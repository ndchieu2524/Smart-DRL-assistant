"""Tích hợp thu thập dữ liệu bằng Browser Use / Computer Use Agent.

Thầy góp ý: quy trình lấy dữ liệu còn thủ công, gợi ý dùng *Computer Use /
Browser Use agent* hoặc *crawl data* để tự động hóa thao tác này.

Module này cung cấp:
  • ``build_agent_task(targets)`` – sinh **nhiệm vụ ngôn ngữ tự nhiên** cho agent
    (dùng làm prompt cho ``browser-use`` / ``computer-use`` / Operator).
  • ``run_browser_use_collector(targets, llm)`` – nếu đã ``pip install browser-use``,
    sẽ chạy một Agent thật đi lướt các cổng Trường, bóc hoạt động và trả về records.
    Nếu chưa cài, trả về rõ ràng prompt + hướng dẫn (không crash).

Thiết kế **import-safe**: không import ``browser_use`` ở đầu file, chỉ import lười
khi thực sự chạy, nên module luôn import được trong app.
"""
from __future__ import annotations

from typing import Any, Optional

from . import config

# Các cổng Trường cần agent tự thao tác (đăng nhập / JS-render khó crawl bằng API).
BROWSER_USE_TARGETS = [
    {
        "name": "Cổng thông tin sinh viên (CTĐB)",
        "url": "https://portal.ctdb.hcmus.edu.vn/",
        "goal": "Lấy lịch học chính khóa của sinh viên (tránh trùng giờ khi xếp lộ trình).",
        "needs_login": True,
    },
    {
        "name": "Hệ thống điểm rèn luyện hcmus.drl.vn",
        "url": "https://hcmus.drl.vn/",
        "goal": "Lấy tổng điểm ĐRL hiện tại và điểm từng tiêu chí của sinh viên.",
        "needs_login": True,
    },
    {
        "name": "Fanpage Đoàn trường / CTSV (Facebook)",
        "url": "https://www.facebook.com/groups/hoi_sv_hcmus",
        "goal": "Quét bài đăng thông báo hoạt động rèn luyện (nơi API công khai không tới được).",
        "needs_login": True,
    },
    {
        "name": "Cổng sự kiện Trường (render JS)",
        "url": "https://hcmus.edu.vn/events/",
        "goal": "Quét sự kiện có start/end + venue khi REST API bị giới hạn.",
        "needs_login": False,
    },
]


def build_agent_task(targets: Optional[list[dict]] = None) -> str:
    """Sinh nhiệm vụ ngôn ngữ tự nhiên cho Browser Use / Computer Use Agent."""
    targets = targets or BROWSER_USE_TARGETS
    lines = [
        "Bạn là trợ lý thu thập dữ liệu cho ứng dụng Smart DRL Assistant (HCMUS).",
        "Nhiệm vụ: truy cập các cổng của Trường, tìm và trích xuất các HOẠT ĐỘNG RÈN LUYỆN "
        "(hội thảo, workshop, cuộc thi, ngày hội, tình nguyện, hiến máu, CLB, ...) và trả về "
        "JSON có cấu trúc.",
        "",
        "Quy tắc BẮT BUỘC (để không bịa dữ liệu):",
        " - CHỈ lấy thông tin hiển thị thật trên trang; tuyệt đối không đoán điểm ĐRL, "
        "không tự thêm địa điểm hay ngày.",
        " - Với mỗi hoạt động, trích xuất: title, description, organizer, location, campus, "
        "start_time, end_time, registration_deadline, url.",
        " - Nếu thiếu thời gian hoặc địa điểm → để trống trường đó, đừng suy diễn.",
        " - Loại các tin học vụ/thủ tục (học phí, lịch thi, tốt nghiệp, tuyển sinh).",
        "",
        "Các cổng cần thao tác:",
    ]
    for t in targets:
        login = " (CẦN đăng nhập bằng tài khoản sinh viên)"if t.get("needs_login") else " (không cần login)"
        lines.append(f" • {t['name']} — {t['url']}{login}\n Mục tiêu: {t['goal']}")
    lines += [
        "",
        "Định dạng trả về (chỉ in JSON, không giải thích):",
        "[\n {\"title\": ..., \"description\": ..., \"organizer\": ..., \"location\": ..., "
        "\"campus\": \"NVC|Linh Trung|Online\", \"start_time\": \"YYYY-MM-DD HH:MM\", "
        "\"end_time\": \"YYYY-MM-DD HH:MM\", \"registration_deadline\": ..., \"url\": ...},\n ...\n]",
    ]
    return "\n".join(lines)


def run_browser_use_collector(targets: Optional[list[dict]] = None,
                              llm: Any = None) -> dict:
    """Chạy Browser Use Agent thu thập hoạt động. Import-safe.

    Trả về ``{"ok": bool, "records": [...], "task": str, "note": str}``.
    Nếu chưa cài ``browser-use``/``playwright`` → ``ok=False`` kèm task prompt để
    người dùng biết chính xác cần chạy gì.
    """
    task = build_agent_task(targets)
    try:
        from browser_use import Agent # noqa: F401
        from langchain_openai import ChatOpenAI # mặc định LLM phổ biến
    except Exception as exc: # noqa: BLE001
        return {
            "ok": False,
            "records": [],
            "task": task,
            "note": (
                f"Chưa cài đặt trình chạy agent (thiếu: {type(exc).__name__}). "
                "Để tự động hóa bằng Browser Use, chạy:\n"
                "pip install browser-use playwright langchain-openai\n"
                "playwright install chromium\n"
                "Sau đó gọi run_browser_use_collector() với một LLM có khả năng tool-use. "
                "Prompt agent đã được sinh sẵn trong trường 'task'."
            ),
        }

    if llm is None:
        import os
        llm = ChatOpenAI(model="gpt-4o", api_key=os.environ.get("OPENAI_API_KEY"))
    agent = Agent(task=task, llm=llm)
    raw = agent.run() # chạy bất đồng bộ nội bộ của browser-use
    records = _parse_records(raw)
    return {
        "ok": True,
        "records": records,
        "task": task,
        "note": f"Agent thu được {len(records)} hoạt động từ các cổng Trường.",
    }


def _parse_records(raw: Any) -> list[dict]:
    """Trích xuất list dict từ kết quả agent (JSON/list/str)."""
    import json
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            return [r for r in data if isinstance(r, dict)]
        except Exception: # noqa: BLE001
            return []
    if isinstance(raw, dict):
        return [raw]
    return []
