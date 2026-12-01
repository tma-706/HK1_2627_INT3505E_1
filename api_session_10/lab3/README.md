# Session 10 - Bài 3: Prometheus và Grafana RED

Lab này chạy **Flask + Prometheus + Grafana thật** bằng Docker Compose. Flask dùng `prometheus_flask_exporter` để lộ `/metrics`; Prometheus scrape mỗi 5 giây và nạp một alert rule; Grafana tự nạp datasource cùng dashboard 4 panel.

## Chạy trên Windows PowerShell

Từ thư mục `api_session_10/lab3`:

```powershell
$env:GRAFANA_ADMIN_PASSWORD = [Guid]::NewGuid().ToString('N')
docker compose up -d --build
docker compose ps
```

Các địa chỉ chỉ bind vào localhost:

- API: `http://127.0.0.1:8002/healthz`, metrics: `http://127.0.0.1:8002/metrics`
- Prometheus: `http://127.0.0.1:9090/targets`
- Grafana: `http://127.0.0.1:3000/d/session10-red/session-10-flask-api-red`

Grafana cho xem dashboard qua anonymous Viewer để chụp ảnh tại máy. Tài khoản admin có password ngẫu nhiên từ biến môi trường. Không đưa stack này ra Internet nguyên trạng.

Tạo request thật để biểu đồ có dữ liệu:

```powershell
..\..\.venv\Scripts\python.exe traffic.py --seconds 90
```

Script gọi `/orders`, `/demo/slow` và `/demo/failure`; endpoint lỗi `503` chỉ phục vụ bài thực hành. Sau khi chạy khoảng một phút, kiểm tra Prometheus:

```powershell
curl.exe http://127.0.0.1:8002/metrics
curl.exe 'http://127.0.0.1:9090/api/v1/targets'
curl.exe 'http://127.0.0.1:9090/api/v1/rules'
```

Trong `/api/v1/targets`, job `flask-api` phải có `health: up`. Trong `/api/v1/rules`, alert `ApiP95High` phải được nạp. Alert chuyển sang firing nếu p95 độ trễ HTTP vượt 0,5 giây liên tục một phút; trạng thái phụ thuộc traffic thực tế.

## Bốn panel RED

| Panel | PromQL chính | Ý nghĩa |
|---|---|---|
| Request rate | `sum(rate(flask_http_request_total[1m]))` | Số request mỗi giây |
| 5xx error rate | 5xx / toàn bộ request × 100 | Tỷ lệ lỗi phía server |
| Request duration p95 | `histogram_quantile(0.95, ...)` | Độ trễ p95 tính bằng giây |
| Requests by status | `sum by (status) (rate(...))` | Tách request theo HTTP status |

Dashboard ở `grafana/dashboards/flask-red.json`, alert rule ở `rules/alert.yml`. Histogram dùng nhãn route thay vì ID cụ thể để tránh cardinality cao. Stack dùng một Gunicorn worker; nếu tăng worker phải cấu hình Prometheus multiprocess mode cho Python exporter.

## Xuất PNG dashboard

Sau khi dashboard có dữ liệu, mở URL Grafana trên Chrome và lưu ảnh toàn dashboard vào `dashboard.png`. Trên Windows có thể dùng Chrome headless:

```powershell
& 'C:\Program Files\Google\Chrome\Application\chrome.exe' --headless=new --no-first-run --disable-gpu --hide-scrollbars --window-size=1600,1200 --virtual-time-budget=10000 '--screenshot=dashboard.png' 'http://127.0.0.1:3000/d/session10-red/session-10-flask-api-red?orgId=1&kiosk'
```

Nếu giao diện còn đang tải dữ liệu, chạy lại lệnh chụp sau vài giây. Dừng stack bằng `docker compose down` (không xóa volume dữ liệu).

## Kết quả đã chạy

- Docker Compose khởi động đủ ba container; Flask `/healthz` trả `200`.
- Prometheus target `flask-api` báo `up`; `promtool check config` hợp lệ và `promtool check rules` tìm thấy đúng một rule.
- Grafana nạp dashboard gồm bốn panel. Script traffic gửi 303 request: 192 phản hồi `200`, 81 phản hồi `201`, 30 phản hồi `503`.
- Alert `ApiP95High` đã chuyển sang `firing` trong lúc tạo traffic chậm. Khi traffic dừng, alert trở về trạng thái không kích hoạt.

![Dashboard Grafana với bốn panel RED](dashboard.png)

Ảnh PNG xuất từ dashboard Grafana sau khi Prometheus scrape traffic thật; các panel thể hiện request rate, tỷ lệ lỗi 5xx, độ trễ p95 và request theo status.
