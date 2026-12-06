"""页面 4：学习报告。

与四号位 Dify 工作流对接：
- 通过 Dify 对话触发「学习报告」意图
- 解析 answer 中的 JSON：type=learning_report, version=1
- 展示 payload.report 中的结构化数据
- 同时展示 payload.reply 的可读文本

数据契约（v1）：
- report: generated_ts / storage_scope / total_attempts / correct_attempts
- mastery[]: knowledge_id + score（按分数升序）
- weak_points[]: 掌握度<60 的知识点，最多5项
- mistake_distribution: {knowledge_id: 错题数}
- goals[]: knowledge_id / current_score(nullable) / target_score / gap(nullable) / deadline_ts / status
- trend: recent_7d_accuracy(nullable) / previous_7d_accuracy(nullable) / change(nullable)

五号位只展示，不重算掌握度。
"""

import os
import sys
from datetime import datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api
import mock
import state
from style import (
    COLORS, achievement_wall, demo_banner, footer, gauge, inject_css,
    kpi_card, knowledge_heatmap, page_header, section_title, sidebar_brand,
)

st.set_page_config(page_title="学习报告", page_icon="📊", layout="wide")
inject_css()
api.sync_conversation_to_url()
page_header("④ 学习报告", "章节雷达、知识点热力图、趋势、目标进度与成就——闭环的最终出口")
demo_banner(api.USE_MOCK)
state.init()
sidebar_brand()

# ---------- 工具函数 ----------

def _ts_to_date(ts):
    """Unix 秒时间戳转可读日期。"""
    if ts is None:
        return "—"
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OSError):
        return str(ts)


def _null_display(val, null_text="暂无记录"):
    """null 值显示友好文本，不显示 0/NaN。"""
    if val is None:
        return null_text
    return val


def _status_badge(status: str):
    """目标状态 → 颜色徽章。"""
    colors = {
        "已达成": ("#10B981", "#ECFDF5"),
        "进行中": ("#F59E0B", "#FFFBEB"),
        "已逾期": ("#EF4444", "#FEF2F2"),
        "未评估": ("#94A3B8", "#F1F5F9"),
    }
    fg, bg = colors.get(status, ("#94A3B8", "#F1F5F9"))
    return (
        f'<span style="display:inline-flex;align-items:center;'
        f'padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;'
        f'background:{bg};color:{fg};border:1px solid {fg}33">{status}</span>'
    )


# ---------- 获取报告 ----------
# 优先尝试从 Dify 获取真实报告；失败则回退到本地 SQLite 演示数据
report = None
report_error = None
reply_text = None

if not api.USE_MOCK:
    with st.spinner("正在从 Dify 获取学习报告…"):
        try:
            result = api.fetch_learning_report()
            if result and result.get("type") == "learning_report":
                report = result.get("report")
                reply_text = result.get("reply")
            else:
                report_error = "Dify 响应格式不符合契约（非学习报告意图或解析失败）"
        except Exception as exc:
            report_error = f"获取报告失败：{exc}"

