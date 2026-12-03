"""页面 1：知识点问答（RAG + 引用 + 护栏拒答）。"""

import os
import sys

import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import api
import state
from style import demo_banner, footer, inject_css, page_header, sidebar_brand

st.set_page_config(page_title="知识点问答", page_icon="💬", layout="wide")
inject_css()
api.sync_conversation_to_url()
page_header("① 知识点问答", "回答带代码示例与知识点引用；C 语言之外的问题自动拒答")
demo_banner(api.USE_MOCK)
state.init()
sidebar_brand()

if "msgs" not in st.session_state:
    # 刷新 / 重新进入页面时，从 Dify 会话拉回历史消息；
    # 会话 ID 已写入 URL（?cid=），所以同一条会话能接上。
    st.session_state.msgs = api.fetch_history() if not api.USE_MOCK else []

# 会话范围提示：数据只活在这一条 Dify 会话里，跨设备/清空后会重新开始
_cid = api.get_conversation_id()
if not api.USE_MOCK and _cid:
    st.markdown(
        f'<div class="hint" style="margin:-6px 0 10px">'
        f'当前会话 <span class="tag">{_cid[-8:]}</span>'
        "数据仅保存在本次会话；换设备或清空会话后将重新开始</div>",
        unsafe_allow_html=True,
    )


def _looks_like_code(text: str) -> bool:
    """判断用户消息是否是代码题。

    除多行文本外，即使换行被输入框吃掉、整段代码挤在一行，
    只要有明显 C 代码特征也按代码块展示（修复：题目发出去后
    被压成一行看不见的问题）。
    """
    if "\n" in text:
        return True
    if "#include" in text or "int main" in text:
        return True
    if ";" in text and "{" in text:
        return True
    return ("printf" in text or "scanf" in text) and ";" in text


def _render_user_content(content: str) -> None:
    """用户消息：代码题用代码块完整展示（保留缩进与换行），普通问题原文展示。"""
    text = content or ""
    if _looks_like_code(text):
        lang = "c" if ("#include" in text or "int main" in text) else None
        st.code(text, language=lang)
    else:
        st.write(text)


def _report_hint(content: str) -> None:
    """回答里提到报告/目标时，给一个直达按钮。"""
    if "「学习报告」页" in content or "学习报告" in content:
        if st.button("📊 打开学习报告", key=f"go_report_{abs(hash(content)) % 99999}"):
            st.switch_page("pages/4_学习报告.py")


def _render_followups(followups):
    """智能追问 chips：点击即作为下一个问题发送。"""
    if not followups:
        return
    st.markdown('<div class="followups"><div class="fu-label">🤔 接着问</div>',
                unsafe_allow_html=True)
    fcols = st.columns(len(followups))
    for i, fu in enumerate(followups):
        with fcols[i]:
            if st.button(fu, key=f"fu_{fu}", width="stretch"):
                st.session_state.pending = fu
    st.markdown("</div>", unsafe_allow_html=True)

# 侧边栏：样例问题
with st.sidebar:
    st.subheader("试试这些问题")
    samples = [
        "指针和数组名有什么区别？",
        "scanf 忘写 & 会怎样？",
        "malloc 和 free 怎么配对？",
        "数组为什么会越界？",
    ]
    for s in samples:
        if st.button(s, key=f"sample_{s}", width="stretch"):
            st.session_state.pending = s
    st.divider()
    if st.button("🧹 清空对话", width="stretch"):
        st.session_state.msgs = []
        api.reset_conversation()  # 同时丢弃 Dify 会话，下次提问自动开启新会话
        st.rerun()
    st.divider()
    st.markdown(
        '<div class="hint">护栏演示：问“帮我写情书”会被拒答——'
        "单智能体编排里的「超范围」分支。</div>",
        unsafe_allow_html=True,
    )

if not st.session_state.msgs:
    st.markdown(
        '<div class="card" style="text-align:center;padding:30px 20px">'
        '<div style="font-size:40px">💬</div>'
        '<div style="font-weight:700;font-size:16px;margin-top:8px">'
        "问一个 C 语言问题试试</div>"
        '<div class="hint" style="margin-top:6px">'
        "回答带代码示例与知识点引用 · 左侧有快捷问题 · "
        "问非 C 语言的问题会被拒答（护栏演示）</div></div>",
        unsafe_allow_html=True,
    )

