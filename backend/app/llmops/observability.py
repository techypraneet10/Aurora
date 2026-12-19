import hashlib
import json
import uuid
from typing import Any, Dict, List, Optional

from app.config import get_settings
from app.llmops.pricing import estimate_cost_usd
from app.security.audit_service import redact_sensitive
from app.utils.logger import logger


def pseudonymize_user_id(user_id: Optional[str]) -> str:
    if not user_id:
        return "anon"
    return hashlib.sha256(f"aurora-telemetry:{user_id}".encode("utf-8")).hexdigest()[:16]


class ObservabilityService:
    """
    Reusable LLMOps observability abstraction supporting:
      - disabled mode (LANGFUSE_ENABLED=False and no export)
      - local structured trace persistence (InvestigationTraceRecord)
      - Langfuse SDK export when LANGFUSE_ENABLED=True and keys are configured

    Telemetry failures never break normal analytics execution.
    """

    def __init__(self) -> None:
        self._langfuse_client = None

    def get_mode(self) -> str:
        s = get_settings()
        if s.LANGFUSE_ENABLED and s.LANGFUSE_PUBLIC_KEY and s.LANGFUSE_SECRET_KEY:
            return "langfuse"
        if s.LANGFUSE_ENABLED:
            return "disabled"
        return "local_structured"

    def _get_langfuse(self):
        if self.get_mode() != "langfuse":
            return None
        if self._langfuse_client is None:
            try:
                from langfuse import Langfuse
                s = get_settings()
                self._langfuse_client = Langfuse(
                    public_key=s.LANGFUSE_PUBLIC_KEY,
                    secret_key=s.LANGFUSE_SECRET_KEY,
                    host=s.LANGFUSE_HOST,
                )
            except Exception as exc:
                logger.warning(f"Langfuse initialization failed (falling back to local telemetry): {exc}")
                return None
        return self._langfuse_client

    def build_trace_payload(
        self,
        *,
        run_id: str,
        investigation_id: str,
        user_id: Optional[str],
        workspace_id: str,
        dataset_version: str,
        catalog_version: str,
        model_id: str,
        prompt_version: str,
        execution_mode: str,
        final_status: str,
        total_duration_ms: float,
        stage_telemetry: List[Dict[str, Any]],
        step_results: Dict[str, Any],
        usage_events: Optional[List[Dict[str, Any]]] = None,
        retry_count: int = 0,
        model_calls: int = 0,
        fallback_used: bool = False,
    ) -> Dict[str, Any]:
        trace_id = f"tr_{uuid.uuid4().hex[:16]}"
        pseudo_user = pseudonymize_user_id(user_id)

        # Aggregate measured provider-reported tokens ONLY when actually reported
        measured_events = [u for u in (usage_events or []) if u.get("tokens_available")]
        if measured_events:
            in_tok = sum(u.get("input_tokens") or 0 for u in measured_events)
            out_tok = sum(u.get("output_tokens") or 0 for u in measured_events)
            cached_tok = sum(u.get("cached_tokens") or 0 for u in measured_events)
            think_tok = sum(u.get("thinking_tokens") or 0 for u in measured_events)
            tot_tok = sum(u.get("total_tokens") or ((u.get("input_tokens") or 0) + (u.get("output_tokens") or 0)) for u in measured_events)
            tokens_available = True
            est_cost = estimate_cost_usd(model_id, in_tok, out_tok, cached_tok)
        else:
            in_tok = out_tok = cached_tok = think_tok = tot_tok = None
            tokens_available = False
            est_cost = None

        # Build privacy-safe spans (redact all metadata)
        stage_spans = [
            redact_sensitive(
                {
                    "span_type": "stage",
                    "stage_number": st.get("stage_number"),
                    "name": st.get("stage_name"),
                    "status": st.get("status"),
                    "duration_ms": st.get("duration_ms"),
                    "retries": st.get("retries", 0),
                    "fallback_used": st.get("fallback_used", False),
                }
            )
            for st in stage_telemetry
        ]
        child_spans = [
            redact_sensitive(
                {
                    "span_type": "db_step",
                    "step_id": sid,
                    "status": sr.get("status"),
                    "sql_source": sr.get("sql_source"),
                    "execution_time_ms": sr.get("execution_time_ms"),
                    "row_count": sr.get("row_count"),
                    "retry_count": sr.get("retry_count", 0),
                }
            )
            for sid, sr in (step_results or {}).items()
        ]

        return {
            "trace_id": trace_id,
            "run_id": run_id,
            "investigation_id": investigation_id,
            "workspace_id": workspace_id,
            "pseudonymized_user_id": pseudo_user,
            "dataset_version": dataset_version,
            "catalog_version": catalog_version,
            "model_id": model_id,
            "prompt_version": prompt_version,
            "execution_mode": execution_mode,
            "final_status": final_status,
            "total_duration_ms": round(total_duration_ms, 2),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "cached_tokens": cached_tok,
            "thinking_tokens": think_tok,
            "total_tokens": tot_tok,
            "tokens_available": tokens_available,
            "model_calls": model_calls,
            "retry_count": retry_count,
            "fallback_used": fallback_used,
            "estimated_cost_usd": est_cost,
            "telemetry_mode": self.get_mode(),
            "spans": {"stages": stage_spans, "children": child_spans},
        }

    def export_to_langfuse(self, trace_payload: Dict[str, Any]) -> bool:
        """
        Safely exports privacy-redacted trace & spans to Langfuse when enabled.
        Returns True if exported, False otherwise. Never raises.
        """
        lf = self._get_langfuse()
        if lf is None:
            return False
        try:
            safe_meta = redact_sensitive(
                {
                    "run_id": trace_payload["run_id"],
                    "workspace_id": trace_payload["workspace_id"],
                    "dataset_version": trace_payload["dataset_version"],
                    "catalog_version": trace_payload["catalog_version"],
                    "prompt_version": trace_payload["prompt_version"],
                    "execution_mode": trace_payload["execution_mode"],
                    "final_status": trace_payload["final_status"],
                }
            )
            trace = lf.trace(
                id=trace_payload["trace_id"],
                name="aurora_v2_investigation",
                user_id=trace_payload["pseudonymized_user_id"],
                metadata=safe_meta,
            )
            for st in trace_payload["spans"]["stages"]:
                trace.span(name=st["name"], metadata=st)
            if trace_payload["tokens_available"]:
                trace.generation(
                    name="gemini_sql_and_reasoning",
                    model=trace_payload["model_id"],
                    usage={
                        "input": trace_payload["input_tokens"],
                        "output": trace_payload["output_tokens"],
                        "total": trace_payload["total_tokens"],
                    },
                )
            lf.flush()
            return True
        except Exception as exc:
            logger.warning(f"Langfuse export failed (isolated): {exc}")
            return False


observability_service = ObservabilityService()