# 演示模式或获取失败时，用本地数据模拟 report 结构
if report is None:
    # 从本地 SQLite 构造符合契约的 report 对象
    records = state.records()
    mistakes = state.mistakes()
    right = sum(1 for r in records if r["is_correct"])
    overall = state.overall_mastery()
    cm = state.chapter_mastery()
    weak = state.weak_points(5)
    trend_local = state.trend()

    # mastery 列表：所有有记录的知识点
    mastery_list = []
    for kid in mock.KNOWLEDGE_IDS:
        sc = state.mastery(kid)
        if sc is not None:
            mastery_list.append({"knowledge_id": kid, "score": round(sc, 1)})
    mastery_list.sort(key=lambda x: x["score"])

    # weak_points：掌握度<60
    weak_list = [{"knowledge_id": kid, "score": round(sc, 1)} for kid, sc in weak if sc < 60]

    # mistake_distribution
    md = {}
    for m in mistakes:
        kid = m.get("knowledge_id") or "未归类"
        md[kid] = md.get(kid, 0) + 1

    # goals：从本地学习目标构造（演示）
    goals_local = api.get_learning_goals() if api.USE_MOCK else []
    goals_list = []
    for g in goals_local:
        kid = g.get("knowledge_id", "")
        cur = state.mastery(kid)
        tgt = g.get("target_score", 80)
        gap_val = round(tgt - cur, 1) if cur is not None else None
        if cur is not None and cur >= tgt:
            st_status = "已达成"
            gap_val = 0
        else:
            # 简化：演示模式不判断逾期
            st_status = "未评估" if cur is None else "进行中"
        goals_list.append({
            "knowledge_id": kid,
            "current_score": round(cur, 1) if cur is not None else None,
            "target_score": tgt,
            "gap": gap_val,
            "deadline_ts": g.get("deadline_ts"),
            "status": st_status,
        })

    # trend：从本地趋势构造
    recent = None
    previous = None
    change = None
    if len(trend_local) >= 2:
        recent_vals = [t["总体掌握度"] for t in trend_local[-7:]]
        prev_vals = [t["总体掌握度"] for t in trend_local[-14:-7]]
        if recent_vals:
            recent = round(sum(recent_vals) / len(recent_vals), 1)
        if prev_vals:
            previous = round(sum(prev_vals) / len(prev_vals), 1)
        if recent is not None and previous is not None:
            change = round(recent - previous, 1)

    report = {
        "generated_ts": datetime.now().timestamp(),
        "storage_scope": "conversation",
        "total_attempts": len(records),
        "correct_attempts": right,
        "mastery": mastery_list,
        "weak_points": weak_list,
        "mistake_distribution": md,
        "goals": goals_list,
        "trend": {
            "recent_7d_accuracy": recent,
            "previous_7d_accuracy": previous,
            "change": change,
        },
    }
    reply_text = "（演示模式：以上为本地模拟报告，接入 Dify 后将显示真实报告。）"

# ---------- 报告元信息 ----------
if report_error and not api.USE_MOCK:
    st.warning(report_error)

_scope = report.get("storage_scope", "conversation")
_scope_cn = "本次会话" if _scope == "conversation" else _scope
_cid = api.get_conversation_id()
st.caption(
    f"报告生成时间：{_ts_to_date(report.get('generated_ts'))} · "
    f"数据范围：{_scope_cn}"
    + (f"（{_cid[-8:]}）" if _cid else "")
    + f" · 来源：{'Dify 工作流' if not api.USE_MOCK else '本地演示数据'}"
)

# ---------- KPI ----------
total = report.get("total_attempts", 0)
correct = report.get("correct_attempts", 0)
accuracy = correct / total if total else 0

k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi_card("累计作答", str(total), f"正确 {correct} 题", COLORS["primary"], "✍️")
with k2:
    kpi_card("正确率", f"{accuracy:.0%}" if total else "—", "近期加权", COLORS["accent"], "✅")
with k3:
    mastery_vals = [m["score"] for m in report.get("mastery", [])]
    avg_mastery = round(sum(mastery_vals) / len(mastery_vals), 1) if mastery_vals else None
    kpi_card("平均掌握度", str(avg_mastery) if avg_mastery is not None else "未评估",
             "时间衰减加权（每 7 天减半）", COLORS["purple"], "🎯")
with k4:
    goals_cnt = len(report.get("goals", []))
    achieved = sum(1 for g in report.get("goals", []) if g.get("status") == "已达成")
    kpi_card("目标进度", f"{achieved}/{goals_cnt}" if goals_cnt else "—",
             "已达成 / 总目标", COLORS["warn"], "🎯")

st.write("")

# ---------- 可读文本报告 ----------
if reply_text:
    with st.expander("📝 AI 可读报告（来自 Dify reply）", expanded=False):
        st.markdown(reply_text)

# ---------- 雷达图 + 薄弱点 ----------
section_title("章节掌握度雷达", "七章体系 · 无记录章节不参与计算")
if api.USE_MOCK:
    cm = state.chapter_mastery()  # 演示模式：本地章节掌握度
else:
    # 真实模式：按章节聚合 report.mastery（纯展示聚合，不重算掌握度），
    # 避免雷达图与下方热力图/薄弱点数据不一致
    from collections import defaultdict
    _chapter_scores = defaultdict(list)
    for _m in report.get("mastery", []):
        _ch = mock.KNOWLEDGE_POINTS.get(_m["knowledge_id"], {}).get("chapter", "其他")
        _chapter_scores[_ch].append(_m["score"])
    cm = {ch: round(sum(v) / len(v), 1) for ch, v in _chapter_scores.items()}
