import os
import psycopg
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

load_dotenv()
DB_URL = os.getenv("DATABASE_URL")

mcp = MCPServer("SupportRefundMCP")


@mcp.tool()
def check_order(order_id: str) -> str:
    """Kiểm tra thông tin chi tiết của đơn hàng theo mã đơn."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, user_id, amount, status, days_since_purchase FROM orders WHERE id = %s",
                (order_id.strip().upper(),),
            )
            row = cur.fetchone()

    if not row:
        return f"Không tìm thấy đơn hàng có mã '{order_id}'."

    oid, user_id, amount, status, days = row
    return (
        f"Đơn hàng: {oid} | Khách hàng: {user_id} | Số tiền: {amount:,.0f} VND | "
        f"Trạng thái: {status} | Số ngày đã mua: {days} ngày."
    )


@mcp.tool()
def check_refund_history(user_id: str) -> str:
    """Kiểm tra số lần khách đã hoàn tiền trong tháng để phát hiện gian lận."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT refund_count_this_month FROM refund_history WHERE user_id = %s",
                (user_id.strip().upper(),),
            )
            row = cur.fetchone()

    if not row:
        return f"Vẫn chưa có lịch sử hoàn tiền nào cho khách hàng '{user_id}'."
    return f"Khách hàng {user_id} đã hoàn tiền {row[0]} lần trong tháng này."


@mcp.tool()
def get_policies() -> str:
    """Đọc quy định và chính sách hoàn tiền của hệ thống."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT title, content FROM policies ORDER BY id ASC")
            rows = cur.fetchall()

    if not rows:
        return "Hiện chưa có chính sách hoàn tiền nào trong hệ thống."

    result = ["Danh sách chính sách hoàn tiền:"]
    for title, content in rows:
        result.append(f"- {title}: {content}")
    return "\n".join(result)

@mcp.tool()
def log_audit(
    order_id: str,
    user_id: str,
    action: str,
    ai_decision: str,
    admin_approval: str = "AUTO",
    note: str = ""
) -> str:
    """ghi lại lịch sử xử lý và phê duyệt hoàn tiền vào bảng audit_logs!!!"""
    db_url = os.getenv("DATABASE_URL")
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO audit_logs (order_id, user_id, action, ai_decision, admin_approval, note)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (order_id, user_id, action, ai_decision, admin_approval, note),
            )
            log_id = cur.fetchone()[0]
        conn.commit()
    return f"đã ghi log kiểm toán (ID: {log_id}) cho đơn {order_id} với trạng thái {action}."
@mcp.tool()
def process_refund(order_id: str, user_id: str, reason: str = "") ->str:
    """thực thi hoàn tiền: cập nhật trạng thái đơn hàng sang REFUNDED và tăng số lần hoàn tiền trong tháng!!!"""
    oid = order_id.strip().upper()
    uid = user_id.strip().upper()

    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            #kiểm tra đơn hàng khóa dòng tránh duyệt trùng
            cur.execute(
                "SELECT user_id, amount, status FROM orders WHERE id = %s FOR UPDATE",
                (oid,),
            )
            row =cur.fetchone()
            if not row:
                return f"LỖI!: không tìm thấy đơn hàng '{oid}'."
            db_uid, amount, status = row
            if db_uid != uid:
                return f"LỖI!: đơn hàng '{oid}'không thuộc về khách hàng '{uid}'."
            if status == "REFUNDED": 
                return f"CẢNH BÁO: ĐƠN HÀNG '{oid}' đã được hoàn tiền trước đó rồi!"
            #cập nhật trạng thái đơn hàng 
            cur.execute(
                "UPDATE orders SET status= 'REFUNDED' WHERE id = %s",
                (oid,),
            )
            # tăng số lần hoàn tiền trong tháng nếu chưa có dòng thì sẽ tạo mới
            cur.execute(
                    """
                    INSERT INTO refund_history (user_id, refund_count_this_month)
                    VALUES (%s, 1)
                    ON CONFLICT (user_id)
                    DO UPDATE SET refund_count_this_month = refund_history.refund_count_this_month +1
                    RETURNING refund_count_this_month;""",
                    (uid,),
            )
            new_count = cur.fetchone()[0]
            #ghi log kiểm toán
            cur.execute(
                """
                INSERT INTO audit_logs (order_id, user_id, action, ai_decision, admin_approval, note)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (oid, uid, "REFUND_EXECUTED", "APPROVE", "APPROVED", reason or "Admin duyệt hoàn tiền"),
            )
            log_id = cur.fetchone()[0]
        conn.commit()
        return (
            f" Thành công! Đã hoàn tiền {amount:,.0f} VND cho đơn hàng {oid} (khách{uid})."
            f"Tổng số lần hoàn tiền tháng này : {new_count}. Audit Log ID: {log_id}."
        )
if __name__ == "__main__":
    mcp.run()
