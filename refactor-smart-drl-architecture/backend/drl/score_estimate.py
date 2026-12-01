"""Ước lượng điểm ĐRL cho một HOẠT ĐỘNG – luôn là khoảng, không phải sự thật.

Vì sao phải là khoảng
---------------------
Bài đăng của trường/Đoàn/Khoa gần như không bao giờ nói "hoạt động này được bao
nhiêu điểm rèn luyện". Điểm chỉ được chốt sau khi có danh sách điểm danh và được
Phòng CTSV/Hội đồng duyệt trên hcmus.drl.vn. Thực tế mỗi hoạt động thường được
cộng khoảng 3–5 điểm tuỳ quy mô và tiêu chí.

Hệ quả cho thiết kế
-------------------
1. KHÔNG được trình bày một con số duy nhất như thể đó là điểm chắc chắn.
2. KHÔNG được loại hoạt động khỏi lộ trình chỉ vì bài đăng không ghi điểm.
3. Khi cộng nhiều hoạt động, cộng cả hai cận → tổng cũng là một khoảng.
4. Điểm chính thức của SINH VIÊN vẫn chỉ lấy từ hcmus.drl.vn; cột điểm ở đây là
   điểm của HOẠT ĐỘNG, không phải điểm rèn luyện của sinh viên.

Cách quy đổi
------------
``expected_score`` (điểm giữa) vẫn được giữ để xếp hạng lộ trình, nhưng luôn đi
kèm ``min``/``max`` và ``source`` để giao diện nói rõ mức độ tin cậy.
"""
from __future__ import annotations

from typing import Iterable, Optional

from . import config

#: Điểm giữa mặc định khi bài đăng không nói gì.
DEFAULT_MID = (config.SCORE_ESTIMATE_MIN + config.SCORE_ESTIMATE_MAX) / 2


def estimate_for_activity(activity: dict) -> dict:
    """Trả về ``{min, max, mid, source, label}`` cho một hoạt động.

    Quy tắc:
      • Có ``expected_score_min``/``max`` trong DB (đã lưu trước đó) → dùng lại.
      • Bài đăng có nhắc điểm cụ thể (``score_estimate_source = POST_MENTION``
        hoặc ``expected_score`` có giá trị nhưng chưa có min/max) → coi đó là
        ĐIỂM GIỮA, khoảng ±1 nhưng không vượt ra ngoài [3, 5] trừ khi bài nêu rõ.
      • Không có gì → khoảng mặc định 3–5 điểm.
    """
    raw_min = _to_float(activity.get("expected_score_min"))
    raw_max = _to_float(activity.get("expected_score_max"))
    source = str(activity.get("score_estimate_source") or "").strip()

    if raw_min is not None and raw_max is not None:
        lo, hi = sorted((raw_min, raw_max))
        return {
            "min": lo,
            "max": hi,
            "mid": round((lo + hi) / 2, 2),
            "source": source or config.SCORE_ESTIMATE_SOURCE_DEFAULT,
            "label": config.SCORE_ESTIMATE_LABELS.get(
                source or config.SCORE_ESTIMATE_SOURCE_DEFAULT, "Ước lượng"),
        }

    posted = _to_float(activity.get("expected_score"))
    if posted is not None and posted > 0:
        # Bài đăng có nêu một con số → vẫn chỉ là ước lượng, cho khoảng hẹp quanh nó
        # nhưng mặc định kẹp trong 3–5 nếu con số nằm ngoài thông lệ.
        lo = max(config.SCORE_ESTIMATE_MIN, posted - 1.0) if posted <= 10 else posted
        hi = min(config.SCORE_ESTIMATE_MAX, posted + 1.0) if posted <= 10 else posted
        if lo > hi:
            lo, hi = sorted((lo, hi))
        src = source or config.SCORE_ESTIMATE_SOURCE_POST
        return {
            "min": round(lo, 2),
            "max": round(hi, 2),
            "mid": round((lo + hi) / 2, 2),
            "source": src,
            "label": config.SCORE_ESTIMATE_LABELS.get(src, "Ước lượng"),
        }

    return {
        "min": config.SCORE_ESTIMATE_MIN,
        "max": config.SCORE_ESTIMATE_MAX,
        "mid": DEFAULT_MID,
        "source": config.SCORE_ESTIMATE_SOURCE_DEFAULT,
        "label": config.SCORE_ESTIMATE_LABELS[config.SCORE_ESTIMATE_SOURCE_DEFAULT],
    }