radar_labels = list(cm.keys())
radar_vals = [v if v is not None else 0 for v in cm.values()]

rc, gc = st.columns([3, 2])
with rc:
    if not cm:
        st.info("📭 当前会话还没有作答记录，暂无章节掌握度。去「③ 针对性练习」做几道题吧。")
    else:
        fig = go.Figure(
            go.Scatterpolar(
                r=radar_vals, theta=radar_labels, fill="toself",
                line_color=COLORS["primary"], fillcolor="rgba(37,99,235,0.15)",
                marker=dict(size=6),
            )
        )
        fig.update_layout(
            height=400, margin=dict(l=50, r=50, t=20, b=20),
            polar=dict(
                radialaxis=dict(visible=True, range=[0, 100], gridcolor="#EEF2F7"),
                angularaxis=dict(gridcolor="#EEF2F7"),
            ),
            paper_bgcolor="rgba(0,0,0,0)", showlegend=False,
        )
        st.plotly_chart(fig, width="stretch")
with gc:
    if avg_mastery is not None:
        st.plotly_chart(
            gauge(avg_mastery, "平均掌握度", COLORS["purple"], max_value=100, suffix=""),
            width="stretch",
        )
    # 薄弱点 Top5（来自 report.weak_points）
    weak = report.get("weak_points", [])
    st.markdown('<div class="card"><b>🎯 薄弱点 Top5</b><div style="height:8px"></div>',
                unsafe_allow_html=True)
    if weak:
        for item in weak:
            kid = item.get("knowledge_id", "")
            score = item.get("score", 0)
            kp = mock.KNOWLEDGE_POINTS.get(kid, {})
            color = COLORS["danger"] if score < 50 else COLORS["warn"]
            st.markdown(
                f'<span class="tag" style="background:{color}1A;color:{color}">'
                f'{kp.get("name", kid)} · {score}</span>',
                unsafe_allow_html=True,
            )
    else:
        st.markdown('<div class="hint">暂无明显薄弱点 🎉</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="hint" style="margin-top:10px">去「③ 针对性练习」优先补这些点。</div></div>',
        unsafe_allow_html=True,
    )

# ---------- 43 知识点热力图 ----------
st.divider()
section_title("知识点掌握度热力图", "43 个知识点 · 绿 ≥70 / 黄 50–69 / 红 <50 / 灰未评估")
# 从 report.mastery 填充掌握度
mastery_map = {m["knowledge_id"]: m["score"] for m in report.get("mastery", [])}
cell_values = {
    chapter: [(mock.KNOWLEDGE_POINTS[kid]["name"], mastery_map.get(kid), kid)
              for kid in kids]
    for chapter, kids in mock.CHAPTERS.items()
}
knowledge_heatmap(cm, cell_values)

# ---------- 目标进度 ----------
st.divider()
section_title("目标进度", "来自 Dify learning_goals · null 显示「未评估」")
goals = report.get("goals", [])
if goals:
    for g in goals:
        kid = g.get("knowledge_id", "")
        kp = mock.KNOWLEDGE_POINTS.get(kid, {})
        name = kp.get("name", kid)
        current = g.get("current_score")
        target = g.get("target_score", 80)
        gap = g.get("gap")
        deadline = _ts_to_date(g.get("deadline_ts"))
        status = g.get("status", "未评估")

        c1, c2, c3, c4, c5 = st.columns([2, 1, 1, 1, 1])
        with c1:
            st.markdown(f"**{name}**<br><span class='hint'>{kid}</span>", unsafe_allow_html=True)
        with c2:
            st.markdown(
                f"当前：<b>{_null_display(current, '未评估')}</b>",
                unsafe_allow_html=True,
            )
        with c3:
            st.markdown(f"目标：<b>{target}</b>", unsafe_allow_html=True)
        with c4:
            st.markdown(
                f"差距：<b>{_null_display(gap, '—')}</b>",
                unsafe_allow_html=True,
            )
        with c5:
            st.markdown(f"{_status_badge(status)}<br><span class='hint'>截止 {deadline}</span>",
                       unsafe_allow_html=True)
        st.divider()
