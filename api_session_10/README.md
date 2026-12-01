# Session 10 - Bài 1: Docker và GitHub Actions

API mẫu có `GET /healthz` (HTTP 200, `{"status":"ok"}`) và `GET /api/v1/info`.

## Chạy và kiểm thử tại máy

```bash
cd api_session_10
python -m pip install -r requirements-dev.txt
python -m pytest -q
python app.py
```

```bash
curl -i http://127.0.0.1:8000/healthz
```

## Chạy bằng Docker

Chạy các lệnh sau từ thư mục gốc của repo:

```bash
docker build -t session-10-api:local api_session_10
docker run --rm -p 8000:8000 session-10-api:local
curl -i http://127.0.0.1:8000/healthz
```

Chạy hai lệnh cuối ở hai terminal khác nhau. Dockerfile dùng builder và runtime cùng Python 3.12, cài Gunicorn, rồi chạy service bằng user không có quyền root.

## GitHub Actions

Workflow ở `.github/workflows/session-10-ci.yml` chạy pytest trước khi build image. Pull request chỉ build để kiểm tra. Push lên `main` sau khi test qua sẽ publish image lên GitHub Container Registry với tag là toàn bộ git SHA của commit:

```text
ghcr.io/<owner>/<repo>-session-10-api:<git-sha>
```

`workflow_dispatch` cho phép chạy thủ công để kiểm tra, nhưng không publish image. Workflow dùng `GITHUB_TOKEN` và quyền `packages: write`, không cần thêm token riêng. Nếu repo đã có package GHCR trùng tên với quyền truy cập riêng, cần cấp quyền Actions của repo cho package đó.

## Bài 2

API auth + CRUD và hướng dẫn chạy nằm trong [`lab2/README.md`](lab2/README.md).

## Bài 3

Prometheus, Grafana, dashboard RED và alert rule nằm trong [`lab3/README.md`](lab3/README.md).
