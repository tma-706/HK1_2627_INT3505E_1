# Chạy thử payment webhook

Tình huống theo phần hands-on: cổng thanh toán gửi `payment.paid` cho merchant. Payload có **event ID ổn định** qua mọi lần gửi, loại sự kiện, payment ID, số tiền nguyên `amount_cents` và đơn vị tiền. Sender ký `timestamp + "." + raw JSON body` bằng HMAC-SHA256; receiver so chữ ký và từ chối timestamp cũ quá 5 phút.

## Chạy một lệnh

Từ `api_session_11_12` trong PowerShell:

```powershell
..\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe webhook_demo\run_demo.py
```

`run_demo.py` tạo secret và SQLite database tạm, khởi động receiver trên `127.0.0.1:8012`, chạy sender, kiểm tra state rồi dừng receiver. Kết quả thực tế được lưu trong [`EVIDENCE.md`](EVIDENCE.md). Không có secret nào được ghi vào file.

## Điều cần quan sát

1. Receiver **ghi giao dịch vào SQLite rồi cố ý trả `500`** ở lần đầu. Đây là mô phỏng ACK thất lạc: sender không thể suy ra rằng nghiệp vụ chưa xử lý.
2. Sender giữ **cùng event ID và body**, chờ theo `Retry-After` rồi gửi lại. Receiver trả `200` với `status=duplicate`.
3. Sender gửi thêm một lần trùng để kiểm tra. Receiver vẫn trả `200`, không cộng doanh thu lần hai.
4. `GET /debug/state` trong demo xác nhận `attempts=3`, `processed_count=1`, `revenue_cents=125000`.

Receiver dùng transaction SQLite và khóa `event_id` duy nhất để bảo đảm một event chỉ được ghi nhận một lần. Nếu cùng ID nhưng payload khác, server trả `409`. Request sai HMAC hoặc timestamp cũ trả `401`. Endpoint debug chỉ bật khi `ENABLE_DEBUG_STATE=1` và demo chỉ bind localhost.

Sender chỉ retry lỗi kết nối hoặc HTTP `408`, `429`, `500`, `502`, `503`, `504`, tối đa 3 lần; dùng exponential backoff + jitter và tôn trọng `Retry-After`. HTTP `500` được retry ở đây vì demo chủ động mô phỏng lỗi tạm thời sau khi commit. Không retry vô hạn hoặc retry lỗi validation/authentication.

## Chạy bằng hai terminal (tùy chọn)

Ở cả hai terminal, đặt **cùng** giá trị `WEBHOOK_SECRET` dài ít nhất 32 ký tự. Terminal 1:

```powershell
$env:WEBHOOK_SECRET = 'replace-with-a-local-secret-of-at-least-32-chars'
$env:WEBHOOK_DB_PATH = 'webhook_demo.db'
$env:ENABLE_DEBUG_STATE = '1'
..\.venv\Scripts\python.exe webhook_demo\receiver.py
```

Terminal 2:

```powershell
$env:WEBHOOK_SECRET = 'replace-with-a-local-secret-of-at-least-32-chars'
..\.venv\Scripts\python.exe webhook_demo\sender.py
curl.exe http://127.0.0.1:8012/debug/state
```

Các giá trị trên chỉ là hướng dẫn chạy local. Dùng secret riêng và không commit database hoặc `.env`.
