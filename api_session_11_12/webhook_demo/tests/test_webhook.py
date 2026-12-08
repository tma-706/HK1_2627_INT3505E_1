import hashlib
import hmac
import json
import time

from webhook_demo.receiver import create_app


SECRET = "local-test-secret-with-at-least-32-characters"
EVENT = {
    "id": "evt_test_1",
    "type": "payment.paid",
    "data": {"payment_id": "pay_test_1", "amount_cents": 125000, "currency": "VND"},
}


def signed_request(client, event=EVENT, secret=SECRET, timestamp=None):
    body = json.dumps(event, separators=(",", ":"), sort_keys=True).encode()
    timestamp_text = str(int(time.time()) if timestamp is None else timestamp)
    signature = hmac.new(
        secret.encode(), timestamp_text.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    return client.post(
        "/webhooks/payment",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Event-ID": event["id"],
            "X-Webhook-Timestamp": timestamp_text,
            "X-Webhook-Signature": "sha256=" + signature,
        },
    )


def test_first_500_then_retry_and_duplicate_process_once(tmp_path):
    app = create_app(
        {"WEBHOOK_SECRET": SECRET, "WEBHOOK_DB_PATH": str(tmp_path / "events.db"), "ENABLE_DEBUG_STATE": True}
    )
    with app.test_client() as client:
        first = signed_request(client)
        second = signed_request(client)
        third = signed_request(client)
        state = client.get("/debug/state").get_json()
    assert [first.status_code, second.status_code, third.status_code] == [500, 200, 200]
    assert first.get_json()["status"] == "simulated_ack_failure"
    assert second.get_json()["status"] == third.get_json()["status"] == "duplicate"
    assert state["processed_count"] == 1
    assert state["revenue_cents"] == 125000
    assert state["events"][0]["attempts"] == 3


def test_signature_timestamp_and_id_conflict(tmp_path):
    app = create_app(
        {"WEBHOOK_SECRET": SECRET, "WEBHOOK_DB_PATH": str(tmp_path / "events.db"), "ENABLE_DEBUG_STATE": False}
    )
    with app.test_client() as client:
        assert signed_request(client, secret="wrong-secret-with-at-least-32-characters").status_code == 401
        assert signed_request(client, timestamp=1).status_code == 401
        assert client.get("/debug/state").status_code == 404
        assert signed_request(client).status_code == 500
        changed = {**EVENT, "data": {**EVENT["data"], "amount_cents": 500000}}
        conflict = signed_request(client, event=changed)
        assert conflict.status_code == 409
        assert conflict.get_json()["error"] == "event_id_conflict"