else:
    st.info("📭 没有设置学习目标。去「⑤ 学习目标」页面设置一个吧。")

# ---------- 趋势 ----------
st.divider()
section_title("总体掌握度趋势", "最近 7 天 vs 此前 7 天 · null 显示「暂无可比数据」")
trend = report.get("trend", {})
recent_7d = trend.get("recent_7d_accuracy")
prev_7d = trend.get("previous_7d_accuracy")
change = trend.get("change")

tcol1, tcol2, tcol3 = st.columns(3)
with tcol1:
    kpi_card("最近 7 天", _null_display(recent_7d, "暂无可比数据"), "正确率 %", COLORS["primary"], "📈")
with tcol2:
    kpi_card("此前 7 天", _null_display(prev_7d, "暂无可比数据"), "正确率 %", COLORS["muted"], "📉")
with tcol3:
    change_text = _null_display(change, "暂无可比数据")
    if isinstance(change, (int, float)):
        change_text = f"{'+' if change >= 0 else ''}{change:.1f} 百分点"
    kpi_card("变化", change_text, "百分点", COLORS["accent"] if (change or 0) >= 0 else COLORS["danger"], "📊")

# 本地趋势图（演示）
trend_local = state.trend()
if trend_local:
    df = pd.DataFrame(trend_local)
    fig2 = px.line(df, x="日期", y="总体掌握度", markers=True)
    fig2.update_traces(line_color=COLORS["primary"], line_width=3, marker_size=8)
    fig2.update_layout(
        height=320, margin=dict(l=10, r=10, t=20, b=10),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        yaxis=dict(range=[0, 100], gridcolor="#EEF2F7"),
        xaxis=dict(gridcolor="#EEF2F7"),
    )
    st.plotly_chart(fig2, width="stretch")

# ---------- 错题分布 ----------
st.divider()
section_title("错题分布", "按知识点统计 · 来自 mistake_distribution")
md = report.get("mistake_distribution", {})
if md:
    dist_data = []
    for kid, cnt in md.items():
        kp = mock.KNOWLEDGE_POINTS.get(kid, {})
        dist_data.append({
            "知识点": kp.get("name", kid),
            "章节": kp.get("chapter", "未归类"),
            "错题数": cnt,
        })
    dist_df = pd.DataFrame(dist_data)
    fig3 = px.bar(dist_df, x="知识点", y="错题数", color="错题数",
                  color_continuous_scale=["#10B981", "#F59E0B", "#EF4444"])
    fig3.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10),
                       paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                       showlegend=False)
    fig3.update_coloraxes(showscale=False)
    st.plotly_chart(fig3, width="stretch")
else:
    st.info("🎉 暂无错题记录。继续保持！")

# ---------- 成就墙 ----------
st.divider()
achs = state.achievements()
unlocked = sum(1 for a in achs if a[3])
section_title("成就墙", f"已解锁 {unlocked}/{len(achs)}")
achievement_wall(achs)

# ---------- 导出 ----------
st.divider()
section_title("导出")
mistakes = state.mistakes()
records = state.records()
e1, e2 = st.columns(2)
with e1:
    if mistakes:
        st.download_button(
            "导出错题本（CSV）",
            pd.DataFrame([{
                "题干": m["question"], "知识点": m["knowledge_id"],
                "错误类型": m.get("error_type", ""), "错误原因": m["reason"],
                "日期": m["created_at"],
            } for m in mistakes]).to_csv(index=False).encode("utf-8-sig"),
            file_name="错题本.csv", mime="text/csv", width="stretch",
        )
    else:
        st.info("暂无错题可导出")
with e2:
    if records:
        st.download_button(
            "导出练习记录（CSV）",
            pd.DataFrame(records).to_csv(index=False).encode("utf-8-sig"),
            file_name="练习记录.csv", mime="text/csv", width="stretch",
        )
    else:
        st.info("暂无练习记录可导出")

st.caption(
    "数据来源：Dify 会话变量 + 工作流输出（当前会话范围）；"
    "演示模式使用本地 SQLite 模拟。跨会话持久化需团队后端支持。"
)

footer()
