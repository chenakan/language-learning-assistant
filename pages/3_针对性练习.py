"""页面 3：针对性练习（薄弱点推荐 → AI 出题/种子题库 → 判题 → 错题回流 + 连击）。"""

import os
import sys

import pandas as pd
import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api
import mock
import state
from style import (
    COLORS, demo_banner, footer, inject_css, page_header,
    section_title, sidebar_brand, streak_badge,
)

st.set_page_config(page_title="针对性练习", page_icon="✍️", layout="wide")
inject_css()
api.sync_conversation_to_url()
page_header("③ 针对性练习", "按掌握度推荐薄弱点；做错自动回流错题本并拉低掌握度")
demo_banner(api.USE_MOCK)
state.init()
sidebar_brand()

# 来自错题本的「去重练」入口
from_mistake = st.session_state.pop("practice_kid", None)
if from_mistake:
    kp = mock.KNOWLEDGE_POINTS.get(from_mistake, {})
    st.success(f"🎯 来自错题本的重练：{kp.get('name', from_mistake)}（{from_mistake}）")

# ---------- 连击 ----------
scol, _ = st.columns([1, 3])
with scol:
    streak_badge(state.get_streak())

# ---------- 薄弱点推荐 ----------
section_title("薄弱点推荐", "掌握度最低的知识点优先练（按作答记录实时计算）")
weak = state.weak_points(3)
wcols = st.columns(3)
for i, (kid, score) in enumerate(weak):
    with wcols[i]:
        kp = mock.KNOWLEDGE_POINTS.get(kid, {})
        color = COLORS["danger"] if score < 50 else COLORS["warn"]
        st.markdown(
            f'<div class="kpi" style="--c:{color}">'
            f'<div class="kpi-label">🎯 {kp.get("name", kid)}</div>'
            f'<div class="kpi-value">{score}</div>'
            f'<div class="kpi-delta">{kp.get("chapter", "")}</div></div>',
            unsafe_allow_html=True,
        )

st.divider()

# ---------- 出题 ----------
_q_total = len(mock.QUESTIONS)
_q_kids = len({q["knowledge_id"] for q in mock.QUESTIONS})
section_title("开始练习", f"种子题库 {_q_total} 道 · 覆盖 {_q_kids} 个知识点")
c1, c2 = st.columns([2, 1])
with c1:
    default_kid = from_mistake or (weak[0][0] if weak else mock.KNOWLEDGE_IDS[0])
    kid_options = mock.KNOWLEDGE_IDS
    sel_idx = kid_options.index(default_kid) if default_kid in kid_options else 0
    kid = st.selectbox(
        "知识点",
        kid_options, index=sel_idx,
        format_func=lambda k: f'{k} · {mock.KNOWLEDGE_POINTS[k]["name"]}',
    )
with c2:
    source = st.radio("题目来源", ["AI 出题", "种子题库"], horizontal=True)


def _clear_answer_state():
    """换题时清掉旧作答，避免选项残留与重复提交。"""
    for k in ("practice_choice", "practice_output", "answered"):
        st.session_state.pop(k, None)


def _new_question():
    """按当前知识点与来源出一道新题。"""
    _clear_answer_state()
    if source == "AI 出题":
        with st.spinner("AI 正在命题…"):
            try:
                st.session_state.cur_q = api.generate_question(kid)
            except Exception as exc:
                st.error(f"接口调用失败：{exc}")
                st.stop()
    else:
        import random
        pool = [q for q in mock.QUESTIONS if q["knowledge_id"] == kid]
        if not pool:
            # 不回退到别的知识点，否则题目和选的知识点对不上
            st.warning(
                f"「{mock.KNOWLEDGE_POINTS[kid]['name']}」暂无种子题，"
                f"可以切换到「AI 出题」，或换个知识点。"
            )
            st.session_state.cur_q = None
            return
        # 避免连续出同一道种子题
        prev = (st.session_state.get("cur_q") or {}).get("id")
        candidates = [q for q in pool if q["id"] != prev] or pool
        st.session_state.cur_q = dict(random.choice(candidates))


if st.button("🎲 出一道题", type="primary", width="stretch"):
    _new_question()

