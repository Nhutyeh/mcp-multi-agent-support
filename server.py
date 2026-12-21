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


if __name__ == "__main__":
    mcp.run()