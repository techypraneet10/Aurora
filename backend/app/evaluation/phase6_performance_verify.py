"""
Phase 6 Task 5 — Performance, Deterministic Routing & SafeQueryCache Verification.
Measures deterministic routing rate, Gemini calls avoided, cold vs warm latency,
cache hit rate, TTL expiration, workspace isolation, and workspace invalidation.
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.investigation.intent_classifier import build_semantic_intent_contract
from app.investigation.workflow_v2 import run_investigation_v2
from app.investigation.models import AccessContext
from app.services.query_cache import SafeQueryCache, safe_query_cache
from app.services.sql_agent import sql_agent


WORKLOAD = [
    ("What is the total merchandise revenue in 2018-Q1?", ["merchandise_revenue"]),
    ("What is the total merchandise revenue in Bahia (BA) in 2018-Q1?", ["merchandise_revenue"]),
    ("What is the total merchandise revenue and order count for computers_accessories in 2018-Q1?", ["merchandise_revenue"]),
    ("What is the total freight value in 2018-Q2?", ["freight_value"]),
    ("What is the total payment volume in 2018-Q1?", ["payment_volume"]),
    ("How many total orders are there in 2017-Q4?", ["total_orders"]),
    ("What is the average customer review score?", ["avg_review_score"]),
    ("What is the overall order cancellation rate?", ["cancellation_rate"]),
    ("What is the total merchandise revenue by customer state in 2018-Q1?", ["merchandise_revenue"]),
    ("Why did merchandise revenue change between 2018-Q1 and 2018-Q2?", ["merchandise_revenue"]),
]


async def main() -> None:
    safe_query_cache.invalidate_all()
    ctx_ws_a = AccessContext(
        user_id="perf-user-a",
        workspace_id="ws-perf-a",
        role="analyst",
        authorized_datasets=["olist_ecommerce"],
    )
    ctx_ws_b = AccessContext(
        user_id="perf-user-b",
        workspace_id="ws-perf-b",
        role="analyst",
        authorized_datasets=["olist_ecommerce"],
    )

    cold_runs = []
    deterministic_count = 0
    total_gemini_calls = 0
    total_tokens = 0
    total_cost_usd = 0.0

    for q, metrics in WORKLOAD:
        t0 = time.perf_counter()
        if "Why did" in q:
            state = await run_investigation_v2(q, access_context=ctx_ws_a.model_dump(), dialect="postgresql")
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            steps = state.get("step_results") or {}
            det = all(
                s.get("sql_source") in ("deterministic_compiled", "deterministic_template")
                for s in steps.values()
            ) if steps else False
            g_calls = sum(int(s.get("gemini_calls") or 0) for s in steps.values())
            sql_src = "deterministic_template" if det else "llm"
            status = state.get("completion_status", "unknown")
        else:
            contract = build_semantic_intent_contract(q, resolved_metrics=metrics)
            res = await sql_agent.ask(
                q,
                dialect="postgresql",
                semantic_contract=contract,
                cache_scope={
                    "workspace_id": ctx_ws_a.workspace_id,
                    "authorized_dataset_ids": ctx_ws_a.authorized_datasets,
                },
            )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            sql_src = res.get("sql_source", "unknown")
            det = sql_src == "deterministic_compiled"
            g_calls = int(res.get("gemini_calls") or 0)
            status = res.get("status", "unknown")

        if det:
            deterministic_count += 1
        total_gemini_calls += g_calls
        cold_runs.append({
            "question": q,
            "status": status,
            "sql_source": sql_src,
            "deterministic": det,
            "gemini_calls": g_calls,
            "cold_latency_ms": elapsed_ms,
        })

    # Warm runs for the 9 single-step SQL queries (repeat 2x to measure SafeQueryCache hit rate)
    warm_runs = []
    for q, metrics in WORKLOAD[:9]:
        contract = build_semantic_intent_contract(q, resolved_metrics=metrics)
        t0 = time.perf_counter()
        res = await sql_agent.ask(
            q,
            dialect="postgresql",
            semantic_contract=contract,
            cache_scope={
                "workspace_id": ctx_ws_a.workspace_id,
                "authorized_dataset_ids": ctx_ws_a.authorized_datasets,
            },
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        warm_runs.append({
            "question": q,
            "cache_hit": bool(res.get("cache_hit")),
            "warm_latency_ms": elapsed_ms,
        })

    # Workspace isolation check: ws-perf-b must NOT get ws-perf-a cache hit
    c0 = build_semantic_intent_contract(WORKLOAD[0][0], resolved_metrics=WORKLOAD[0][1])
    res_b = await sql_agent.ask(
        WORKLOAD[0][0],
        dialect="postgresql",
        semantic_contract=c0,
        cache_scope={
            "workspace_id": ctx_ws_b.workspace_id,
            "authorized_dataset_ids": ctx_ws_b.authorized_datasets,
        },
    )
    ws_b_cache_hit = bool(res_b.get("cache_hit"))

    # Invalidation & TTL check on SafeQueryCache
    ttl_cache = SafeQueryCache(max_entries=16, ttl_seconds=1)
    k = SafeQueryCache.build_key(
        workspace_id="ws-1",
        authorized_dataset_ids=["olist_ecommerce"],
        dataset_version="olist-v1",
        catalog_version="v2.0.0",
        dialect="postgresql",
        semantic_intent={"metric": "total_orders"},
        normalized_query="SELECT COUNT(*) FROM orders",
        bound_params={},
        model_id="gemini-3.5-flash-lite",
        prompt_version="v2",
    )
    ttl_cache.set(k, {"status": "success", "records": [{"c": 99441}]}, workspace_id="ws-1")
    hit_before_ttl = ttl_cache.get(k, expected_workspace_id="ws-1") is not None
    wrong_ws_blocked = ttl_cache.get(k, expected_workspace_id="ws-2") is None
    time.sleep(1.05)
    expired_after_ttl = ttl_cache.get(k, expected_workspace_id="ws-1") is None

    # Workspace invalidation check
    ttl_cache.set(k, {"status": "success", "records": [{"c": 99441}]}, workspace_id="ws-1")
    removed = ttl_cache.invalidate_workspace("ws-1")
    invalidated_ok = ttl_cache.get(k, expected_workspace_id="ws-1") is None

    cache_stats = safe_query_cache.stats()
    cold_single_latencies = [r["cold_latency_ms"] for r in cold_runs[:9]]
    warm_latencies = [r["warm_latency_ms"] for r in warm_runs]

    summary = {
        "workload_size": len(WORKLOAD),
        "deterministic_routed": deterministic_count,
        "deterministic_routing_rate": round(deterministic_count / len(WORKLOAD), 4),
        "gemini_calls_total": total_gemini_calls,
        "gemini_calls_avoided": deterministic_count,
        "cold_single_step_avg_ms": round(sum(cold_single_latencies) / len(cold_single_latencies), 2),
        "warm_single_step_avg_ms": round(sum(warm_latencies) / len(warm_latencies), 2),
        "warm_cache_hits": sum(1 for r in warm_runs if r["cache_hit"]),
        "warm_cache_hit_rate": round(sum(1 for r in warm_runs if r["cache_hit"]) / len(warm_runs), 4),
        "global_cache_stats": cache_stats,
        "security_checks": {
            "cross_workspace_cache_hit_blocked": not ws_b_cache_hit,
            "ttl_hit_before_expiry": hit_before_ttl,
            "ttl_wrong_workspace_blocked": wrong_ws_blocked,
            "ttl_expired_after_1s": expired_after_ttl,
            "workspace_invalidation_removed": removed,
            "workspace_invalidation_verified": invalidated_ok,
        },
        "cold_runs": cold_runs,
        "warm_runs": warm_runs,
    }

    out_path = Path(__file__).resolve().parents[3] / "docs" / "v2" / "evaluation" / "phase6_performance_results.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("cold_runs", "warm_runs")}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
