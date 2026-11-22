"""统一接口层（五号位 · 与四号位 Dify 工作流对接版）。

约定：
- 环境变量 USE_MOCK=1 时全部返回假数据，页面不依赖后端即可演示完整闭环。
- Dify 就绪后，把 USE_MOCK 设为 0、DIFY_API_KEY / DIFY_BASE_URL 配好即可。
- 字段与 docs/interface-contract.md 及四号位数据契约保持一致。

五号位核心职责：
1. 解析 Dify 对话响应中的 JSON（学习报告、学习目标等）
2. 展示数据，不重复计算掌握度
3. 处理 null、空数组、时间戳、空值等边界
"""

import json
import os
import time
from datetime import datetime

import requests

import mock

# ---------- 配置 ----------
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
DIFY_BASE_URL = os.getenv("DIFY_BASE_URL", "http://localhost/v1")
DIFY_API_KEY = os.getenv("DIFY_API_KEY", "")
DIFY_USER = os.getenv("DIFY_USER", "student-demo")
USE_MOCK = os.getenv("USE_MOCK", "1") == "1"
TIMEOUT = int(os.getenv("API_TIMEOUT", "60"))

# 学科护栏：C 语言之外的问题拒答（演示模式模拟编排的「超范围」分支）
_OUT_OF_SCOPE = ("情书", "数学题", "物理", "化学", "英语语法", "股票", "基金",
                 "写诗", "游戏", "python", "java", "javascript", "聊天")

# 会话状态（演示模式用内存，真实模式依赖 Dify 会话变量）
_learning_goals = []  # 演示模式下的学习目标缓存


# ---------- 内部工具 ----------

def _post(path: str, payload: dict) -> dict:
    resp = requests.post(f"{API_BASE_URL}{path}", json=payload, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def _dify_chat(message: str, inputs: dict = None, conversation_id: str = "") -> dict:
    """调用 Dify 对话 API（阻塞模式，等完整响应后返回）。
    返回：{ answer, conversation_id, ... }
    """
    headers = {"Authorization": f"Bearer {DIFY_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "inputs": inputs or {},
        "query": message,
        "response_mode": "blocking",
        "conversation_id": conversation_id,
        "user": DIFY_USER,
    }
    resp = requests.post(
        f"{DIFY_BASE_URL}/chat-messages",
        headers=headers,
        json=payload,
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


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


# ---------- 知识点问答 ----------

def chat(question: str) -> dict:
    """知识点问答（RAG + 引用）。出参：answer / citations / latency_ms / model"""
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
    return _post("/api/chat", {"question": question})


# ---------- 错题抽取 ----------

def extract_mistake(text: str) -> dict:
    """错题抽取（Mistake 结构，与编排层一致）。
    出参：question / my_answer / correct_answer / reason / knowledge_id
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
    return _post("/api/analyze_mistake", {"text": text})


# ---------- AI 出题 ----------

def generate_question(knowledge_id: str) -> dict:
    """AI 出题（与 智能体层「出题助手」编排一致）。
    出参：knowledge_id / type / stem / options / answer / explanation / difficulty
    """
    if USE_MOCK:
        time.sleep(0.6)
        data = dict(mock.MOCK_GEN_QUESTIONS.get(knowledge_id, mock.MOCK_GEN_DEFAULT))
        data["knowledge_id"] = knowledge_id
        return data
    return _post("/api/generate_question", {"knowledge_id": knowledge_id})


# ---------- 判题 ----------

def grade(qid: str, answer: str, correct_answer: str = None) -> dict:
    """判题。出参：score / correct / error_type / mastery / feedback / analysis
    演示模式：若前端提供 correct_answer 则本地比对；否则查种子题库。
    """
    if USE_MOCK:
        time.sleep(0.3)
        if correct_answer is None:
            q = next((x for x in mock.QUESTIONS if x["id"] == qid), None)
            correct_answer = q["answer"] if q else ""
        ok = str(answer).strip().upper().startswith(str(correct_answer).strip().upper())
        return {
            "score": 100 if ok else 0,
            "correct": ok,
            "error_type": "无" if ok else "待分析",
            "mastery": None,
            "feedback": "回答正确，思路清晰。" if ok else "回答有误，看看解析，然后去错题本归因。",
            "analysis": "",
        }
    return _post("/api/grade", {"qid": qid, "answer": answer})


# ---------- 健康检查 ----------

def health() -> bool:
    """后端连通性探测，供首页显示状态。"""
    if USE_MOCK:
        return False
    try:
        r = requests.get(f"{API_BASE_URL}/health", timeout=3)
        return r.status_code == 200
    except Exception:
        return False


# ============================================================
#  以下为与四号位 Dify 工作流对接的新增接口（学习报告 + 学习目标）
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
    resp = _dify_chat("生成我的学习报告")
    answer = resp.get("answer", "")

    # 尝试解析 JSON
    payload = _safe_json_loads(answer)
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
    payload = _safe_json_loads(answer)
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
    kid = g.get("knowledge_id", "")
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

    # 真实模式：先尝试「查看我的学习目标」意图
    raw_goals = None
    try:
        resp = _dify_chat("查看我的学习目标")
        payload = _safe_json_loads(resp.get("answer", ""))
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
        resp = _dify_chat(msg)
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
        resp = _dify_chat(msg)
        return {"ok": True, "raw": resp}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
