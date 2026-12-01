from app import app


def test_healthz_returns_200():
    with app.test_client() as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_info_endpoint_returns_service_metadata():
    with app.test_client() as client:
        response = client.get("/api/v1/info")

    assert response.status_code == 200
    assert response.get_json() == {
        "service": "session-10-api",
        "version": "1.0.0",
    }
