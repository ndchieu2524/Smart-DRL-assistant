"""Lượng hóa bài toán tối ưu lộ trình rèn luyện (theo góp ý giảng viên).

Module này **đóng gói lại** pipeline tối ưu ở ``pathway.py`` và bổ sung lớp
"lượng hóa" mà thầy phản hồi còn thiếu:

1. Định nghĩa bài toán chuẩn (tên, phân lớp, biến quyết định, tham số, hàm mục
   tiêu, ràng buộc, giải thuật) — xem ``PROBLEM_DEFINITION``.
2. Quy đổi chi phí (thời gian, khoảng cách/di chuyển, độ khó) thành **con số cụ
   thể** đưa vào hàm mục tiêu thông qua các trọng số ``lambda_*``.
3. Tính toán chi phí từng hoạt động và "giá trị ròng" (net value) của lộ trình.
4. Mô hình dự đoán điểm cho hoạt động MỚI / chưa công bố (``score_estimate``).
5. So sánh lộ trình "tối đa điểm" (gross) vs "tối ưu chi phí" (net) để minh hoạ
   sự đánh đổi (trade-off).

Tất cả con số đều có thể chỉnh trên giao diện (tab Lộ trình) qua ``params``.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Optional

import pandas as pd

from . import config, pathway, score_estimate
from .score_estimate import estimate_difficulty, predict_new_activity


# =============================================================================
# ĐỊNH NGHĨA BÀI TOÁN (formal problem statement)
# =============================================================================
PROBLEM_DEFINITION = {
    "name_vi": config.PROBLEM_NAME_VI,
    "name_en": config.PROBLEM_NAME_EN,
    "class": config.PROBLEM_CLASS,
    "algorithm": config.ALGORITHM_NAME,
    # Biến quyết định
    "decision_variables": [
        "x_i ∈ {0,1} : hoạt động i có được chọn vào lịch cá nhân hay không",
        "y_ij ∈ {0,1} : hoạt động j có ngay sau i trong lộ trình (cạnh di chuyển)",
    ],
    # Tham số đầu vào (số hóa)
    "parameters": [
        "s_i : điểm ĐRL kỳ vọng (trung vị khoảng ước lượng) của hoạt động i",
        "t_i : chi phí thời gian (phút) = thời lượng + đệm + di chuyển từ cơ sở nhà",
        "τ_h→c: thời gian di chuyển từ cơ sở nhà đến cơ sở c của hoạt động",
        "d_i : độ khó (thang 1–5) suy từ loại hình hoạt động",
        "cap_c: trần điểm còn lại của tiêu chí c (= max_c − điểm hiện có)",
        "B_T : ngân sách thời gian/kỳ (phút) — ràng buộc mềm",
        "C : ngân sách công sức (= Σ d_i) — ràng buộc mềm",
        "λ_T, λ_D, λ_τ : trọng số đánh đổi thời gian / độ khó / khoảng cách",
    ],
    # Hàm mục tiêu
    "objective": (
        "Max Z = Σ_i s_i·x_i "
        "− λ_T·Σ_i t_i·x_i "
        "− λ_D·Σ_i d_i·x_i "
        "− λ_τ·Σ_i τ_h→c(i)·x_i"
    ),
    "objective_vi": (
        "Cực đại tổng điểm kỳ vọng, trừ đi chi phí đánh đổi: "
        "thời gian tham gia, độ khó và khoảng cách di chuyển."
    ),
    # Ràng buộc
    "constraints": [
        "Tính khả thi thời gian (DAG): nếu chọn y_ij thì "
        "kết_thúc_i + τ_ij + đệm ≤ bắt_đầu_j (cạnh chỉ nối hoạt động kịp di chuyển).",
        "Trần điểm tiêu chí: Σ_{i∈c} s_i·x_i ≤ cap_c với mọi tiêu chí c.",
        "Không trùng giờ học chính khóa CTĐB (loại trước khi dựng đồ thị).",
        "Ngân sách mềm: Σ_i t_i·x_i ≤ B_T ; Σ_i d_i·x_i ≤ C.",
        "Mỗi hoạt động chỉ tham gia một lần: x_i ∈ {0,1}.",
    ],
    "why": (
        "Việc chọn hoạt động điền vào lịch cá nhân là hợp lý vì ta cực đại hoá "
        "tổng điểm rèn luyện kỳ vọng (mục tiêu ĐRL) ĐỒNG THỜI lượng hóa và gánh "
        "các chi phí đánh đổi (thời gian, khoảng cách giữa cơ sở, độ khó) vào cùng "
        "một hàm mục tiêu có trọng số — thay vì chỉ đếm điểm. Điểm kỳ vọng s_i lấy "
        "từ khoảng ước lượng (3–5đ) hoặc từ mô hình dự đoán với hoạt động mới."
    ),
}


# =============================================================================
# TÍNH CHI PHÍ TỪNG HOẠT ĐỘNG
# =============================================================================
def enrich_cost(activity: dict, params: dict) -> dict:
    """Gắn các trường chi phí & giá trị ròng cho một ứng viên đã chuẩn bị.

    Trả về dict mới (không sửa activity gốc) với các trường:
    ``duration_minutes, travel_from_home, time_cost, difficulty, gross_score,
    distance_points, time_points, difficulty_points, cost_points, net_value``.
    """
    p = {**config.COST_PARAMS_DEFAULT, **(params or {})}
    lam_t = float(p["lambda_time"])
    lam_d = float(p["lambda_distance"])
    lam_k = float(p["lambda_difficulty"])
    buffer = float(p["buffer_minutes"])
    home = p.get("home_campus", "NVC")

    start = activity.get("_start")
    end = activity.get("_end")
    if start and end:
        duration = (end - start).total_seconds() / 60.0
    else:
        duration = float(activity.get("duration_minutes") or 0.0)
    # lấy campus đã chuẩn hóa từ pathway
    campus = activity.get("_campus") or activity.get("campus") or "NVC"
    travel = float(pathway.travel_minutes(home, campus))

    difficulty = int(activity.get("_difficulty")
                     or estimate_difficulty(activity))
    score = float(activity.get("_score")
                  if activity.get("_score") is not None else activity.get("expected_score") or 0.0)

    time_cost = duration + buffer + travel
    distance_points = lam_d * travel
    time_points = lam_t * time_cost
    difficulty_points = lam_k * difficulty
    cost_points = distance_points + time_points + difficulty_points
    net_value = score - cost_points

    return {
        **activity,
        "duration_minutes": round(duration, 1),
        "campus_used": campus,
        "home_campus": home,
        "travel_from_home": round(travel, 1),
        "time_cost": round(time_cost, 1),
        "difficulty": difficulty,
        "gross_score": round(score, 2),
        "distance_points": round(distance_points, 3),
        "time_points": round(time_points, 3),
        "difficulty_points": round(difficulty_points, 3),
        "cost_points": round(cost_points, 3),
        "net_value": round(net_value, 3),
    }


def _overlaps(a: dict, b: dict) -> bool:
    sa, ea = a.get("_start"), a.get("_end")
    sb, eb = b.get("_start"), b.get("_end")
    if not (sa and ea and sb and eb):
        return False
    return sa < eb and sb < ea


# =============================================================================
# GIẢI THUẬT CHI PHÍ (net) — tham lam giá trị ròng, cắt tỉa theo ngân sách/trần
# =============================================================================
def net_greedy_selection(candidates: list[dict], caps: dict[str, float],
                         params: dict) -> dict:
    """Chọn tập hoạt động tối ưu chi phí (net-value greedy).

    Sắp xếp theo giá trị ròng giảm dần, lần lượt chọn nếu còn ngân sách thời
    gian, ngân sách công sức, còn dư địa tiêu chí và KHÔNG trùng giờ với hoạt
    động đã chọn. Đây là heuristic (tham lam) minh bạch, dễ giải thích — dùng để
    so sánh với lộ trình cực đại điểm (gross) nhằm minh hoạ trade-off.
    """
    p = {**config.COST_PARAMS_DEFAULT, **(params or {})}
    time_budget = float(p["time_budget_minutes"])
    effort_budget = float(p["effort_budget"])
    caps = dict(caps or {})

    items = sorted(candidates, key=lambda c: c.get("net_value", 0.0), reverse=True)

    picked: list[dict] = []
    used_time = used_effort = 0.0
    used_cap: dict[str, float] = {}
    rejected_cost: list[dict] = []

    for c in items:
        code = c.get("criterion_code") or "__NONE__"
        s = c.get("gross_score", 0.0)
        t = c.get("time_cost", 0.0)
        d = c.get("difficulty", 0)
        cap_left = caps.get(code, float("inf"))
        used = used_cap.get(code, 0.0)

        reasons = []
        if s > cap_left - used:
            reasons.append(f"vượt trần tiêu chí {code}")
        if used_time + t > time_budget:
            reasons.append("vượt ngân sách thời gian")
        if used_effort + d > effort_budget:
            reasons.append("vượt ngân sách công sức")
        if any(_overlaps(c, picked_c) for picked_c in picked):
            reasons.append("trùng giờ với hoạt động đã chọn")
        if c.get("net_value", 0.0) <= 0:
            reasons.append("giá trị ròng ≤ 0 (chi phí đánh đổi lớn hơn điểm)")

        if reasons:
            rejected_cost.append({"id": c.get("id"), "title": c.get("title"),
                                 "net_value": c.get("net_value"), "reasons": reasons})
            continue
        picked.append(c)
        used_time += t
        used_effort += d
        used_cap[code] = used + s

    gross = round(sum(c.get("gross_score", 0.0) for c in picked), 2)
    net = round(sum(c.get("net_value", 0.0) for c in picked), 2)
    cost = round(sum(c.get("cost_points", 0.0) for c in picked), 3)
    return {
        "activities": picked,
        "n": len(picked),
        "total_gross_score": gross,
        "total_net_value": net,
        "total_cost_points": cost,
        "total_time_cost": round(used_time, 1),
        "total_effort": round(used_effort, 1),
        "rejected_due_to_cost": rejected_cost,
    }


# =============================================================================
# HÀM CHÍNH — giải bài toán & trả về kết quả đầy đủ cho UI
# =============================================================================
def solve_optimization(db_path=None, student_id: Optional[str] = None,
                       semester: Optional[str] = None,
                       params: Optional[dict] = None,
                       include_past: bool = False) -> dict:
    """Giải bài toán LL-ĐRL, trả về dict tích hợp chi phí & dự đoán.

    Kế thừa pipeline ``pathway.compute_optimal_pathway`` (candidate prep, DAG,
    xung đột), rồi bổ sung lớp lượng hóa chi phí và so sánh gross/net.
    """
    p = {**config.COST_PARAMS_DEFAULT, **(params or {})}
    base = pathway.compute_optimal_pathway(
        db_path=db_path, student_id=student_id, semester=semester,
        buffer_minutes=int(p["buffer_minutes"]), include_past=include_past)
    if "error"in base:
        return base

    candidates = base.get("candidates", [])
    for c in candidates:
        c["_difficulty"] = estimate_difficulty(c)
    enriched = [enrich_cost(c, p) for c in candidates]

    caps = base["route"].get("criterion_missing", {})
    net = net_greedy_selection(enriched, caps, p)

    # Gắn chi phí cho từng bước lộ trình (gross) để UI hiển thị
    route = base["route"]
    by_id = {e["id"]: e for e in enriched}
    route_activities = []
    for a in route.get("activities", []):
        e = by_id.get(a["id"])
        if e:
            a = {**a,
                 "duration_minutes": e["duration_minutes"],
                 "travel_from_home": e["travel_from_home"],
                 "time_cost": e["time_cost"],
                 "difficulty": e["difficulty"],
                 "cost_points": e["cost_points"],
                 "net_value": e["net_value"]}
        route_activities.append(a)

    gross_net = round(sum(a.get("net_value", 0.0) for a in route_activities), 3)
    gross_cost = round(sum(a.get("cost_points", 0.0) for a in route_activities), 3)
    gross_time = round(sum(a.get("time_cost", 0.0) for a in route_activities), 1)

    # Tổng hợp chi phí lộ trình gross
    cost_summary = {
        "gross_total_score": route.get("total_expected_score", 0.0),
        "gross_total_score_min": route.get("total_expected_score_min", 0.0),
        "gross_total_score_max": route.get("total_expected_score_max", 0.0),
        "gross_net_value": gross_net,
        "gross_cost_points": gross_cost,
        "gross_time_cost": gross_time,
        "net_total_score": net["total_gross_score"],
        "net_net_value": net["total_net_value"],
        "net_cost_points": net["total_cost_points"],
        "net_time_cost": net["total_time_cost"],
        "projected_total": route.get("projected_total", 0.0),
        "target": route.get("target", 0.0),
        "current": route.get("current", 0.0),
    }

    comparison = {
        "gross": {
            "label": "Lộ trình cực đại điểm (ưu tiên điểm)",
            "score": cost_summary["gross_total_score"],
            "net_value": gross_net,
            "cost_points": gross_cost,
            "n_activities": len(route_activities),
        },
        "net": {
            "label": "Lựa chọn tối ưu chi phí (tham lam giá trị ròng)",
            "score": net["total_gross_score"],
            "net_value": net["total_net_value"],
            "cost_points": net["total_cost_points"],
            "n_activities": net["n"],
        },
    }

    return {
        "problem": PROBLEM_DEFINITION,
        "params": p,
        "student": base.get("student"),
        "semester": base.get("semester"),
        "graph": base.get("graph"),
        "route_activities": route_activities,
        "route_full": base.get("route"),
        "plain_longest_path": base.get("plain_longest_path", {}),
        "dp": base.get("dp", {}),
        "net_selection": net,
        "excluded_conflicts": route.get("excluded_conflicts", []),
        "excluded_missing": route.get("excluded_missing", []),
        "discover_activities": base.get("discover_activities", []),
        "cost_summary": cost_summary,
        "comparison": comparison,
        "candidates_enriched": enriched,
        "prediction_model": {
            "description": (
                "Hoạt động MỚI / chưa công bố điểm được dự đoán bằng mô hình tuyến "
                "tính theo đặc trưng (loại hình, đơn vị tổ chức, thời lượng, có đăng "
                "ký). Hệ số trong score_estimate.PREDICT_COEF."),
            "coefficients": score_estimate.PREDICT_COEF,
            "example": predict_new_activity({"title": "Hội thi Olympic Tin học",
                                             "organizer": "Đoàn trường HCMUS",
                                             "duration_minutes": 240,
                                             "registration_deadline": "2026-12-01"}),
        },
    }


# =============================================================================
# BÀI DIỄN GIẢI (markdown) cho UI / báo cáo
# =============================================================================
def format_problem_statement_markdown(params: Optional[dict] = None) -> str:
    """Trả về đoạn markdown mô tả bài toán (dùng hiển thị trên UI)."""
    p = {**config.COST_PARAMS_DEFAULT, **(params or {})}
    d = PROBLEM_DEFINITION
    lines = []
    lines.append(f"### {d['name_vi']}")
    lines.append(f"*{d['name_en']}*")
    lines.append("")
    lines.append(f"**Phân lớp:** {d['class']}")
    lines.append("")
    lines.append("**Biến quyết định**")
    for v in d["decision_variables"]:
        lines.append(f"- `{v}`")
    lines.append("")
    lines.append("**Thông số đầu vào (đã số hóa)**")
    for v in d["parameters"]:
        lines.append(f"- `{v}`")
    lines.append("")
    lines.append("**Hàm mục tiêu**")
    lines.append(f"```\n{d['objective']}\n```")
    lines.append("")
    lines.append(f"Ý nghĩa: {d['objective_vi']}")
    lines.append("")
    lines.append("**Ràng buộc**")
    for c in d["constraints"]:
        lines.append(f"- {c}")
    lines.append("")
    lines.append("**Giải thuật:** "+ d["algorithm"])
    lines.append("")
    lines.append("**Trọng số chi phí đang dùng**")
    for k in ("lambda_time", "lambda_distance", "lambda_difficulty",
              "buffer_minutes", "time_budget_minutes", "effort_budget"):
        label = config.COST_PARAM_LABELS.get(k, k)
        lines.append(f"- {label} = `{p[k]}`")
    return "\n".join(lines)


def format_range(lo, hi, suffix: str = "đ") -> str:
    return score_estimate.format_range(lo, hi, suffix)
