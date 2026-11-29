import logging
import os
import threading

from google import genai
from google.genai import types


DEFAULT_MODEL = "gemma-4-26b-a4b-it"
SYSTEM_INSTRUCTION = "คุณเป็นผู้เชี่ยวชาญด้านการวิเคราะห์และสรุปความข้อมูลจากเอกสาร"
logger = logging.getLogger(__name__)
_client = None
_client_lock = threading.Lock()


class GeminiChatError(RuntimeError):
    pass


def _get_client():
    global _client

    with _client_lock:
        if _client is not None:
            return _client

        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise GeminiChatError("Gemini chat is not configured: set GEMINI_API_KEY")

        _client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=60_000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        return _client


def generate_response(prompt: str, *, contents=None, system_instruction=SYSTEM_INSTRUCTION, temperature=0.3, max_output_tokens=4096) -> str:
    model_name = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    try:
        client = _get_client()
        answer_chunks = []
        for chunk in client.models.generate_content_stream(
            model=model_name,
            contents=prompt if contents is None else contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                max_output_tokens=max_output_tokens,
                temperature=temperature,
                top_p=0.9,
            ),
        ):
            if chunk.text:
                answer_chunks.append(chunk.text)
        answer = "".join(answer_chunks)
    except GeminiChatError:
        raise
    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        if status_code is None:
            status_code = getattr(exc, "code", None)

        if isinstance(status_code, int) and 100 <= status_code <= 599:
            safe_message = f"Gemini chat completion failed (upstream HTTP {status_code})"
        else:
            safe_message = "Gemini chat completion failed"
        logger.error("%s", safe_message)
        raise GeminiChatError(safe_message) from exc

    if not answer.strip():
        raise GeminiChatError("Gemini chat completion returned an empty answer")
    return answer


def close_client() -> None:
    global _client

    with _client_lock:
        client = _client
        _client = None
        if client is not None:
            try:
                client.close()
            except Exception:
                logger.error("Gemini chat client shutdown failed")