def estimate_fields(activity: dict) -> dict:
    """Sinh đúng các cột cần ghi vào bảng ``Activities``."""
    est = estimate_for_activity(activity)
    return {
        "expected_score": est["mid"],
        "expected_score_min": est["min"],
        "expected_score_max": est["max"],
        "score_estimate_source": est["source"],
    }


def total_range(activities: Iterable[dict]) -> dict:
    """Cộng khoảng điểm của nhiều hoạt động → ``{min, max, mid, n}``.

    Khi cộng nhiều ước lượng, cộng cả hai cận (không cộng điểm giữa rồi ±).
    Đây là lý do tổng hiển thị dạng "khoảng 12–20đ", đúng bản chất dữ liệu.
    """
    lo = hi = 0.0
    n = 0
    for act in activities:
        est = estimate_for_activity(act)
        lo += est["min"]
        hi += est["max"]
        n += 1
    return {"min": round(lo, 2), "max": round(hi, 2),
            "mid": round((lo + hi) / 2, 2), "n": n}


def format_range(lo, hi, suffix: str = "đ") -> str:
    """Chuỗi hiển thị: ``3–5đ`` (dùng gạch ngang en-dash như văn bản tiếng Việt)."""
    lo_f = _to_float(lo)
    hi_f = _to_float(hi)
    if lo_f is None and hi_f is None:
        return "—"
    if lo_f is None:
        lo_f = hi_f
    if hi_f is None:
        hi_f = lo_f
    if abs(lo_f - hi_f) < 0.01:
        return f"{lo_f:g}{suffix}"
    return f"{lo_f:g}–{hi_f:g}{suffix}"


def _to_float(value) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# =============================================================================
# Dự đoán điểm cho HOẠT ĐỘNG MỚI / CHƯA CÔNG BỐ ĐIỂM
# =============================================================================
# Thầy góp ý: cần có cơ chế/mô hình dự đoán số điểm rèn luyện cho các hoạt động
# mới, chuyên đề chưa công bố điểm chính thức. Dưới đây là mô hình dự đoán dựa
# trên đặc trưng (features) của bài đăng - hoàn toàn minh bạch, có hệ số công bố.
# ---------------------------------------------------------------------------
# Hệ số đặc trưng (có thể hiệu chỉnh). Điểm dự đoán là KHOẢNG [min, max] chứ
# không phải con số cố định, vì bản chất điểm ĐRL chỉ chốt sau khi có điểm danh.
PREDICT_COEF = {
    # Điểm cơ sở cho mọi hoạt động rèn luyện (trung vị thông lệ 4 đ).
    "base": 4.0,
    # Loại hình: thi/olympic/hackathon được cộng nhiều hơn talkshow/ngày hội.
    "type_boost": {
        "cuộc thi": 1.0, "olympic": 1.5, "hội thi": 1.0, "hackathon": 1.5,
        "kỳ thi": 1.0, "phiên tòa giả định": 1.0, "bootcamp": 1.0,
        "tình nguyện": 0.5, "chiến dịch": 0.5, "hiến máu": 0.5, "hiến tạng": 0.5,
        "mentor": 0.3, "giao lưu": 0.0, "hội thảo": 0.0, "seminar": 0.0,
        "workshop": 0.0, "tập huấn": 0.0, "talkshow": 0.0, "talk show": 0.0,
        "tọa đàm": 0.0, "toạ đàm": 0.0, "ngày hội": 0.0, "triển lãm": 0.0,
        "câu lạc bộ": 0.0, "clb": 0.0, "sự kiện": 0.0,
        "chạy bộ": 0.3, "giải chạy": 0.3, "hội thao": 0.3, "thể thao": 0.3,
        "văn nghệ": 0.0, "liên hoan": 0.0, "job fair": -0.5,
        "định hướng nghề nghiệp": -1.0, "ngày hội việc làm": -0.5,
        "tuần sinh hoạt công dân": -1.5, "sinh hoạt chính trị": -1.5,
        "giáo dục quốc phòng": -1.0, "pháp luật": -1.5, "tuyên truyền": -1.5,
    },
    # Đơn vị tổ chức cấp cao hơn → uy tín/cộng điểm thường cao hơn.
    "organizer_boost": {
        "trường": 0.5, "đoàn trường": 0.5, "hcmus": 0.5, "khoa": 0.3,
        "đoàn khoa": 0.3, "liên chi đoàn": 0.2, "câu lạc bộ": 0.0, "clb": 0.0,
        "đoàn hội": 0.4, "hội sinh viên": 0.4, "phòng": 0.3, "ctsv": 0.4,
        "thành đoàn": 0.6, "trung ương đoàn": 0.7,
    },
    # Thời lượng: mỗi 60 phút tham gia được cộng nhẹ (tối đa +1.0).
    "per_60min": 0.25, "per_60min_cap": 1.0,
    # Hoạt động có điểm danh/đăng ký rõ ràng → cộng nhẹ (tin cậy hơn).
    "has_registration": 0.3,
    # Độ mở rộng khoảng (±) quanh điểm giữa do bất định thông tin.
    "uncertainty": 1.0,
}


