"""统一接口层（五号位 · Dify 直连版）。

约定：
- 环境变量 USE_MOCK=1 时全部返回假数据，页面不依赖后端即可演示完整闭环。
- 真实模式（USE_MOCK=0）下全部接口统一走 Dify 对话 API（chat-messages，阻塞模式），
  不再依赖早期自研后端（localhost:8000 已下线）。
- 需要 DIFY_API_KEY / DIFY_BASE_URL 两个环境变量（docker compose 场景默认
  http://nginx/v1，即 Dify 的 nginx 服务）。
- 字段与 docs/interface-contract.md 及四号位数据契约保持一致。

Dify 会话保持（重要）：
- Dify 返回的 conversation_id 会保存在 Streamlit session_state 中，后续问答 /
  错题抽取 / 出题 / 判题沿用同一会话，「上次的错题」等上下文才记得住。
- 问答页「清空对话」按钮需同时调用 reset_conversation() 开启新会话。

五号位核心职责：
1. 解析 Dify 对话响应中的 JSON（错题 / 题目 / 判题 / 学习报告 / 学习目标）
2. 展示数据，不重复计算掌握度
3. 处理 null、空数组、时间戳、空值等边界
"""

import json
import os
import re
import time
from datetime import datetime

import requests

import mock
import state

# ---------- 配置 ----------
DIFY_BASE_URL = os.getenv("DIFY_BASE_URL", "http://nginx/v1")
DIFY_API_KEY = os.getenv("DIFY_API_KEY", "")
DIFY_USER = os.getenv("DIFY_USER", "student-demo")
USE_MOCK = os.getenv("USE_MOCK", "1") == "1"
TIMEOUT = int(os.getenv("API_TIMEOUT", "120"))

# 学科护栏：C 语言之外的问题拒答（演示模式模拟编排的「超范围」分支；
# 真实模式由 Dify 编排的护栏分支拒答，前端只透传 answer）
_OUT_OF_SCOPE = ("情书", "数学题", "物理", "化学", "英语语法", "股票", "基金",
                 "写诗", "游戏", "python", "java", "javascript", "聊天")

# 错误类型枚举（契约 §4.3 / §6.3）
_ERROR_TYPES = ("概念混淆", "审题不清", "计算失误", "方法选择错误", "记忆偏差")

# 会话状态（演示模式用内存，真实模式依赖 Dify 会话变量）
_learning_goals = []  # 演示模式下的学习目标缓存

# Dify 会话 ID 的模块级兜底（非 Streamlit 环境调用时退化使用）
_module_conversation_id = ""


# ---------- 内部工具 ----------

def _dify_user() -> str:
    """Dify 的 user 字段：优先用当前学号，实现按人隔离。"""
    sid = ""
    try:
        sid = state.current_student()
    except Exception:
        pass
    return sid or DIFY_USER


def _state_inputs() -> dict:
    """把本地错题 / 作答 / 目标打包给工作流。

    字段名与四号位工作流入参严格一致，不能改：
    mistakes_json / records_json / learning_goals_json
    """
    if USE_MOCK:
        return {}
    try:
        return {
            "mistakes_json": json.dumps(state.mistakes()[-50:], ensure_ascii=False),
            "records_json": json.dumps(
                [_record_for_flow(r) for r in state.records()[-100:]],
                ensure_ascii=False,
            ),
            "learning_goals_json": json.dumps(state.goals(), ensure_ascii=False),
        }
    except Exception:
        return {}


def _record_for_flow(r: dict) -> dict:
    """作答记录字段对齐工作流：is_correct→correct(0/1)，answered_at→ts(时间戳)。

    本地库用 is_correct / answered_at，工作流读 correct / ts，
    不转换会出现"2 次作答、0 次答对"这类错位。
    """
    return {
        "question_id": r.get("question_id"),
        "knowledge_id": r.get("knowledge_id"),
        "correct": 1 if r.get("is_correct") else 0,
        "ts": _ts_of(r.get("answered_at")),
    }


