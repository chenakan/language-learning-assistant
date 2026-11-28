"""页面 2：错题本（录入 → AI 抽取归类 → 确认卡片 → 入库 → 一键去重练）。"""

import os
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api
import mock
import state
from style import (
    COLORS, demo_banner, error_type_badge, footer, inject_css, sidebar_brand,
    page_header, section_title,
)

st.set_page_config(page_title="错题本", page_icon="📕", layout="wide")
inject_css()
api.sync_conversation_to_url()
page_header("② 错题本", "一句话或表单录入，AI 抽取归类 + 错误类型识别，确认后入库")
demo_banner(api.USE_MOCK)
state.init()
sidebar_brand()

left, right = st.columns([3, 2])

with left:
    section_title("录入错题")
    mode = st.radio("录入方式", ["表单（推荐）", "自然语言"], horizontal=True)

    if mode == "表单（推荐）":
        with st.form("mistake_form", border=True):
            question = st.text_area("题干 / 题目描述", height=80,
                                    placeholder="例：int a[5]; 打印 a[5] 的值")
            c1, c2 = st.columns(2)
            my_answer = c1.text_input("你的答案", placeholder="例：0")
            correct_answer = c2.text_input("正确答案", placeholder="例：越界，未定义行为")
            reason = st.text_input("错在哪（可选，AI 会补全）", placeholder="例：以为 a[5] 是最后一个元素")
            knowledge_id = st.selectbox(
                "归类知识点（白名单）",
                ["（AI 自动归类）"] + mock.KNOWLEDGE_IDS,
                format_func=lambda k: "（AI 自动归类）" if k.startswith("（") else f'{k} · {mock.KNOWLEDGE_POINTS[k]["name"]}',
            )
            submitted = st.form_submit_button("🔍 抽取并预览", type="primary", use_container_width=True)

        if submitted:
            if not question.strip():
                st.warning("请先填写题干。")
                st.stop()
            with st.spinner("AI 正在抽取归类…"):
                try:
                    extracted = api.extract_mistake(f"{question} {my_answer} {reason}")
                except Exception as exc:
                    st.error(f"接口调用失败：{exc}")
                    st.stop()
            st.session_state.draft = {
                "question": question,
                "my_answer": my_answer or extracted.get("my_answer", ""),
                "correct_answer": correct_answer or extracted.get("correct_answer", ""),
                "reason": reason or extracted.get("reason", ""),
                "knowledge_id": (knowledge_id if not knowledge_id.startswith("（")
                                 else extracted.get("knowledge_id", "")),
                "error_type": extracted.get("error_type", "待分析"),
            }

    else:  # 自然语言
        nl_text = st.text_area(
            "用一句话描述你的错题",
            height=100,
            placeholder="例：我做错了一道题：循环里写了 a[5]，我以为下标能到 5",
        )
        if st.button("🔍 抽取并预览", type="primary", width="stretch"):
            if not nl_text.strip():
                st.warning("请先描述你的错题。")
                st.stop()
            with st.spinner("AI 正在抽取归类…"):
                try:
                    extracted = api.extract_mistake(nl_text)
                except Exception as exc:
                    st.error(f"接口调用失败：{exc}")
                    st.stop()
            st.session_state.draft = {
                "question": extracted.get("question", nl_text[:60]),
                "my_answer": extracted.get("my_answer", ""),
                "correct_answer": extracted.get("correct_answer", ""),
                "reason": extracted.get("reason", ""),
                "knowledge_id": extracted.get("knowledge_id", ""),
                "error_type": extracted.get("error_type", "待分析"),
            }

    # 确认卡片
    if "draft" in st.session_state:
        d = st.session_state.draft
        kid = d["knowledge_id"]
        valid = kid in mock.KNOWLEDGE_POINTS
        tag_color = COLORS["accent"] if valid else COLORS["warn"]
        st.markdown(
            f'<div class="card"><b>✅ 确认卡片</b>'
            f'<div class="hint" style="margin-top:8px">题干</div>'
            f'<div style="margin-top:2px">{d["question"]}</div>'
            f'<div class="hint" style="margin-top:8px">你的答案：{d["my_answer"] or "（未填）"} · '
            f'正确答案：{d["correct_answer"] or "（未填）"}</div>'
            f'<div class="hint" style="margin-top:8px">错误原因</div>'
            f'<div style="margin-top:2px">{d["reason"] or "（AI 未识别，可补充）"}</div>'
            f'<div style="margin-top:10px">'
            f'{error_type_badge(d.get("error_type", "待分析"))}'
            f'<span class="tag" style="background:{tag_color}1A;color:{tag_color}">'
            f'{"知识点 · " + kid if valid else "未归类（不在白名单）"}</span></div></div>',
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            if st.button("✔ 确认入库", type="primary", width="stretch"):
                state.add_mistake(d["question"], d["my_answer"], d["correct_answer"],
                                  d["reason"], kid, d.get("error_type"))
                del st.session_state.draft
                st.success("已入库，并计入该知识点一次错误作答（掌握度将下降）。")
                st.rerun()
        with c2:
            if st.button("✏ 重新编辑", width="stretch"):
                del st.session_state.draft
                st.rerun()

with right:
    section_title("错题分布")
    mistakes = state.mistakes()
    if mistakes:
        df = pd.DataFrame([
            {"章节": state.chapter_of(m["knowledge_id"]),
             "知识点": m["knowledge_id"] or "未归类"}
            for m in mistakes
        ])
        cnt = df.groupby("章节", as_index=False).size().rename(columns={"size": "错题数"})
        fig = px.bar(cnt, x="章节", y="错题数", color="错题数",
                     color_continuous_scale=["#10B981", "#F59E0B", "#EF4444"])
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10),
                          paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          showlegend=False)
        fig.update_coloraxes(showscale=False)
        st.plotly_chart(fig, width="stretch")

        st.markdown('<div class="hint">错误类型分布</div>', unsafe_allow_html=True)
        et_cnt = {}
        for m in mistakes:
            et_cnt[m.get("error_type") or "待分析"] = et_cnt.get(m.get("error_type") or "待分析", 0) + 1
        chips = " ".join(error_type_badge(k) + f' <span class="hint">×{v}</span>'
                         for k, v in et_cnt.items())
        st.markdown(f'<div class="card">{chips}</div>', unsafe_allow_html=True)
    else:
        st.info("还没有错题记录。")

