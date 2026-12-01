"""Thành phần giao diện dùng chung cho 6 tab Streamlit."""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional

import pandas as pd

try:  # bản web FastAPI không cần Streamlit — chỉ các hàm hiển thị mới dùng tới
    import streamlit as st
except ImportError:  # pragma: no cover
    st = None

from . import config, database, nlp_engine

# ---------------------------------------------------------------------------
# CSS & thương hiệu
# ---------------------------------------------------------------------------
APPLE_CSS = """
<style>
/* =====================================================================
   APPLE MINIMALISM — MỘT stylesheet duy nhất
   (thay cho4 lớp BRAND/GLASS/LIGHT/MINIMAL trước đây còn đánh nhau)
   ===================================================================== */
html, body, .stApp {background: #fbfbfd !important;}
.stApp {background: #fbfbfd !important; background-attachment: fixed;}
.stApp > header {background: transparent !important;}
body, .stApp, .main {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text",
    "Inter", "Segoe UI", Roboto, system-ui, sans-serif !important;}
.main {font-size: 15px; line-height: 1.6; color: #1d1d1f; letter-spacing: -0.01em;}
.main .block-container {padding-top: 2rem; max-width: 1080px;}
.main .stMarkdown p, .main .stText {font-size: 15px; line-height: 1.6;}

/* ---- Hero: tiêu đề trang Apple ---- */
.sdrs-hero {
  background: transparent !important; border: none !important; box-shadow: none !important;
  padding: 0 0 1.1rem 0 !important; border-bottom: 1px solid #e6e6eb !important;
  border-radius: 0 !important; margin-bottom: 1.4rem;}
.sdrs-hero h1 {color: #1d1d1f !important; font-size: 2.1rem !important;
  font-weight: 700 !important; letter-spacing: -0.02em; margin: 0 0 .45rem 0 !important;}
.sdrs-hero p {color: #6e6e73 !important; font-size: 1.05rem !important;
  font-weight: 400 !important; letter-spacing: -0.01em !important; margin: 0 !important;}

/* ---- Card trắng ---- */
.sdrs-card, .sdrs-glass {
  background: #ffffff !important; border: 1px solid #e6e6eb !important;
  border-radius: 16px !important; box-shadow: none !important; color: #1d1d1f !important;
  padding: 1rem 1.2rem; margin-bottom: .8rem;}
.sdrs-card *, .sdrs-glass * {color: #1d1d1f !important;}
.sdrs-card h4 {margin: 0 0 .35rem 0; font-size: 1rem; color: #1d1d1f !important;}

/* ---- Badge trạng thái (icon SVG từ config.LABEL_ICONS) ---- */
.sdrs-badge {display: inline-block; padding: .12rem .55rem; border-radius: 999px;
  font-size: .74rem; font-weight: 600; white-space: nowrap;
  border: 1px solid rgba(15,23,42,.08); vertical-align: middle;}
.sdrs-badge svg {margin-right: 3px; vertical-align: -1px;}
.bd-verified {background:#dcfce7; color:#166534 !important;}
.bd-potential {background:#fef3c7; color:#92400e !important;}
.bd-candidate {background:#dbeafe; color:#1e40af !important;}
.bd-insufficient {background:#fee2e2; color:#991b1b !important;}
.bd-notrel {background:#e5e7eb; color:#374151 !important;}
.sdrs-demo-tag {background:#111827; color:#fde68a !important; font-size:.68rem;
  padding:.08rem .45rem; border-radius:6px; font-weight:700; letter-spacing:.02em;}

/* ---- Note / Warn / Ok (icon SVG trong helper) ---- */
.sdrs-note, .sdrs-warn, .sdrs-ok {
  padding:.75rem 1rem; border-radius: 0 12px 12px 0 !important;
  font-size:.9rem; margin:.4rem 0 .8rem; line-height:1.55;}
.sdrs-note {background:#f2f6ff !important; border-left:3px solid #1d4ed8 !important;}
.sdrs-warn {background:#fff5f5 !important; border-left:3px solid #d9534f !important;}
.sdrs-ok {background:#f1fbf4 !important; border-left:3px solid #2e9e54 !important;}
.sdrs-note, .sdrs-note * {color:#1d3a8a !important;}
.sdrs-warn, .sdrs-warn * {color:#7a1f1f !important;}
.sdrs-ok, .sdrs-ok * {color:#144e2a !important;}

/* ---- Bước lộ trình ---- */
.sdrs-route-step {background:#ffffff !important; border-left:3px solid #2e9e54 !important;
  border-radius:0 12px 12px 0 !important; box-shadow:none !important; color:#1d1d1f !important;
  border-top:1px solid #eef0f3; border-right:1px solid #eef0f3; border-bottom:1px solid #eef0f3;
  padding:.65rem .95rem; margin-bottom:.55rem;}
.sdrs-route-step.potential {border-left-color:#e0a32e !important; background:#fffdf7 !important;}
.sdrs-route-step, .sdrs-route-step * {color:#1d1d1f !important;}
.sdrs-route-step .ttl {font-weight:650; font-size:1.02rem;}
.sdrs-route-step .meta, .sdrs-route-step .meta * {color:#6e6e73 !important; font-size:.9rem;}

/* ---- Footer ---- */
.sdrs-footer {color:#6e6e73; font-size:.78rem; margin-top:1.6rem;
  border-top:1px solid #e6e6eb; padding-top:.7rem;}

/* ---- Cost / Param / Số lớn ---- */
.sdrs-cost, .sdrs-param {background:#ffffff !important; border:1px solid #e6e6eb !important;
  border-radius:14px !important; box-shadow:none !important; color:#1d1d1f !important;}
.sdrs-cost {padding:.75rem .95rem; margin-bottom:.6rem;}
.sdrs-cost *, .sdrs-param * {color:#1d1d1f !important;}
.sdrs-cost .ct-label {font-size:.85rem; color:#6e6e73 !important; font-weight:600;}
.sdrs-cost .ct-value {font-size:1.5rem; font-weight:700; color:#E07B2D !important;
  letter-spacing:-0.02em;}
.sdrs-cost .ct-unit {font-size:.85rem; color:#6e6e73 !important; font-weight:600;}
.sdrs-cost .ct-sub {font-size:.8rem; color:#6e6e73 !important;}
.sdrs-param {padding:.55rem .75rem; margin-bottom:.5rem;}
.sdrs-param .pp-name {font-weight:600; font-size:.92rem; color:#1d1d1f !important;}
.sdrs-param .pp-val {float:right; font-weight:700; font-size:1rem; color:#E07B2D !important;}
.sdrs-big {font-size:2rem; font-weight:700; color:#1d1d1f !important;
  line-height:1.1; letter-spacing:-0.02em;}
.sdrs-pos {color:#15803d !important;}
.sdrs-neg {color:#b91c1c !important;}

/* ---- Formula / Problem ---- */
.sdrs-formula {background:#1d1d1f !important; color:#f5f5f7 !important; border-radius:14px;
  padding:.85rem 1.1rem; font-family:'SFMono-Regular',Consolas,'Liberation Mono',monospace;
  font-size:.92rem; overflow-x:auto; margin:.4rem 0; line-height:1.6;}
.sdrs-formula * {color:#f5f5f7 !important;}
.sdrs-problem {background:#fbf7fa !important; border:1px solid #f0d4e4 !important;
  border-left:4px solid #8E2D6B !important; border-radius:14px !important;
  padding:.95rem 1.15rem; margin:.5rem 0; color:#1d1d1f !important;}
.sdrs-problem * {color:#1d1d1f !important;}
.sdrs-problem h3 {color:#8E2D6B !important; font-size:1.1rem; margin-top:0;}

/* ---- Sidebar ---- */
section[data-testid="stSidebar"] {background:#fbfbfd !important;
  border-right:1px solid #e6e6eb !important;}
section[data-testid="stSidebar"] > div {background:transparent !important;}
section[data-testid="stSidebar"] * {color:#1d1d1f !important;}
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] .stMarkdown h2, section[data-testid="stSidebar"] .stMarkdown h3
  {color:#1d1d1f !important; font-weight:700; letter-spacing:-0.01em;}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
section[data-testid="stSidebar"] .stCaption, section[data-testid="stSidebar"] .stCaption *
  {color:#6e6e73 !important; font-size:.8rem !important;}
section[data-testid="stSidebar"] hr {border-color:#e6e6eb !important;}

/* ---- NAV: pill cam + icon SVG (mask), không emoji ---- */
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] {
  gap:2px; display:flex; flex-direction:column;}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] label {
  display:flex !important; align-items:center; gap:10px;
  background:transparent !important; border:none !important; border-radius:10px !important;
  padding:.55rem .7rem !important; color:#1d1d1f !important; font-size:.95rem !important;
  cursor:pointer; transition:background .12s ease;}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] label:hover {background:#f0f0f3 !important;}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] label:has(input:checked) {background:#E07B2D !important; color:#fff !important;
  font-weight:600;}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] label:has(input:checked) * {color:#fff !important;}
/* ẩn vòng tròn radio gốc của Streamlit */
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] label > div > div:first-child {display:none !important;}
/* icon SVG thay emoji */
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] label::before {
  content:""; width:18px; height:18px; flex:0 0 18px; background-color:currentColor;
  -webkit-mask-repeat:no-repeat; mask-repeat:no-repeat;
  -webkit-mask-size:contain; mask-size:contain;
  -webkit-mask-position:center; mask-position:center;}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(1) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='3' width='7' height='7' rx='1.5'/><rect x='14' y='3' width='7' height='7' rx='1.5'/><rect x='3' y='14' width='7' height='7' rx='1.5'/><rect x='14' y='14' width='7' height='7' rx='1.5'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='3' width='7' height='7' rx='1.5'/><rect x='14' y='3' width='7' height='7' rx='1.5'/><rect x='3' y='14' width='7' height='7' rx='1.5'/><rect x='14' y='14' width='7' height='7' rx='1.5'/></svg>");}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(2) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M12 4v10'/><path d='M7.5 10.5L12 15l4.5-4.5'/><path d='M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M12 4v10'/><path d='M7.5 10.5L12 15l4.5-4.5'/><path d='M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3'/></svg>");}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(3) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M3 13h6l1.5 2.5h3L15 13h6'/><path d='M5.5 4.5h13L21 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-6z'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M3 13h6l1.5 2.5h3L15 13h6'/><path d='M5.5 4.5h13L21 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-6z'/></svg>");}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(4) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='4' width='18' height='5' rx='1'/><path d='M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9'/><path d='M10 13h4'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='4' width='18' height='5' rx='1'/><path d='M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9'/><path d='M10 13h4'/></svg>");}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(5) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='5' width='18' height='16' rx='2'/><path d='M3 10h18'/><path d='M8 3v4'/><path d='M16 3v4'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><rect x='3' y='5' width='18' height='16' rx='2'/><path d='M3 10h18'/><path d='M8 3v4'/><path d='M16 3v4'/></svg>");}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(6) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M4 18l5-7 4 4 7-9'/><circle cx='4' cy='18' r='1.6' fill='black' stroke='none'/><circle cx='20' cy='6' r='1.6' fill='black' stroke='none'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M4 18l5-7 4 4 7-9'/><circle cx='4' cy='18' r='1.6' fill='black' stroke='none'/><circle cx='20' cy='6' r='1.6' fill='black' stroke='none'/></svg>");}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(7) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M6 3h8l4 4v14H6z'/><path d='M14 3v4h4'/><path d='M9 12h6'/><path d='M9 16h6'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M6 3h8l4 4v14H6z'/><path d='M14 3v4h4'/><path d='M9 12h6'/><path d='M9 16h6'/></svg>");}
section[data-testid="stSidebar"] [role="radiogroup"][aria-label="MENU"] > div:nth-child(8) label::before {
  -webkit-mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M3 20h18'/><path d='M6 17v-4'/><path d='M12 17V8'/><path d='M18 17v-7'/></svg>"); mask-image: url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='M3 20h18'/><path d='M6 17v-4'/><path d='M12 17V8'/><path d='M18 17v-7'/></svg>");}

/* ---- Tiêu đề / caption ---- */
.stSubheader, [data-testid="stSubheader"], h2, h3 {color:#1d1d1f !important;
  font-weight:600 !important; letter-spacing:-0.01em; font-size:1.3rem !important;}
h4 {font-size:1.02rem !important; font-weight:600 !important; color:#1d1d1f !important;}
[data-testid="stCaptionContainer"], .stCaption {color:#6e6e73 !important;
  font-size:.82rem !important; line-height:1.5;}

/* ---- Metric ---- */
div[data-testid="stMetric"] {background:transparent !important; border:none !important;
  box-shadow:none !important; padding:.3rem 0 !important;}
div[data-testid="stMetricLabel"] {color:#6e6e73 !important; font-size:.85rem !important;
  letter-spacing:-0.01em;}
div[data-testid="stMetricValue"] {color:#1d1d1f !important; font-size:2rem !important;
  font-weight:700; letter-spacing:-0.02em;}

/* ---- Bảng ---- */
div[data-testid="stDataFrame"] {background:#ffffff !important;
  border:1px solid #e6e6eb !important; border-radius:14px !important; overflow:hidden;}
div[data-testid="stDataFrame"] table {font-size:14.5px !important;}
div[data-testid="stDataFrame"] th {font-size:13.5px !important; font-weight:600 !important;}

/* ---- Nút pill ---- */
.stButton button {border-radius:980px !important; font-weight:500 !important;
  padding:.5rem 1.1rem !important; letter-spacing:-0.01em;
  background:#ffffff !important; border:1px solid #d2d2d7 !important; color:#1d1d1f !important;}
.stButton button:hover {background:#f5f5f7 !important;}
.stButton button[kind="primary"], .stButton button[data-testid="stBaseButton-primary"] {
  background:#E07B2D !important; border-color:#E07B2D !important; color:#fff !important;}
.stButton button[kind="primary"]:hover,
.stButton button[data-testid="stBaseButton-primary"]:hover {
  background:#c96a22 !important; border-color:#c96a22 !important; color:#fff !important;}

/* ---- Input / slider ---- */
input, textarea {color:#1d1d1f !important;}
div[data-testid="stSlider"] {color:#1d1d1f !important;}
</style>
"""


