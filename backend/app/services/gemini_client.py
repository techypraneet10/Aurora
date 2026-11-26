import asyncio
import hashlib
import time
from typing import Any, Dict, Optional
from google import genai
from google.genai import types
from app.config import get_settings
from app.utils.logger import logger

_PROMPT_CACHE: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 3600  # 1 hour in-memory cache for identical queries


class GeminiNotConfiguredError(Exception):
    """Raised when an operation requires the Gemini API key but none is configured."""
    pass


class GeminiService:
    def __init__(self):
        self.settings = get_settings()
        self._client: Optional[genai.Client] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.GEMINI_API_KEY)

    def get_client(self) -> genai.Client:
        if not self.is_configured:
            raise ValueError(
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
    ) -> str:
        """
        Calls real Gemini model to generate content with in-memory caching and backoff.
        """
        client = self.get_client()
        model_name = self.settings.GEMINI_MODEL

        # Cache key based on model, prompt, and system instruction
        cache_key = hashlib.sha256(
            f"{model_name}:{system_instruction or ''}:{prompt}".encode("utf-8")
        ).hexdigest()

        now = time.time()
        if cache_key in _PROMPT_CACHE:
            cached = _PROMPT_CACHE[cache_key]
            if now - cached["timestamp"] < CACHE_TTL_SECONDS:
                logger.info("Serving Gemini response from in-memory cache.")
                return cached["text"]

        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction if system_instruction else None,
        )

        max_retries = 3
        for attempt in range(max_retries):
            try:
                logger.info(f"Calling real Gemini model '{model_name}' (attempt {attempt + 1}/{max_retries})...")
                response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=config,
                    ),
                    timeout=15.0,
                )
                result_text = response.text or ""
                # Store in cache
                _PROMPT_CACHE[cache_key] = {"timestamp": now, "text": result_text}
                return result_text
            except Exception as e:
                err_type = type(e).__name__
                err_msg = str(e).strip() or repr(e)
                err_desc = f"{err_type}: {err_msg}"
                err_str_lower = (str(e) + " " + repr(e)).lower()
                is_transient = (
                    "429" in err_str_lower
                    or "resource_exhausted" in err_str_lower
                    or "quota" in err_str_lower
                    or "timeouterror" in err_str_lower
                    or "readtimeout" in err_str_lower
                    or "connecttimeout" in err_str_lower
                    or "deadline" in err_str_lower
                )
                if is_transient and attempt < max_retries - 1:
                    sleep_time = 1.0 if attempt == 0 else 2.0
                    logger.warning(
                        f"Transient Gemini issue ({err_desc}). Retrying in {sleep_time}s (attempt {attempt + 1}/{max_retries})..."
                    )
                    await asyncio.sleep(sleep_time)
                else:
                    logger.error(f"Gemini API call failed ({err_desc})", exc_info=True)
                    raise RuntimeError(f"{err_desc}") from e


# Cached singleton instance
gemini_service = GeminiService()