st.divider()
section_title("错题清单", f"共 {len(mistakes)} 条 · 选一条可直接去重练")
if mistakes:
    # 一键去重练
    pick = st.selectbox(
        "选择错题",
        range(len(mistakes)),
        format_func=lambda i: f'[{mistakes[i].get("error_type", "待分析")}] '
                               f'{mistakes[i]["question"][:36]}',
    )
    pc1, pc2 = st.columns(2)
    with pc1:
        if st.button("🎯 去重练这道题的知识点", type="primary", width="stretch"):
            st.session_state.practice_kid = mistakes[pick]["knowledge_id"]
            st.switch_page("pages/3_针对性练习.py")
    with pc2:
        with st.popover("🗑 删除这条错题", width="stretch"):
            st.write("删除后不可恢复，确认删除？")
            if st.button("确认删除", type="primary", width="stretch"):
                with state._db() as c:
                    c.execute("DELETE FROM mistakes WHERE id=?", (mistakes[pick]["id"],))
                st.rerun()

    rows = [{
        "题干": m["question"][:40],
        "知识点": m["knowledge_id"] or "未归类",
        "章节": state.chapter_of(m["knowledge_id"]),
        "错误类型": m.get("error_type", "待分析"),
        "错误原因": m["reason"][:30],
        "日期": m["created_at"],
    } for m in mistakes]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    st.download_button(
        "导出错题（CSV）",
        pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"),
        file_name="错题本.csv", mime="text/csv", width="stretch",
    )
    if st.button("♻ 重置演示数据（清空本地库并重灌演示画像）"):
        state.reset_demo()
        st.rerun()

footer()
