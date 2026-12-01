"""全局样式与配色。四个页面共用，保证视觉统一（高级版）。"""

import streamlit as st

import mock

COLORS = {
    "primary": "#4338CA",
    "primary2": "#7C3AED",
    "accent": "#0EA5A4",
    "warn": "#D97706",
    "danger": "#DC2626",
    "purple": "#6D28D9",
    "cyan": "#0891B2",
    "bg": "#F5F6FA",
    "card": "#FFFFFF",
    "text": "#0B1220",
    "muted": "#5B6478",
    "line": "#E6E8F0",
}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stApp {{
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI",
               "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", sans-serif;
}}
.stApp {{
  background:
    radial-gradient(1200px 500px at 10% -10%, rgba(37,99,235,0.07), transparent 60%),
    radial-gradient(900px 400px at 100% 0%, rgba(124,58,237,0.06), transparent 55%),
    {COLORS['bg']};
}}
h1, h2, h3 {{ color: {COLORS['text']}; letter-spacing: -0.025em; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 2rem; max-width: 1180px; }}

/* 隐藏 Streamlit 默认装饰，保留功能 */
#MainMenu {{ visibility: hidden; }}
footer {{ visibility: hidden; }}
[data-testid="stDecoration"] {{ display: none; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* 入场动效 */
@keyframes fadeUp {{
  from {{ opacity: 0; transform: translateY(10px); }}
  to   {{ opacity: 1; transform: translateY(0); }}
}}
.block-container > div {{ animation: fadeUp .45s ease both; }}

/* 侧边栏 */
[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #FFFFFF 0%, #F1F5F9 100%);
  border-right: 1px solid {COLORS['line']};
}}
[data-testid="stSidebarNav"] a {{
  border-radius: 10px;
  transition: background .18s ease, transform .18s ease;
}}
[data-testid="stSidebarNav"] a:hover {{
  background: #EFF6FF;
  transform: translateX(2px);
}}

/* ---------- 指标卡（旧） ---------- */
[data-testid="stMetric"] {{
  background: rgba(255,255,255,0.85);
  border: 1px solid {COLORS['line']};
  border-radius: 16px;
  padding: 16px 18px;
  box-shadow: 0 4px 16px rgba(15,23,42,0.05);
  backdrop-filter: blur(6px);
}}
[data-testid="stMetricValue"] {{ font-weight: 800; }}

/* ---------- 高级 KPI 卡 ---------- */
.kpi {{
  position: relative;
  background: rgba(255,255,255,0.9);
  border: 1px solid rgba(226,232,240,0.9);
  border-radius: 18px;
  padding: 18px 20px 14px;
  overflow: hidden;
  box-shadow: 0 6px 24px rgba(15,23,42,0.06);
  backdrop-filter: blur(8px);
  transition: transform .22s ease, box-shadow .22s ease;
  height: 100%;
}}
.kpi:hover {{
  transform: translateY(-3px);
  box-shadow: 0 14px 34px rgba(15,23,42,0.12);
}}
.kpi::before {{
  content: "";
  position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
  background: linear-gradient(180deg, var(--c, {COLORS['primary']}), transparent);
}}
.kpi-top {{ display: flex; align-items: center; justify-content: space-between; }}
.kpi-label {{
  color: {COLORS['muted']};
  font-size: 13px; font-weight: 500;
  display: flex; align-items: center; gap: 6px;
}}
.kpi-badge {{
  font-size: 11px; font-weight: 700;
  color: var(--c, {COLORS['primary']});
  background: color-mix(in srgb, var(--c, {COLORS['primary']}) 12%, white);
  padding: 2px 8px; border-radius: 999px;
}}
.kpi-value {{
  color: {COLORS['text']};
  font-size: 32px; font-weight: 800;
  line-height: 1.2; margin-top: 8px;
  letter-spacing: -0.03em;
}}
.kpi-spark {{ margin-top: 8px; height: 34px; }}

/* ---------- 卡片 / 标签 ---------- */
[data-testid="stChatMessage"] {{
  background: rgba(255,255,255,0.92);
  border: 1px solid {COLORS['line']};
  border-radius: 16px;
  padding: 12px 16px 20px;
  box-shadow: 0 3px 14px rgba(15,23,42,0.04);
}}
.card {{
  background: rgba(255,255,255,0.9);
  border: 1px solid {COLORS['line']};
  border-radius: 16px;
  padding: 16px 20px;
  margin-bottom: 12px;
  box-shadow: 0 3px 14px rgba(15,23,42,0.04);
  transition: transform .2s ease, box-shadow .2s ease;
}}
.card:hover {{
  transform: translateY(-2px);
  box-shadow: 0 10px 26px rgba(15,23,42,0.09);
}}
.cite {{
  border-left: 3px solid {COLORS['primary']};
  background: #F8FAFF;
  border-radius: 0 8px 8px 0;
  padding: 8px 12px;
  margin: 8px 0;
  color: {COLORS['muted']};
  font-size: 13px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}}
.cite-body {{
  margin-top: 2px;
  color: #334155;
  font-size: 13px;
  line-height: 1.6;
}}
.tag {{
  display: inline-block;
  padding: 2px 9px;
  border-radius: 999px;
  background: #EFF6FF;
  color: {COLORS['primary']};
  font-size: 12px; font-weight: 600;
  margin-right: 6px;
}}
.pill {{
  display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 12px; border-radius: 999px;
  font-size: 12px; font-weight: 600;
  background: rgba(16,185,129,0.12); color: #047857;
  max-width: 100%; white-space: nowrap;
}}
.pill.warn {{ background: rgba(245,158,11,0.14); color: #B45309; }}
.pill.info {{ background: rgba(37,99,235,0.12); color: #1D4ED8; }}
.answer-extras {{ margin: 0; padding: 0; }}
.pill-row {{
  display: flex; flex-wrap: wrap; gap: 8px;
  margin: 10px 0 0 0; padding: 0 0 2px 6px; max-width: calc(100% - 6px);
  align-items: center;
}}
.hint {{ color: {COLORS['muted']}; font-size: 13px; }}

/* ---------- 章节标题 ---------- */
.section {{
  display: flex; align-items: center; gap: 10px;
  margin: 6px 0 12px;
}}
.section .bar {{
  width: 5px; height: 20px; border-radius: 3px;
  background: linear-gradient(180deg, {COLORS['primary']}, {COLORS['purple']});
}}
.section .t {{ font-size: 18px; font-weight: 700; color: {COLORS['text']}; }}
.section .s {{ color: {COLORS['muted']}; font-size: 13px; }}

/* ---------- 顶部演示横幅 ---------- */
.demo-banner {{
  display: flex; align-items: center; gap: 8px;
  background: linear-gradient(90deg, #FFFBEB, #FEF3C7);
  border: 1px solid #FDE68A;
  color: #92400E;
  border-radius: 12px;
  padding: 9px 14px;
  font-size: 13px;
  margin-bottom: 14px;
}}
.demo-dot {{
  width: 8px; height: 8px; border-radius: 50%;
  background: {COLORS['warn']};
  display: inline-block;
  box-shadow: 0 0 0 0 rgba(245,158,11,0.6);
  animation: pulse 2s infinite;
}}
@keyframes pulse {{
  0%   {{ box-shadow: 0 0 0 0 rgba(245,158,11,0.55); }}
  70%  {{ box-shadow: 0 0 0 8px rgba(245,158,11,0); }}
  100% {{ box-shadow: 0 0 0 0 rgba(245,158,11,0); }}
}}

/* ---------- 首页 hero ---------- */
.hero {{
  position: relative;
  background:
    radial-gradient(900px 380px at 8% -20%, rgba(99,102,241,0.55), transparent 62%),
    radial-gradient(700px 320px at 95% 120%, rgba(14,165,164,0.30), transparent 60%),
    linear-gradient(140deg, #0B1220 0%, #131A33 55%, #1B1442 100%);
  border: 1px solid rgba(129,140,248,0.28);
  border-radius: 26px;
  padding: 40px 44px 34px;
  margin-bottom: 20px;
  overflow: hidden;
  box-shadow: 0 28px 70px -28px rgba(15,23,42,0.55),
              inset 0 1px 0 rgba(255,255,255,0.07);
}}
.hero::before {{
  content: "";
  position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
  background-size: 44px 44px;
  mask-image: radial-gradient(circle at 70% 30%, #000 0%, transparent 78%);
  pointer-events: none;
}}
.hero::after {{
  content: "";
  position: absolute; right: -90px; top: -110px;
  width: 300px; height: 300px; border-radius: 50%;
  background: radial-gradient(circle, rgba(124,58,237,0.35), transparent 68%);
  filter: blur(4px);
  pointer-events: none;
}}
.hero h1 {{
  position: relative;
  margin: 0 0 10px 0; font-size: 36px; font-weight: 800;
  letter-spacing: -0.035em;
  background: linear-gradient(92deg, #FFFFFF 10%, #C7D2FE 60%, #A5F3EC 100%);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}}
.hero .sub {{
  position: relative;
  color: #9AA6BE; font-size: 15px; line-height: 1.7;
  max-width: 760px; letter-spacing: 0.01em;
}}
.hero .techstack {{
  position: relative;
  margin-top: 18px; font-size: 12px; color: #8892A6;
  letter-spacing: 0.04em;
}}
.hero .techstack span {{
  display: inline-block; margin: 0 8px 8px 0; padding: 4px 12px;
  background: rgba(255,255,255,0.055); border-radius: 999px;
  border: 1px solid rgba(255,255,255,0.11);
  color: #C3CCDE; backdrop-filter: blur(6px);
}}

/* ---------- 流程图 ---------- */
.flow {{ display: flex; align-items: stretch; gap: 8px; flex-wrap: wrap; margin: 4px 0 8px; }}
.flow-step {{
  flex: 1 1 140px;
  background: rgba(255,255,255,0.92);
  border: 1px solid {COLORS['line']};
  border-radius: 16px;
  padding: 14px;
  text-align: center;
  box-shadow: 0 4px 16px rgba(15,23,42,0.04);
  transition: transform .2s ease;
}}
.flow-step:hover {{ transform: translateY(-3px); }}
.flow-step .n {{
  display: inline-flex; align-items: center; justify-content: center;
  width: 24px; height: 24px; border-radius: 50%;
  background: linear-gradient(135deg, {COLORS['primary']}, {COLORS['purple']});
  color: #fff; font-size: 12px; font-weight: 700; margin-bottom: 7px;
}}
.flow-step .t {{ font-weight: 700; color: {COLORS['text']}; font-size: 14px; }}
.flow-step .d {{ color: {COLORS['muted']}; font-size: 12px; margin-top: 3px; }}
.flow-arrow {{ display: flex; align-items: center; color: #94A3B8; font-size: 18px; }}

/* ---------- 按钮 ---------- */
.stButton > button {{
  border-radius: 11px; font-weight: 600;
  transition: transform .18s ease, box-shadow .18s ease, background .18s ease;
}}
.stButton > button:hover {{ transform: translateY(-1px); }}
.stButton > button[kind="primary"] {{
  background: linear-gradient(135deg, {COLORS['primary']}, {COLORS['primary2']});
  border: none;
  box-shadow: 0 6px 18px rgba(37,99,235,0.28);
}}
.stButton > button[kind="primary"]:hover {{
  box-shadow: 0 10px 26px rgba(37,99,235,0.36);
}}
.stDownloadButton > button {{ border-radius: 11px; }}

/* 输入控件圆角与焦点 */
[data-baseweb="select"] > div, .stTextInput input, .stTextArea textarea {{
  border-radius: 11px !important;
}}
.stTextArea textarea:focus, .stTextInput input:focus {{
  box-shadow: 0 0 0 3px rgba(37,99,235,0.15) !important;
}}

/* 表格 */
[data-testid="stDataFrame"] {{ border-radius: 12px; overflow: hidden; }}

/* 滚动条 */
::-webkit-scrollbar {{ width: 8px; height: 8px; }}
::-webkit-scrollbar-thumb {{ background: #CBD5E1; border-radius: 8px; }}
::-webkit-scrollbar-thumb:hover {{ background: #94A3B8; }}

/* ---------- 页脚 ---------- */
.footer {{
  margin-top: 32px; padding-top: 16px;
  border-top: 1px solid {COLORS['line']};
  color: {COLORS['muted']}; font-size: 12px; text-align: center;
}}

/* ---------- 错误类型徽章（5 类 + 待分析） ---------- */
.etype {{
  display: inline-flex; align-items: center; gap: 4px;
  padding: 2px 10px; border-radius: 999px;
  font-size: 12px; font-weight: 700;
}}
.etype.confusion  {{ background: rgba(239,68,68,0.12);  color: #B91C1C; }}
.etype.misread     {{ background: rgba(245,158,11,0.14); color: #B45309; }}
.etype.calc        {{ background: rgba(37,99,235,0.12);  color: #1D4ED8; }}
.etype.method      {{ background: rgba(139,92,246,0.14); color: #6D28D9; }}
.etype.memory      {{ background: rgba(6,182,212,0.14);  color: #0E7490; }}
.etype.unknown     {{ background: rgba(100,116,139,0.14); color: #475569; }}

/* ---------- 连击火焰 ---------- */
.streak {{
  display: inline-flex; align-items: center; gap: 8px;
  background: linear-gradient(135deg, #FFF7ED, #FFEDD5);
  border: 1px solid #FED7AA;
  border-radius: 14px;
  padding: 8px 16px;
  font-weight: 800; color: #C2410C;
  box-shadow: 0 4px 14px rgba(249,115,22,0.15);
}}
.streak .flame {{
  font-size: 20px;
  animation: flicker 1.2s ease-in-out infinite alternate;
}}
@keyframes flicker {{
  from {{ transform: scale(1) rotate(-3deg); }}
  to   {{ transform: scale(1.15) rotate(3deg); }}
}}

/* ---------- 知识点热力图 ---------- */
.heat-grid {{
  background: rgba(255,255,255,0.9);
  border: 1px solid {COLORS['line']};
  border-radius: 16px;
  padding: 16px;
  box-shadow: 0 3px 14px rgba(15,23,42,0.04);
}}
.heat-row {{
  display: flex; align-items: stretch; gap: 8px; margin-bottom: 8px;
}}
.heat-row:last-child {{ margin-bottom: 0; }}
.heat-chapter {{
  flex: 0 0 96px; display: flex; align-items: center;
  font-size: 12px; font-weight: 700; color: {COLORS['muted']};
}}
.heat-cell {{
  flex: 1 1 0; border-radius: 10px;
  padding: 8px 6px; text-align: center;
  font-size: 11px; color: {COLORS['text']};
  border: 1px solid rgba(226,232,240,0.7);
  transition: transform .18s ease, box-shadow .18s ease;
  min-width: 0;
  overflow: hidden;
}}
.heat-cell:hover {{
  transform: translateY(-2px);
  box-shadow: 0 8px 18px rgba(15,23,42,0.12);
  z-index: 1;
}}
.heat-cell b {{
  display: block; font-size: 15px; margin-top: 2px;
}}

/* ---------- 成就墙 ---------- */
.ach {{
  display: flex; flex-wrap: wrap; gap: 10px;
}}
.ach-item {{
  flex: 1 1 130px;
  background: rgba(255,255,255,0.92);
  border: 1px solid {COLORS['line']};
  border-radius: 14px;
  padding: 12px 10px;
  text-align: center;
  transition: transform .2s ease, box-shadow .2s ease;
}}
.ach-item:hover {{ transform: translateY(-2px); box-shadow: 0 8px 20px rgba(15,23,42,0.09); }}
.ach-item .ic {{ font-size: 26px; }}
.ach-item .nm {{ font-weight: 700; font-size: 13px; margin-top: 4px; color: {COLORS['text']}; }}
.ach-item .ds {{ font-size: 11px; color: {COLORS['muted']}; margin-top: 2px; }}
.ach-item.locked {{ opacity: 0.38; filter: grayscale(1); }}

/* ---------- AI 建议卡 ---------- */
.suggestion {{
  background: linear-gradient(135deg, #F5F3FF, #EFF6FF);
  border: 1px solid #DDD6FE;
  border-radius: 16px;
  padding: 16px 20px;
  box-shadow: 0 6px 20px rgba(124,58,237,0.08);
}}
.suggestion .hd {{
  display: flex; align-items: center; gap: 8px;
  font-weight: 800; color: #5B21B6; margin-bottom: 8px;
}}
.suggestion ul {{ margin: 0; padding-left: 18px; }}
.suggestion li {{ margin: 6px 0; font-size: 14px; color: #312E81; }}

/* ---------- 追问 chips ---------- */
.followups {{ margin-top: 10px; }}
.followups .fu-label {{
  font-size: 12px; color: {COLORS['muted']}; margin-bottom: 6px;
}}
</style>
"""


def inject_css() -> None:
    """在每个页面顶部调用一次。"""
    st.markdown(CSS, unsafe_allow_html=True)


def demo_banner(active: bool = True) -> None:
    """顶部演示模式提示条。"""
    if not active:
        return
    st.markdown(
        '<div class="demo-banner"><span class="demo-dot"></span>'
        "演示数据模式（Mock）· 首页可一键重置演示画像 · 接口就绪后设 USE_MOCK=0 自动切换</div>",
        unsafe_allow_html=True,
    )


def sidebar_brand() -> None:
    """侧边栏顶部品牌区（每个页面调用，保持导航区视觉统一）。"""
    st.sidebar.markdown(
        '<div style="padding:6px 4px 16px 4px;border-bottom:1px solid #E6E8F0;'
        'margin-bottom:14px;display:flex;align-items:center;gap:11px">'
        '<div style="width:38px;height:38px;border-radius:12px;flex:0 0 38px;'
        'background:linear-gradient(140deg,#0B1220,#312E81);display:flex;'
        'align-items:center;justify-content:center;font-size:18px;'
        'box-shadow:0 6px 16px -6px rgba(49,46,129,.6)">🧑‍🏫</div>'
        '<div>'
        '<div style="font-weight:800;font-size:15px;color:#0B1220;'
        'letter-spacing:-0.03em;line-height:1.2">C Tutor</div>'
        '<div style="font-size:11px;color:#5B6478;margin-top:2px;'
        'letter-spacing:.04em">C 语言智能助教 · 2026</div>'
        '</div></div>',
        unsafe_allow_html=True,
    )
    student_selector()


def _on_student_change() -> None:
    """学号变更：切库 + 丢掉当前 Dify 会话（换人就是另一个学生的数据）。"""
    import state
    state.set_student(st.session_state.get("student_input", ""))
    st.session_state.pop("dify_conversation_id", None)


def student_selector() -> None:
    """侧边栏学号输入。数据按学号隔离，关掉浏览器再打开还能找回。"""
    import state
    with st.sidebar:
        cur = state.current_student()
        if "student_input" not in st.session_state:
            st.session_state["student_input"] = cur
        st.text_input(
            "学号 / 昵称",
            key="student_input",
            on_change=_on_student_change,
            placeholder="例如 2021001",
            help="同一学号在本机数据互通；换学号就是另一个学生的数据。",
        )
        if cur:
            st.markdown(
                f'<div class="hint" style="margin:-6px 0 8px">'
                f'当前学生：<b>{cur}</b></div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="hint" style="margin:-6px 0 8px">'
                '未填学号 → 使用默认演示账号</div>',
                unsafe_allow_html=True,
            )


def page_header(title: str, subtitle: str = "") -> None:
    """统一页面标题区。"""
    st.title(title)
    if subtitle:
        st.markdown(f'<div class="hint">{subtitle}</div>', unsafe_allow_html=True)
    st.divider()


def section_title(title: str, sub: str = "") -> None:
    """带渐变竖条的章节标题。"""
    sub_html = f'<span class="s">{sub}</span>' if sub else ""
    st.markdown(
        f'<div class="section"><span class="bar"></span>'
        f'<span class="t">{title}</span>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def sparkline_svg(values, color: str, width: int = 140, height: int = 34) -> str:
    """把一列数值画成内联 SVG 迷你趋势线。"""
    vals = [float(v) for v in values]
    if len(vals) < 2:
        return ""
    mn, mx = min(vals), max(vals)
    rng = (mx - mn) or 1.0
    n = len(vals)
    pts = []
    for i, v in enumerate(vals):
        x = i / (n - 1) * (width - 4) + 2
        y = height - 3 - (v - mn) / rng * (height - 6)
        pts.append(f"{x:.1f},{y:.1f}")
    poly = " ".join(pts)
    area = f"2,{height - 2} " + poly + f" {width - 2},{height - 2}"
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'preserveAspectRatio="none">'
        f'<polygon points="{area}" fill="{color}" opacity="0.10"/>'
        f'<polyline points="{poly}" fill="none" stroke="{color}" stroke-width="2.2" '
        f'stroke-linejoin="round" stroke-linecap="round"/></svg>'
    )


def kpi_card(
    label: str,
    value: str,
    delta: str = "",
    color: str = None,
    icon: str = "",
    spark=None,
) -> None:
    """高级指标卡：彩色侧条 + 徽标 + 可选迷你趋势图。"""
    c = color or COLORS["primary"]
    icon_html = f"{icon} " if icon else ""
    badge = f'<span class="kpi-badge">{delta}</span>' if delta else ""
    spark_html = ""
    if spark:
        spark_html = f'<div class="kpi-spark">{sparkline_svg(spark, c)}</div>'
    st.markdown(
        f'<div class="kpi" style="--c:{c}">'
        f'<div class="kpi-top"><span class="kpi-label">{icon_html}{label}</span>{badge}</div>'
        f'<div class="kpi-value">{value}</div>'
        f"{spark_html}</div>",
        unsafe_allow_html=True,
    )


def metric_card(label: str, value: str, delta: str = "", color: str = None, icon: str = "") -> None:
    """兼容旧接口，内部走 kpi_card。"""
    kpi_card(label, value, delta, color, icon)


def gauge(value: float, title: str = "", color: str = None, max_value: float = 1.0, suffix: str = ""):
    """环形仪表盘（plotly），返回 figure。"""
    import plotly.graph_objects as go

    c = color or COLORS["primary"]
    pct = value / max_value * 100 if max_value else 0
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=pct,
            number={"suffix": suffix, "font": {"size": 30, "color": COLORS["text"]}},
            title={"text": title, "font": {"size": 13, "color": COLORS["muted"]}},
            gauge={
                "axis": {"range": [0, 100], "tickwidth": 0, "tickcolor": "#E2E8F0",
                         "tickfont": {"size": 10, "color": "#94A3B8"}},
                "bar": {"color": c, "thickness": 0.28},
                "bgcolor": "#F1F5F9",
                "borderwidth": 0,
                "steps": [{"range": [0, 100], "color": "#F8FAFC"}],
                "threshold": {"line": {"color": c, "width": 3}, "thickness": 0.75, "value": pct},
            },
        )
    )
    fig.update_layout(
        height=200,
        margin=dict(l=18, r=18, t=36, b=6),
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, sans-serif"},
    )
    return fig


def flow(steps) -> None:
    """横向流程图。steps: [(标题, 说明), ...]"""
    parts = []
    for i, (title, desc) in enumerate(steps):
        parts.append(
            f'<div class="flow-step"><div class="n">{i + 1}</div>'
            f'<div class="t">{title}</div><div class="d">{desc}</div></div>'
        )
        if i < len(steps) - 1:
            parts.append('<div class="flow-arrow">→</div>')
    st.markdown(f'<div class="flow">{"".join(parts)}</div>', unsafe_allow_html=True)


def footer(text: str = "C Tutor · C 语言智能助教 · 2026 · Streamlit 演示版") -> None:
    """统一页脚。"""
    st.markdown(f'<div class="footer">{text}</div>', unsafe_allow_html=True)


def citation_block(citations) -> None:
    """统一引用卡片样式。"""
    if not citations:
        return
    for c in citations:
        title = c.get("title", "未命名来源")
        snippet = c.get("snippet", "")
        url = c.get("url", "")
        text = f"📎 <b>{title}</b> · {snippet}"
        if url:
            text += f' · <a href="{url}" target="_blank">查看原文</a>'
        st.markdown(f'<div class="cite">{text}</div>', unsafe_allow_html=True)


_ETYPE_CLS = {"概念混淆": "confusion", "审题不清": "misread", "计算失误": "calc",
              "方法选择错误": "method", "记忆偏差": "memory", "待分析": "unknown"}


def error_type_badge(error_type: str) -> str:
    """错误类型徽章 HTML（5 类 + 待分析）。"""
    cls = _ETYPE_CLS.get(error_type, "unknown")
    return f'<span class="etype {cls}">{error_type or "待分析"}</span>'


def streak_badge(streak: int) -> None:
    """连击火焰徽章。"""
    if streak <= 0:
        return
    st.markdown(
        f'<div class="streak"><span class="flame">🔥</span>'
        f"连对 {streak} 题</div>",
        unsafe_allow_html=True,
    )


def achievement_wall(achievements) -> None:
    """成就墙。achievements: [(图标, 名称, 说明, 是否解锁)]"""
    parts = []
    for icon, name, desc, unlocked in achievements:
        cls = "" if unlocked else "locked"
        parts.append(
            f'<div class="ach-item {cls}"><div class="ic">{icon}</div>'
            f'<div class="nm">{name}</div><div class="ds">{desc}</div></div>'
        )
    st.markdown(f'<div class="ach">{"".join(parts)}</div>', unsafe_allow_html=True)


def heat_cell_style(value):
    """掌握度 → 热力图背景色。"""
    if value is None:
        return "#F1F5F9"
    if value >= 70:
        return f"rgba(16,185,129,{0.18 + value / 250:.2f})"
    if value >= 50:
        return f"rgba(245,158,11,{0.18 + value / 250:.2f})"
    return f"rgba(239,68,68,{0.18 + value / 250:.2f})"


def knowledge_heatmap(chapter_mastery_map, cell_values) -> None:
    """43 知识点掌握度热力图（HTML 网格）。
    chapter_mastery_map: {章节: 掌握度或None}（行头）
    cell_values: {章节: [(知识点名, 掌握度或None, kid)]}（格子）
    """
    rows = []
    for chapter, cells in cell_values.items():
        cm = chapter_mastery_map.get(chapter)
        head = f"{chapter}<br><b style='color:#0F172A'>{cm if cm is not None else '—'}</b>"
        cell_html = []
        for name, v, kid in cells:
            bg = heat_cell_style(v)
            txt = str(v) if v is not None else "未评估"
            cell_html.append(
                f'<div class="heat-cell" style="background:{bg}" '
                f'title="{kid}">{name}<b>{txt}</b></div>'
            )
        rows.append(
            f'<div class="heat-row"><div class="heat-chapter">{head}</div>'
            f"{''.join(cell_html)}</div>"
        )
    st.markdown(f'<div class="heat-grid">{"".join(rows)}</div>', unsafe_allow_html=True)
