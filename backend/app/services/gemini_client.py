import asyncio
import hashlib
import random
import time
from typing import Any, Dict, Optional, Tuple
from google import genai
from google.genai import types
from app.config import get_settings
from app.utils.logger import logger

_PROMPT_CACHE: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 3600  # 1 hour in-memory cache for identical queries

TRANSIENT_MARKERS = (
    "429",
    "500",
    "502",
    "503",
    "504",
    "resource_exhausted",
    "unavailable",
    "internal",
    "bad gateway",
    "service unavailable",
    "gateway timeout",
    "quota",
    "timeouterror",
    "readtimeout",
    "connecttimeout",
    "connectionerror",
    "deadline",
    "high demand",
)

PERMANENT_MARKERS = (
    "400",
    "401",
    "403",
    "invalid_argument",
    "permission_denied",
    "unauthenticated",
    "api key not valid",
    "invalid api key",
    "per_day",
    "requestsperday",
    "requests per day",
    "per day limit",
    "daily_limit",
    "limit: 0",
)

_PACING_LOCK = asyncio.Lock()
_LAST_REQUEST_TS = 0.0


class GeminiNotConfiguredError(Exception):
    """Raised when an operation requires the Gemini API key but none is configured."""
    pass


def classify_gemini_error(exc: Exception) -> Tuple[bool, Optional[float]]:
    """
    Determines whether a Gemini exception is transient (retryable) and extracts
    a Retry-After delay in seconds if available.
    """
    err_str = (str(exc) + " " + repr(exc)).lower()
    if any(pm in err_str for pm in PERMANENT_MARKERS):
        return False, None

    is_transient = isinstance(exc, (asyncio.TimeoutError, TimeoutError, ConnectionError)) or any(
        tm in err_str for tm in TRANSIENT_MARKERS
    )

    retry_after: Optional[float] = None
    resp = getattr(exc, "response", None)
    if resp is not None and hasattr(resp, "headers"):
        ra = resp.headers.get("retry-after") or resp.headers.get("Retry-After")
        if ra:
            try:
                retry_after = float(ra)
            except ValueError:
                retry_after = None
    return is_transient, retry_after


class GeminiService:
    def __init__(self):
        self.settings = get_settings()
        self._client: Optional[genai.Client] = None
        self.last_call_telemetry: Dict[str, Any] = {}

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.GEMINI_API_KEY)

    def get_client(self) -> genai.Client:
        if not self.is_configured:
            raise GeminiNotConfiguredError(
                "GEMINI_API_KEY is not configured in backend/.env. "
                "Please configure a valid API key to enable autonomous AI intelligence."
            )

        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        if self._client is None or getattr(self, "_loop", None) != current_loop:
            self._client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
            self._loop = current_loop
            logger.info("Initialized Google GenAI client successfully.")
        return self._client

    async def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        deadline_monotonic: Optional[float] = None,
    ) -> str:
        """
        Calls real Gemini model with in-memory caching, bounded retries (429/500/502/503/504/network),
        exponential backoff with jitter, Retry-After support, and deadline enforcement.
        """
        client = self.get_client()
        model_name = self.settings.GEMINI_MODEL

        cache_key = hashlib.sha256(
            f"{model_name}:{system_instruction or ''}:{prompt}".encode("utf-8")
        ).hexdigest()

        now = time.time()
        if cache_key in _PROMPT_CACHE:
            cached = _PROMPT_CACHE[cache_key]
            if now - cached["timestamp"] < CACHE_TTL_SECONDS:
                logger.info("Serving Gemini response from in-memory cache.")
                self.last_call_telemetry = {"cached": True, "retries": 0, "calls": 0}
                return cached["text"]

        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction if system_instruction else None,
        )

        max_retries = max(1, int(getattr(self.settings, "GEMINI_MAX_RETRIES", 3)))
        base_backoff = float(getattr(self.settings, "GEMINI_BASE_BACKOFF_S", 1.0))
        per_call_timeout = float(getattr(self.settings, "GEMINI_TIMEOUT_S", 20.0))

        retries_used = 0
        calls_made = 0

        for attempt in range(max_retries):
            if deadline_monotonic is not None and time.monotonic() >= deadline_monotonic:
                raise TimeoutError("Overall investigation deadline exceeded before Gemini call.")

            remaining_budget = (
                max(1.0, deadline_monotonic - time.monotonic())
                if deadline_monotonic is not None
                else per_call_timeout
            )
            call_timeout = min(per_call_timeout, remaining_budget)

            try:
                min_interval = float(getattr(self.settings, "GEMINI_MIN_REQUEST_INTERVAL_S", 0.0) or 0.0)
                if min_interval > 0:
                    global _LAST_REQUEST_TS
                    async with _PACING_LOCK:
                        elapsed = time.monotonic() - _LAST_REQUEST_TS
                        if elapsed < min_interval:
                            await asyncio.sleep(min_interval - elapsed)
                        _LAST_REQUEST_TS = time.monotonic()
                calls_made += 1
                logger.info(f"Calling real Gemini model '{model_name}' (attempt {attempt + 1}/{max_retries})...")
                response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=config,
                    ),
                    timeout=call_timeout,
                )
                result_text = response.text or ""
                um = getattr(response, "usage_metadata", None)
                if um is not None:
                    usage_info = {
                        "tokens_available": True,
                        "input_tokens": getattr(um, "prompt_token_count", None),
                        "output_tokens": getattr(um, "candidates_token_count", None),
                        "cached_tokens": getattr(um, "cached_content_token_count", None),
                        "thinking_tokens": getattr(um, "thoughts_token_count", None),
                        "total_tokens": getattr(um, "total_token_count", None),
                    }
                else:
                    usage_info = {"tokens_available": False}

                _PROMPT_CACHE[cache_key] = {"timestamp": time.time(), "text": result_text, "usage": usage_info}
                self.last_call_telemetry = {"cached": False, "retries": retries_used, "calls": calls_made, **usage_info}
                return result_text
            except Exception as e:
                is_transient, retry_after = classify_gemini_error(e)
                err_desc = f"{type(e).__name__}: {str(e).strip() or repr(e)}"

                if is_transient and attempt < max_retries - 1:
                    retries_used += 1
                    jitter = random.uniform(0.1, 0.5)
                    backoff = retry_after if retry_after is not None else (base_backoff * (2 ** attempt) + jitter)
                    if deadline_monotonic is not None:
                        rem = deadline_monotonic - time.monotonic()
                        if rem <= backoff:
                            self.last_call_telemetry = {"cached": False, "retries": retries_used, "calls": calls_made}
                            raise RuntimeError(f"Deadline too tight to retry Gemini error ({err_desc})") from e
                    logger.warning(
                        f"Transient Gemini issue ({err_desc}). Retrying in {backoff:.2f}s "
                        f"(attempt {attempt + 1}/{max_retries})..."
                    )
                    await asyncio.sleep(backoff)
                else:
                    self.last_call_telemetry = {"cached": False, "retries": retries_used, "calls": calls_made}
                    logger.error(f"Gemini API call failed ({err_desc})", exc_info=True)
                    raise RuntimeError(err_desc) from e

        raise RuntimeError("Gemini retries exhausted.")


gemini_service = GeminiService()
