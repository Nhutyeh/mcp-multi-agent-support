# MCP-Powered Multi-Agent Support & Refund System

Hệ thống hỗ trợ khách hàng và xử lý hoàn tiền tự động theo kiến trúc **Multi-Agent + Model Context Protocol (MCP)**, kết hợp cơ chế **Human-in-the-loop** (yêu cầu quản trị viên phê duyệt trước khi ghi dữ liệu vào PostgreSQL).

## Tính năng chính

- **Kiến trúc MCP chuẩn (`mcp` v2.3.0):** Tách biệt hoàn toàn phần công cụ truy xuất dữ liệu (`server.py`) và AI Agent (`agent.py`) thông qua giao thức `stdio`.
- **Điều phối đa vai trò:** Phân tích yêu cầu theo 3 góc nhìn: `[Chuyên viên Đơn hàng]`, `[Chuyên viên Chống gian lận]`, và `[Quyết định cuối cùng]`.
- **Bảo mật thao tác ghi dữ liệu:**
  - Dùng transaction PostgreSQL với `SELECT ... FOR UPDATE` để tránh hoàn tiền trùng lặp (race condition).
  - Bắt buộc **Human-in-the-loop** (`y/n`) trong CLI trước khi cho phép AI thực thi tool `process_refund`.
- **100% công cụ miễn phí:** Python 3.13, Gemini API (`gemini-3.5-flash-lite`), PostgreSQL 16 (Docker).

## Cấu trúc dự án

```text
mcp-multi-agent-support/
├── server.py          # MCP Server (check_order, check_refund_history, get_policies, process_refund)
├── agent.py           # MCP Client & Multi-Agent Gemini + Human-in-the-loop
├── seed.py            # Script khởi tạo dữ liệu kiểm thử
├── requirements.txt   # Danh sách thư viện Python
├── .env.example       # Mẫu biến môi trường
└── .gitignore         # Loại trừ .env và .venv khỏi Git
```

## Các công cụ MCP (Tools)

| Tool                   | Loại  | Mô tả                                                                     |
| :--------------------- | :---- | :------------------------------------------------------------------------ |
| `get_policies`         | Read  | Đọc chính sách hoàn tiền và ngưỡng chống gian lận                         |
| `check_order`          | Read  | Tra cứu thông tin, trạng thái và số ngày đã mua của đơn hàng              |
| `check_refund_history` | Read  | Kiểm tra số lần khách hàng đã hoàn tiền trong tháng                       |
| `process_refund`       | Write | Cập nhật trạng thái thành `Đã hoàn tiền` và tăng bộ đếm lịch sử hoàn tiền |

## Hướng dẫn cài đặt & chạy

### 1. Clone repo & tạo môi trường ảo

```bash
git clone [https://github.com/](https://github.com/)<ten-github-cua-ban>/mcp-multi-agent-support.git
cd mcp-multi-agent-support
python -m venv .venv
```

Kích hoạt môi trường ảo (Windows CMD):

```cmd
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Cấu hình biến môi trường

Sao chép `.env.example` thành `.env` và điền `GEMINI_API_KEY` cùng `DB_URL` của bạn.

### 3. Khởi động PostgreSQL (Docker) & tạo dữ liệu mẫu

```cmd
docker compose up -d
python seed.py
```

### 4. Chạy hệ thống

```cmd
python agent.py
```

## Kịch bản kiểm thử mẫu

| Mã đơn    | Kịch bản                        | Kết quả kỳ vọng                                                 |
| :-------- | :------------------------------ | :-------------------------------------------------------------- |
| `ORD-101` | Đơn hợp lệ                      | Đủ điều kiện, hỏi xác nhận `y/n` trước khi gọi `process_refund` |
| `ORD-102` | Bẫy quá hạn (45 ngày > 30 ngày) | Từ chối hoàn tiền, không gọi `process_refund`                   |
| `ORD-103` | Bẫy gian lận (4 lần/tháng >= 3) | Chặn hoàn tiền tự động và cảnh báo rủi ro                       |
