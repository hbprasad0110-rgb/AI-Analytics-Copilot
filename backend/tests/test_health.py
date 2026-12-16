import main


def test_health():
    assert main.health() == {"status": "ok"}


def test_health_with_test_client(test_client):
    response = test_client.get("/health")
    assert response.status_code == 200


def test_me_returns_user_payload():
    user = {"user_id": "u1", "organization_id": "o1", "role": "owner", "email": "dev@example.com"}
    assert main.me(user)["user"] == user


def test_schema_endpoint(monkeypatch):
    monkeypatch.setattr(main, "discover_schema", lambda: {"tables": {"orders": {"columns": []}}})
    response = main.get_schema({"user_id": "u1", "organization_id": "o1", "role": "owner"})
    assert "prompt_text" in response
