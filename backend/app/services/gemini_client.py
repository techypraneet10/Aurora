from typing import Any, Optional
from google import genai
from google.genai import types
from app.config import get_settings
from app.utils.logger import logger

settings = get_settings()


class GeminiNotConfiguredError(RuntimeError):
    """Raised when an AI operation is requested but GEMINI_API_KEY is not configured."""
    pass


class GeminiService:
    """
    Backend-exclusive Gemini API Service using the official Google GenAI SDK.
    Strictly avoids fake/placeholder AI responses: real API calls or explicit error guidance.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Optional[genai.Client] = None

    @property
    def is_configured(self) -> bool:
        """Verify whether a real Gemini API key is present in environment."""
        return self.settings.is_gemini_configured

    def get_client(self) -> genai.Client:
        """
        Lazily initialize and return the authenticated GenAI client.
        Raises GeminiNotConfiguredError if no valid key is provided.
        """
        if not self.is_configured:
            raise GeminiNotConfiguredError(
                "GEMINI_API_KEY is not configured in backend environment (.env). "
                "Autonomous AI reasoning requires a valid Google Gemini API key. "
                "Obtain a key at https://aistudio.google.com/ and set GEMINI_API_KEY in backend/.env"
            )

        if self._client is None:
            self._client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
            logger.info("Initialized Google GenAI client successfully.")
        return self._client

    async def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
    ) -> str:
        """
        Calls real Gemini model to generate content.
        """
        client = self.get_client()
        model_name = self.settings.GEMINI_MODEL

        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction if system_instruction else None,
        )

        try:
            logger.info(f"Calling real Gemini model '{model_name}' for autonomous reasoning...")
            import asyncio
            if hasattr(client, "aio") and hasattr(client.aio, "models"):
                coro = client.aio.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )
                response = await asyncio.wait_for(coro, timeout=20.0)
            else:
                loop = asyncio.get_event_loop()
                response = await asyncio.wait_for(
                    loop.run_in_executor(
                        None,
                        lambda: client.models.generate_content(
                            model=model_name,
                            contents=prompt,
                            config=config,
                        )
                    ),
                    timeout=20.0,
                )
            return response.text or ""
        except Exception as e:
            logger.error(f"Gemini API call failed: {e}", exc_info=True)
            raise


# Cached singleton instance
gemini_service = GeminiService()
