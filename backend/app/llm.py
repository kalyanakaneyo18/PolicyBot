import logging

from groq import Groq, GroqError

from app.config import Settings

logger = logging.getLogger(__name__)


class LlmError(Exception):
    pass


def complete(settings: Settings, messages: list[dict[str, str]]) -> str:
    client = Groq(api_key=settings.groq_api_key, timeout=settings.groq_timeout_s)
    try:
        response = client.chat.completions.create(
            model=settings.groq_model,
            temperature=0.2,
            messages=messages,
        )
    except GroqError as exc:
        logger.error("Groq call failed: %s", exc.__class__.__name__)
        raise LlmError("The language model request failed.") from exc

    content = response.choices[0].message.content
    if not content:
        raise LlmError("The language model returned an empty answer.")
    return content.strip()
