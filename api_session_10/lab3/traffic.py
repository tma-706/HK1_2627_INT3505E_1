"""Generate real HTTP traffic so Prometheus and Grafana panels have data."""

import argparse
import json
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8002")
    parser.add_argument("--seconds", type=int, default=90)
    args = parser.parse_args()
    end = time.monotonic() + args.seconds
    counts = {}
    index = 0
    while time.monotonic() < end:
        index += 1
        if index % 10 == 0:
            path = "/demo/failure"
            request = Request(args.base_url + path)
        elif index % 5 == 0:
            path = "/demo/slow"
            request = Request(args.base_url + path)
        elif index % 3 == 0:
            path = "/orders"
            request = Request(
                args.base_url + path,
                data=json.dumps({"product": "lab-item"}).encode(),
                headers={"Content-Type": "application/json"},
            )
        else:
            path = "/orders"
            request = Request(args.base_url + path)
        try:
            with urlopen(request, timeout=3) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
        counts[status] = counts.get(status, 0) + 1
        time.sleep(0.2)
    print("HTTP responses:", counts)


if __name__ == "__main__":
    main()
