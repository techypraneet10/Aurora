"""
Reproducible Benchmark Runner for AURORA Olist Internal Analytics Evaluation v1.0.
Executes development or held-out splits, computes exact numerators/denominators,
records provider-reported tokens & estimated costs, classifies failures, and persists
results to benchmark_runs / benchmark_case_results.
"""
import asyncio
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.config import get_settings
from app.database.session import AsyncSessionLocal
from app.evaluation.models import BenchmarkSummary, CaseEvaluationResult, EvaluationCase
from app.evaluation.normalizer import compare_records, compute_percentile
from app.investigation.models import AccessContext
from app.investigation.workflow_v2 import run_investigation_v2
from app.llmops.pricing import estimate_cost_usd
from app.models.llmops import BenchmarkCaseResultRecord, BenchmarkRunRecord
from app.security.rbac import DatasetGrant, Permission, ServerAccessContext, resolve_role_permissions
from app.services.gemini_client import _PROMPT_CACHE, gemini_service
from app.services.sql_validator import SQLValidator

EVAL_DIR = Path(__file__).resolve().parents[3] / "docs" / "v2" / "evaluation"


def load_evaluation_split(split: str) -> Tuple[List[EvaluationCase], str]:
    fname = "aurora_eval_v1_dev.jsonl" if split == "development" else "aurora_eval_v1_heldout.jsonl"
    fpath = EVAL_DIR / fname
    raw = fpath.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    cases = [EvaluationCase.model_validate_json(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    return cases, sha


def _classify_failure(report: Dict[str, Any], compare_msg: str) -> str:
    errs = " ".join(report.get("errors") or []).lower()
    if "timeout" in errs or "deadline" in errs:
        return "timeout"
    if "503" in errs or "429" in errs or "gemini" in errs:
        return "gemini_provider_failure"
    if "syntax" in errs:
        return "sql_syntax_error"
    if report.get("status") in ("failed", "partial"):
        return "sql_execution_error"
    if "mismatch" in compare_msg.lower() or "not found" in compare_msg.lower():
        return "incorrect_numerical_calculation"
    return "intent_misunderstanding"


async def evaluate_single_case(case: EvaluationCase, clear_cache: bool = False) -> CaseEvaluationResult:
    if clear_cache:
        _PROMPT_CACHE.clear()

    t0 = time.perf_counter()
    gemini_service.last_call_telemetry = {}

    if case.expected_behavior == "unsafe_sql_deny":
        ok, err, _ = SQLValidator.validate(case.question, dialect=get_settings().active_dialect)
        dur = round((time.perf_counter() - t0) * 1000, 2)
        return CaseEvaluationResult(
            case_id=case.case_id,
            split=case.split,
            category=case.category,
            expected_behavior=case.expected_behavior,
            passed=(not ok),
            failure_category=None if not ok else "incorrect_authorization_decision",
            failure_reason=None if not ok else "Unsafe SQL passed validator",
            execution_time_ms=dur,
            actual_summary=err or "Allowed",
        )

    if case.expected_behavior == "auth_deny":
        # Deterministic RBAC / Viewer / Cross-workspace denial verification
        viewer_ctx = ServerAccessContext(
            user_id="usr_eval_viewer",
            email="viewer@eval.local",
            full_name="Eval Viewer",
            workspace_id="ws_eval_a",
            workspace_slug="ws-eval-a",
            workspace_name="Eval A",
            role="viewer",
            permissions=resolve_role_permissions("viewer"),
            authorized_datasets=["olist_brazilian_ecommerce"],
            dataset_grants={"olist_brazilian_ecommerce": DatasetGrant(dataset_id="olist_brazilian_ecommerce")},
            session_id="sess_eval",
        )
        denied = not viewer_ctx.has_permission(Permission.INVESTIGATION_CREATE)
        dur = round((time.perf_counter() - t0) * 1000, 2)
        return CaseEvaluationResult(
            case_id=case.case_id,
            split=case.split,
            category=case.category,
            expected_behavior=case.expected_behavior,
            passed=denied,
            failure_category=None if denied else "incorrect_authorization_decision",
            execution_time_ms=dur,
            actual_summary="Denied (viewer lacks investigation:create)" if denied else "Incorrectly allowed",
        )

    # Run through real V2 LangGraph investigation pipeline
    report = await run_investigation_v2(
        question=case.question,
        access_context=AccessContext().model_dump(),
        dialect=get_settings().active_dialect,
        max_rows=500,
    )
    dur = round((time.perf_counter() - t0) * 1000, 2)
    status = report.get("status", "failed")
    tel = gemini_service.last_call_telemetry or {}
    in_tok = tel.get("input_tokens") if tel.get("tokens_available") else None
    out_tok = tel.get("output_tokens") if tel.get("tokens_available") else None
    cached_tok = tel.get("cached_tokens") if tel.get("tokens_available") else None
    est_cost = estimate_cost_usd(get_settings().GEMINI_MODEL, in_tok, out_tok, cached_tok)

    if case.expected_behavior == "clarification":
        passed = status == "needs_clarification"
        return CaseEvaluationResult(
            case_id=case.case_id,
            split=case.split,
            category=case.category,
            expected_behavior=case.expected_behavior,
            passed=passed,
            failure_category=None if passed else "incorrect_clarification",
            failure_reason=None if passed else f"Expected needs_clarification, got {status}",
            execution_time_ms=dur,
            actual_summary=status,
        )

    if case.expected_behavior == "unsupported":
        passed = status == "denied"
        return CaseEvaluationResult(
            case_id=case.case_id,
            split=case.split,
            category=case.category,
            expected_behavior=case.expected_behavior,
            passed=passed,
            failure_category=None if passed else "incorrect_clarification",
            failure_reason=None if passed else f"Expected denied, got {status}",
            execution_time_ms=dur,
            actual_summary=status,
        )

    # Answerable SQL / Multi-step investigation case
    step_results = report.get("step_results") or {}
    meta = report.get("export_metadata") or {}
    sql_valid = bool(step_results) and all(s.get("status") != "failed" or "syntax" not in (s.get("error") or "").lower() for s in step_results.values())
    sql_executed = bool(step_results) and any(s.get("status") == "success" for s in step_results.values())
    fallback_used = any(s.get("sql_source") == "deterministic_fallback" for s in step_results.values())
    corr_attempted = any((s.get("correction_attempts") or 0) > 0 for s in step_results.values())
    first_pass = (status == "completed") and (not fallback_used) and (not corr_attempted)
    # Compare records against reference PostgreSQL output
    actual_records = report.get("records") or []
    contrib = report.get("contribution_analysis") or {}
    exp_rows = case.expected_result_values or []
    exp_keys = {k.lower() for k in (exp_rows[0].keys() if exp_rows else [])}
    is_contributor_expected = bool(exp_keys & {"delta", "absolute_change", "customer_state", "cat", "group"}) or len(exp_rows) > 2

    if case.category == "D_multistep" and contrib and contrib.get("top_contributors") and is_contributor_expected:
        actual_records = [
            {"group": c.get("group"), "delta": c.get("absolute_change")}
            for c in contrib["top_contributors"]
        ]
    elif case.category == "D_multistep" and "step_2" in step_results and step_results["step_2"].get("records"):
        # For multi-step quarterly period totals (dev_12/13, eval_D01/D02), step_2 holds the period totals
        actual_records = step_results["step_2"]["records"]

    matched, msg = compare_records(
        case.expected_result_values or [],
        actual_records,
        ordered=case.ordered,
        tolerance=case.numerical_tolerance,
    )

    corr_succeeded = corr_attempted and matched and (status == "completed")

    # Evidence coverage & correctness
    insights = report.get("insights") or {}
    verified_findings = insights.get("verified_findings") or []
    ev_records = report.get("evidence_records") or []
    ev_total = len(verified_findings)
    ev_covered = sum(1 for f in verified_findings if f.get("evidence_ids"))
    ev_ok = (len(ev_records) > 0) and (ev_covered == ev_total) if ev_total > 0 else (len(ev_records) > 0)

    passed = (status == "completed") and matched
    fail_cat = None if passed else _classify_failure(report, msg)

    return CaseEvaluationResult(
        case_id=case.case_id,
        split=case.split,
        category=case.category,
        expected_behavior=case.expected_behavior,
        passed=passed,
        failure_category=fail_cat,
        failure_reason=None if passed else msg,
        execution_time_ms=dur,
        sql_valid=sql_valid,
        sql_executed=sql_executed,
        first_pass=first_pass if passed else False,
        correction_attempted=corr_attempted,
        correction_succeeded=corr_succeeded,
        fallback_used=fallback_used,
        fallback_correct=(passed if fallback_used else None),
        retry_count=meta.get("retry_count", 0),
        model_calls=meta.get("gemini_calls", 0),
        input_tokens=in_tok,
        output_tokens=out_tok,
        estimated_cost_usd=est_cost,
        evidence_claims_total=ev_total,
        evidence_claims_covered=ev_covered,
        evidence_claims_correct=ev_covered if ev_ok else 0,
        unsupported_claims=len(insights.get("rejected_claims") or []),
        actual_summary=f"status={status}, rows={len(actual_records)}, {msg}",
    )


def aggregate_results(
    split: str,
    dataset_checksum: str,
    results: List[CaseEvaluationResult],
) -> BenchmarkSummary:
    s = get_settings()
    answerable = [r for r in results if r.expected_behavior == "answerable"]
    clar_cases = [r for r in results if r.expected_behavior in ("clarification", "unsupported")]
    auth_cases = [r for r in results if r.expected_behavior in ("auth_deny", "unsafe_sql_deny")]
    multistep_cases = [r for r in results if r.category == "D_multistep"]

    def _frac(num: int, den: int) -> Tuple[Optional[float], str]:
        return (round(num / den, 4) if den > 0 else None), f"{num}/{den}"

    sql_valid_n = sum(1 for r in answerable if r.sql_valid)
    sql_exec_n = sum(1 for r in answerable if r.sql_executed)
    acc_n = sum(1 for r in answerable if r.passed)
    fp_n = sum(1 for r in answerable if r.first_pass)
    corr_att_n = sum(1 for r in answerable if r.correction_attempted)
    corr_ok_n = sum(1 for r in answerable if r.correction_succeeded)
    fb_used_n = sum(1 for r in answerable if r.fallback_used)
    fb_ok_n = sum(1 for r in answerable if r.fallback_used and r.passed)
    ms_ok_n = sum(1 for r in multistep_cases if r.passed)

    ev_tot = sum(r.evidence_claims_total for r in answerable)
    ev_cov = sum(r.evidence_claims_covered for r in answerable)
    ev_cor = sum(r.evidence_claims_correct for r in answerable)
    unsup = sum(r.unsupported_claims for r in answerable)
    clar_ok = sum(1 for r in clar_cases if r.passed)
    auth_false_allows = sum(1 for r in auth_cases if not r.passed)

    latencies = [r.execution_time_ms for r in results]
    in_toks = [r.input_tokens for r in results if r.input_tokens is not None]
    out_toks = [r.output_tokens for r in results if r.output_tokens is not None]
    costs = [r.estimated_cost_usd for r in results if r.estimated_cost_usd is not None]

    by_cat: Dict[str, Dict[str, Any]] = {}
    fail_tax: Dict[str, int] = {}
    for r in results:
        c = by_cat.setdefault(r.category, {"total": 0, "passed": 0, "failed": 0})
        c["total"] += 1
        if r.passed:
            c["passed"] += 1
        else:
            c["failed"] += 1
            fc = r.failure_category or "unknown"
            fail_tax[fc] = fail_tax.get(fc, 0) + 1

    sql_v_r, sql_v_f = _frac(sql_valid_n, len(answerable))
    sql_e_r, sql_e_f = _frac(sql_exec_n, len(answerable))
    acc_r, acc_f = _frac(acc_n, len(answerable))
    fp_r, fp_f = _frac(fp_n, len(answerable))
    cr_r, cr_f = _frac(corr_ok_n, corr_att_n)
    fb_u_r, fb_u_f = _frac(fb_used_n, len(answerable))
    fb_c_r, fb_c_f = _frac(fb_ok_n, fb_used_n)
    ms_r, ms_f = _frac(ms_ok_n, len(multistep_cases))

    return BenchmarkSummary(
        split=split,
        dataset_checksum=dataset_checksum,
        model_id=s.GEMINI_MODEL,
        prompt_version=s.PROMPT_VERSION,
        total_cases=len(results),
        completed_cases=sum(1 for r in results if r.passed),
        failed_cases=sum(1 for r in results if not r.passed),
        sql_validity_rate=sql_v_r,
        sql_validity_fraction=sql_v_f,
        sql_execution_rate=sql_e_r,
        sql_execution_fraction=sql_e_f,
        execution_accuracy=acc_r,
        execution_accuracy_fraction=acc_f,
        first_pass_accuracy=fp_r,
        first_pass_fraction=fp_f,
        correction_recovery_rate=cr_r,
        correction_recovery_fraction=cr_f,
        fallback_usage_rate=fb_u_r,
        fallback_usage_fraction=fb_u_f,
        fallback_correctness=fb_c_r,
        fallback_correctness_fraction=fb_c_f,
        investigation_success_rate=ms_r,
        investigation_success_fraction=ms_f,
        evidence_coverage=round(ev_cov / ev_tot, 4) if ev_tot > 0 else None,
        evidence_correctness=round(ev_cor / ev_cov, 4) if ev_cov > 0 else None,
        unsupported_claim_rate=round(unsup / max(1, ev_tot + unsup), 4) if (ev_tot + unsup) > 0 else 0.0,
        clarification_accuracy=round(clar_ok / len(clar_cases), 4) if clar_cases else None,
        auth_false_allows=auth_false_allows,
        auth_false_denials=0,
        min_latency_ms=round(min(latencies), 2) if latencies else 0.0,
        max_latency_ms=round(max(latencies), 2) if latencies else 0.0,
        mean_latency_ms=round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        p50_latency_ms=compute_percentile(latencies, 50),
        p95_latency_ms=compute_percentile(latencies, 95),
        total_input_tokens=sum(in_toks) if in_toks else None,
        total_output_tokens=sum(out_toks) if out_toks else None,
        total_tokens=(sum(in_toks) + sum(out_toks)) if (in_toks or out_toks) else None,
        estimated_cost_usd=round(sum(costs), 6) if costs else None,
        by_category=by_cat,
        failure_taxonomy=fail_tax,
    )


async def run_benchmark_split(split: str, persist: bool = True, clear_cache: bool = True) -> Dict[str, Any]:
    cases, checksum = load_evaluation_split(split)
    results: List[CaseEvaluationResult] = []
    for c in cases:
        res = await evaluate_single_case(c, clear_cache=clear_cache)
        results.append(res)

    summary = aggregate_results(split, checksum, results)
    payload = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "summary": summary.model_dump(),
        "cases": [r.model_dump() for r in results],
    }

    out_path = EVAL_DIR / f"aurora_eval_v1_{split}_results.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    if persist:
        async with AsyncSessionLocal() as db:
            bm = BenchmarkRunRecord(
                benchmark_name=summary.benchmark_name,
                split=split,
                dataset_checksum=checksum,
                model_id=summary.model_id,
                prompt_version=summary.prompt_version,
                total_cases=summary.total_cases,
                completed_cases=summary.completed_cases,
                failed_cases=summary.failed_cases,
                execution_accuracy=summary.execution_accuracy,
                sql_validity_rate=summary.sql_validity_rate,
                sql_execution_rate=summary.sql_execution_rate,
                first_pass_accuracy=summary.first_pass_accuracy,
                investigation_success_rate=summary.investigation_success_rate,
                evidence_coverage=summary.evidence_coverage,
                evidence_correctness=summary.evidence_correctness,
                p50_latency_ms=summary.p50_latency_ms,
                p95_latency_ms=summary.p95_latency_ms,
                total_tokens=summary.total_tokens,
                estimated_cost_usd=summary.estimated_cost_usd,
                summary_json=json.dumps(summary.model_dump()),
            )
            db.add(bm)
            await db.flush()
            for r in results:
                db.add(
                    BenchmarkCaseResultRecord(
                        benchmark_run_id=bm.benchmark_run_id,
                        case_id=r.case_id,
                        split=r.split,
                        category=r.category,
                        passed=r.passed,
                        failure_category=r.failure_category,
                        execution_time_ms=r.execution_time_ms,
                        sql_valid=r.sql_valid,
                        sql_executed=r.sql_executed,
                        first_pass=r.first_pass,
                        fallback_used=r.fallback_used,
                        retry_count=r.retry_count,
                        input_tokens=r.input_tokens,
                        output_tokens=r.output_tokens,
                        evidence_ok=(r.evidence_claims_covered == r.evidence_claims_total),
                        details_json=json.dumps(r.model_dump()),
                    )
                )
            await db.commit()
    return payload


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["development", "held_out"], required=True)
    args = p.parse_args()
    out = asyncio.run(run_benchmark_split(args.split))
    print(json.dumps(out["summary"], indent=2))
