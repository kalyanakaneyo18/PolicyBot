from backend.app.rag import is_small_talk, plain_text


def test_greetings_are_small_talk() -> None:
    assert is_small_talk("Hi")
    assert is_small_talk("Hello How are you")
    assert is_small_talk("thanks")


def test_plain_text_removes_markdown() -> None:
    raw = "**3 days** each week.\n| Meal | 25 USD |\n<br>Source: remote.md"
    cleaned = plain_text(raw)
    assert "**" not in cleaned
    assert "|" not in cleaned
    assert "<br>" not in cleaned
    assert "3 days" in cleaned
    assert "remote.md" in cleaned


def test_policy_questions_are_not_small_talk() -> None:
    assert not is_small_talk("How many annual leave days?")
    assert not is_small_talk("What is the pet insurance amount?")