def inject_css() -> None:
    st.markdown(APPLE_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="sdrs-hero"><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def label_badge(label: str) -> str:
    cls = {
        config.LABEL_VERIFIED: "bd-verified",
        config.LABEL_POTENTIAL: "bd-potential",
        config.LABEL_EVENT_CANDIDATE: "bd-candidate",
        config.LABEL_INSUFFICIENT: "bd-insufficient",
        config.LABEL_NOT_RELEVANT: "bd-notrel",
    }.get(label, "bd-notrel")
    icon = config.LABEL_ICONS.get(label, "")
    return f'<span class="sdrs-badge {cls}">{icon}{label}</span>'


def demo_tag() -> str:
    return '<span class="sdrs-demo-tag">[DEMO]</span>'


def md_in_html(text: str) -> str:
    """Chuyển markdown nội tuyến sang HTML để hiển thị BÊN TRONG khối styled.

    Vì sao cần: khi dùng ``unsafe_allow_html=True``, Streamlit KHÔNG parse markdown
    bên trong thẻ HTML. Kết quả là người dùng thấy dấu sao thô ``**[DEMO]**`` thay
    vì chữ đậm — đây là lỗi thật đã gặp trên ảnh chụp giao diện.
    """
    import html as _html
    import re as _re

    escaped = _html.escape(str(text or ""), quote=False)
    escaped = _re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = _re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = _re.sub(r"`([^`]+?)`", r"<code>\1</code>", escaped)
    return escaped.replace("\n", "<br>")


# Icon SVG kiểu Apple (dùng chung cho các hộp thông báo — thay emoji)
_SVG_INFO = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#1d4ed8" '
             'stroke-width="2" stroke-linecap="round" style="vertical-align:-2px;'
             'margin-right:7px"><circle cx="12" cy="12" r="9"/><path d="M12 8h.01"/>'
             '<path d="M12 11.5V16"/></svg>')
