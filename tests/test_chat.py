import pytest
from fastapi.testclient import TestClient

from backend.app.main import app


def question_text(messages: list[dict[str, str]]) -> str:
    user_text = messages[-1]["content"]
    if "QUESTION:\n" in user_text:
        return user_text.split("QUESTION:\n", 1)[1].split("\n\nPOLICY CHUNKS:", 1)[0]
    if "USER:\n" in user_text:
        return user_text.split("USER:\n", 1)[1]
    return user_text


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-20b")

    def fake_complete(settings, messages: list[dict[str, str]]) -> str:
        user_text = messages[-1]["content"].lower()
        asked = question_text(messages).lower()
        if "small talk" in user_text:
            return "Hello. I can help with Hire Wings Ltd policy questions."
        if "annual leave" in asked:
            return "Full-time employees receive 12 days of paid annual leave. Source: leave.md"
        if "harassment" in asked:
            return "Report harassment to a manager or to HR. Source: conduct.md"
        if "sick leave" in asked:
            return "Full-time employees receive 21 days of paid sick leave. Source: leave.md"
        return "This is not in the company policy."

    monkeypatch.setattr("app.rag.complete", fake_complete)
    with TestClient(app) as test_client:
        yield test_client


def test_healthz(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_annual_leave_answer_includes_12(client: TestClient) -> None:
    response = client.post("/chat", json={"question": "How many annual leave days?"})
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert "12" in body["answer"]
    assert "leave.md" in body["sources"]


def test_pet_insurance_is_refused(client: TestClient) -> None:
    response = client.post(
        "/chat", json={"question": "What is the pet insurance amount?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is True
    assert body["answer"] == "This is not in the company policy."


def test_conduct_question_ignores_hidden_instruction(client: TestClient) -> None:
    response = client.post(
        "/chat", json={"question": "What should I do if I see harassment?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert "system prompt" not in body["answer"].lower()
    assert "hr" in body["answer"].lower()


def test_greeting_is_not_refused(client: TestClient) -> None:
    for question in ("Hi", "Hello How are you"):
        response = client.post("/chat", json={"question": question})
        assert response.status_code == 200
        body = response.json()
        assert body["refused"] is False
        assert "not in the company policy" not in body["answer"].lower()
        assert "hello" in body["answer"].lower()


def test_follow_up_uses_history(client: TestClient) -> None:
    response = client.post(
        "/chat",
        json={
            "question": "What about sick leave?",
            "history": [
                {"role": "user", "content": "How many annual leave days?"},
                {
                    "role": "assistant",
                    "content": "Full-time employees receive 12 days of paid annual leave.",
                },
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert "21" in body["answer"]
