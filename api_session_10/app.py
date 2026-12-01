"""Small Flask API used for the Session 10 container and CI exercise."""

from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/healthz")
def healthz():
    return jsonify(status="ok"), 200


@app.get("/api/v1/info")
def info():
    return jsonify(service="session-10-api", version="1.0.0"), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)
