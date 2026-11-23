"""页面 5：学习目标（设置 / 查看 / 清除）。

与四号位 Dify 工作流对接：
- 展示当前学习目标列表（来自 Dify 会话变量 learning_goals）
- 支持设置新目标（触发 Dify「学习目标」意图）
- 支持清除目标（触发 Dify「清除目标」意图）
- 展示目标进度：当前掌握度、目标分数、差距、截止时间、状态

数据契约：
- learning_goals 为 JSON 数组字符串，每个对象含 knowledge_id / target_score / deadline_ts / created_ts
- 同一知识点再次设置时更新原目标
- 默认目标 80 分、期限 7 天
- 未评估时 current_score / gap 为 null，status 为「未评估」
"""

import os
import sys
from datetime import datetime, timedelta

import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api
import mock
import state
from style import COLORS, demo_banner, footer, inject_css, page_header, section_title, sidebar_brand

st.set_page_config(page_title="学习目标", page_icon="🎯", layout="wide")
inject_css()
api.sync_conversation_to_url()
page_header("⑤ 学习目标", "设置目标 → 针对性练习 → 追踪进度——让学习有方向、有期限、有反馈")
demo_banner(api.USE_MOCK)
state.init()
sidebar_brand()

# ---------- 工具函数 ----------

def _ts_to_date(ts):
    """Unix 秒时间戳转可读日期字符串。"""
    if ts is None:
        return "—"
    try:
        dt = datetime.fromtimestamp(float(ts))
        return dt.strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        return str(ts)


def _status_badge(status: str):
    """状态 → 颜色徽章 HTML。"""
    colors = {
        "已达成": ("#10B981", "#ECFDF5"),
        "进行中": ("#F59E0B", "#FFFBEB"),
        "已逾期": ("#EF4444", "#FEF2F2"),
        "未评估": ("#94A3B8", "#F1F5F9"),
    }
    fg, bg = colors.get(status, ("#94A3B8", "#F1F5F9"))
    return (
        f'<span style="display:inline-flex;align-items:center;'
        f'padding:3px 10px;border-radius:999px;font-size:12px;font-weight:700;'
        f'background:{bg};color:{fg};border:1px solid {fg}33">{status}</span>'
    )


# ---------- 当前目标列表 ----------
section_title("当前目标", "展示所有有效目标及进度（数据来自 Dify 会话变量 learning_goals）")

goals = api.get_learning_goals()

if not goals:
    st.info("📭 还没有设置学习目标。在下方设置一个目标，系统会优先推荐薄弱点练习。")
else:
    # 展示字段（current_score / gap / status）由 api 层统一提供：
    # 真实模式取四号位计算结果（必要时用学习报告 goals 快照补齐，前端不重算）；
    # 演示模式由本地数据模拟。此处只做知识点名称映射。
    for g in goals:
        kid = g.get("knowledge_id", "")
        kp = mock.KNOWLEDGE_POINTS.get(kid, {})
        g["knowledge_name"] = kp.get("name", kid)
        g["chapter"] = kp.get("chapter", "未归类")

    # 按状态排序：已逾期 → 进行中 → 未评估 → 已达成
    status_order = {"已逾期": 0, "进行中": 1, "未评估": 2, "已达成": 3}
    goals.sort(key=lambda x: status_order.get(x.get("status", ""), 99))

    cols = st.columns(2)
    for i, g in enumerate(goals):
        with cols[i % 2]:
            kid = g.get("knowledge_id", "")
            name = g.get("knowledge_name", kid)
            target = g.get("target_score") or 80
            current = g.get("current_score")
            gap = g.get("gap")
            deadline = _ts_to_date(g.get("deadline_ts"))
            status = g.get("status") or "未评估"

            # 进度条
            if current is not None:
                pct = min(current / target * 100, 100) if target else 0
                bar_color = COLORS["primary"] if status == "进行中" else (
                    COLORS["accent"] if status == "已达成" else (
                        COLORS["danger"] if status == "已逾期" else COLORS["muted"]
                    )
                )
                bar_html = (
                    f'<div style="width:100%;height:8px;background:#E2E8F0;border-radius:4px;'
                    f'margin:10px 0;overflow:hidden">'
                    f'<div style="width:{pct:.0f}%;height:100%;background:{bar_color};'
                    f'border-radius:4px;transition:width .3s ease"></div></div>'
                )
                score_text = f"{current:.0f} / {target:.0f} 分"
            else:
                bar_html = (
                    f'<div style="width:100%;height:8px;background:#E2E8F0;border-radius:4px;'
                    f'margin:10px 0"></div>'
                )
                score_text = f"未评估 / {target:.0f} 分"

            gap_text = f"差距：{gap:.1f} 分" if gap is not None else "差距：—"

            st.markdown(
                f'<div class="card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center">'
                f'<b style="font-size:15px">{name}</b>'
                f'{_status_badge(status)}</div>'
                f'<div class="hint" style="margin-top:6px">{kid} · {g.get("chapter", "")}</div>'
                f'{bar_html}'
                f'<div style="display:flex;justify-content:space-between;font-size:13px">'
                f'<span>{score_text}</span><span>{gap_text}</span></div>'
                f'<div class="hint" style="margin-top:8px">⏰ 截止：{deadline}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

# ---------- 设置新目标 ----------
st.divider()
section_title("设置新目标", "选择知识点、设定目标分数和期限；同一知识点会覆盖旧目标")

c1, c2, c3 = st.columns([2, 1, 1])
with c1:
    kid = st.selectbox(
        "知识点（白名单）",
        mock.KNOWLEDGE_IDS,
        format_func=lambda k: f'{k} · {mock.KNOWLEDGE_POINTS[k]["name"]}',
    )
with c2:
    target_score = st.number_input("目标分数", min_value=1, max_value=100, value=80, step=5)
with c3:
    days = st.number_input("期限（天）", min_value=1, max_value=365, value=7, step=1)

if st.button("🎯 设置目标", type="primary", width="stretch"):
    deadline_ts = int((datetime.now() + timedelta(days=int(days))).timestamp())
    result = api.set_learning_goal(kid, target_score, deadline_ts)
    if result.get("ok"):
        st.success(f"已设置目标：{mock.KNOWLEDGE_POINTS[kid]['name']} → {target_score} 分，期限 {days} 天")
        st.rerun()
    else:
        st.error(result.get("error", "设置失败"))

# ---------- 清除目标 ----------
st.divider()
section_title("清除目标", "移除已设置的学习目标")
if goals:
    kid_to_clear = st.selectbox(
        "选择要清除的目标",
        [g["knowledge_id"] for g in goals],
        format_func=lambda k: f'{k} · {mock.KNOWLEDGE_POINTS.get(k, {}).get("name", k)}',
    )
    if st.button("🗑 清除该目标", width="stretch"):
        result = api.clear_learning_goal(kid_to_clear)
        if result.get("ok"):
            st.success("已清除目标")
            st.rerun()
        else:
            st.error(result.get("error", "清除失败"))
else:
    st.info("当前没有可清除的目标。")

# ---------- 空状态提示 ----------
st.divider()
st.caption(
    "数据来源：Dify 会话变量 learning_goals（当前会话范围）。"
    "跨会话持久化需团队后端支持。"
)

footer()
