"""Gemini request compatibility and safe user-facing error messages."""
import json
import os

from httpx import TransportError
from google.genai import types
from google.genai.errors import ClientError

from backend.report import Report


NETWORK_ERRORS = (TransportError, TimeoutError, ConnectionError)
try:
    from httpx2 import TransportError as Httpx2TransportError
except ImportError:
    pass
else:
    NETWORK_ERRORS += (Httpx2TransportError,)


class EmptyResponse(RuntimeError):
    pass


def rejection(exc: ClientError) -> tuple[str, str]:
    # Google error details can contain credentials. Only return fixed messages.
    detail = str(exc.details).casefold()
    if exc.code == 429:
        return "quota", "Gemini quota reached. Check usage in AI Studio or try later."
    if "location" in detail or "region" in detail or "country" in detail:
        return "region", "Gemini reports that access is unavailable in this location."
    if "billing" in detail or "free tier" in detail:
        return "billing", "Gemini requires billing for this request. Check the project's plan in AI Studio."
    if "api_key_invalid" in detail or "api key not valid" in detail or "expired" in detail or "leaked" in detail:
        return "key", "Google marked this key invalid, expired or compromised. Create a new key in AI Studio."
    if exc.code in (401, 403) or "api key" in detail or "api_key" in detail:
        return "access", "Google denied access. Check project permissions and key restrictions for server-side Gemini API calls."
    if exc.code == 404 or "model is not supported" in detail or "model not found" in detail:
        return "model", "The requested model is unavailable for generateContent. Check GEMINI_MODEL and project access."
    if "token limit" in detail or "too many tokens" in detail:
        return "size", "The squad exceeds the model context limit. Reduce the bench or shorten the focus."
    if exc.code == 400:
        return "format", "Gemini rejected the request format. Check the configured model's generateContent support."
    return "other", "Gemini could not process this request. Try again later."


def generate(client, prompt: str, structured: bool) -> str:
    configured = os.getenv("GEMINI_MODEL", "").strip()
    model = configured or "gemini-3.1-flash-lite"
    config = types.GenerateContentConfig(
        response_mime_type="application/json", response_schema=Report
    ) if structured else None
    # Each fallback is used at most once, only after a rejected request.
    while True:
        try:
            response = client.models.generate_content(model=model, contents=prompt, config=config)
            break
        except ClientError as exc:
            reason, _ = rejection(exc)
            if reason == "model" and not configured and model != "gemini-flash-latest":
                model = "gemini-flash-latest"
                continue
            if reason == "format" and config is not None:
                # Some backends reject complex schemas. Keep the same validation locally.
                schema = json.dumps(Report.model_json_schema(), separators=(",", ":"))
                prompt += "\nReturn only one JSON object satisfying this JSON Schema:\n" + schema
                config = None
                continue
            raise
    if not response.text:
        raise EmptyResponse("Empty coach response")
    return response.text
