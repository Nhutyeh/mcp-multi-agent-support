import asyncio
import os
import sys
from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()  # Đọc GOOGLE_API_KEY từ file .env
client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

# Cấu hình để Agent tự khởi chạy file server.py qua chuẩn stdio
server_params = StdioServerParameters(
    command=sys.executable,
    args=["server.py"],
)


def mcp_tools_to_gemini_tools(mcp_tools):
    """Chuyển đổi danh sách tool từ MCP Server sang định dạng mà Gemini hiểu."""
    declarations = []
    for tool in mcp_tools:
        schema = tool.input_schema or {"type": "object", "properties": {}}
        declarations.append(
            types.FunctionDeclaration(
                name=tool.name,
                description=tool.description or "",
                parameters_json_schema=schema,
            )
        )
    return [types.Tool(function_declarations=declarations)]


async def run_support_agent(user_question: str, interactive: bool = True) -> str:
    """Mở kết nối MCP, giao tiếp với Gemini và thực thi vòng lặp gọi tool."""
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # 1. Bắt tay với MCP Server (server.py)
            await session.initialize()

            # 2. Hỏi server xem hiện có những tool nào
            tools_result = await session.list_tools()
            gemini_tools = mcp_tools_to_gemini_tools(tools_result.tools)

            # 3. Giao vai trò (System Prompt) cho đội ngũ hỗ trợ & hoàn tiền
            system_instruction = (
                "Bạn là Hệ thống Hỗ trợ & Xử lý Hoàn tiền Đa tác tử (Multi-Agent) bằng tiếng Việt. "
                "Trước khi đưa ra bất kỳ quyết định duyệt hay từ chối hoàn tiền nào, bạn BẮT BUỘC phải: "
                "1) Gọi tool get_policies để đọc chính sách mới nhất. "
                "2) Gọi tool check_order để kiểm tra đơn hàng. "
                "3) Gọi tool check_refund_history cho user_id của đơn đó để phát hiện gian lận. "
                "Sau khi đủ dữ kiện, hãy trình bày rõ ràng theo 3 vai trò: "
                "[Chuyên viên Đơn hàng], [Chuyên viên Chống gian lận], và [Quyết định cuối cùng]. "
                "QUY TẮC BẮT BUỘC: "
                "1. Chỉ trích dẫn ĐÚNG con số thời hạn và ngưỡng gian lận từ kết quả tool `get_policies`. "
                "Tuyệt đối không tự suy diễn hoặc đổi con số (ví dụ: policy ghi 30 ngày thì chỉ được ghi 30 ngày). "
                "2. Luôn gọi `get_policies`, `check_order` và `check_refund_history` trước khi đưa ra quyết định. "
                "3. Sau khi hoàn tất quyết định cuối cùng (chấp nhận, từ chối, hay chuyển thẩm định), "
                "luôn gọi `log_audit` để lưu vết vào cơ sở dữ liệu."
            )

            contents = [
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=user_question)],
                )
            ]

            print(f"\n👤 Khách hàng: {user_question}")
            print("🤖 Hệ thống đang điều phối công cụ qua MCP...\n")

            final_text = "Không nhận được phản hồi cuối cùng từ AI."

            # 4. Vòng lặp để Gemini tự gọi nhiều tool cho đến khi có câu trả lời cuối
            for _ in range(8):
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        tools=gemini_tools,
                        temperature=0.0,
                    ),
                )

                if not response.function_calls:
                    final_text = response.text or ""
                    print(final_text)
                    return final_text

                contents.append(response.candidates[0].content)

                tool_response_parts = []
                for call in response.function_calls:
                    tool_name = call.name
                    tool_args = dict(call.args or {})

                    print(f"  🔧 Đang gọi MCP Tool: {tool_name}({tool_args})")

                    if tool_name == "process_refund":
                        if not interactive:
                            result_text = (
                                "Đang ở chế độ phân tích trên giao diện web (chờ Admin phê duyệt). "
                                "Tuyệt đối không gọi lại process_refund. Hãy tổng hợp dữ liệu và đưa ra đề xuất "
                                "(APPROVE / REJECT / MANUAL_REVIEW) để Admin quyết định."
                            )
                            print("  ⏸ Đã tạm giữ process_refund để chờ Admin duyệt trên Streamlit.\n")
                        else:
                            print("\nCẢNH BÁO: AI yêu cầu hoàn tiền vào Database!")
                            xac_nhan = input(
                                f"Bạn có đồng ý duyệt hoàn tiền cho {tool_args} không? (y/n): "
                            ).strip().lower()
                            if xac_nhan not in ("y", "yes"):
                                result_text = (
                                    "Quản trị viên đã từ chối phê duyệt hoàn tiền cho đơn hàng này. "
                                    "Tuyệt đối không gọi lại process_refund. Hãy thông báo lịch sự cho khách hàng."
                                )
                                print("  ⛔ Đã chặn gọi tool process_refund theo quyết định của quản trị viên.\n")
                            else:
                                print("  ✅ Đã phê duyệt! Đang thực thi hoàn tiền...")
                                mcp_result = await session.call_tool(tool_name, tool_args)
                                result_text = "\n".join(
                                    item.text for item in mcp_result.content if hasattr(item, "text")
                                )
                                print(f"  Kết quả tool: {result_text}\n")
                    else:
                        # Các tool chỉ đọc dữ liệu hoặc log_audit cho chạy tự động
                        mcp_result = await session.call_tool(tool_name, tool_args)
                        result_text = "\n".join(
                            item.text for item in mcp_result.content if hasattr(item, "text")
                        )
                        print(f"  Kết quả tool: {result_text}\n")

                    tool_response_parts.append(
                        types.Part.from_function_response(
                            name=tool_name,
                            response={"result": result_text},
                        )
                    )

                contents.append(types.Content(role="user", parts=tool_response_parts))

            return final_text


def analyze_order(order_id: str, user_id: str, question: str = "") -> str:
    """Chạy Agent phân tích đơn hàng dựa trên policy và lịch sử hoàn tiền."""
    prompt = (
        f"Hãy kiểm tra yêu cầu hoàn tiền cho đơn hàng {order_id} của khách {user_id}. "
        f"Ghi chú thêm: {question or 'Không có'}. "
        "Trình bày rõ (1) thông tin đơn hàng và chính sách áp dụng, (2) lịch sử hoàn tiền, "
        "(3) đề xuất cuối cùng (APPROVE / REJECT / MANUAL_REVIEW)."
    )
    return asyncio.run(run_support_agent(prompt, interactive=False))


if __name__ == "__main__":
    cau_hoi = input("Nhập yêu cầu hỗ trợ (VD: Tôi muốn hoàn tiền đơn ORD-103): ")
    asyncio.run(run_support_agent(cau_hoi, interactive=True))