# ---------- 作答与判题 ----------
if "cur_q" in st.session_state and st.session_state.cur_q:
    q = st.session_state.cur_q
    qtype = q.get("type", "choice")
    diff = q.get("difficulty", 2)
    badge = {1: "🟢 难度 1", 2: "🟡 难度 2", 3: "🔴 难度 3"}.get(diff, "🟡 难度 2")
    qid = q.get("id", "AI·" + str(q.get("knowledge_id", "")))

    st.markdown(
        f'<div class="card"><span class="tag">{qid}</span>'
        f'<span class="tag">{q.get("knowledge_id", "")}</span>'
        f'<span class="tag">{qtype}</span><span class="tag">{badge}</span>'
        f'<div style="margin-top:10px;font-size:16px">{q["stem"]}</div></div>',
        unsafe_allow_html=True,
    )
    if q.get("code"):
        st.code(q["code"], language="c")

    opts = q.get("options") or []
    if opts:
        user_answer = st.radio(
            "选择答案", range(len(opts)),
            format_func=lambda i: f"{chr(65 + i)}. {opts[i]}",
            key="practice_choice", label_visibility="collapsed",
        )
        submit_answer = f"{chr(65 + user_answer)}. {opts[user_answer]}"
    else:
        _multi = "\n" in str(q.get("answer", ""))
        user_answer = st.text_area(
            "输入你预测的输出",
            key="practice_output",
            height=130 if _multi else 68,
            placeholder=("多行输出，一行一个，回车换行" if _multi else "输入你预测的输出"),
        )
        submit_answer = user_answer

    answered = st.session_state.get("answered", False)
    if not answered:
        if st.button("提交判题", type="primary", width="stretch"):
            if not str(submit_answer).strip():
                st.warning("请先作答。")
                st.stop()
            # 判题：演示模式本地判 + api.grade 拿点评；真实模式走后端
            # 题目信息内联进判题请求，判题服务不依赖 last_practice
            result = api.grade(qid, submit_answer, question=q)
            if api.USE_MOCK:
                ok_mock, _score = state.judge(q, submit_answer)
                result["evaluated"] = True
                result["correct"] = ok_mock

            evaluated = result.get("evaluated", True)
            ok = result.get("correct") if evaluated else None
            kid = q.get("knowledge_id", "")

            # 契约 v1.1：只有真正判出对错才落库；未评估一律零落库
            if evaluated:
                state.add_practice(qid, kid, bool(ok))
                state.set_streak(state.get_streak() + 1 if ok else 0)
                if ok is False:
                    # API 模式工作流不再写错题，由前端回流
                    state.add_mistake(
                        count_as_wrong=False,  # 上面已 add_practice 记过一次
                        question=q["stem"][:60],
                        my_answer=str(submit_answer)[:40],
                        correct_answer=str(q.get("answer", ""))[:40],
                        explanation=q.get("explanation", ""),
                        reason="练习判题判定错误，自动回流错题本",
                        knowledge_id=kid,
                        error_type="待分析",
                    )
            st.session_state.last_result = {
                "evaluated": evaluated,
                "ok": ok,
                "retryable": result.get("retryable", False),
                "error_type": result.get("error_type"),
                "mastery": result.get("mastery"),
                "answer": q.get("answer", "-"),
                "explanation": q.get("explanation", ""),
                "kid": kid,
                "feedback": result.get("feedback", ""),
            }
            st.session_state.answered = True
            st.rerun()
    else:
        r = st.session_state.get("last_result", {})
        evaluated = r.get("evaluated", True)
        ok = r.get("ok")
        kid = r.get("kid", "")

        if not evaluated:
            # 未评估：不是答错，零落库，按 retryable 决定按钮
            st.markdown(
                '<div class="card"><span class="pill warn">⚠️ 本题未评估</span>'
                f'<div style="margin-top:8px">'
                f'{r.get("feedback") or "判题服务暂时不可用，本题未计入成绩与掌握度。"}</div>'
                f'<div class="hint" style="margin-top:8px">'
                f'异常类型：{r.get("error_type") or "not_evaluated"}'
                " · 未写入作答记录、未更新掌握度、未回流错题</div></div>",
                unsafe_allow_html=True,
            )
            if r.get("retryable"):
                if st.button("🔁 重试判题", type="primary", width="stretch"):
                    st.session_state.answered = False
                    st.rerun()
            else:
                if st.button("🎲 重新出题", type="primary", width="stretch"):
                    _new_question()
                    st.rerun()
        else:
            pill_cls = "pill" if ok else "pill warn"
            streak_now = state.get_streak()
            streak_html = f'<span class="pill">🔥 连击 {streak_now}</span>' if streak_now >= 2 else ""
            # 掌握度优先取工作流返回值，缺失才本地兜底
            m_now = r.get("mastery")
            if not isinstance(m_now, (int, float)):
                m_now = state.mastery(kid)
            m_txt = f"{round(m_now)}" if isinstance(m_now, (int, float)) else "未评估"
            st.markdown(
                f'<div class="card"><span class="{pill_cls}">'
                f'{"回答正确 ✅" if ok else "回答错误 ❌ 已自动回流错题本"}</span>{streak_html}'
                f'<div class="hint" style="margin-top:8px">正确答案：{r.get("answer", "-")}</div>'
                f'<div style="margin-top:8px">💡 {r.get("explanation", "")}</div>'
                f'<div class="hint" style="margin-top:8px">该知识点最新掌握度：'
                f'{m_txt}</div></div>',
                unsafe_allow_html=True,
            )
            if ok is False:
                st.info("这道题已进入错题本（② 页面可查看），对应知识点掌握度已下降。")
            st.caption("点评：" + (r.get("feedback") or ""))
            if st.button("🎲 再来一题（同知识点）", type="primary", width="stretch"):
                _new_question()
                st.rerun()
else:
    st.markdown(
        '<div class="card" style="text-align:center;padding:34px 20px">'
        '<div style="font-size:40px">✍️</div>'
        '<div style="font-weight:700;font-size:16px;margin-top:8px">'
        "还没出题</div>"
        '<div class="hint" style="margin-top:6px">'
        "上方选好知识点，点「🎲 出一道题」开始 · "
        "推荐从红色薄弱点练起，做错会自动回流错题本</div></div>",
        unsafe_allow_html=True,
    )

# ---------- 练习记录 ----------
st.divider()
section_title("练习记录")
records = state.records()
if records:
    df = pd.DataFrame([{
        "题目": r["question_id"],
        "知识点": r["knowledge_id"],
        "结果": "✅ 对" if r["is_correct"] else "❌ 错",
        "时间": r["answered_at"],
    } for r in records])
    done = len(df)
    right = int((df["结果"] == "✅ 对").sum())
    m1, m2, m3 = st.columns(3)
    m1.metric("累计作答", done)
    m2.metric("正确率", f"{right / done:.0%}")
    m3.metric("当前连击", state.get_streak())
    st.dataframe(df, width="stretch", hide_index=True)
    if st.button("清空练习记录（慎点）"):
        with state._db() as c:
            c.execute("DELETE FROM practice")
            c.execute("DELETE FROM mastery_log")
        state.set_streak(0)
        st.rerun()
else:
    st.info("还没有练习记录，先在上面出一道题。")

footer()
