"""Signed, idempotent payment webhook receiver with a simulated lost ACK."""

import hashlib
import hmac
import os
import sqlite3
import time
from contextlib import closing

from flask import Flask, jsonify, request


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        WEBHOOK_SECRET=os.environ.get("WEBHOOK_SECRET"),
        WEBHOOK_DB_PATH=os.environ.get("WEBHOOK_DB_PATH", "webhook_demo.db"),
        SIMULATE_LOST_ACK=True,
        ENABLE_DEBUG_STATE=os.environ.get("ENABLE_DEBUG_STATE") == "1",
    )
    if config:
        app.config.update(config)
    secret = app.config["WEBHOOK_SECRET"]
    if not isinstance(secret, str) or len(secret) < 32:
        raise RuntimeError("WEBHOOK_SECRET must contain at least 32 characters")

    def connect():
        db = sqlite3.connect(app.config["WEBHOOK_DB_PATH"], timeout=10)
        db.row_factory = sqlite3.Row
        return db

    with closing(connect()) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS delivery_attempts (
                event_id TEXT PRIMARY KEY,
                attempts INTEGER NOT NULL
            )"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS processed_events (
                event_id TEXT PRIMARY KEY,
                payload_hash TEXT NOT NULL,
                payment_id TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                processed_at INTEGER NOT NULL
            )"""
        )
        db.commit()

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.post("/webhooks/payment")
    def receive_payment():
        body = request.get_data()
        timestamp_text = request.headers.get("X-Webhook-Timestamp", "")
        signature = request.headers.get("X-Webhook-Signature", "")
        if not timestamp_text.isascii() or not timestamp_text.isdigit():
            return jsonify(error="invalid_signature"), 401
        timestamp = int(timestamp_text)
        if abs(time.time() - timestamp) > 300:
            return jsonify(error="stale_timestamp"), 401
        signed_content = timestamp_text.encode("ascii") + b"." + body
        expected = "sha256=" + hmac.new(
            secret.encode("utf-8"), signed_content, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return jsonify(error="invalid_signature"), 401

        event = request.get_json(silent=True)
        if not isinstance(event, dict):
            return jsonify(error="invalid_event"), 400
        event_id = event.get("id")
        data = event.get("data")
        if (
            not isinstance(event_id, str)
            or not 1 <= len(event_id) <= 128
            or request.headers.get("X-Event-ID") != event_id
            or event.get("type") != "payment.paid"
            or not isinstance(data, dict)
            or not isinstance(data.get("payment_id"), str)
            or not data["payment_id"]
            or type(data.get("amount_cents")) is not int
            or data["amount_cents"] <= 0
            or data.get("currency") != "VND"
        ):
            return jsonify(error="invalid_event"), 400

        payload_hash = hashlib.sha256(body).hexdigest()
        with closing(connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT attempts FROM delivery_attempts WHERE event_id = ?", (event_id,)
            ).fetchone()
            attempts = 1 if row is None else row["attempts"] + 1
            db.execute(
                """INSERT INTO delivery_attempts (event_id, attempts) VALUES (?, ?)
                ON CONFLICT(event_id) DO UPDATE SET attempts = excluded.attempts""",
                (event_id, attempts),
            )
            processed = db.execute(
                "SELECT payload_hash FROM processed_events WHERE event_id = ?", (event_id,)
            ).fetchone()
            if processed is not None:
                db.commit()
                if processed["payload_hash"] != payload_hash:
                    return jsonify(error="event_id_conflict", event_id=event_id), 409
                app.logger.info("event_id=%s attempt=%s duplicate", event_id, attempts)
                return jsonify(event_id=event_id, status="duplicate", attempts=attempts), 200

            db.execute(
                """INSERT INTO processed_events
                (event_id, payload_hash, payment_id, amount_cents, processed_at)
                VALUES (?, ?, ?, ?, ?)""",
                (
                    event_id,
                    payload_hash,
                    data["payment_id"],
                    data["amount_cents"],
                    int(time.time()),
                ),
            )
            db.commit()

        app.logger.info("event_id=%s attempt=%s processed once", event_id, attempts)
        if attempts == 1 and app.config["SIMULATE_LOST_ACK"]:
            response = jsonify(event_id=event_id, status="simulated_ack_failure")
            response.status_code = 500
            response.headers["Retry-After"] = "1"
            return response
        return jsonify(event_id=event_id, status="processed", attempts=attempts), 200

    @app.get("/debug/state")
    def debug_state():
        if not app.config["ENABLE_DEBUG_STATE"]:
            return jsonify(error="not_found"), 404
        with closing(connect()) as db:
            rows = db.execute(
                """SELECT p.event_id, p.payment_id, p.amount_cents, a.attempts
                FROM processed_events p JOIN delivery_attempts a USING (event_id)
                ORDER BY p.event_id"""
            ).fetchall()
        return jsonify(
            processed_count=len(rows),
            revenue_cents=sum(row["amount_cents"] for row in rows),
            events=[dict(row) for row in rows],
        )

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8012)
