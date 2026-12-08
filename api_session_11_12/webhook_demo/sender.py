"""Send one payment event with bounded retry and a deliberate duplicate delivery."""

import argparse
import hashlib
import hmac
import json
import os
import random
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4


RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


def deliver(url, body, event_id, secret):
    timestamp = str(int(time.time()))
    message = timestamp.encode("ascii") + b"." + body
    signature = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    req = Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Event-ID": event_id,
            "X-Webhook-Timestamp": timestamp,
            "X-Webhook-Signature": "sha256=" + signature,
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=5) as response:
            return response.status, json.load(response), response.headers.get("Retry-After")
    except HTTPError as error:
        with error:
            return error.code, json.load(error), error.headers.get("Retry-After")


def send_with_retry(url, body, event_id, secret, max_attempts=3):
    for attempt in range(1, max_attempts + 1):
        try:
            status, response, retry_after = deliver(url, body, event_id, secret)
        except URLError as error:
            status, response, retry_after = 0, {"error": str(error.reason)}, None
        print(f"attempt={attempt} event_id={event_id} http={status} response={response}")
        if 200 <= status < 300:
            return status
        if attempt == max_attempts or (status and status not in RETRYABLE_STATUS):
            raise RuntimeError(f"Delivery failed after {attempt} attempt(s): HTTP {status}")
        backoff = min(4.0, 0.25 * 2 ** (attempt - 1)) + random.uniform(0, 0.1)
        if retry_after and retry_after.isdigit():
            backoff = max(backoff, min(int(retry_after), 10))
        print(f"retry_in={backoff:.2f}s")
        time.sleep(backoff)
    raise AssertionError("unreachable")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8012/webhooks/payment")
    args = parser.parse_args()
    secret = os.environ.get("WEBHOOK_SECRET", "")
    if len(secret) < 32:
        raise SystemExit("WEBHOOK_SECRET must contain at least 32 characters")
    event_id = "evt_" + uuid4().hex
    event = {
        "id": event_id,
        "type": "payment.paid",
        "data": {
            "payment_id": "pay_" + uuid4().hex,
            "amount_cents": 125000,
            "currency": "VND",
        },
    }
    body = json.dumps(event, separators=(",", ":"), sort_keys=True).encode("utf-8")
    send_with_retry(args.url, body, event_id, secret)
    status, response, _ = deliver(args.url, body, event_id, secret)
    print(f"duplicate_check event_id={event_id} http={status} response={response}")
    if status != 200 or response.get("status") != "duplicate":
        raise SystemExit("Duplicate event was not acknowledged safely")


if __name__ == "__main__":
    main()
