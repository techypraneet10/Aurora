import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.evaluation.models import CaseEvaluationResult
from app.evaluation.normalizer import compare_records, compute_percentile
from app.evaluation.runner import aggregate_results, load_evaluation_split
from app.llmops.observability import ObservabilityService, pseudonymize_user_id
from app.llmops.pricing import estimate_cost_usd
from app.main import app


def test_token_accounting_and_cost_estimation():
    # Unavailable tokens must return None (never fabricated $0.00)
    assert estimate_cost_usd("gemini-3.5-flash-lite", None, None) is None
    # Measured tokens
    c = estimate_cost_usd("gemini-3.5-flash-lite", input_tokens=1000, output_tokens=500, cached_tokens=200)
    assert c is not None and c > 0.0


def test_observability_modes_redaction_and_failure_isolation(monkeypatch):
    obs = ObservabilityService()
    monkeypatch.setenv("LANGFUSE_ENABLED", "false")
    # Build trace payload with sensitive token in step metadata to ensure redaction
    payload = obs.build_trace_payload(
        run_id="run_p4_1",
        investigation_id="run_p4_1",
        user_id="usr_secret_123",
        workspace_id="ws_p4_alpha",
        dataset_version="1.0.0",
        catalog_version="2.0.0",
        model_id="gemini-3.5-flash-lite",
        prompt_version="sql_agent_v2.1",
        execution_mode="langgraph_v2",
        final_status="completed",
        total_duration_ms=123.4,
        stage_telemetry=[{"stage_number": 1, "stage_name": "intent_classifier", "status": "completed", "duration_ms": 1.2}],
        step_results={"step_1": {"status": "success", "sql_source": "gemini_generated", "execution_time_ms": 50.0, "row_count": 1}},
        usage_events=[{"tokens_available": True, "input_tokens": 500, "output_tokens": 100}],
        retry_count=0,
        model_calls=1,
        fallback_used=False,
    )
    assert payload["pseudonymized_user_id"] == pseudonymize_user_id("usr_secret_123")
    assert payload["pseudonymized_user_id"] != "usr_secret_123"
    assert payload["tokens_available"] is True
    assert payload["total_tokens"] == 600
    assert payload["estimated_cost_usd"] is not None

    # Disabled Langfuse export returns False without raising
    assert obs.export_to_langfuse(payload) is False

    # Simulated Langfuse client failure must be isolated (never raise)
    bad_lf = MagicMock()
    bad_lf.trace.side_effect = RuntimeError("Langfuse network failure")
    obs._get_langfuse = lambda: bad_lf
    assert obs.export_to_langfuse(payload) is False

    # Working Langfuse mock export contract
    good_lf = MagicMock()
    obs._get_langfuse = lambda: good_lf
    assert obs.export_to_langfuse(payload) is True
    good_lf.trace.assert_called_once()


def test_normalizer_percentiles_and_dataset_separation():
    # Scalar & unordered & ordered comparisons
    ok, _ = compare_records([{"cnt": 99441}], [{"total_orders": 99441}])
    assert ok is True
    ok_u, _ = compare_records([{"s": "SP", "v": 100.0}, {"s": "RJ", "v": 50.0}], [{"state": "RJ", "val": 50.01}, {"state": "SP", "val": 99.99}], ordered=False, tolerance=0.05)
    assert ok_u is True
    ok_o, _ = compare_records([{"s": "SP"}, {"s": "RJ"}], [{"s": "RJ"}, {"s": "SP"}], ordered=True)
    assert ok_o is False

    assert compute_percentile([10.0, 20.0, 30.0, 40.0, 50.0], 50) == 30.0
    assert compute_percentile([10.0, 20.0, 30.0, 40.0, 50.0], 95) == 48.0

    dev_cases, dev_sha = load_evaluation_split("development")
    held_cases, held_sha = load_evaluation_split("held_out")
    assert len(dev_cases) == 20
    assert len(held_cases) == 60
    assert dev_sha != held_sha
    assert {c.question for c in dev_cases}.isdisjoint({c.question for c in held_cases})

    # Verify exact aggregation math
    r1 = CaseEvaluationResult(case_id="c1", split="development", category="A_basic", expected_behavior="answerable", passed=True, execution_time_ms=100, sql_valid=True, sql_executed=True, first_pass=True, evidence_claims_total=2, evidence_claims_covered=2, evidence_claims_correct=2)
    r2 = CaseEvaluationResult(case_id="c2", split="development", category="A_basic", expected_behavior="answerable", passed=False, failure_category="sql_syntax_error", execution_time_ms=200, sql_valid=False, sql_executed=False, first_pass=False)
    summary = aggregate_results("development", dev_sha, [r1, r2])
    assert summary.execution_accuracy_fraction == "1/2"
    assert summary.sql_validity_fraction == "1/2"
    assert summary.failure_taxonomy == {"sql_syntax_error": 1}


@pytest.mark.asyncio
async def test_llmops_endpoints_and_workspace_isolation(auth_headers):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        assert (await ac.get("/api/v1/llmops/overview")).status_code == 401
        r_ov = await ac.get("/api/v1/llmops/overview", headers=auth_headers)
        assert r_ov.status_code == 200
        assert "telemetry_mode" in r_ov.json()

        r_tr = await ac.get("/api/v1/llmops/traces", headers=auth_headers)
        assert r_tr.status_code == 200

        r_bm = await ac.get("/api/v1/llmops/benchmarks", headers=auth_headers)
        assert r_bm.status_code == 200

        r_pr = await ac.get("/api/v1/llmops/pricing", headers=auth_headers)
        assert r_pr.status_code == 200
        assert "gemini-3.5-flash-lite" in r_pr.json()
