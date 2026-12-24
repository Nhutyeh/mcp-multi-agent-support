# MCP Multi-Agent Support — Hệ thống Hỗ trợ Hoàn tiền & Kiểm toán

Hệ thống hỗ trợ xét duyệt hoàn tiền tự động kết hợp **MCP (Model Context Protocol)**, **Multi-Agent AI (Google Gemini)**, **PostgreSQL** và giao diện quản trị **Streamlit** theo mô hình **Human-in-the-loop** (AI phân tích, Admin phê duyệt).

---

## Tính năng nổi bật

- **Phân tích tự động đa tác tử (Multi-Agent AI):**
  - Tra cứu thông tin đơn hàng (`check_order`).
  - Đọc chính sách hoàn tiền hiện hành (`get_policies`).
  - Kiểm tra lịch sử hoàn tiền trong tháng để phát hiện rủi ro gian lận (`check_refund_history`).
  - Đưa ra đề xuất quyết định (`APPROVE`, `REJECT`, hoặc `MANUAL_REVIEW`).
- **Xử lý hoàn tiền an toàn bằng Transaction (PostgreSQL):**
  - Công cụ `process_refund` sử dụng khóa dòng `SELECT ... FOR UPDATE` chống duyệt trùng (idempotency / race condition).
  - Kiểm tra chéo quyền sở hữu đơn hàng (`user_id`), trạng thái đã hoàn (`REFUNDED`) và tự động rollback nếu có lỗi.
  - Cập nhật đồng bộ 3 bảng trong cùng một transaction:
    1. Đổi trạng thái đơn hàng sang `REFUNDED` trong bảng `orders`.
    2. Tăng `refund_count_this_month` (tự tạo dòng mới qua `ON CONFLICT DO UPDATE`) trong bảng `refund_history`.
    3. Ghi vết kiểm toán vào bảng `audit_logs`.
- **Giao diện quản trị Streamlit (Human-in-the-loop):**
  - Tab **Phê duyệt hoàn tiền**: chạy AI phân tích, xem/chỉnh sửa đánh giá, duyệt hoàn tiền hoặc từ chối kèm ghi chú Admin.
  - Tab **Lịch sử Audit Logs**: xem danh sách log mới nhất, tìm kiếm theo mã đơn hàng/khách hàng, lọc theo trạng thái (`action`) và xuất file **CSV** (`audit_logs.csv`).

---

## Cấu trúc thư mục

```text
mcp-multi-agent-support/
├── .venv/               # Môi trường ảo Python
├── .env                 # Biến môi trường (API key, DATABASE_URL) - không commit lên Git
├── server.py            # MCP Server cung cấp các tool truy vấn & xử lý PostgreSQL
├── agent.py             # Logic gọi Google Gemini Multi-Agent để phân tích đơn hàng
├── app.py               # Giao diện web Streamlit (Phê duyệt & Audit Logs)
└── README.md            # Tài liệu hướng dẫn dự án
```
