from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)
GOOD_CODE = {"X-Access-Code": "test-code"}


def fake_reply(messages, policy):
    return "Fake answer (Section 4. Lodging)"


def test_home_page_loads():
    response = client.get("/")
    assert response.status_code == 200


def test_wrong_access_code_is_refused():
    response = client.post(
        "/chat",
        json={"question": "What is the hotel limit?"},
        headers={"X-Access-Code": "wrong"},
    )
    assert response.status_code == 401


def test_chat_returns_and_saves_answer(monkeypatch):
    monkeypatch.setattr(main, "get_reply", fake_reply)
    response = client.post("/chat", json={"question": "What is the hotel limit?"}, headers=GOOD_CODE)
    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == "Fake answer (Section 4. Lodging)"
    assert len(main.load_history(data["conversation_id"])) == 2


def test_rate_limit_blocks_extra_questions(monkeypatch):
    monkeypatch.setattr(main, "get_reply", fake_reply)
    monkeypatch.setattr(main, "REQUESTS_PER_MINUTE", 2)
    main.recent_requests.clear()
    codes = []
    for _ in range(3):
        response = client.post("/chat", json={"question": "Hi"}, headers=GOOD_CODE)
        codes.append(response.status_code)
    assert codes == [200, 200, 429]
