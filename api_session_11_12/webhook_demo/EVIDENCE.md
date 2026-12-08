# Minh chứng chạy webhook

Chạy lệnh `..\.venv\Scripts\python.exe webhook_demo\run_demo.py` từ thư mục `api_session_11_12`.

![Kết quả chạy thử webhook](img/whdm.png)

*Ảnh 1. Lần gửi đầu nhận HTTP 500 sau khi receiver đã ghi giao dịch. Sender gửi lại cùng `event_id` và nhận HTTP 200 với trạng thái `duplicate`. Lần gửi trùng tiếp theo vẫn nhận HTTP 200. `receiver_state` cho thấy `attempts=3`, nhưng `processed_count=1` và `revenue_cents=125000`, nghĩa là giao dịch chỉ được xử lý một lần.*


