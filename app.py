import hmac
import os
import traceback

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv

import agent
import server

load_dotenv()
DB_URL = os.getenv("DATABASE_URL")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

# Bắt buộc đặt đầu tiên trước mọi lệnh st.* khác
st.set_page_config(page_title="MCP-Agent Support", layout="wide")

# --- XÁC THỰC ADMIN ---
if not ADMIN_PASSWORD:
    st.error("Chưa cấu hình biến `ADMIN_PASSWORD` trong file `.env`.")
    st.stop()

if "is_admin" not in st.session_state:
    st.session_state.is_admin = False

if not st.session_state.is_admin:
    st.title("Đăng nhập Quản trị viên")
    with st.form("admin_login_form"):
        password_input = st.text_input("Mật khẩu Admin", type="password")
        submitted = st.form_submit_button("Đăng nhập")

    if submitted:
        if hmac.compare_digest(password_input, ADMIN_PASSWORD):
            st.session_state.is_admin = True
            st.rerun()
        else:
            st.error("Mật khẩu không đúng. Vui lòng thử lại.")
    st.stop()

with st.sidebar:
    st.success("Đã đăng nhập quyền Admin")
    if st.button("Đăng xuất"):
        st.session_state.is_admin = False
        st.rerun()
# --- HẾT PHẦN XÁC THỰC ---

st.title("Hệ thống hỗ trợ hoàn tiền và kiểm toán")


def load_table(query: str) -> pd.DataFrame:
    """Đọc dữ liệu từ PostgreSQL trả về dạng bảng DataFrame."""
    with psycopg.connect(DB_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
    return pd.DataFrame(rows, columns=cols)


if "ai_decision" not in st.session_state:
    st.session_state["ai_decision"] = ""

tab_review, tab_audit, tab_dashboard = st.tabs(
    ["Phê duyệt hoàn tiền", "Lịch sử Audit Logs", "Dashboard Thống kê"]
)
with tab_review:
    st.subheader("1. AI tự động phân tích đơn hàng")
    c1, c2 = st.columns(2)
    order_id = c1.text_input("Mã đơn hàng", value="ORD-101")
    user_id = c2.text_input("Mã khách hàng", value="USER-A")
    customer_note = st.text_input("Lý do khách yêu cầu hoàn tiền", value="")

    if st.button("Chạy AI phân tích"):
        with st.spinner("AI đang tra cứu policy, đơn hàng và lịch sử hoàn tiền..."):
            try:
                result = agent.analyze_order(order_id, user_id, customer_note)
                st.session_state["ai_decision"] = result
                st.success("AI đã phân tích xong!")
            except Exception as e:
                st.error(f"Lỗi khi gọi agent: {e}")
                st.code(traceback.format_exc())

    st.divider()
    st.subheader("2. Phê duyệt thủ công (Human-in-the-loop)")
    with st.form("review_form"):
        ai_decision = st.text_area(
            "Đánh giá / Đề xuất của AI",
            value=st.session_state["ai_decision"],
            height=180,
        )
        note = st.text_input("Ghi chú của Admin", value="")

        col1, col2 = st.columns(2)
        approve_btn = col1.form_submit_button("Duyệt hoàn tiền", type="primary")
        reject_btn = col2.form_submit_button("Từ chối hoàn tiền")

    if approve_btn:
        try:
            msg = server.process_refund(
                order_id=order_id,
                user_id=user_id,
                reason=note or "Admin đã duyệt trên giao diện Streamlit",
            )
            if msg.startswith("LỖI"):
                st.error(msg)
            elif msg.startswith("CẢNH BÁO"):
                st.warning(msg)
            else:
                st.success(msg)
        except Exception as e:
            st.error(f"Lỗi khi thực thi hoàn tiền: {e}")
            st.code(traceback.format_exc())

    if reject_btn:
        msg = server.log_audit(
            order_id=order_id,
            user_id=user_id,
            action="REFUND_DENIED_BY_ADMIN",
            ai_decision=ai_decision,
            admin_approval="n",
            note=note or "Admin đã từ chối trên giao diện Streamlit",
        )
        st.warning(msg)

with tab_audit:
    st.subheader("Danh sách Audit Logs mới nhất")
    if st.button("Làm mới dữ liệu"):
        st.rerun()

    try:
        df_logs = load_table(
            "SELECT id, order_id, user_id, action, admin_approval, ai_decision, note, created_at "
            "FROM audit_logs ORDER BY id DESC;"
        )
        f1, f2 = st.columns(2)
        keyword = f1.text_input("Tìm theo mã đơn hàng / khách hàng", value="").strip().upper()
        action_options = ["Tất cả"] + sorted(df_logs["action"].dropna().unique().tolist())
        selected_action = f2.selectbox("Lọc theo trạng thái (action)", options=action_options)

        filtered_df = df_logs.copy()
        if keyword:
            filtered_df = filtered_df[
                filtered_df["order_id"].astype(str).str.upper().str.contains(keyword, na=False)
                | filtered_df["user_id"].astype(str).str.upper().str.contains(keyword, na=False)
            ]
        if selected_action != "Tất cả":
            filtered_df = filtered_df[filtered_df["action"] == selected_action]

        st.dataframe(filtered_df, use_container_width=True)

        csv_data = filtered_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="Tải xuống CSV",
            data=csv_data,
            file_name="audit_logs.csv",
            mime="text/csv",
        )
    except Exception as e:
        st.error(f"Lỗi khi tải dữ liệu Audit Logs: {e}")
        st.code(traceback.format_exc())

