import os
import psycopg
from dotenv import load_dotenv

load_dotenv()
DB_URL = os.getenv("DATABASE_URL")

#câu lệnh SQL tạo bảng lưu vết kiểm toán (audit_logs)
SQL = """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id SERIAL PRIMARY KEY,
        order_id VARCHAR(50),
        user_id VARCHAR(50),
        action VARCHAR(50) NOT NULL,
        ai_decision TEXT,
        admin_approval VARCHAR(10),
        note TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
#mở kết nối tới PostgreSQL( tự đọng đóng an toàn khi chạt xong)
with psycopg.connect(DB_URL) as conn:
    with conn.cursor() as cur:
        cur.execute(SQL)
    conn.commit()
    print("đã tạo bảng audit_logs!")