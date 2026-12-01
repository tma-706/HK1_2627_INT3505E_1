"""Session 10 lab 2: JWT-protected CRUD with runtime safeguards."""

import hmac
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import Flask, g, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        JWT_SECRET=os.getenv("JWT_SECRET"),
        LAB2_USERNAME=os.getenv("LAB2_USERNAME"),
        LAB2_PASSWORD=os.getenv("LAB2_PASSWORD"),
        DATABASE_PATH=os.getenv("LAB2_DB_PATH", "lab2.db"),
        FORCE_HTTPS=os.getenv("LAB2_FORCE_HTTPS", "1").lower() in ("1", "true", "yes"),
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
    )
    if config:
        app.config.update(config)

    if not app.config["JWT_SECRET"] or len(app.config["JWT_SECRET"]) < 32:
        raise RuntimeError("JWT_SECRET must be set to at least 32 characters")
    if not app.config["LAB2_USERNAME"] or not app.config["LAB2_PASSWORD"]:
        raise RuntimeError("LAB2_USERNAME and LAB2_PASSWORD must be set")

    app.config["DEBUG"] = False
    Talisman(
        app,
        force_https=app.config["FORCE_HTTPS"],
        strict_transport_security=True,
        content_security_policy={"default-src": "'none'"},
        frame_options="DENY",
    )

    def client_key():
        authorization = request.headers.get("Authorization", "")
        if authorization.startswith("Bearer "):
            try:
                claims = jwt.decode(
                    authorization[7:],
                    app.config["JWT_SECRET"],
                    algorithms=["HS256"],
                    options={"require": ["sub", "exp"]},
                )
                return "user:" + claims["sub"]
            except (jwt.PyJWTError, KeyError, TypeError):
                pass
        return "ip:" + get_remote_address()

    limiter = Limiter(
        client_key,
        app=app,
        storage_uri=app.config["RATELIMIT_STORAGE_URI"],
        default_limits=["60/minute"],
        headers_enabled=True,
    )

    def db_connection():
        connection = sqlite3.connect(app.config["DATABASE_PATH"])
        connection.row_factory = sqlite3.Row
        return connection

    with closing(db_connection()) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL
            )"""
        )
        db.commit()

    def jwt_required(handler):
        @wraps(handler)
        def protected(*args, **kwargs):
            authorization = request.headers.get("Authorization", "")
            if not authorization.startswith("Bearer "):
                return jsonify(error="missing_token"), 401
            try:
                claims = jwt.decode(
                    authorization[7:],
                    app.config["JWT_SECRET"],
                    algorithms=["HS256"],
                    options={"require": ["sub", "exp"]},
                )
            except jwt.PyJWTError:
                return jsonify(error="invalid_token"), 401
            g.user_id = claims["sub"]
            return handler(*args, **kwargs)

        return protected

    def validated_post(partial=False):
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return None, "JSON object required"
        allowed = {"title", "body"}
        if not data or set(data) - allowed:
            return None, "Only title and body are accepted"
        if not partial and "title" not in data:
            return None, "title is required"
        if "title" in data and (
            not isinstance(data["title"], str)
            or not 1 <= len(data["title"].strip()) <= 100
        ):
            return None, "title must be 1-100 characters"
        if "body" in data and (
            not isinstance(data["body"], str) or len(data["body"]) > 1000
        ):
            return None, "body must be at most 1000 characters"
        if "title" in data:
            data["title"] = data["title"].strip()
        return data, None

    def post_dict(row):
        return {"id": row["id"], "title": row["title"], "body": row["body"]}

    @app.errorhandler(429)
    def rate_limited(_error):
        return jsonify(error="rate_limited"), 429

    @app.get("/healthz")
    @limiter.exempt
    def healthz():
        return jsonify(status="ok"), 200

    @app.post("/auth/login")
    @limiter.limit("5/minute", key_func=get_remote_address)
    def login():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify(error="validation_error", message="JSON object required"), 400
        username = data.get("username")
        password = data.get("password")
        if not isinstance(username, str) or not isinstance(password, str):
            return jsonify(error="validation_error", message="Credentials required"), 400
        valid_user = hmac.compare_digest(username, app.config["LAB2_USERNAME"])
        valid_password = hmac.compare_digest(password, app.config["LAB2_PASSWORD"])
        if not (valid_user and valid_password):
            return jsonify(error="invalid_credentials"), 401
        now = datetime.now(timezone.utc)
        access_token = jwt.encode(
            {"sub": username, "iat": now, "exp": now + timedelta(minutes=15)},
            app.config["JWT_SECRET"],
            algorithm="HS256",
        )
        response = jsonify(access_token=access_token, token_type="Bearer", expires_in=900)
        response.cache_control.no_store = True
        return response, 200

    @app.get("/posts")
    @jwt_required
    def list_posts():
        with closing(db_connection()) as db:
            rows = db.execute(
                "SELECT id, title, body FROM posts WHERE owner = ? ORDER BY id",
                (g.user_id,),
            ).fetchall()
        return jsonify(posts=[post_dict(row) for row in rows]), 200

    @app.post("/posts")
    @limiter.limit("10/minute")
    @jwt_required
    def create_post():
        data, error = validated_post()
        if error:
            return jsonify(error="validation_error", message=error), 400
        with closing(db_connection()) as db:
            cursor = db.execute(
                "INSERT INTO posts (owner, title, body) VALUES (?, ?, ?)",
                (g.user_id, data["title"], data.get("body", "")),
            )
            db.commit()
            post_id = cursor.lastrowid
        return jsonify(id=post_id, title=data["title"], body=data.get("body", "")), 201

    @app.get("/posts/<int:post_id>")
    @jwt_required
    def get_post(post_id):
        with closing(db_connection()) as db:
            row = db.execute(
                "SELECT id, title, body FROM posts WHERE id = ? AND owner = ?",
                (post_id, g.user_id),
            ).fetchone()
        if row is None:
            return jsonify(error="not_found"), 404
        return jsonify(post_dict(row)), 200

    @app.patch("/posts/<int:post_id>")
    @jwt_required
    def update_post(post_id):
        data, error = validated_post(partial=True)
        if error:
            return jsonify(error="validation_error", message=error), 400
        with closing(db_connection()) as db:
            row = db.execute(
                "SELECT id, title, body FROM posts WHERE id = ? AND owner = ?",
                (post_id, g.user_id),
            ).fetchone()
            if row is None:
                return jsonify(error="not_found"), 404
            title = data.get("title", row["title"])
            body = data.get("body", row["body"])
            db.execute(
                "UPDATE posts SET title = ?, body = ? WHERE id = ? AND owner = ?",
                (title, body, post_id, g.user_id),
            )
            db.commit()
        return jsonify(id=post_id, title=title, body=body), 200

    @app.delete("/posts/<int:post_id>")
    @jwt_required
    def delete_post(post_id):
        with closing(db_connection()) as db:
            cursor = db.execute(
                "DELETE FROM posts WHERE id = ? AND owner = ?",
                (post_id, g.user_id),
            )
            db.commit()
        if cursor.rowcount == 0:
            return jsonify(error="not_found"), 404
        return "", 204

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8001)
