import jwt
import pytest

from lab2.app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "JWT_SECRET": "test-secret-with-at-least-thirty-two-characters",
            "LAB2_USERNAME": "student",
            "LAB2_PASSWORD": "local-test-password",
            "DATABASE_PATH": str(tmp_path / "posts.db"),
            "FORCE_HTTPS": False,
            "RATELIMIT_STORAGE_URI": "memory://",
        }
    )
    return app.test_client()


def login(client):
    response = client.post(
        "/auth/login",
        json={"username": "student", "password": "local-test-password"},
    )
    assert response.status_code == 200
    return response.get_json()["access_token"]


def test_security_headers_and_secret_config(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.headers["Content-Security-Policy"] == "default-src 'none'"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"

    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        create_app({"JWT_SECRET": "short"})


def test_https_redirect_is_enabled_by_default(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "JWT_SECRET": "test-secret-with-at-least-thirty-two-characters",
            "LAB2_USERNAME": "student",
            "LAB2_PASSWORD": "local-test-password",
            "DATABASE_PATH": str(tmp_path / "posts.db"),
            "FORCE_HTTPS": True,
            "RATELIMIT_STORAGE_URI": "memory://",
        }
    )
    response = app.test_client().get("/healthz")
    assert response.status_code == 302
    assert response.headers["Location"].startswith("https://")


def test_jwt_and_validation(client):
    assert client.get("/posts").status_code == 401
    assert client.get("/posts", headers={"Authorization": "Bearer wrong"}).status_code == 401
    token = login(client)
    headers = {"Authorization": f"Bearer {token}"}
    invalid = client.post("/posts", headers=headers, json={"title": ""})
    assert invalid.status_code == 400
    assert invalid.get_json()["error"] == "validation_error"

    other_token = jwt.encode(
        {"sub": "another-user", "exp": 4102444800},
        "test-secret-with-at-least-thirty-two-characters",
        algorithm="HS256",
    )
    created = client.post("/posts", headers=headers, json={"title": "First"})
    assert created.status_code == 201
    post_id = created.get_json()["id"]
    assert client.get(f"/posts/{post_id}", headers={"Authorization": f"Bearer {other_token}"}).status_code == 404
    assert client.patch(f"/posts/{post_id}", headers=headers, json={"body": "Updated"}).status_code == 200
    assert client.delete(f"/posts/{post_id}", headers=headers).status_code == 204
    assert client.get(f"/posts/{post_id}", headers=headers).status_code == 404


def test_login_rate_limit(client):
    for _ in range(5):
        assert client.post(
            "/auth/login", json={"username": "student", "password": "wrong"}
        ).status_code == 401
    response = client.post(
        "/auth/login", json={"username": "student", "password": "wrong"}
    )
    assert response.status_code == 429
    assert response.get_json()["error"] == "rate_limited"
