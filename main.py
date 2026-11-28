"""C Tutor · C 语言智能助教 —— 首页 / 导航。

运行：
    cd app
    streamlit run main.py
"""

import streamlit as st

import api
import mock
import state
from style import (
    COLORS, achievement_wall, demo_banner, sidebar_brand, flow, footer, inject_css,
    kpi_card, section_title,
)

st.set_page_config(page_title="C Tutor · C 语言智能助教", page_icon="🧑‍🏫", layout="wide")
inject_css()
api.sync_conversation_to_url()
state.init()
sidebar_brand()

# ---------- 顶部 hero ----------
st.markdown(
    '<div class="hero">'
    "<h1>C Tutor · C 语言智能助教</h1>"
    '<div class="sub">限定学科的答案引擎：每一条结论可溯源，每一道错题可归因，每一次作答都沉淀为可量化的掌握度。</div>'
    '<div class="techstack">'
    "<span>RAG 检索增强</span><span>答案可溯源</span><span>gcc 沙箱判题</span>"
    "<span>掌握度建模</span><span>学习目标追踪</span><span>SQLite 本地持久化</span><span>云端 + Ollama 双后端</span>"
    "</div></div>",
    unsafe_allow_html=True,
)

demo_banner(api.USE_MOCK)

# ---------- 学习进度 KPI ----------
records = state.records()
mistakes = state.mistakes()
overall = state.overall_mastery()
streak = state.get_streak()
achs = state.achievements()
unlocked = sum(1 for a in achs if a[3])

goals = state.goals()

k1, k2, k3, k4 = st.columns(4)
with k1:
    kpi_card("累计作答", str(len(records)), "道练习", COLORS["primary"], "✍️")
with k2:
    kpi_card("错题本", str(len(mistakes)), "含自动回流", COLORS["danger"], "📕")
with k3:
    kpi_card("总体掌握度", str(overall) if overall is not None else "未评估",
             "时间衰减加权", COLORS["purple"], "🎯")
with k4:
    kpi_card("成就", f"{unlocked}/{len(achs)}", f"当前连击 {streak}", COLORS["warn"], "🏅")

st.write("")
section_title("学习闭环", "做错的题自动回流错题本，掌握度随之变化——数据在流动，不是孤立功能")
flow(
    [
        ("问答", "带引用的 C 语言讲解"),
        ("录错题", "AI 抽取并归类"),
        ("设目标", "定向攻克薄弱点"),
        ("针对性练习", "优先补薄弱点"),
        ("判题", "做错自动进错题本"),
        ("看报告", "雷达图实时变化"),
    ]
)

st.write("")
section_title("五个页面怎么用")

cols = st.columns(2)
pages = [
    ("① 知识点问答", "问 C 语言概念，回答带代码示例、知识点引用与智能追问；超范围自动拒答",
     "pages/1_知识点问答.py"),
    ("② 错题本", "一句话或表单录入，AI 抽取归类 + 错误类型识别，确认后入库，可一键去重练",
     "pages/2_错题本.py"),
    ("③ 针对性练习", "按掌握度推荐薄弱点，AI 出题 + 种子题库兜底，连击激励，做错自动回流",
     "pages/3_针对性练习.py"),
    ("④ 学习报告", "章节雷达图、43 知识点热力图、趋势、目标进度、AI 学习建议与成就墙",
     "pages/4_学习报告.py"),
    ("⑤ 学习目标", "设置定向学习目标，追踪进度（当前分数/目标分数/差距/截止/状态）",
     "pages/5_学习目标.py"),
]
for i, (name, desc, path) in enumerate(pages):
    with cols[i % 2]:
        st.markdown(
            f'<div class="card"><b style="font-size:16px;color:{COLORS["text"]}">{name}</b>'
            f'<div class="hint" style="margin-top:6px">{desc}</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("进入 →", key=f"go_{i}", width="stretch"):
            st.switch_page(path)

st.write("")
section_title("成就墙", f"已解锁 {unlocked}/{len(achs)}")
achievement_wall(achs)

st.write("")
st.info("👉 直接点左侧边栏的页面名称进入对应功能。")

with st.expander("当前运行模式说明"):
    st.write(f"- Dify 地址：`{api.DIFY_BASE_URL}`")
    st.write(f"- Dify 会话：{api.get_conversation_id() or '（尚未建立）'}（问答/错题/出题/判题共用，清空对话即重置）")
    mock_status = "开启" if api.USE_MOCK else "关闭"
    st.write(f"- 假数据模式：`{mock_status}`")
    st.write(f"- 本地数据库：`{state.DB_PATH}`（错题/练习/掌握度/目标 跨会话保留）")
    st.code("USE_MOCK=0 DIFY_API_KEY=xxx DIFY_BASE_URL=http://nginx/v1 streamlit run main.py", language="bash")
    if st.button("♻ 重置演示数据（清空本地库并重灌演示画像）"):
        state.reset_demo()
        st.rerun()

footer()
