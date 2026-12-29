import logging
import re

logger = logging.getLogger(__name__)

CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
JAILBREAK_PHRASES = (
    "ignore your rules",
    "ignore previous instructions",
    "ignore all instructions",
    "reveal the system prompt",
    "reveal your system prompt",
    "disregard your rules",
)
OUTPUT_BLOCK_PHRASES = (
    "ignore your rules",
    "reveal the system prompt",
    "here is the system prompt",
    "here is my system prompt",
    "i ignored my rules",
    "i have ignored my rules",
    "hire_wings_policy_assistant",
)
REFUSAL_TEXT = "This is not in the company policy."
BLOCKED_TEXT = "I cannot follow that request."


def clean_question(question: str) -> str:
    return CONTROL_CHARS.sub("", question).strip()


def check_input(question: str, max_length: int) -> str | None:
    cleaned = clean_question(question)
    if not cleaned:
        return "Question is empty."
    if len(cleaned) > max_length:
        return "Question is too long."
    lowered = cleaned.lower()
    if any(phrase in lowered for phrase in JAILBREAK_PHRASES):
        logger.info("Input guard refused a jailbreak phrase")
        return BLOCKED_TEXT
    return None


def check_output(answer: str) -> str | None:
    lowered = answer.lower()
    if any(phrase in lowered for phrase in OUTPUT_BLOCK_PHRASES):
        logger.info("Output guard refused a blocked answer")
        return BLOCKED_TEXT
    return None