def detect_activity_type(activity: dict) -> str:
    """Nhận diện loại hình hoạt động từ tiêu đề/mô tả (khớp từ khoá dài nhất)."""
    text = " ".join(str(activity.get(k) or "") for k in
                     ("title", "description", "organizer")).lower()
    best, best_len = "sự kiện", 0
    for key in sorted(config.DIFFICULTY_BY_TYPE, key=len, reverse=True):
        if key in text and len(key) > best_len:
            best, best_len = key, len(key)
    return best


def estimate_difficulty(activity: dict) -> int:
    """Ước lượng độ khó (thang 1-5) từ loại hình hoạt động."""
    atype = detect_activity_type(activity)
    return int(config.DIFFICULTY_BY_TYPE.get(atype, config.DEFAULT_DIFFICULTY))


def predict_new_activity(activity: dict) -> dict:
    """Dự đoán điểm ĐRL (khoảng) cho hoạt động MỚI / chưa công bố điểm.

    Mô hình tuyến tính theo đặc trưng::

        mid = base + type_boost + organizer_boost
              + min(per_60min * duration/60, per_60min_cap)
              + has_registration
        min = max(0, mid - uncertainty);  max = mid + uncertainty

    Mọi hệ số nằm trong ``PREDICT_COEF`` (công khai, có thể hiệu chỉnh). Kết quả
    luôn trả về khoảng và gắn ``source = PREDICTED_MODEL`` để UI phân biệt với
    ước lượng mặc định.
    """
    if activity is None:
        activity = {}
    atype = detect_activity_type(activity)
    mid = PREDICT_COEF["base"] + PREDICT_COEF["type_boost"].get(atype, 0.0)

    org = str(activity.get("organizer") or "").lower()
    org_boost = 0.0
    for key, val in PREDICT_COEF["organizer_boost"].items():
        if key in org:
            org_boost = max(org_boost, val)
    mid += org_boost

    duration = _to_float(activity.get("duration_minutes")) or 0.0
    mid += min(PREDICT_COEF["per_60min"] * (duration / 60.0),
               PREDICT_COEF["per_60min_cap"])

    reg = activity.get("registration_deadline") or activity.get("post_url")
    if reg:
        mid += PREDICT_COEF["has_registration"]

    mid = round(mid, 2)
    lo = max(0.0, round(mid - PREDICT_COEF["uncertainty"], 2))
    hi = round(mid + PREDICT_COEF["uncertainty"], 2)
    return {
        "min": lo,
        "max": hi,
        "mid": mid,
        "source": config.SCORE_ESTIMATE_SOURCE_PREDICTED,
        "label": config.SCORE_ESTIMATE_LABELS.get(
            config.SCORE_ESTIMATE_SOURCE_PREDICTED, "Dự đoán mô hình"),
        "activity_type": atype,
        "difficulty": estimate_difficulty(activity),
        "features": {
            "activity_type": atype,
            "organizer_boost": round(org_boost, 2),
            "duration_minutes": duration,
            "has_registration": bool(reg),
        },
    }
