# API Session 11–12 - API Design Patterns

Hai buổi được để chung trong folder này theo nội dung bài học.

## Bài tập cần làm

PDF yêu cầu **phân tích một API công khai**, liệt kê các design pattern và chỉ ra ít nhất một anti-pattern. Bài làm ở [`analysis.md`](analysis.md) phân tích GitHub REST Issues API bằng tài liệu chính thức và một lần gọi API đọc-only.

Phần chạy thử webhook trên lớp yêu cầu quan sát receiver trả `500` lượt đầu, sender retry **cùng event ID**, và nghiệp vụ được xử lý **một lần**. Code, lệnh chạy và kết quả nằm trong [`webhook_demo/README.md`](webhook_demo/README.md) và [`webhook_demo/EVIDENCE.md`](webhook_demo/EVIDENCE.md).

## Kiểm tra nhanh

```powershell
cd G:\SOA\api_session_11_12
..\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe webhook_demo\run_demo.py
```

Demo chỉ dùng localhost, secret ngẫu nhiên và database tạm. Sender/receiver dừng sau khi kiểm chứng.
