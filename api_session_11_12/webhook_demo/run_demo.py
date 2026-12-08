"""Run the real receiver and sender locally, then save verified evidence."""

import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "EVIDENCE.md"


def main():
    with tempfile.TemporaryDirectory(prefix="soa_webhook_") as temporary:
        env = os.environ.copy()
        env.update(
            WEBHOOK_SECRET=secrets.token_hex(32),
            WEBHOOK_DB_PATH=str(Path(temporary) / "webhook.db"),
            ENABLE_DEBUG_STATE="1",
        )
        receiver = subprocess.Popen(
            [sys.executable, "-u", str(HERE / "receiver.py")],
            cwd=HERE,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            for _ in range(50):
                try:
                    with urlopen("http://127.0.0.1:8012/healthz", timeout=1):
                        break
                except (URLError, TimeoutError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("Webhook receiver did not start")
            result = subprocess.run(
                [sys.executable, str(HERE / "sender.py")],
                cwd=HERE,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            with urlopen("http://127.0.0.1:8012/debug/state", timeout=2) as response:
                state = json.load(response)
            if not (
                state["processed_count"] == 1
                and state["revenue_cents"] == 125000
                and state["events"][0]["attempts"] == 3
            ):
                raise AssertionError(state)
            print(result.stdout, end="")
            print("receiver_state=", json.dumps(state, ensure_ascii=False))
            EVIDENCE.write_text(
                "# Minh chứng chạy webhook\n\n"
                "Chạy lệnh `..\\.venv\\Scripts\\python.exe webhook_demo\\run_demo.py` "
                "từ thư mục `api_session_11_12`.\n\n"
                "![Kết quả chạy thử webhook](img/whdm.png)\n\n"
                "*Ảnh 1. Lần gửi đầu nhận HTTP 500 sau khi receiver đã ghi giao dịch. "
                "Sender gửi lại cùng `event_id` và nhận HTTP 200 với trạng thái `duplicate`. "
                "Lần gửi trùng tiếp theo vẫn nhận HTTP 200. `receiver_state` cho thấy "
                "`attempts=3`, nhưng `processed_count=1` và `revenue_cents=125000`, "
                "nghĩa là giao dịch chỉ được xử lý một lần.*\n\n"
                "## Log lần chạy gần nhất\n\n"
                "```text\n" + result.stdout
                + "receiver_state=" + json.dumps(state, ensure_ascii=False) + "\n```\n\n"
                "Secret được tạo riêng cho lần chạy này và không lưu vào file.\n",
                encoding="utf-8",
            )
            print(f"Saved {EVIDENCE}")
        finally:
            receiver.terminate()
            receiver.wait(timeout=5)


if __name__ == "__main__":
    main()
