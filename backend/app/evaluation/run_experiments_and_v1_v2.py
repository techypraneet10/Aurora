"""
Runs controlled optimization experiments (A, E, F) on development cases,
V1 vs V2 comparison on mutually supported questions, and Flagship regression.
Saves results to docs/v2/evaluation/phase4_experiments_and_v1_v2.json.
"""
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings
from app.evaluation.runner import EVAL_DIR, evaluate_single_case, load_evaluation_split
from app.graph.workflow import aurora_workflow
from app.investigation.models import AccessContext
from app.investigation.workflow_v2 import run_investigation_v2
from app.semantic.catalog_service import semantic_catalog_service
from app.services.gemini_client import _PROMPT_CACHE, gemini_service
from app.services.schema_service import schema_discovery_service
from app.services.sql_executor import sql_executor


async def main() -> None:
    dev_cases, _ = load_evaluation_split("development")
    results: dict = {"executed_at_utc": datetime.now(timezone.utc).isoformat()}

    # Experiment A: Schema Context Token Size (Full Schema vs Focused Semantic Catalog)
    full_schema_text = json.dumps(schema_discovery_service.discover_schema().get("tables", {}), default=str)
    focused_texts = [
        semantic_catalog_service.generate_relevant_context(c.question, dialect="postgresql")
        for c in dev_cases[:5]
    ]
    results["experiment_a_schema_context"] = {
        "hypothesis": "Focused semantic catalog context reduces prompt characters/tokens vs full raw schema.",
        "full_schema_chars": len(full_schema_text),
        "avg_focused_context_chars": round(sum(len(t) for t in focused_texts) / len(focused_texts), 1),
        "reduction_pct": round(
            100.0 * (1.0 - (sum(len(t) for t in focused_texts) / len(focused_texts)) / max(1, len(full_schema_text))),
            2,
        ),
    }

    # Experiment E: PostgreSQL EXPLAIN ANALYZE on 3 approved reference queries
    explain_queries = {
        "dev_02_merchandise_revenue": "SELECT ROUND(SUM(price)::numeric, 2) FROM order_items",
        "dev_06_top_5_states": "SELECT c.customer_state, ROUND(SUM(oi.price)::numeric, 2) FROM orders o JOIN customers c ON o.customer_id = c.customer_id JOIN order_items oi ON o.order_id = oi.order_id GROUP BY c.customer_state ORDER BY 2 DESC LIMIT 5",
        "dev_12_q1_q2_totals": "SELECT CASE WHEN o.order_purchase_timestamp < '2018-04-01' THEN '2018-Q1' ELSE '2018-Q2' END AS q, ROUND(SUM(oi.price)::numeric, 2) FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.order_purchase_timestamp >= '2018-01-01' AND o.order_purchase_timestamp < '2018-07-01' GROUP BY 1",
    }
    exp_e = {}
    for name, q in explain_queries.items():
        res = sql_executor.execute_query(f"EXPLAIN (ANALYZE, FORMAT JSON) {q}", dialect="postgresql", max_rows=10)
        plan_info = res["records"][0]["QUERY PLAN"][0] if res["status"] == "success" and res["records"] else {}
        exp_e[name] = {
            "planning_time_ms": plan_info.get("Planning Time"),
            "execution_time_ms": plan_info.get("Execution Time"),
        }
    results["experiment_e_pg_query_plans"] = exp_e

    # Experiment F: Cold vs Warm Prompt Cache (dev_01, 3 repetitions)
    _PROMPT_CACHE.clear()
    cold_res = await evaluate_single_case(dev_cases[0], clear_cache=True)
    warm_latencies = []
    for _ in range(3):
        wr = await evaluate_single_case(dev_cases[0], clear_cache=False)
        warm_latencies.append(wr.execution_time_ms)
    results["experiment_f_caching"] = {
        "case_id": dev_cases[0].case_id,
        "cold_ms": cold_res.execution_time_ms,
        "warm_repetitions_ms": warm_latencies,
        "warm_mean_ms": round(sum(warm_latencies) / len(warm_latencies), 2),
    }

    # V1 vs V2 Comparison on 5 mutually supported questions (dev_01..dev_05)
    v1_vs_v2 = []
    for c in dev_cases[:5]:
        _PROMPT_CACHE.clear()
        t0 = time.perf_counter()
        v1_state = await aurora_workflow.ainvoke(
            {"user_question": c.question, "query": c.question, "max_rows": 500, "traces": [], "errors": []}
        )
        v1_ms = round((time.perf_counter() - t0) * 1000, 2)
        v1_resp = v1_state.get("final_response") or {}

        _PROMPT_CACHE.clear()
        v2_res = await evaluate_single_case(c, clear_cache=True)
        v1_vs_v2.append(
            {
                "case_id": c.case_id,
                "question": c.question,
                "v1_status": v1_resp.get("status"),
                "v1_latency_ms": v1_ms,
                "v1_records": v1_resp.get("records"),
                "v2_passed": v2_res.passed,
                "v2_latency_ms": v2_res.execution_time_ms,
                "v2_tokens": (v2_res.input_tokens or 0) + (v2_res.output_tokens or 0) if v2_res.input_tokens is not None else None,
            }
        )
    results["v1_vs_v2_comparison"] = v1_vs_v2

    # Flagship Investigation Regression
    t0 = time.perf_counter()
    flag_rep = await run_investigation_v2(
        question=dev_cases[11].question,
        access_context=AccessContext().model_dump(),
        dialect=get_settings().active_dialect,
    )
    flag_ms = round((time.perf_counter() - t0) * 1000, 2)
    ca = flag_rep.get("contribution_analysis") or {}
    results["flagship_regression"] = {
        "run_id": flag_rep.get("run_id"),
        "status": flag_rep.get("status"),
        "duration_ms": flag_ms,
        "previous_total": ca.get("previous_total"),
        "current_total": ca.get("current_total"),
        "overall_change": ca.get("overall_change"),
        "reconciled": ca.get("reconciled"),
        "reconciliation_delta": ca.get("reconciliation_delta"),
        "top_5_states": [
            {"group": g["group"], "absolute_change": g["absolute_change"]}
            for g in (ca.get("top_contributors") or [])[:5]
        ],
        "evidence_count": len(flag_rep.get("evidence_records") or []),
        "stage_telemetry": flag_rep.get("stage_telemetry"),
    }

    out_path = EVAL_DIR / "phase4_experiments_and_v1_v2.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
