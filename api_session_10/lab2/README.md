# Session 10 - Bài 2: bảo vệ API auth + CRUD

Buổi 6 trong repo chỉ có `openapi.yaml` và `securityaudit.md`, nên Lab 2 hiện thực hóa API bài viết theo thiết kế auth/ownership đó. Endpoint: `POST /auth/login`, `GET/POST /posts`, `GET/PATCH/DELETE /posts/{id}` và `GET /healthz`. Dữ liệu lưu trong SQLite bằng câu lệnh tham số; mỗi user chỉ xem và sửa bài của mình.

## Bốn lớp bảo vệ

1. **Flask-Talisman:** CSP, `nosniff`, chống nhúng frame và chuyển hướng HTTPS khi bật `LAB2_FORCE_HTTPS=1`.
2. **JWT:** `/posts` yêu cầu Bearer token HS256 hợp lệ, có `sub` và `exp`; danh sách và từng bài viết đều lọc theo chủ sở hữu.
3. **Input validation:** chỉ nhận JSON object có `title` 1–100 ký tự và `body` tối đa 1000 ký tự; từ chối field lạ.
4. **Flask-Limiter:** login tối đa 5 lần/phút theo IP; `POST /posts` 10 lần/phút theo user đã xác thực hoặc IP.

`JWT_SECRET` (ít nhất 32 ký tự), `LAB2_USERNAME`, `LAB2_PASSWORD` phải lấy từ biến môi trường. Không lưu các giá trị này trong Git. `RATELIMIT_STORAGE_URI` mặc định là `memory://` để thực hành một process; khi chạy nhiều worker/instance, dùng Redis chung. Bật HTTPS qua reverse proxy có TLS khi triển khai thật.

## Chạy trên Windows PowerShell

Từ `api_session_10/lab2`:

```powershell
..\..\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:JWT_SECRET = [Guid]::NewGuid().ToString('N') + [Guid]::NewGuid().ToString('N')
$env:LAB2_USERNAME = 'student'
$env:LAB2_PASSWORD = 'local-demo-password'
$env:LAB2_DB_PATH = 'lab2.db'
$env:LAB2_FORCE_HTTPS = '0' # Chỉ dùng HTTP khi thử curl tại localhost
..\..\.venv\Scripts\python.exe app.py
```

Ở terminal khác, kiểm tra health và security headers:

```powershell
curl.exe -i http://127.0.0.1:8001/healthz
curl.exe -i http://127.0.0.1:8001/posts
```

Để lấy token và thử validation, ghi JSON vào file (tránh lỗi escaping JSON của PowerShell khi gọi `curl.exe`):

```powershell
@{username='student';password='local-demo-password'} | ConvertTo-Json -Compress | Set-Content login.json -Encoding Ascii
$token = (curl.exe -sS -H 'Content-Type: application/json' --data-binary '@login.json' http://127.0.0.1:8001/auth/login | ConvertFrom-Json).access_token
@{title=''} | ConvertTo-Json -Compress | Set-Content invalid.json -Encoding Ascii
curl.exe -i -H "Authorization: Bearer $token" -H 'Content-Type: application/json' --data-binary '@invalid.json' http://127.0.0.1:8001/posts
```

Thử POST hợp lệ và giới hạn login (đã dùng một lượt login để lấy token):

```powershell
@{title='First post';body='Hello'} | ConvertTo-Json -Compress | Set-Content valid.json -Encoding Ascii
curl.exe -i -H "Authorization: Bearer $token" -H 'Content-Type: application/json' --data-binary '@valid.json' http://127.0.0.1:8001/posts
@{username='student';password='wrong'} | ConvertTo-Json -Compress | Set-Content wrong.json -Encoding Ascii
1..5 | ForEach-Object { curl.exe -sS -o NUL -w '%{http_code}\n' -H 'Content-Type: application/json' --data-binary '@wrong.json' http://127.0.0.1:8001/auth/login }
```

Bốn lần sai đầu trả `401`, lần thứ năm trả `429`. Chạy `python -m pytest -q` từ `api_session_10` để kiểm thử cả Bài 1 và Bài 2. Các file JSON mẫu được Git bỏ qua; có thể xóa sau khi thử.