def _ts_of(s) -> int:
    """answered_at 转时间戳。兼容 "%Y-%m-%d %H:%M" 与旧的 "%m-%d %H:%M"。"""
    s = str(s or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%m-%d %H:%M"):
        try:
            dt = datetime.strptime(s, fmt)
            if fmt == "%m-%d %H:%M":
                now = datetime.now()
                dt = dt.replace(year=now.year)
                # 跨年兜底：补今年后若落在未来，说明是去年的记录
                if dt > now:
                    dt = dt.replace(year=now.year - 1)
            return int(dt.timestamp())
        except ValueError:
            continue
    return 0


def _dify_chat(message: str, inputs: dict = None, conversation_id: str = None,
               keep_session: bool = True) -> dict:
    """调用 Dify 对话 API（阻塞模式，等完整响应后返回）。

    - conversation_id 传 None 时自动沿用当前保存的会话（跨页面上下文连续）；
      传 "" 则强制开启新会话。
    - keep_session=False：结构化接口专用。不读也不写主对话的 conversation_id，
      每次都是独立会话，避免主对话上下文干扰工作流的前缀路由。
    - 返回 Dify 原始响应 dict：{ answer, conversation_id, metadata, ... }。
    """
    if conversation_id is None:
        conversation_id = get_conversation_id()
    headers = {"Authorization": f"Bearer {DIFY_API_KEY}", "Content-Type": "application/json"}
    # 每轮把本地数据带给工作流：换会话 / 换设备也能读到（工作流入参名固定）
    payload_inputs = _state_inputs()
    payload_inputs.update(inputs or {})
    payload = {
        "inputs": payload_inputs,
        "query": message,
        "response_mode": "blocking",
        "conversation_id": conversation_id or "",
        "user": _dify_user(),
    }
    resp = requests.post(
        f"{DIFY_BASE_URL}/chat-messages",
        headers=headers,
        json=payload,
        timeout=TIMEOUT,
    )
    # 会话失效（被清理 / 工作流重新发布）时 Dify 返回 4xx：
    # 丢弃旧 conversation_id，用新会话重试一次，避免页面直接报错。
    if resp.status_code in (400, 404) and payload.get("conversation_id"):
        reset_conversation()
        payload["conversation_id"] = ""
        resp = requests.post(
            f"{DIFY_BASE_URL}/chat-messages",
            headers=headers,
            json=payload,
            timeout=TIMEOUT,
        )
    resp.raise_for_status()
    data = resp.json()
    if keep_session:
        save_conversation_id(data.get("conversation_id", "") or "")
    return data


def get_conversation_id() -> str:
    """取当前保存的 Dify 会话 ID。

    三级回退：session_state → URL 查询参数 ?cid= → 模块级兜底。
    写入 URL 是为了让「刷新 / 重新进入页面」仍能接上同一条 Dify 会话，
    否则每次进页面都是新会话，错题本、掌握度等会话变量会全部变空。
    """
    try:
        import streamlit as st
        cid = st.session_state.get("dify_conversation_id", "")
        if cid:
            return cid
        # 关掉浏览器后 session_state 会丢，从本地库（按学号隔离）读回来
        cid = str(state.kv_get(_cid_key(), "") or "")
        if cid:
            st.session_state["dify_conversation_id"] = cid
            return cid
        cid = str(st.query_params.get("cid", "") or "")
        if cid:
            st.session_state["dify_conversation_id"] = cid
            return cid
        return ""
    except Exception:
        return _module_conversation_id


def _cid_key() -> str:
    """会话 ID 在本地库里的键：按学号隔离，换学号不会串会话。"""
    try:
        return f"dify_cid::{state.current_student() or 'default'}"
    except Exception:
        return "dify_cid::default"


def save_conversation_id(conversation_id: str) -> None:
    """保存 Dify 返回的 conversation_id：内存 + session_state + URL 三处同写。"""
    global _module_conversation_id
    if not conversation_id:
        return
    _module_conversation_id = conversation_id
    try:
        state.kv_set(_cid_key(), conversation_id)   # 落库：关浏览器也不丢
    except Exception:
        pass
    try:
        import streamlit as st
        st.session_state["dify_conversation_id"] = conversation_id
        # 注意：不在请求过程中直接改 URL——st.query_params 赋值会触发 rerun，
        # 会把正在渲染的回答打断。这里只挂标记，由页面顶部的
        # sync_conversation_to_url() 统一写入。
        st.session_state["_cid_pending"] = conversation_id
    except Exception:
        pass


def reset_conversation() -> None:
    """丢弃当前 Dify 会话（问答页「清空对话」按钮调用），下一次调用自动开新会话。"""
    global _module_conversation_id
    _module_conversation_id = ""
    try:
        state.kv_del(_cid_key())
    except Exception:
        pass
    try:
        import streamlit as st
        st.session_state.pop("dify_conversation_id", None)
        st.session_state["_cid_clear"] = True
    except Exception:
        pass


def sync_conversation_to_url() -> None:
    """把待同步的会话 ID 写入 URL（每个页面顶部、渲染前调用一次）。

    放在页面顶部是为了让 st.query_params 赋值触发的 rerun 发生在
    消息写入 session_state 之后，不会打断正在生成的回答。
    """
    try:
        import streamlit as st
    except Exception:
        return
    try:
        if st.session_state.pop("_cid_clear", False):
            if "cid" in st.query_params:
                del st.query_params["cid"]
            return
        cid = st.session_state.pop("_cid_pending", None)
        if cid and str(st.query_params.get("cid", "")) != cid:
            st.query_params["cid"] = cid
    except Exception:
        pass


def fetch_history(limit: int = 20) -> list:
    """拉取当前 Dify 会话的历史消息，用于刷新后恢复对话。

    Dify 的 /messages 接口按会话返回消息列表；解析成页面用的
    [{role, content, citations, followups, latency_ms, model}]。
    任何异常都返回空列表，不影响页面正常使用。
    """
    if USE_MOCK or not DIFY_API_KEY:
        return []
    cid = get_conversation_id()
    if not cid:
        return []
    try:
        r = requests.get(
            f"{DIFY_BASE_URL}/messages",
            headers={"Authorization": f"Bearer {DIFY_API_KEY}"},
            params={"conversation_id": cid, "user": _dify_user(), "limit": limit},
            timeout=15,
        )
        if r.status_code != 200:
            return []
        items = (r.json() or {}).get("data") or []
    except Exception:
        return []

    msgs = []
    for item in items:
        q = str(item.get("query") or "").strip()
        a = str(item.get("answer") or "").strip()
        if q:
            msgs.append({"role": "user", "content": q})
        if a:
            cites = []
            for res in item.get("retriever_resources") or []:
                content = str(res.get("content") or "").strip()
                cites.append({
                    "knowledge_id": _guess_knowledge_id(
                        str(res.get("document_name") or ""), content),
                    "title": res.get("document_name") or "知识库片段",
                    "snippet": _clean_snippet(content),
                })
            a = humanize_answer(a, has_citations=bool(cites))
            msgs.append({
                "role": "assistant",
                "content": a,
                "citations": cites,
                "followups": [],
                "latency_ms": int(item.get("elapsed_time") or 0) or "-",
                "model": "dify",
            })
    return msgs


def _safe_json_loads(text: str):
    """安全解析 JSON，失败返回 None。"""
    if not text or not isinstance(text, str):
        return None
    text = text.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _extract_json(text: str):
    """从 Dify answer 中提取第一个 JSON 对象。

    兼容三种情况：
    1. 整个 answer 就是 JSON
    2. JSON 被 ```json 代码块包裹
    3. JSON 前后有多余解释文字（取第一个花括号平衡块）
    都失败则返回 None。
    """
    if not text or not isinstance(text, str):
        return None
    s = text.strip()
    if s.startswith("```"):
        s = "\n".join(line for line in s.splitlines()
                      if not line.strip().startswith("```")).strip()
    payload = _safe_json_loads(s)
    if payload is not None:
        return payload
    start = s.find("{")
    while start != -1:
        depth = 0
        end = -1
        for i in range(start, len(s)):
            if s[i] == "{":
                depth += 1
            elif s[i] == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end == -1:
            break
        payload = _safe_json_loads(s[start:end + 1])
        if payload is not None:
            return payload
        start = s.find("{", start + 1)
    return None


def _guess_knowledge_id(*texts: str) -> str:
    """在检索片段文本里匹配知识点白名单编号（命中不到则返回空串）。"""
    joined = " ".join(t or "" for t in texts)
    for kid in mock.KNOWLEDGE_IDS:
        if kid in joined:
            return kid
    return ""


# ---------- 回答净化：聊天里只给人看的东西 ----------

_IMG_MD = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_IMG_HTML = re.compile(r"<img\b[^>]*>", re.I)
_IMG_LINK = re.compile(
    r"\[([^\]]*)\]\(([^)]+\.(?:png|jpe?g|gif|webp|svg))[^)]*\)", re.I)
_IMG_TIP = "🖼 图片未在聊天中显示，请到「学习报告」页查看"

# 回答正文末尾的「引用：kid1, kid2」行（契约 §6.4 的引用格式）
_CITE_LINE = re.compile(r"^\s*引用\s*[:：]\s*([A-Za-z0-9_.]+(?:\s*[,，、]\s*[A-Za-z0-9_.]+)*)\s*$", re.M)

# 结构化 JSON 类型 → 页面引导语
_TYPE_HINTS = {
    "learning_report": "📊 完整报告请到「学习报告」页查看。",
    "learning_goals": "🎯 目标详情请到「学习目标」页查看。",
}


def knowledge_label(kid: str):
    """知识点 ID → 中文名；白名单外的 ID 返回 None（不原样露出）。"""
    kp = mock.KNOWLEDGE_POINTS.get(kid)
    return kp["name"] if kp else None


_FENCE_BLOCK = re.compile(r"```.*?```", re.S)


def _find_json_span(text: str, from_pos: int = 0):
    """在 from_pos 之后定位第一个可解析的 {...} JSON 对象块。

    返回 (start, end, payload)；找不到返回 (None, None, None)。
    与 _extract_json 的区别：给出 span 位置，便于把 JSON 块从正文里
    原位替换掉（回答可能是「解释文字 + JSON」或「JSON + 解释文字」）。
    """
    start = text.find("{", from_pos)
    while start != -1:
        depth = 0
        end = -1
        for i in range(start, len(text)):
            ch = text[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end == -1:
            return None, None, None
        payload = _safe_json_loads(text[start:end + 1])
        if payload is not None:
            return start, end, payload
        start = text.find("{", start + 1)
    return None, None, None


def _is_protocol_json(payload) -> bool:
    """判断是否为团队数据契约里的结构化 JSON（带 type 且带业务字段）。"""
    if not isinstance(payload, dict) or not payload.get("type"):
        return False
    return any(k in payload for k in ("reply", "report", "goals", "version"))


def _strip_structured_json(s: str) -> str:
    """把正文里混有的结构化 JSON 块（learning_report / learning_goals 等）
    原位替换为「reply + 页面引导语」。

    - JSON 块在正文任意位置都能被处理（修复：只在开头判断导致整段
      原始 JSON 泄漏到聊天里）；
    -  fenced 代码块先整体占位保护，C 代码里的花括号不会被误扫；
    - 非协议 JSON（如数学集合写法）原样保留，跳过往后找。
    """
    fenced = []

    def _hold(m):
        fenced.append(m.group(0))
        return f"\x00F{len(fenced) - 1}\x00"

    s = _FENCE_BLOCK.sub(_hold, s)

    pos = 0
    for _ in range(5):  # 最多处理 5 个协议块，防御异常输入死循环
        start, end, payload = _find_json_span(s, pos)
        if payload is None:
            break
        if not _is_protocol_json(payload):
            pos = end + 1  # 不是协议 JSON，跳过往后找
            continue
        t = payload.get("type")
        reply = str(payload.get("reply") or "").strip()
        hint = _TYPE_HINTS.get(t, "已处理完成，请到对应页面查看结果。")
        rest = (s[:start] + s[end + 1:]).strip()
        # 空白归一化后取 reply 开头做判重探针：模型常把 reply 原文
        # 又贴在 JSON 前面（可能只贴了开头一段、换行略有差异），
        # 整段子串判断会漏掉这种重复
        squash = lambda x: re.sub(r"\s+", "", x)
        probe = squash(reply)[:15] if reply else ""
        if reply and (not probe or probe not in squash(rest)):
            seg = (reply + "\n\n" + hint).strip()
        else:
            seg = hint
        s = (s[:start] + seg + s[end + 1:]).strip()
        pos = start + len(seg)

    return re.sub(r"\x00F(\d+)\x00", lambda m: fenced[int(m.group(1))], s)


def _strip_images(s: str) -> str:
    """聊天里渲染不了的图片 → 只在首个图片位置留一句提示，其余清除。

    覆盖三种形态：markdown 图片 ![]()、HTML <img>、指向图片文件的
    markdown 链接 []()。多条提示合并成一条，避免页面显得乱。
    """
    matches = []
    for pat in (_IMG_MD, _IMG_HTML, _IMG_LINK):
        matches.extend(pat.finditer(s))
    if not matches:
        return s
    matches.sort(key=lambda m: m.start())
    out = []
    last = 0
    for i, m in enumerate(matches):
        out.append(s[last:m.start()])
        out.append(_IMG_TIP if i == 0 else "")
        last = m.end()
    out.append(s[last:])
    return "".join(out)


def _clean_snippet(s: str) -> str:
    """清洗 RAG 片段：只留可读的解释正文。

    原始片段长这样：
        知识点名称：指针与数组的关系 - **知识点 ID**：pointer.array.relation
        - **所属章节**：指针与内存 - **知识点解释**：数组名在多数表达式中...
    清洗后：
        数组名在多数表达式中会转换为指向首元素的指针，a[i] 等价于 *(a+i)...
    """
    if not s:
        return ""
    body = str(s)

    # 1. 先去掉 Markdown 成对标记（**粗体** / `代码`），
    #    只去成对标记，避免把 C 代码里的 * 和 & 删掉
    body = re.sub(r"\*\*(.+?)\*\*", r"\1", body)
    body = re.sub(r"`(.+?)`", r"\1", body)

    # 2. 有「知识点解释」就只取它的正文，其余字段整段丢弃
    m = re.search(r"知识点解释\s*[:：]\s*(.+)$", body, re.S)
    if m:
        body = m.group(1)

    # 3. 清掉可能残留的字段标签、列表符号与引用符
    body = re.sub(r"知识点\s*ID\s*[:：]\s*\S+", " ", body)
    body = re.sub(r"所属章节\s*[:：]\s*\S+", " ", body)
    body = re.sub(r"知识点名称\s*[:：]\s*", " ", body)
    body = re.sub(r"^\s*>\s*", "", body)
    body = re.sub(r"^#{1,6}\s*", "", body)
    body = re.sub(r"(?:^|\s)[-•]\s*", " ", body)
    body = re.sub(r"\s+", " ", body).strip(" -·")

    return body[:80] + ("…" if len(body) > 80 else "")


def _beautify_cite_line(s: str, has_citations: bool) -> str:
    """把正文末尾「引用：basic.loop, basic.variable_init」的原始 ID
    转成中文知识点名；若下方已渲染引用卡片，则整行移除避免重复。"""
    def _repl(m):
        if has_citations:
            return ""
        kids = re.split(r"\s*[,，、]\s*", m.group(1).strip())
        names = [knowledge_label(k) for k in kids if k]
        names = [n for n in names if n]  # 白名单外的 ID 丢弃，避免原始编号露给用户
        if not names:
            return ""
        return "📎 引用：" + "、".join(names)

    s = _CITE_LINE.sub(_repl, s)
    # 移除引用行被删掉后留下的连续空行
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def humanize_answer(text: str, has_citations: bool = False) -> str:
    """把 Dify 的 answer 变成「人该在聊天里看到的内容」。

    1. 学习报告 / 学习目标等结构化 JSON → 只保留 reply + 页面引导，
       JSON 块在正文任意位置都会被原位替换（不再要求位于开头）；
    2. 图片（markdown / HTML / 图片链接）→ 合并成一句「请到报告页查看」；
    3. 回答末尾「引用：id1, id2」的原始知识点 ID → 中文名（有引用卡片时移除）；
    4. 其余文本原样返回（代码块保留）。
    """
    if not text:
        return ""
    s = str(text).strip()
    s = _strip_structured_json(s)
    s = _strip_images(s)
    s = _beautify_cite_line(s, has_citations)
    return s


# ---------- 知识点问答 ----------

def chat(question: str) -> dict:
    """知识点问答（RAG + 引用）。出参：answer / citations / latency_ms / model

    真实模式：直连 Dify 对话 API；引用取自 metadata.retriever_resources；
    超范围拒答由 Dify 编排的护栏分支完成，前端只透传 answer。
    """
    if USE_MOCK:
        time.sleep(0.4)
        if any(k in question for k in _OUT_OF_SCOPE):
            return dict(mock.MOCK_REFUSAL)
        for case in mock.MOCK_CHAT_ANSWERS:
            if all(k in question for k in case["keywords"]):
                return {"answer": case["answer"], "citations": case["citations"],
                        "followups": case.get("followups", []),
                        "latency_ms": 1620, "model": "mock-llm"}
        data = dict(mock.MOCK_CHAT_DEFAULT)
        return {**data, "followups": [], "latency_ms": 900, "model": "mock-llm"}

    # 真实 Dify 调用（沿用当前会话，保证多轮上下文）
    start = time.time()
    resp = _dify_chat(question)
    latency_ms = int((time.time() - start) * 1000)
    answer = (resp.get("answer") or "").strip()

    # RAG 引用：Dify 阻塞响应在 metadata.retriever_resources 中给出命中片段
    citations = []
    metadata = resp.get("metadata") or {}
    for r in metadata.get("retriever_resources") or []:
        content = (r.get("content") or "").strip()
        citations.append({
            "knowledge_id": _guess_knowledge_id(r.get("document_name", ""), content),
            "title": r.get("document_name") or "知识库片段",
            "snippet": _clean_snippet(content),
        })

    return {
        "answer": humanize_answer(answer, has_citations=bool(citations)),
        "raw_answer": answer,
        "citations": citations,
        "followups": [],  # 追问建议当前由编排侧承载，契约未约定字段，置空
        "latency_ms": latency_ms,
        "model": resp.get("model") or "dify",
    }


# ---------- 错题抽取 ----------

def extract_mistake(text: str) -> dict:
    """错题抽取（Mistake 结构，与编排层一致）。
    出参：question / my_answer / correct_answer / reason / error_type / knowledge_id
    """
    if USE_MOCK:
        time.sleep(0.5)
        for case in mock.MOCK_MISTAKE_CASES:
            if any(k in text for k in case["keywords"]):
                data = dict(case["result"])
                break
        else:
            data = dict(mock.MOCK_MISTAKE_DEFAULT)
        data["question"] = text[:60]
        data["my_answer"] = ""
        data["correct_answer"] = ""
        data["error_type"] = mock.error_type_of(data.get("reason", ""))
        return data

    # 真实 Dify 调用：用提示词触发「错题分析」编排，解析返回 JSON
    prompt = (
        "【错题抽取】请分析下面这条学生错题，只输出一个 JSON 对象，字段："
        "question（题干）/ my_answer（学生答案，未提及则空串）/ "
        "correct_answer（正确答案，未提及则空串）/ reason（错误原因分析）/ "
        "error_type（只能为：概念混淆/审题不清/计算失误/方法选择错误/记忆偏差/待分析）/ "
        "knowledge_id（团队知识点白名单中的 ID，无法归类置空串）。"
        "不得编造学生答案或正确答案。\n\n错题记录：" + text
    )
    resp = _dify_chat(prompt, conversation_id="", keep_session=False)
    payload = _extract_json(resp.get("answer", "")) or {}

    data = {
        "question": str(payload.get("question") or "").strip() or text[:60],
        "my_answer": str(payload.get("my_answer") or "").strip(),
        "correct_answer": str(payload.get("correct_answer") or "").strip(),
        "reason": str(payload.get("reason") or "").strip(),
    }
    error_type = str(payload.get("error_type") or "").strip()
    if error_type not in _ERROR_TYPES + ("待分析",):
        error_type = mock.error_type_of(data["reason"])
    data["error_type"] = error_type
    kid = mock.normalize_kid(str(payload.get("knowledge_id") or "").strip())
    data["knowledge_id"] = kid if kid in mock.KNOWLEDGE_POINTS else ""
    return data


# ---------- AI 出题 ----------

def generate_question(knowledge_id: str) -> dict:
    """AI 出题（与智能体层「出题助手」编排一致）。
    出参：knowledge_id / type / stem / options / answer / explanation / difficulty
    质量闸门：解析失败或缺关键字段时降级种子题库兜底。
    """
    if USE_MOCK:
        time.sleep(0.6)
        data = dict(mock.MOCK_GEN_QUESTIONS.get(knowledge_id, mock.MOCK_GEN_DEFAULT))
        data["knowledge_id"] = knowledge_id
        return data

    # 真实 Dify 调用
    knowledge_id = mock.normalize_kid(knowledge_id)
    kp_name = mock.KNOWLEDGE_POINTS.get(knowledge_id, {}).get("name", knowledge_id)
    prompt = (
        f"【AI 出题】请针对知识点 {knowledge_id}（{kp_name}）出一道 C 语言练习题，"
        "只输出一个 JSON 对象，字段："
        "type（choice 或 output_predict）/ stem（题干）/ options（choice 题给 4 个选项，"
        "output_predict 题为空数组）/ answer（choice 题为选项字母，output_predict 题为预期输出，"
        "output_predict 题另附 code 字段，完整可运行 C 代码）/ explanation（解析）/ "
        "difficulty（1-3）。"
    )
    resp = _dify_chat(prompt, conversation_id="", keep_session=False)
    payload = _extract_json(resp.get("answer", "")) or {}

    qtype = payload.get("type")
    options = payload.get("options")
    data = {
        "knowledge_id": knowledge_id,
        "type": qtype if qtype in ("choice", "output_predict") else "choice",
        "stem": str(payload.get("stem") or "").strip(),
        "options": [str(o) for o in options] if isinstance(options, list) else [],
        "answer": str(payload.get("answer") or "").strip(),
        "explanation": str(payload.get("explanation") or "").strip(),
        "difficulty": payload.get("difficulty") if payload.get("difficulty") in (1, 2, 3) else 2,
    }
    if payload.get("code"):
        data["code"] = str(payload["code"])

    # 质量闸门：题干或答案缺失 → 降级种子题库（契约 §5.3）
    if not data["stem"] or not data["answer"]:
        fallback = dict(mock.MOCK_GEN_QUESTIONS.get(knowledge_id, mock.MOCK_GEN_DEFAULT))
        fallback["knowledge_id"] = knowledge_id
        return fallback
    return data


# ---------- 判题 ----------

def grade(qid: str, answer: str, correct_answer: str = None, question: dict = None) -> dict:
    """判题。契约 v1.1：answer 是 grade_result JSON，先读 evaluated。

    出参：
        evaluated       bool    是否真的判出对错
        correct         bool?   evaluated=False 时为 None（不是答错）
        score           int?    evaluated=False 时为 None
        mastery         float?  判题后掌握度，前端直接展示、不重算
        mastery_before  float?  判题前掌握度
        compile_ok      bool?   代码题编译是否通过，choice 恒 None
        error_type      str?    判题异常类型（judge_timeout 等），正常时恒 None
        retryable       bool    未评估时是否可重试
        feedback/analysis  str  展示用文案
        mistake_written bool    恒 False——API 模式错题由前端回流

    注意 error_type 是「判题异常类型」，不是错题归因五类
    （概念混淆/审题不清/计算失误/方法选择错误/记忆偏差），两者不可混用。

    question（可选）：种子题库的题目对象，含 type / code / answer。
    真实模式把题型、代码、标准答案内联进判题请求，判题服务不依赖
    last_practice 会话上下文。返回不是可解析 JSON 时本地比对兜底。
    """
    if question is None:
        question = next((x for x in mock.QUESTIONS if x["id"] == qid), None) or {}
    if correct_answer is None:
        correct_answer = question.get("answer", "")

    def _norm_match(ans: str, ca: str, qtype: str = "choice") -> bool:
        """与判题服务同口径：choice 比对字母；output_predict 按空白分词。"""
        a, c = str(ans).strip(), str(ca).strip()
        if qtype != "output_predict":
            return a.upper().startswith(c.upper())
        return a.split() == c.split()

    if USE_MOCK:
        time.sleep(0.3)
        ok = _norm_match(answer, correct_answer, question.get("type", "choice"))
        return {
            "evaluated": True,
            "score": 100 if ok else 0,
            "correct": ok,
            "error_type": "无" if ok else "待分析",
            "mastery": None,
            "mastery_before": None,
            "compile_ok": None,
            "retryable": False,
            "feedback": "回答正确，思路清晰。" if ok else "回答有误，看看解析，然后去错题本归因。",
            "analysis": "",
            "mistake_written": False,
        }

    # 真实 Dify 调用：题目信息内联，判题服务不依赖会话上下文。
    # choice 内联标准答案本地比对字母；output_predict 内联完整代码，
    # 判题服务空输入实跑后按空白分词比对（不要在回复中回显标准答案）。
    qtype = question.get("type", "choice")
    prompt = f"【判题】题目编号：{qid}\n【题型】{qtype}"
    if qtype == "output_predict" and question.get("code"):
        prompt += f"\n【题目代码】\n{question['code']}"
    prompt += (
        f"\n【标准答案】{correct_answer}\n【学生作答】{answer}\n"
        "请判分并只输出一个 JSON 对象（type=grade_result、version=1），字段："
        "evaluated（true 或 false）/ correct / score（0-100）/ mastery / "
        "mastery_before / compile_ok / retryable / "
        "error_type（判题异常类型，正常时为 null）/ "
        "feedback（一句话点评）/ analysis（解析）。标准答案不要出现在回复中。"
    )
    resp = _dify_chat(prompt, conversation_id="", keep_session=False)
    payload = _extract_json(resp.get("answer", ""))

    if payload is None:
        # 兜底：本地比对，闭环不中断
        ca = correct_answer or ""
        ok = _norm_match(answer, ca, qtype)
        return {
            "evaluated": True,
            "score": 100 if ok else 0,
            "correct": ok,
            "error_type": "无" if ok else "待分析",
            "mastery": None,
            "mastery_before": None,
            "compile_ok": None,
            "retryable": False,
            "feedback": "回答正确，思路清晰。" if ok else "回答有误，看看解析，然后去错题本归因。",
            "analysis": "",
            "mistake_written": False,
        }

    # ---------- 契约 v1.1：answer 是 grade_result JSON，先读 evaluated ----------
    if "evaluated" in payload:
        if not payload.get("evaluated"):
            # 未评估（服务不可用/超时/沙箱异常/编译失败/多题拦截等）：
            # correct/score/mastery 一律 None——不是 0，不是答错，且零落库。
            return {
                "evaluated": False,
                "correct": None,
                "score": None,
                "mastery": None,
                "mastery_before": None,
                "compile_ok": payload.get("compile_ok"),
                "error_type": payload.get("error_type") or "not_evaluated",
                "retryable": bool(payload.get("retryable")),
                "feedback": str(payload.get("feedback") or "").strip(),
                "analysis": str(payload.get("analysis") or "").strip(),
                "mistake_written": False,
            }

        correct = payload.get("correct")
        correct = bool(correct) if isinstance(correct, bool) else None
        score = payload.get("score")
        if not isinstance(score, (int, float)):
            score = 100 if correct else 0
        m, mb = payload.get("mastery"), payload.get("mastery_before")
        return {
            "evaluated": True,
            "correct": correct,
            "score": int(score),
            "mastery": m if isinstance(m, (int, float)) else None,
            "mastery_before": mb if isinstance(mb, (int, float)) else None,
            "compile_ok": payload.get("compile_ok"),
            "error_type": None,        # v1.1：评估成功时恒为 null
            "retryable": False,
            "feedback": str(payload.get("feedback") or "").strip(),
            "analysis": str(payload.get("analysis") or "").strip(),
            "mistake_written": False,  # API 模式错题回流由前端负责
        }

    # ---------- 兼容旧版（无 evaluated 字段）----------
    correct = bool(payload.get("correct"))
    score = payload.get("score")
    if not isinstance(score, (int, float)):
        score = 100 if correct else 0
    error_type = str(payload.get("error_type") or "").strip()
    if error_type not in ("无",) + _ERROR_TYPES:
        error_type = "无" if correct else "待分析"
    mastery = payload.get("mastery")
    return {
        "evaluated": True,
        "score": int(score),
        "correct": correct,
        "error_type": error_type,
        "mastery": mastery if isinstance(mastery, (int, float)) else None,
        "mastery_before": None,
        "compile_ok": None,
        "retryable": False,
        "feedback": str(payload.get("feedback") or "").strip(),
        "analysis": str(payload.get("analysis") or "").strip(),
        "mistake_written": False,
    }


# ---------- 健康检查 ----------

def health() -> bool:
    """Dify 连通性探测（服务 API GET /parameters），供首页显示状态。"""
    if USE_MOCK:
        return False
    if not DIFY_API_KEY:
        return False
    try:
        r = requests.get(
            f"{DIFY_BASE_URL}/parameters",
            headers={"Authorization": f"Bearer {DIFY_API_KEY}"},
            timeout=5,
        )
        return r.status_code == 200
    except Exception:
        return False


# ============================================================
#  以下为与四号位 Dify 工作流对接的接口（学习报告 + 学习目标）
# ============================================================

# ---------- 学习报告 ----------

def fetch_learning_report() -> dict:
    """触发「学习报告」意图并解析 Dify 响应。

    取数路径（按四号位契约 v1）：
    1. 发送 "生成我的学习报告" 触发学习报告意图
    2. 获取 Dify 完整 answer
    3. JSON.parse(answer) 一次
    4. 检查 type == "learning_report" 且 version == 1
    5. 返回 { type, version, reply, report }

    空值处理：
    - 解析失败 → 抛异常
    - type/version 不匹配 → 返回 None
    """
    if USE_MOCK:
        return None  # 演示模式走本地模拟

    # 真实 Dify 调用
    resp = _dify_chat("生成我的学习报告", conversation_id="", keep_session=False)
    answer = resp.get("answer", "")

    # 尝试解析 JSON
    payload = _extract_json(answer)
    if payload is None:
        raise ValueError(f"学习报告响应不是有效 JSON：{answer[:200]}")

    if payload.get("type") != "learning_report":
        raise ValueError(f"响应 type 不是 learning_report：{payload.get('type')}")

    if payload.get("version") != 1:
        raise ValueError(f"不支持的报告版本：{payload.get('version')}")

    # report 字段应该是对象，不需要再次 JSON.parse
    report = payload.get("report")
    if not isinstance(report, dict):
        raise ValueError(f"report 字段不是对象：{type(report)}")

    return payload


def parse_report_response(answer: str) -> dict:
    """手动解析 Dify answer 中的学习报告（供外部调用）。
    返回解析后的 payload 对象，或 None（如果不是报告响应）。
    """
    payload = _extract_json(answer)
    if payload is None:
        return None
    if payload.get("type") != "learning_report" or payload.get("version") != 1:
        return None
    return payload


# ---------- 学习目标 ----------

# 契约 §2.4：状态由四号位工作流计算，前端不重算
_GOAL_STATUSES = ("未评估", "已达成", "已逾期", "进行中")


def _normalize_goal(g: dict, snapshot: dict = None) -> dict:
    """把目标对象规整为页面展示结构。

    真实模式绝不重算掌握度/状态：current_score / gap / status 优先取四号位
    给出的字段；缺省时按 knowledge_id 从学习报告 goals 快照补齐（快照中的
    状态是四号位已计算好的，仅做字段搬运）；仍缺省则回退「未评估」/ None。
    """
    kid = mock.normalize_kid(g.get("knowledge_id", ""))
    out = {
        "knowledge_id": kid,
        "target_score": g.get("target_score"),
        "deadline_ts": g.get("deadline_ts"),
        "created_ts": g.get("created_ts"),
        "current_score": g.get("current_score"),
        "gap": g.get("gap"),
        "status": g.get("status"),
    }
    snap = (snapshot or {}).get(kid) or {}
    for k in ("current_score", "gap", "status"):
        if out[k] is None and snap.get(k) is not None:
            out[k] = snap[k]
    if out["status"] not in _GOAL_STATUSES:
        out["status"] = "未评估"
    return out


def _report_goals_snapshot() -> dict:
    """取学习报告中的 goals 快照（含四号位计算好的 status/gap/current_score）。

    返回 {knowledge_id: goal}；获取失败返回 {}，不影响目标列表展示。
    """
    try:
        payload = fetch_learning_report()
    except Exception:
        return {}
    if not payload:
        return {}
    goals = payload.get("report", {}).get("goals", []) or []
    return {g.get("knowledge_id"): g for g in goals if g.get("knowledge_id")}


def get_learning_goals() -> list:
    """获取当前学习目标列表（页面展示结构）。

    演示模式：本地 SQLite + 本地掌握度模拟状态（演示闭环本身就是本地模拟）。
    真实模式：优先「查看我的学习目标」意图；字段不齐时用学习报告 goals 快照
    补齐（不重算）；工作流暂未提供该意图时，直接以报告快照为准。

    返回每项：knowledge_id / target_score / deadline_ts / created_ts /
              current_score / gap / status
    """
    if USE_MOCK:
        import state
        out = []
        for g in state.goals():
            item = _normalize_goal(g)
            cur = state.mastery(item["knowledge_id"])
            item["current_score"] = round(cur, 1) if cur is not None else None
            tgt = item["target_score"] or 80
            if item["current_score"] is None:
                item["status"] = "未评估"
                item["gap"] = None
            elif item["current_score"] >= tgt:
                item["status"] = "已达成"
                item["gap"] = 0.0
            else:
                # 演示模式不判断逾期（与报告页演示逻辑一致）
                item["status"] = "进行中"
                item["gap"] = round(tgt - item["current_score"], 1)
            out.append(item)
        return out

    # 真实模式：本地库是唯一数据源，有数据就以本地为准
    import state
    local_goals = state.goals()
    if local_goals:
        snapshot = _report_goals_snapshot()
        return [_normalize_goal(g, snapshot) for g in local_goals]

    # 本地为空时，再尝试「查看我的学习目标」意图
    raw_goals = None
    try:
        resp = _dify_chat("查看我的学习目标", conversation_id="", keep_session=False)
        payload = _extract_json(resp.get("answer", ""))
        if payload and payload.get("type") == "learning_goals":
            raw_goals = payload.get("goals", []) or []
    except Exception:
        raw_goals = None

    # 字段补齐快照（report.goals 由四号位计算 status/gap/current_score）
    snapshot = _report_goals_snapshot()

    if raw_goals is None:
        # 工作流暂未提供目标查询意图时，以报告快照为准（契约 §1.3：goals 即当前有效目标）
        return [_normalize_goal(g, None) for g in snapshot.values()]
    return [_normalize_goal(g, snapshot) for g in raw_goals]


def set_learning_goal(knowledge_id: str, target_score: int, deadline_ts: int) -> dict:
    """设置学习目标。

    演示模式：更新本地 SQLite（与 state.py 同步）。
    真实模式：发送自然语言触发 Dify「学习目标」意图。
    """
    knowledge_id = mock.normalize_kid(knowledge_id)
    if knowledge_id not in mock.KNOWLEDGE_POINTS:
        return {"ok": False, "error": f"知识点 {knowledge_id} 不在白名单中"}

    if USE_MOCK:
        import state
        state.set_goal(knowledge_id, target_score, deadline_ts)
        return {"ok": True}

    # 真实模式：用自然语言触发「学习目标」意图（日期转可读格式，便于工作流解析）
    try:
        deadline_str = datetime.fromtimestamp(int(deadline_ts)).strftime("%Y-%m-%d")
        msg = f"我要把{knowledge_id}学到{target_score}分，期限到{deadline_str}"
        resp = _dify_chat(msg, conversation_id="", keep_session=False)
        # 本地库是唯一数据源：Dify 确认后必须落库，否则「当前目标」读不到
        import state
        state.set_goal(knowledge_id, target_score, deadline_ts)
        return {"ok": True, "raw": resp}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def clear_learning_goal(knowledge_id: str) -> dict:
    """清除学习目标。"""
    if USE_MOCK:
        import state
        state.clear_goal(knowledge_id)
        return {"ok": True}

    try:
        msg = f"清除{knowledge_id}的学习目标"
        resp = _dify_chat(msg, conversation_id="", keep_session=False)
        import state
        state.clear_goal(knowledge_id)
        return {"ok": True, "raw": resp}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