_SVG_WARN = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#d9534f" '
             'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
             'style="vertical-align:-2px;margin-right:7px"><path d="M12 3L2.5 20h19z"/>'
             '<path d="M12 9.5v4.5"/><path d="M12 17h.01"/></svg>')
_SVG_OK = ('<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#2e9e54" '
           'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
           'style="vertical-align:-2px;margin-right:7px"><circle cx="12" cy="12" r="9"/>'
           '<path d="M8 12.5l2.7 2.7L16.5 9.5"/></svg>')


def note_box(text: str) -> None:
    st.markdown(f'<div class="sdrs-note">{_SVG_INFO}{md_in_html(text)}</div>',
                unsafe_allow_html=True)


def warn_box(text: str) -> None:
    st.markdown(f'<div class="sdrs-warn">{_SVG_WARN}{md_in_html(text)}</div>',
                unsafe_allow_html=True)


def ok_box(text: str) -> None:
    st.markdown(f'<div class="sdrs-ok">{_SVG_OK}{md_in_html(text)}</div>',
                unsafe_allow_html=True)


def footer() -> None:
    st.markdown(
        f'<div class="sdrs-footer">Smart DRL Assistant HCMUS · '
        f'Điểm ĐRL là ước lượng hỗ trợ lập kế hoạch, '
        f'điểm chính thức do Phòng CTSV quyết định.</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Thẻ hiển thị chi phí / thông số tối ưu (UI nâng cấp theo góp ý giảng viên)
# ---------------------------------------------------------------------------
def cost_card(label: str, value, unit: str = "", sub: str = "") -> None:
    """Thẻ nhỏ hiển thị một con số chi phí/thông số với cỡ chữ lớn, dễ đọc."""
    val = f"{value:g}"if isinstance(value, (int, float)) else str(value)
    st.markdown(
        f'<div class="sdrs-cost">'
        f'<div class="ct-label">{label}</div>'
        f'<span class="ct-value">{val}</span>'
        f'<span class="ct-unit"> {unit}</span>'
        + (f'<div class="ct-sub">{sub}</div>'if sub else '')
        + '</div>',
        unsafe_allow_html=True,
    )


def param_card(name: str, value, unit: str = "") -> None:
    """Dòng hiển thị một thông số tối ưu đang áp dụng."""
    val = f"{value:g}"if isinstance(value, (int, float)) else str(value)
    st.markdown(
        f'<div class="sdrs-param"><span class="pp-name">{name}</span>'
        f'<span class="pp-val">{val}{(""+ unit) if unit else ""}</span></div>',
        unsafe_allow_html=True,
    )


def formula_box(text: str) -> None:
    st.markdown(f'<div class="sdrs-formula">{md_in_html(text)}</div>',
                unsafe_allow_html=True)


def problem_box(title: str, body_html: str) -> None:
    st.markdown(f'<div class="sdrs-problem"><h3>{title}</h3>{body_html}</div>',
                unsafe_allow_html=True)


def big_number(value, unit: str = "", positive: bool = True) -> str:
    cls = "sdrs-pos"if positive else "sdrs-neg"
    return f'<span class="{cls} sdrs-big">{value}{(""+ unit) if unit else ""}</span>'


def glass_card(title_html: str = "", body_html: str = "") -> None:
    """Thẻ kính mờ (glassmorphism) dùng cho các khối nội dung lớn."""
    inner = ""
    if title_html:
        inner += f'<div style="font-weight:800;font-size:1.05rem;color:#0b2a5b;margin-bottom:.4rem;">{title_html}</div>'
    inner += f'<div style="color:#0f172a;">{body_html}</div>'
    st.markdown(f'<div class="sdrs-glass">{inner}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Định dạng bảng hiển thị
# ---------------------------------------------------------------------------
def to_int(value, default: int = 0) -> int:
    """Ép int an toàn: None / NaN / '' / chuỗi lạ → default (Pandas trả NaN cho cột rỗng)."""
    try:
        if value is None:
            return default
        if isinstance(value, float) and value != value: # NaN
            return default
        return int(float(value))
    except (TypeError, ValueError):
        return default


def to_float(value, default: float = 0.0) -> float:
    """Ép float an toàn tương tự ``to_int``."""
    try:
        if value is None:
            return default
        result = float(value)
        return default if result != result else result
    except (TypeError, ValueError):
        return default


ACTIVITY_DISPLAY_COLUMNS = {
    "id": "ID",
    "title": "Hoạt động",
    "organizer": "Đơn vị tổ chức",
    "location": "Địa điểm",
    "campus": "Cơ sở",
    "start_time": "Bắt đầu",
    "end_time": "Kết thúc",
    "registration_deadline": "Hạn đăng ký",
    "expected_score": "Điểm (ước lượng)",
    "criterion_code": "Tiêu chí",
    "relevance_label": "Nhãn",
    "verification_status": "Xác minh",
    "is_missing_time": "Thiếu TG",
    "is_missing_location": "Thiếu ĐĐ",
    "is_missing_content": "Thiếu ND",
    "_done": "Đã tham gia",
}

def activities_to_display_df(df: pd.DataFrame) -> pd.DataFrame:
    """Bảng hiển thị. Điểm của hoạt động LUÔN hiện dạng khoảng (vd "3–5đ").

    Bài đăng của trường không công bố điểm chính thức; app chỉ ước lượng theo
    thông lệ 3–5đ/hoạt động, nên không được hiện một con số như thể chắc chắn.
    """
    from . import score_estimate

    out_df = df.copy()
    if "expected_score"in out_df.columns:
        ranges = []
        for _, row in out_df.iterrows():
            est = score_estimate.estimate_for_activity(row.to_dict())
            ranges.append(score_estimate.format_range(est["min"], est["max"]))
        out_df["expected_score"] = ranges
    if "_done"in out_df.columns:
        out_df["_done"] = out_df["_done"].apply(lambda v: "✓"if to_int(v) else "")
    cols = [c for c in ACTIVITY_DISPLAY_COLUMNS if c in out_df.columns]
    out = out_df[cols].copy()
    out = out.rename(columns=ACTIVITY_DISPLAY_COLUMNS)
    for col in ("Thiếu TG", "Thiếu ĐĐ", "Thiếu ND"):
        if col in out.columns:
            out[col] = out[col].apply(lambda v: "Thiếu"if to_int(v) == 1 else "")
    return out

def _warning_text(record: dict) -> str:
    """Cột cảnh báo dạng CHỮ — thay cho việc tô nền màu.

    Tô màu bằng pandas Styler dễ sinh ô chữ trắng trên nền hồng khi người dùng
    bật dark mode → không đọc được. Dùng emoji + chữ thì theme nào cũng rõ.
    """
    missing = []
    if to_int(record.get("is_missing_time")) == 1:
        missing.append("thời gian")
    if to_int(record.get("is_missing_location")) == 1:
        missing.append("địa điểm")
    if to_int(record.get("is_missing_content")) == 1:
        missing.append("nội dung")
    if missing:
        return "Thiếu "+ ", ".join(missing)
    return "Đủ"


def style_activity_table(flag_df: pd.DataFrame, style_df: pd.DataFrame) -> pd.DataFrame:
    """Ghép dữ liệu hiển thị với cột cảnh báo dạng chữ (không dùng màu nền)."""
    out = style_df.copy()
    flags = []
    for idx in range(len(out)):
        record = flag_df.iloc[idx].to_dict() if idx < len(flag_df) else {}
        flags.append(_warning_text(record))
    out["Tình trạng"] = flags
    return out


def show_activities_table(df: pd.DataFrame, height: int = 430, key: str = "tbl") -> None:
    if df.empty:
        st.info("Không có dữ liệu phù hợp bộ lọc.")
        return
    display = activities_to_display_df(df)
    st.dataframe(
        style_activity_table(df.reset_index(drop=True), display),
        width="stretch", height=height, hide_index=True, key=key,
    )


# ---------------------------------------------------------------------------
# Đồng bộ gói JSON từ Chrome Extension
# ---------------------------------------------------------------------------
REQUIRED_SYNC_KEYS = ["sync_source", "student_profile", "drl_progress", "timetable"]


def _to_float_or_none(value):
    """Đổi sang float; None/chuỗi rỗng/không hợp lệ → None (KHÁC với 0)."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def validate_sync_payload(payload: dict) -> tuple[bool, list[str]]:
    """Kiểm tra cấu trúc gói JSON Schema 2 trước khi ghi vào DB."""
    errors: list[str] = []
    for key in REQUIRED_SYNC_KEYS:
        if key not in payload:
            errors.append(f"Thiếu khoá bắt buộc: '{key}'")
    profile = payload.get("student_profile") or {}
    if not str(profile.get("student_id") or "").strip():
        errors.append("student_profile.student_id không được rỗng")
    if not str(profile.get("semester") or "").strip():
        errors.append("student_profile.semester không được rỗng")
    try:
        float(profile.get("current_total_score") or 0)
    except (TypeError, ValueError):
        errors.append("student_profile.current_total_score phải là số")
    for idx, row in enumerate(payload.get("drl_progress") or []):
        if not row.get("criterion_code"):
            errors.append(f"drl_progress[{idx}] thiếu criterion_code")
    for idx, row in enumerate(payload.get("timetable") or []):
        for key in ("course_code", "day_of_week", "start_time", "end_time"):
            if not row.get(key):
                errors.append(f"timetable[{idx}] thiếu '{key}'")
    return (len(errors) == 0), errors


def apply_sync_payload(payload: dict, db_path=None) -> dict:
    """Ghi gói đồng bộ vào SQLite: tiêu chí → hồ sơ → tiến độ → thời khóa biểu."""
    profile_in = payload["student_profile"]
    student_id = str(profile_in["student_id"]).strip()
    semester = str(profile_in["semester"]).strip()
    is_demo = bool(payload.get("is_demo"))
    progress_rows = payload.get("drl_progress") or []

    # 1. Cập nhật danh mục tiêu chí (nếu gói mang theo tên/max_score)
    #
    # LỖI TỪNG GẶP: extension gửi max_score = null khi trang ĐRL không hiển thị
    # điểm tối đa (rất hay xảy ra). Code cũ lấy `or 0` → mọi max_score thành 0 →
    # biểu đồ tiến độ có "Còn thiếu = max − current" = 0 hết, cột nào cũng đầy
    # 100%, nhìn như thể sinh viên đã đạt điểm tối đa ở mọi tiêu chí.
    #
    # Cách xử lý đúng: ưu tiên max_score trong gói → nếu trống thì lấy từ KHUNG
    # QUY CHẾ đã có trong DB → nếu vẫn không có thì để None (không bịa ra 0).
    # Nếu gói không kèm điểm tối đa mà danh mục cũng trống → nạp khung quy chế,
    # để "còn thiếu bao nhiêu điểm"vẫn tính được thay vì hiện 0 khắp nơi.
    # Khung quy chế 5 nhóm là NGUỒN CHUẨN cho tên nhóm và điểm tối đa. Danh mục
    # phải tồn tại TRƯỚC khi ghi tiến độ, nếu không mỗi dòng quét về sẽ tự tạo
    # một tiêu chí rác với tên lấy từ bài quét (hoặc "x") và trần 0.
    database.ensure_rule_framework(db_path)

    missing_max: list[str] = []
    for row in progress_rows:
        code = row.get("criterion_code")
        if not code:
            continue
        catalog = database.get_criteria_dict(db_path)
        existing = catalog.get(code)
        incoming_max = _to_float_or_none(row.get("max_score"))
        existing_max = _to_float_or_none((existing or {}).get("max_score"))
        max_score = incoming_max if incoming_max is not None else existing_max
        # Tên: khung quy chế thắng vì đó là văn bản chính thức của trường. Chỉ
        # dùng tên trong gói khi tiêu chí này KHÔNG có trong khung.
        framework_name = str((existing or {}).get("name") or "").strip()
        packet_name = str(row.get("name") or "").strip()
        name = framework_name or packet_name or code
        if max_score is None:
            missing_max.append(code)
        database.upsert_criterion({
            "code": code,
            "name": name,
            "category": (existing or {}).get("category", ""),
            "max_score": max_score if max_score is not None else 0.0,
            "mandatory": bool(row.get("mandatory", (existing or {}).get("mandatory", 0))),
            "evidence_required": (existing or {}).get("evidence_required", ""),
            "rule_reference": (existing or {}).get("rule_reference", ""),
            "is_demo": (existing or {}).get("is_demo", int(is_demo)),
        }, db_path)

    # 2. Hồ sơ sinh viên (giữ nguyên target_score cũ nếu có)
    old_profile = database.get_profile(student_id, semester, db_path)
    target = float(old_profile.get("target_score") or 0) or 90.0

    # Phân biệt 2 trường hợp khác nhau (đây từng là lỗi):
    # (a) gói KHÔNG CÓ trường điểm → giữ điểm cũ (gói chỉ chứa TKB)
    # (b) gói CÓ trường điểm = 0 → ĐIỂM THẬT LÀ 0, phải ghi 0
    # Trước đây code lấy `bool(old_score)` nên trường hợp (b) vẫn giữ điểm cũ:
    # người dùng nhập JSON 0 điểm mà màn hình vẫn hiện 61 điểm của dữ liệu DEMO.
    raw_total = profile_in.get("current_total_score")
    has_score = raw_total is not None and str(raw_total).strip() != ""
    new_total = None
    if has_score:
        try:
            new_total = float(raw_total)
        except (TypeError, ValueError):
            new_total = None
    kept_old_score = False
    if new_total is None:
        # (a) không có trường điểm → giữ nguyên giá trị cũ, KHÔNG bịa ra 0.
        # None nghĩa là "chưa từng đồng bộ điểm" → giữ None, không phải 0.0
        # (0.0 sẽ hiện "Điểm hiện tại đã có: 0" — đúng lỗi người dùng báo).
        old_raw = old_profile.get("current_total_score")
        if old_raw is not None and str(old_raw).strip() != "":
            new_total = float(old_raw)
            kept_old_score = True
        else:
            new_total = None

    incoming_score_type = profile_in.get("score_type") or ""
    if new_total and not kept_old_score and incoming_score_type:
        score_type = incoming_score_type
    else:
        score_type = old_profile.get("score_type") or config.SCORE_TYPE_OFFICIAL

    database.upsert_profile({
        "student_id": student_id,
        "full_name": profile_in.get("full_name") or old_profile.get("full_name", ""),
        "faculty": profile_in.get("faculty") or old_profile.get("faculty", ""),
        "semester": semester,
        "current_total_score": new_total,
        "score_type": score_type,
        "target_score": target,
        # Phải là "có bảng tiêu chí thật sự hay không", KHÔNG phải "đã từng có".
        # Nếu để `or old_...` thì sau khi xoá bảng, cờ vẫn = 1 và giao diện
        # tưởng còn dữ liệu chi tiết.
        "has_detailed_criteria": bool(progress_rows),
    }, db_path)

    # 3. Tiến độ từng tiêu chí.
    # Ba trường hợp, phải xử lý KHÁC nhau:
    # • có bảng tiêu chí → thay toàn bộ
    # • không có + KHÔNG có điểm → giữ nguyên (gói chỉ chứa TKB)
    # • không có + CÓ điểm mới → XOÁ bảng cũ, vì bảng cũ mâu thuẫn với
    # tổng điểm mới (tổng 0 mà tiêu chí vẫn hiện 18, 10…)
    cleared_progress = False
    if progress_rows:
        # Chặn trạng thái TỰ MÂU THUẪN duy nhất: gói khai TỔNG = 0 mà bảng tiêu chí
        # lại có điểm. Khi đó bảng vô nghĩa (0 điểm thì mọi tiêu chí phải 0) → bỏ bảng.
        #
        # KHÔNG tính lại tổng điểm từ bảng: gói quét có thể chỉ liệt kê MỘT PHẦN
        # tiêu chí (tổng 61 mà bảng chỉ có dòng 18 điểm). Lấy bảng làm nguồn sẽ
        # làm điểm thật của sinh viên bị tụt — đó là lỗi, không phải cách sửa.
        # Lệch kiểu "thiếu dòng"chỉ cần hiển thị ghi chú ở dashboard.
        rows_sum = 0.0
        for row in progress_rows:
            try:
                rows_sum += float(row.get("current_score") or 0)
            except (TypeError, ValueError):
                pass
        if (has_score and not kept_old_score and new_total is not None
                and float(new_total) < 0.5 and rows_sum > 0.5):
            database.clear_criterion_progress(student_id, semester, db_path)
            n_progress = 0
            cleared_progress = True
        else:
            database.replace_criterion_progress(student_id, semester, progress_rows, db_path)
            n_progress = len(progress_rows)
    elif has_score and not kept_old_score:
        database.clear_criterion_progress(student_id, semester, db_path)
        n_progress = 0
        cleared_progress = True
    else:
        # Không có bảng tiêu chí mới → KHÔNG giữ bảng cũ nếu nó cộng lại khác
        # tổng điểm đang có (bảng cũ mâu thuẫn thì phải bỏ, không hiển thị sai).
        existing_rows = database.get_criterion_progress(student_id, semester, db_path)
        if existing_rows is not None and len(existing_rows):
            try:
                old_sum = float(pd.to_numeric(existing_rows["current_score"],
                                              errors="coerce").fillna(0).sum())
            except Exception: # noqa: BLE001
                old_sum = 0.0
            if (float(new_total or 0) > 0.5
                    and abs(old_sum - float(new_total or 0)) >= 0.5 and not kept_old_score):
                database.clear_criterion_progress(student_id, semester, db_path)
                cleared_progress = True
                existing_rows = existing_rows.iloc[0:0]
        n_progress = len(existing_rows) if existing_rows is not None else 0

    # 4. Thời khóa biểu
    timetable_rows = [dict(r) for r in (payload.get("timetable") or [])]
    if timetable_rows:
        database.replace_schedule(student_id, semester, timetable_rows,
                                  synced_from=payload.get("sync_source", config.SYNC_SOURCE_TAG),
                                  is_demo=is_demo, db_path=db_path)

    database.log_action("SYNC_FROM_EXTENSION", {
        "student_id": student_id,
        "semester": semester,
        "sync_source": payload.get("sync_source"),
        "synced_at": payload.get("synced_at"),
        "n_progress": len(progress_rows),
        "n_timetable": len(timetable_rows),
        "kept_previous_score": kept_old_score,
        "is_demo": is_demo,
    }, db_path)
    return {
        "student_id": student_id,
        "semester": semester,
        "n_progress": n_progress,
        "n_timetable": len(timetable_rows),
        "kept_previous_score": kept_old_score,
        "kept_previous_progress": (not bool(progress_rows)) and not cleared_progress,
        "cleared_previous_progress": cleared_progress,
    }


def parse_sync_json_text(text: str) -> tuple[Optional[dict], list[str]]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"JSON không hợp lệ: {exc}"]
    if not isinstance(payload, dict):
        return None, ["Nội dung JSON phải là một object {...}"]
    ok, errors = validate_sync_payload(payload)
    return (payload if ok else None), errors


# ---------------------------------------------------------------------------
# Hiển thị & tải file
# ---------------------------------------------------------------------------
def download_json_button(data: dict | list, filename: str, label: str, key: str) -> None:
    st.download_button(
        label,
        data=json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
        file_name=filename,
        mime="application/json",
        key=key,
    )


def download_csv_button(df: pd.DataFrame, filename: str, label: str, key: str) -> None:
    st.download_button(
        label,
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=filename,
        mime="text/csv",
        key=key,
    )


def parse_dt(value: Optional[str]):
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value)[:19], fmt)
        except ValueError:
            continue
    return None


def fmt_deadline_note(value: Optional[str]) -> str:
    dt = parse_dt(value)
    if not dt:
        return ""
    delta = (dt - datetime.now()).days
    if delta < 0:
        return "Hạn đã qua"
    if delta == 0:
        return "Hạn hôm nay"
    return f"Còn {delta} ngày"


def profile_summary_oneliner(profile: dict) -> str:
    if not profile:
        return "Chưa có hồ sơ sinh viên."
    raw_score = profile.get("current_total_score")
    if raw_score is None or str(raw_score).strip() == "":
        score_txt = "**chưa đồng bộ điểm**(gói JSON không kèm tổng điểm ĐRL)"
    else:
        score_txt = f"Điểm hiện tại **{float(raw_score):g}**"
    return (
        f"MSSV **{profile.get('student_id')}**· {profile.get('semester')} · "
        f"{score_txt}/mục tiêu **{float(profile.get('target_score') or 0):g}**· "
        f"Nguồn: {config.SCORE_TYPE_LABELS.get(profile.get('score_type'), profile.get('score_type'))}"
    )


def ensure_database_ready() -> None:
    """Gọi 1 lần khi khởi động: tạo schema + DỌN SẠCH dữ liệu mẫu còn sót.

    Không còn công tắc nào bật lại được: bản này không sinh hoạt động, hồ sơ hay
    thời khóa biểu mẫu trong bất kỳ trường hợp nào (kể cả khi DB trống).

    Đồng thời dọn dữ liệu mẫu của **bản cũ**— người dùng nâng cấp tại chỗ vẫn
    còn ``[DEMO] Nguyễn Văn A``, 11 hoạt động mẫu và bảng tiến độ 61 điểm trong
    DB. Không dọn thì màn hình vẫn trộn dữ liệu giả với dữ liệu thật.
    """
    database.init_db()
    try:
        removed = database.purge_all_demo_data()
    except Exception: # noqa: BLE001
        return
    total = sum(int(v or 0) for v in removed.values())
    if total:
        st.session_state["demo_purged_on_start"] = removed


def ai_settings_from_session() -> tuple[str, str, str]:
    return (
        st.session_state.get("ai_provider", "LOCAL"),
        st.session_state.get("ai_key", ""),
        st.session_state.get("ai_model", ""),
    )


def criteria_records() -> list[dict]:
    return database.get_criteria().fillna("").to_dict("records")
