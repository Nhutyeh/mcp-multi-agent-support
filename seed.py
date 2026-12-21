import os  # Thư viện hệ thống để đọc biến môi trường (như DATABASE_URL)
import psycopg  # Thư viện giúp Python kết nối và chạy lệnh SQL trên PostgreSQL
from dotenv import load_dotenv  # Hàm đọc file .env

load_dotenv()  # Nạp toàn bộ thông tin trong file .env vào bộ nhớ tạm của Python

DB_URL = os.getenv("DATABASE_URL")  # Lấy địa chỉ kết nối database từ nhãn DATABASE_URL


def seed_database():  # Gom toàn bộ việc tạo bảng & bơm dữ liệu vào 1 hàm
    print("Đang kết nối tới PostgreSQL...")  # In thông báo đang bắt đầu chạy

    # Mở kết nối tới PostgreSQL; dùng 'with' để chạy xong tự động đóng kết nối cho an toàn
    with psycopg.connect(DB_URL) as conn:
        # Tạo "con trỏ" (cur) — người cầm bút thay bạn gửi lệnh SQL vào database
        with conn.cursor() as cur:

            # 1. Tạo bảng đơn hàng (nếu bảng chưa có thì tạo mới, có rồi thì bỏ qua)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id VARCHAR(20) PRIMARY KEY,            -- Mã đơn (tối đa 20 ký tự, không trùng)
                    user_id VARCHAR(20) NOT NULL,          -- Mã khách hàng (bắt buộc phải có)
                    amount NUMERIC(12, 2) NOT NULL,        -- Số tiền (12 chữ số, 2 số thập phân)
                    status VARCHAR(30) NOT NULL,           -- Trạng thái đơn hàng
                    days_since_purchase INT NOT NULL       -- Số ngày đã mua (số nguyên)
                );
            """)

            # 2. Tạo bảng lịch sử hoàn tiền (dùng để kiểm tra gian lận)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS refund_history (
                    user_id VARCHAR(20) PRIMARY KEY,            -- Mã khách hàng (mỗi người 1 dòng)
                    refund_count_this_month INT NOT NULL        -- Số lần đã hoàn tiền trong tháng
                );
            """)

            # 3. Tạo bảng chính sách hoàn tiền (dùng để AI đọc và đối chiếu)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS policies (
                    id SERIAL PRIMARY KEY,                 -- Số thứ tự tự động tăng (1, 2, 3...)
                    title VARCHAR(100) UNIQUE NOT NULL,    -- Tiêu đề chính sách (không được trùng)
                    content TEXT NOT NULL                  -- Nội dung chi tiết (văn bản dài)
                );
            """)

            # 4. Bơm 3 đơn hàng mẫu (dùng %s để điền dữ liệu an toàn, tránh lỗi SQL)
            # Nếu mã đơn đã tồn tại thì tự cập nhật lại cột status
            cur.executemany("""
                INSERT INTO orders (id, user_id, amount, status, days_since_purchase)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status;
            """, [
                ("ORD-101", "USER-A", 500000, "ĐÃ GIAO HÀNG", 5),    # Hợp lệ: mua 5 ngày
                ("ORD-102", "USER-B", 1200000, "ĐÃ GIAO HÀNG", 45),  # Bẫy 1: quá hạn 30 ngày
                ("ORD-103", "USER-C", 300000, "ĐÃ GIAO HÀNG", 3),    # Bẫy 2: mua 3 ngày nhưng...
            ])

            # 5. Bơm lịch sử hoàn tiền (nếu user_id đã có rồi thì bỏ qua, không báo lỗi)
            cur.executemany("""
                INSERT INTO refund_history (user_id, refund_count_this_month)
                VALUES (%s, %s)
                ON CONFLICT (user_id) DO NOTHING;
            """, [
                ("USER-A", 0),  # Khách mới hoàn 0 lần -> An toàn
                ("USER-B", 1),  # Hoàn 1 lần -> An toàn
                ("USER-C", 4),  # Hoàn 4 lần/tháng -> Chạm ngưỡng gian lận (>= 3 lần)
            ])

            # 6. Bơm 2 chính sách hoàn tiền (nếu tiêu đề đã có thì bỏ qua)
            cur.executemany("""
                INSERT INTO policies (title, content)
                VALUES (%s, %s)
                ON CONFLICT (title) DO NOTHING;
            """, [
                ("Thời hạn hoàn tiền", "Chỉ chấp nhận hoàn tiền trong vòng 30 ngày kể từ ngày mua hàng."),
                ("Chống gian lận", "Từ chối hoặc cảnh báo ngay nếu khách hàng đã hoàn tiền từ 3 lần trở lên trong tháng."),
            ])

            conn.commit()  # Lệnh quan trọng nhất: chốt lưu toàn bộ thay đổi xuống ổ cứng DB

    print("✅ Đã tạo bảng và bơm dữ liệu bẫy thành công (ORD-101, ORD-102, ORD-103)!")


# Kiểm tra xem file này có đang được chạy trực tiếp (python seed.py) hay không
if __name__ == "__main__":
    seed_database()  # Gọi hàm ở trên để bắt đầu chạy