with tab_dashboard:
    st.subheader("Tổng quan hoạt động hoàn tiền")
    if st.button("Làm mới thống kê"):
        st.rerun()

    try:
        df_orders = load_table("SELECT id, user_id, amount, status FROM orders;")
        df_refund_hist = load_table(
            "SELECT user_id, refund_count_this_month FROM refund_history ORDER BY refund_count_this_month DESC;"
        )
        df_audit_stat = load_table("SELECT action, order_id, user_id FROM audit_logs;")

        # --- Tính toán các chỉ số KPI ---
        refunded_orders = df_orders[df_orders["status"] == "REFUNDED"]
        total_refunded_count = len(refunded_orders)
        total_refunded_amount = float(refunded_orders["amount"].sum()) if not refunded_orders.empty else 0.0
        total_denied_count = int((df_audit_stat["action"] == "REFUND_DENIED_BY_ADMIN").sum())
        high_risk_users = int((df_refund_hist["refund_count_this_month"] >= 3).sum())

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Đơn đã hoàn tiền", total_refunded_count)
        k2.metric("Tổng tiền đã hoàn", f"{total_refunded_amount:,.0f} VND")
        k3.metric("Đơn bị từ chối", total_denied_count)
        k4.metric("Khách rủi ro (>=3 lần)", high_risk_users)

        st.divider()

        # --- 2 Biểu đồ cột ---
        ch1, ch2 = st.columns(2)
        with ch1:
            st.markdown("**Phân bố trạng thái xử lý (Action)**")
            if not df_audit_stat.empty:
                action_counts = df_audit_stat["action"].value_counts()
                st.bar_chart(action_counts)
            else:
                st.info("Chưa có dữ liệu trong audit_logs.")

        with ch2:
            st.markdown("**Số lần hoàn tiền trong tháng theo khách hàng**")
            if not df_refund_hist.empty:
                st.bar_chart(df_refund_hist.set_index("user_id")["refund_count_this_month"])
            else:
                st.info("Chưa có dữ liệu trong refund_history.")

        # --- Bảng cảnh báo khách hàng rủi ro ---
        risky_df = df_refund_hist[df_refund_hist["refund_count_this_month"] >= 3]
        if not risky_df.empty:
            st.warning("Danh sách khách hàng vượt ngưỡng gian lận (>= 3 lần/tháng):")
            st.dataframe(risky_df, use_container_width=True)

    except Exception as e:
        st.error(f"Không tải được dữ liệu thống kê: {e}")