for m in st.session_state.msgs:
    with st.chat_message(m["role"]):
        if m["role"] == "user":
            _render_user_content(m["content"])
        else:
            st.markdown(m["content"])
        if m["role"] == "assistant":
            for c in m.get("citations", []):
                title = c.get("title") or c.get("knowledge_id", "")
                snippet = c.get("snippet", "")
                st.markdown(
                    f'<div class="cite">📎 <b>{title}</b>'
                    f'<div class="cite-body">{snippet}</div></div>',
                    unsafe_allow_html=True,
                )
            meta = (
                f'<span class="pill info">引用 {len(m.get("citations", []))} 条</span>'
                f'<span class="pill">耗时 {m.get("latency_ms", "-")} ms</span>'
                f'<span class="pill info">{m.get("model", "-")}</span>'
            )
            st.markdown(
                f'<div style="display:flex;flex-wrap:wrap;gap:8px;'
                f'max-width:100%;margin-top:8px;padding-left:2px">{meta}</div>',
                unsafe_allow_html=True,
            )
            _render_followups(m.get("followups", []))

# 重新生成 / 复制
if len(st.session_state.msgs) >= 2 and st.session_state.msgs[-1]["role"] == "assistant":
    last_q = next((m["content"] for m in reversed(st.session_state.msgs)
                   if m["role"] == "user"), None)
    b1, b2, _ = st.columns([1, 1, 3])
    with b1:
        if st.button("🔄 重新生成", key="regen", width="stretch") and last_q:
            idx = max(i for i, m in enumerate(st.session_state.msgs) if m["role"] == "user")
            st.session_state.msgs = st.session_state.msgs[:idx]
            st.session_state.pending = last_q
            st.rerun()
    with b2:
        with st.popover("📋 复制回答", width="stretch"):
            st.code(st.session_state.msgs[-1]["content"], language="markdown")

# 多行题目入口：st.chat_input 是单行输入，粘贴的整段代码会被吃掉换行；
# 用文本域承接整段题目，发送时保留原始格式，发出后按代码块展示。
with st.expander("📋 粘贴整段题目代码（保留换行格式）"):
    _pasted = st.text_area(
        "题目代码", height=180, label_visibility="collapsed",
        placeholder="把整段 C 代码粘贴到这里，点击下面按钮发送…",
        key="pasted_code",
    )
    if st.button("发送这段代码", width="stretch"):
        if _pasted.strip():
            st.session_state.pending = _pasted.strip()
            st.session_state["pasted_code"] = ""  # 发送后清空，避免重复提交
            st.rerun()

question = st.session_state.pop("pending", None) or st.chat_input("问一个 C 语言问题，例如：指针和数组名有什么区别？")

if question:
    st.session_state.msgs.append({"role": "user", "content": question})
    with st.chat_message("user"):
        _render_user_content(question)
    with st.chat_message("assistant"):
        with st.spinner("正在检索知识点…"):
            try:
                data = api.chat(question)
            except Exception as exc:
                st.error(f"接口调用失败：{exc}")
                st.stop()
        st.markdown(data["answer"])
        _report_hint(data["answer"])
        for c in data.get("citations", []):
            title = c.get("title") or c.get("knowledge_id", "")
            snippet = c.get("snippet", "")
            st.markdown(
                f'<div class="cite">📎 <b>{title}</b>'
                f'<div class="cite-body">{snippet}</div></div>',
                unsafe_allow_html=True,
            )
        meta = (
            f'<span class="pill info">引用 {len(data.get("citations", []))} 条</span>'
            f'<span class="pill">耗时 {data.get("latency_ms", "-")} ms</span>'
            f'<span class="pill info">{data.get("model", "-")}</span>'
        )
        st.markdown(
            f'<div style="display:flex;flex-wrap:wrap;gap:8px;'
            f'max-width:100%;margin-top:8px;padding-left:2px">{meta}</div>',
            unsafe_allow_html=True,
        )
    st.session_state.msgs.append({
        "role": "assistant", "content": data["answer"],
        "citations": data.get("citations", []),
        "followups": data.get("followups", []),
        "latency_ms": data.get("latency_ms"),
        "model": data.get("model"),
    })

footer()
