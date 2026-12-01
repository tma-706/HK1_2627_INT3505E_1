"""Flask service instrumented for the Session 10 RED dashboard."""

import time
from uuid import uuid4

from flask import Flask, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="url_rule")
metrics.info("session10_app_info", "Session 10 lab 3 service", version="1.0.0")


@app.get("/healthz")
@metrics.do_not_track()
def healthz():
    return jsonify(status="ok"), 200


@app.get("/orders")
def list_orders():
    return jsonify(orders=[]), 200


@app.post("/orders")
def create_order():
    body = request.get_json(silent=True)
    product = body.get("product") if isinstance(body, dict) else None
    if not isinstance(product, str) or not 1 <= len(product.strip()) <= 100:
        return jsonify(error="invalid_product"), 400
    return jsonify(id=str(uuid4()), product=product.strip()), 201


@app.get("/demo/slow")
def demo_slow():
    time.sleep(0.8)
    return jsonify(status="slow_demo"), 200


@app.get("/demo/failure")
def demo_failure():
    return jsonify(error="demo_failure"), 503


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8002)
