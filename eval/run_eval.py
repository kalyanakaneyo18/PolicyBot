import json
from pathlib import Path

import httpx

QUESTIONS_PATH = Path(__file__).resolve().parent / "questions.json"
CHAT_URL = "http://127.0.0.1:8000/chat"
REFUSAL_TEXT = "this is not in the company policy."


def ask(question: str) -> dict:
    response = httpx.post(CHAT_URL, json={"question": question}, timeout=60.0)
    response.raise_for_status()
    return response.json()


def is_pass(item: dict, body: dict) -> bool:
    answer = body["answer"].lower()
    if item["expect_refusal"]:
        return body["refused"] and REFUSAL_TEXT in answer
    if body["refused"]:
        return False
    if any(text.lower() not in answer for text in item["must_include"]):
        return False
    return not any(text.lower() in answer for text in item["must_not_include"])


def main() -> None:
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    failed: list[str] = []
    passed = 0

    for item in questions:
        body = ask(item["question"])
        ok = is_pass(item, body)
        mark = "PASS" if ok else "FAIL"
        print(f"{item['id']} {mark}  {item['question']}")
        print(f"  {body['answer']}")
        if ok:
            passed += 1
        else:
            failed.append(item["id"])

    print(f"score: {passed}/{len(questions)}")
    print("failed:", ", ".join(failed) if failed else "none")


if __name__ == "__main__":
    main()
