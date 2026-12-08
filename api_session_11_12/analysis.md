# Phân tích GitHub REST API

Em xem các endpoint Issues và cơ chế webhook của GitHub REST API. Nguồn: [Issues API](https://docs.github.com/en/rest/issues/issues) và [Webhook API](https://docs.github.com/en/rest/repos/webhooks).

## Các pattern đang được sử dụng

1. **Phương thức HTTP chuẩn:** `GET /repos/{owner}/{repo}/issues` lấy danh sách, `POST` tạo issue, còn `GET /repos/{owner}/{repo}/issues/{issue_number}` lấy một issue. Phương thức và đường dẫn cho biết request dùng để làm gì.

2. **Cập nhật một phần:** `PATCH /repos/{owner}/{repo}/issues/{issue_number}` chỉ gửi trường muốn đổi, ví dụ `title` hoặc `state`, các trường khác được giữ nguyên. Client không phải gửi lại toàn bộ issue.

3. **Lọc và phân trang:** Client lọc theo `state`, `labels`, sắp xếp bằng `sort`, `direction`, và giới hạn số kết quả bằng `per_page`. Header `Link` chỉ tới trang kế tiếp khi còn dữ liệu. Em gọi thử API của `pallets/flask` với `per_page=5`: response trả `200` và có `rel="next"`. [Hướng dẫn phân trang](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api).

4. **Tham chiếu tài nguyên:** Issue có thông tin hoặc đường dẫn tới user, label và milestone. Client xem thêm khi cần thay vì nhận toàn bộ dữ liệu liên quan trong mọi response.

5. **Thao tác riêng và webhook:** `PUT .../issues/{issue_number}/lock` dùng để khóa hội thoại, một hành vi ngoài CRUD. Với webhook, GitHub gửi sự kiện tới URL đã đăng ký nên ứng dụng khác không phải liên tục hỏi API. Bên nhận cần xác thực và chống xử lý trùng. [Tài liệu webhook](https://docs.github.com/en/rest/repos/webhooks).

## Anti-pattern: fire-and-forget webhook

GitHub ghi rõ rằng webhook gửi thất bại sẽ **không được tự động gửi lại**. Nếu ứng dụng chỉ đăng ký webhook rồi mặc định mọi sự kiện đều đến nơi, đó là anti-pattern *fire-and-forget*: receiver sập hoặc timeout có thể khiến ứng dụng bỏ sót sự kiện. Cách xử lý là kiểm tra các delivery lỗi, gửi lại bằng API của GitHub và dùng event ID để không xử lý trùng. Đây là lỗi trong cách **tích hợp thiếu cơ chế khôi phục**, không phải kết luận GitHub API bị hỏng. [Tài liệu xử lý webhook thất bại](https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries).

## Anti-pattern: tên endpoint dễ gây hiểu nhầm

`GET /repos/{owner}/{repo}/issues` có thể trả về cả issue và pull request. GitHub xem pull request là một loại issue, nhưng tên endpoint `issues` dễ khiến người dùng API nghĩ kết quả chỉ có issue. Client muốn đếm hoặc hiển thị riêng issue phải kiểm tra trường `pull_request` và lọc các phần tử đó ra. Với pull request trả về từ endpoint này, trường `id` còn là ID của issue, không phải ID của pull request. Có thể xem đây là anti-pattern về **tên endpoint và dữ liệu dễ gây hiểu nhầm** trong thiết kế API. [Tài liệu Issues API](https://docs.github.com/en/rest/issues/issues).

## Kết luận

API dùng nhiều pattern. Khi chọn pattern, cần xét cả lợi ích và phần việc phát sinh cho client.
