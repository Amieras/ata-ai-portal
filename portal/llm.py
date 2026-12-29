"""The only file that talks to Gemini. Every call returns checked, structured JSON."""
import logging
from typing import TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from . import config

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger(__name__)


class LLMError(Exception):
    """`reason` is 'no_key', 'bad_key' or 'busy'; the UI turns it into a friendly message."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class GeminiClient:
    def __init__(self):
        self.last_model = ""
        self._client = None

    def ask(self, system: str, prompt: str, schema: type[T]) -> T:
        """Ask for JSON matching `schema`, moving to the next model if one is unavailable."""
        if not config.GEMINI_API_KEY:
            raise LLMError("no_key")
        if self._client is None:
            self._client = genai.Client(
                api_key=config.GEMINI_API_KEY,
                http_options=types.HttpOptions(timeout=60_000),
            )
        for model in config.GEMINI_MODELS:
            try:
                response = self._client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        response_mime_type="application/json",
                        response_schema=schema,
                    ),
                )
                result = schema.model_validate_json(response.text or "")
                self.last_model = model
                return result
            except errors.APIError as e:
                log.warning("Model %s failed: %s %s", model, e.code, e.message)
                if e.code in (401, 403) or "API key" in (e.message or ""):
                    raise LLMError("bad_key") from e
            except ValidationError:
                log.warning("Model %s returned JSON that does not match the schema", model)
            except Exception as e:  # network problems, timeouts
                log.warning("Model %s failed: %s", model, type(e).__name__)
        raise LLMError("busy")
