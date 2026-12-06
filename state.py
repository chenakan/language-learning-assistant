"""本地状态：错题本 / 练习记录 / 掌握度 / 连击 / 成就 / 学习目标。

高级版：SQLite 持久化（实施方案 §0.1「数据存在本地数据库里」），
运行库落在 app/data/xiaoyi.db（该目录在 .gitignore 中忽略，不进仓库），跨会话保留；
题库在仓库根 data/question_reviewed_86.json（提交进仓库）。真实后端就绪后由 /api/report 提供。

闭环（评分核心，答辩可讲）：
    做错 → 自动回流错题本 → 计入一次错误作答 → 掌握度下降 → 报告雷达图变化

掌握度公式（团队 v1.1 定稿口径）：
    掌握度 = 时间衰减加权正确率 × 100
    权重 w = 0.5 ^ (距今天数 ÷ 7)，即每 7 天权重减半，越新越重要
    无记录的知识点标「未评估」
    真实模式下掌握度由四号位工作流计算并随判题/报告返回，前端只解析展示、零重算

学习目标（新增，与四号位对接）：
    - 演示模式：SQLite 本地存储 + api.py 内存缓存
    - 真实模式：Dify 会话变量 learning_goals（通过对话触发）
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

import streamlit as st

import mock

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DATA_DIR, "xiaoyi.db")   # 默认学生库（兼容旧代码）

# ---------- 多学生隔离 ----------
# 每个学号一个独立 SQLite 文件：data/xiaoyi_<学号>.db
# 不填学号时用默认库 data/xiaoyi.db（演示画像）
_student_id = ""
_db_file = "xiaoyi.db"
_META_FILE = "meta.db"


def _safe_name(sid: str) -> str:
    """学号转文件名：只保留字母数字下划线短横，避免路径注入。"""
    keep = "".join(ch for ch in (sid or "") if ch.isalnum() or ch in "-_")
    return keep[:32] or "default"


def _path() -> str:
    return os.path.join(DATA_DIR, _db_file)


def _meta_conn():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(os.path.join(DATA_DIR, _META_FILE))
    conn.execute("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)")
    return conn


def current_student() -> str:
    """当前学号（空串表示默认演示账号）。"""
    return _student_id


def set_student(sid: str) -> None:
    """切换学生：换一个库文件，实现按人隔离。"""
    global _student_id, _db_file
    sid = (sid or "").strip()
    if sid == _student_id:
        return
    _student_id = sid
    _db_file = "xiaoyi.db" if not sid else f"xiaoyi_{_safe_name(sid)}.db"
    try:
        conn = _meta_conn()
        conn.execute("INSERT INTO kv(k,v) VALUES('student_id',?) "
                     "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (sid,))
        conn.commit()
        conn.close()
    except Exception:
        pass


def _restore_student() -> None:
    """启动时从 meta.db 恢复上次使用的学号（关掉浏览器再打开还在）。"""
    global _student_id, _db_file
    try:
        conn = _meta_conn()
        row = conn.execute("SELECT v FROM kv WHERE k='student_id'").fetchone()
        conn.close()
        sid = (row[0] if row else "") or ""
    except Exception:
        sid = ""
    _student_id = sid
    _db_file = "xiaoyi.db" if not sid else f"xiaoyi_{_safe_name(sid)}.db"


def kv_get(key: str, default=None):
    """通用 kv 读取（存在当前学生的库里）。"""
    try:
        with _db() as c:
            row = c.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        return row["v"] if row else default
    except Exception:
        return default


def kv_set(key: str, value) -> None:
    """通用 kv 写入（存在当前学生的库里）。"""
    try:
        with _db() as c:
            c.execute("INSERT INTO kv(k,v) VALUES(?,?) "
                      "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (key, str(value)))
    except Exception:
        pass


def kv_del(key: str) -> None:
    try:
        with _db() as c:
            c.execute("DELETE FROM kv WHERE k=?", (key,))
    except Exception:
        pass

@contextmanager
def _db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now() -> str:
    return datetime.now().strftime("%m-%d %H:%M")


def _today() -> str:
    return datetime.now().strftime("%m-%d")


def _parse_ts(s) -> float:
    """answered_at 转时间戳。兼容 "%Y-%m-%d %H:%M:%S"、"%Y-%m-%d %H:%M"、
    "%m-%d %H:%M" 与 "%m-%d"；无年份时补当年，落在未来则回退上一年。"""
    s = str(s or "").strip()
    now = datetime.now()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%m-%d %H:%M", "%m-%d"):
        try:
            dt = datetime.strptime(s, fmt)
        except ValueError:
            continue
        if "%Y" not in fmt:
            dt = dt.replace(year=now.year)
            if dt > now:
                dt = dt.replace(year=now.year - 1)
        return dt.timestamp()
    return 0.0


def init() -> None:
    """每个页面开头调用一次：恢复学号、建表，默认库空则灌入演示数据。"""
    _restore_student()
    with _db() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS mistakes(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT, my_answer TEXT, correct_answer TEXT,
                reason TEXT, knowledge_id TEXT, error_type TEXT,
                explanation TEXT, created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS practice(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id TEXT, knowledge_id TEXT,
                is_correct INTEGER, answered_at TEXT
            );
            CREATE TABLE IF NOT EXISTS mastery_log(
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, overall REAL
            );
            CREATE TABLE IF NOT EXISTS goals(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id TEXT UNIQUE,
                target_score INTEGER,
                deadline_ts INTEGER,
                created_ts INTEGER
            );
            CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
            """
        )
        # 兼容旧库：v1.1 回流错题需要 explanation 列
        try:
            c.execute("ALTER TABLE mistakes ADD COLUMN explanation TEXT")
        except sqlite3.OperationalError:
            pass
        demo = _db_file == "xiaoyi.db"   # 指定学号时用干净库，避免串演示数据
        if demo and c.execute("SELECT COUNT(*) FROM mistakes").fetchone()[0] == 0:
            for m in mock.DEMO_MISTAKES:
                c.execute(
                    "INSERT INTO mistakes(question,my_answer,correct_answer,reason,"
                    "knowledge_id,error_type,created_at) VALUES(?,?,?,?,?,?,?)",
                    (m["question"], m["my_answer"], m["correct_answer"], m["reason"],
                     m["knowledge_id"], m.get("error_type", "待分析"), m["created_at"]),
                )
        if demo and c.execute("SELECT COUNT(*) FROM practice").fetchone()[0] == 0:
            for r in mock.DEMO_PRACTICE_RECORDS:
                c.execute(
                    "INSERT INTO practice(question_id,knowledge_id,is_correct,answered_at)"
                    " VALUES(?,?,?,?)",
                    (r["question_id"], r["knowledge_id"], int(r["is_correct"]),
                     r["answered_at"]),
                )
        if demo and c.execute("SELECT COUNT(*) FROM mastery_log").fetchone()[0] == 0:
            for t in mock.DEMO_TREND:
                c.execute("INSERT INTO mastery_log(ts,overall) VALUES(?,?)",
                          (t["日期"], t["总体掌握度"]))
        if demo and c.execute("SELECT COUNT(*) FROM goals").fetchone()[0] == 0:
            for g in mock.DEMO_GOALS:
                c.execute(
                    "INSERT INTO goals(knowledge_id,target_score,deadline_ts,created_ts)"
                    " VALUES(?,?,?,?)",
                    (g["knowledge_id"], g["target_score"], g["deadline_ts"], g["created_ts"]),
                )


def reset_demo() -> None:
    """清空所有数据并重灌演示画像（页面上「重置演示数据」按钮调用）。"""
    with _db() as c:
        for t in ("mistakes", "practice", "mastery_log", "goals", "kv"):
            c.execute(f"DELETE FROM {t}")
    init()


# ---------- 读取 ----------

def mistakes() -> list:
    with _db() as c:
        rows = c.execute(
            "SELECT * FROM mistakes ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def records() -> list:
    with _db() as c:
        rows = c.execute(
            "SELECT * FROM practice ORDER BY id ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def trend() -> list:
    """每日取最后一条，形成趋势序列。"""
    with _db() as c:
        rows = c.execute(
            "SELECT ts, overall FROM mastery_log ORDER BY id ASC"
        ).fetchall()
    daily = {}
    for r in rows:
        day = str(r["ts"])[:5]
        daily[day] = r["overall"]
    return [{"日期": d, "总体掌握度": v} for d, v in daily.items()]


def goals() -> list:
    """获取本地存储的学习目标（演示模式）。"""
    with _db() as c:
        rows = c.execute(
            "SELECT * FROM goals ORDER BY created_ts DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def kp_name(knowledge_id: str) -> str:
    kp = mock.KNOWLEDGE_POINTS.get(knowledge_id)
    return f'{kp["name"]}（{kp["chapter"]}）' if kp else "未归类"


def chapter_of(knowledge_id: str) -> str:
    kp = mock.KNOWLEDGE_POINTS.get(knowledge_id)
    return kp["chapter"] if kp else "未归类"


# ---------- 写入 ----------

def add_mistake(question: str, my_answer: str, correct_answer: str,
                reason: str, knowledge_id: str, error_type: str = None,
                count_as_wrong: bool = True, explanation: str = "") -> None:
    """录入错题。

    count_as_wrong=True（默认）：同时补一条错误作答记录，掌握度随之变化
    ——手动录错题时用这个，界面提示"已计入掌握度"才对得上。
    count_as_wrong=False：调用方已经记过作答（如练习页判错自动回流），
    避免一次判错扣两回。

    explanation：题目解析，练习判错自动回流时带上，方便错题本里回看。
    """
    if error_type is None:
        error_type = mock.error_type_of(reason)
    with _db() as c:
        c.execute(
            "INSERT INTO mistakes(question,my_answer,correct_answer,reason,"
            "knowledge_id,error_type,explanation,created_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (question, my_answer, correct_answer, reason, knowledge_id,
             error_type, explanation, _now()),
        )
    if count_as_wrong:
        add_practice(f"manual_{knowledge_id}_{_now()}", knowledge_id, False)


def add_practice(question_id: str, knowledge_id: str, is_correct: bool) -> None:
    with _db() as c:
        c.execute(
            "INSERT INTO practice(question_id,knowledge_id,is_correct,answered_at)"
            " VALUES(?,?,?,?)",
            (question_id, knowledge_id, int(is_correct), _now()),
        )
        c.execute("INSERT INTO mastery_log(ts,overall) VALUES(?,?)",
                  (_today(), overall_mastery()))


def set_goal(knowledge_id: str, target_score: int, deadline_ts: int) -> None:
    """设置/更新学习目标。同一知识点会覆盖旧目标。"""
    with _db() as c:
        c.execute(
            "INSERT INTO goals(knowledge_id,target_score,deadline_ts,created_ts)"
            " VALUES(?,?,?,?)"
            " ON CONFLICT(knowledge_id) DO UPDATE SET"
            " target_score=excluded.target_score,"
            " deadline_ts=excluded.deadline_ts,"
            " created_ts=excluded.created_ts",
            (knowledge_id, target_score, deadline_ts, int(datetime.now().timestamp())),
        )


def clear_goal(knowledge_id: str) -> None:
    """清除学习目标。"""
    with _db() as c:
        c.execute("DELETE FROM goals WHERE knowledge_id=?", (knowledge_id,))


# ---------- 连击 ----------

def get_streak() -> int:
    with _db() as c:
        row = c.execute("SELECT v FROM kv WHERE k='streak'").fetchone()
    return int(row["v"]) if row else 0


def set_streak(v: int) -> None:
    with _db() as c:
        c.execute("INSERT INTO kv(k,v) VALUES('streak',?) "
                  "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(v),))


# ---------- 掌握度 ----------

def mastery(knowledge_id: str):
    """单知识点掌握度 = 时间衰减加权正确率 × 100，无记录返回 None（未评估）。

    权重 w = 0.5 ^ (距今天数 ÷ 7)，即每 7 天权重减半、越新越重要，
    与四号位工作流 v1.1 定稿口径一致。真实模式下报告页直接用工作流
    返回的 mastery，本函数仅演示模式本地兜底，保证两种模式数字口径相同。
    """
    with _db() as c:
        rows = c.execute(
            "SELECT is_correct, answered_at FROM practice WHERE knowledge_id=?",
            (knowledge_id,),
        ).fetchall()
    if not rows:
        return None
    now_ts = datetime.now().timestamp()
    num = den = 0.0
    for r in rows:
        ts = _parse_ts(r["answered_at"])
        if ts <= 0:
            continue
        age_days = max(0.0, (now_ts - ts) / 86400.0)
        w = 0.5 ** (age_days / 7.0)
        den += w
        if r["is_correct"]:
            num += w
    if den <= 0:
        return None
    return round(num / den * 100, 1)


def overall_mastery():
    vals = [mastery(k) for k in mock.KNOWLEDGE_IDS]
    vals = [v for v in vals if v is not None]
    return round(sum(vals) / len(vals)) if vals else None


def chapter_mastery() -> dict:
    """按七章聚合（雷达图用），无记录章节为 None。"""
    out = {}
    for chapter, kids in mock.CHAPTERS.items():
        vals = [mastery(k) for k in kids]
        vals = [v for v in vals if v is not None]
        out[chapter] = round(sum(vals) / len(vals)) if vals else None
    return out


def weak_points(n: int = 3):
    """掌握度最低的 n 个知识点（排除未评估），练习页推荐用。"""
    scored = [(k, mastery(k)) for k in mock.KNOWLEDGE_IDS]
    scored = [(k, v) for k, v in scored if v is not None]
    scored.sort(key=lambda x: x[1])
    return scored[:n]


# ---------- 成就 ----------

def achievements() -> list:
    """返回 [(图标, 名称, 说明, 是否解锁)]。"""
    recs = records()
    ms = mistakes()
    streak = get_streak()
    best = max((mastery(k) or 0 for k in mock.KNOWLEDGE_IDS), default=0)
    chapters_done = {chapter_of(r["knowledge_id"]) for r in recs} - {"未归类"}
    defs = [
        ("🎯", "首战告捷", "完成第一道练习", len(recs) >= 1),
        ("🔥", "三连击", "连续答对 3 题", streak >= 3),
        ("📕", "错题猎人", "错题本收录 5 条", len(ms) >= 5),
        ("💪", "刻意练习", "累计作答 20 题", len(recs) >= 20),
        ("🧠", "补短板", "任一知识点掌握度 ≥ 80", best >= 80),
        ("📚", "全章覆盖", "七章都有作答记录",
         len(chapters_done & set(mock.CHAPTERS)) >= 7),
    ]
    return defs


# ---------- 判题（演示模式，真实模式走 /api/grade） ----------

def judge(question: dict, user_answer: str):
    """返回 (is_correct, score)。choice 按字母精确匹配；output_predict 按文本比对。"""
    qtype = question.get("type", "choice")
    ans = str(question.get("answer", ""))
    if qtype == "choice":
        ok = user_answer.strip().upper().startswith(ans.strip().upper())
    else:
        # 按空白分词比对（与判题服务口径一致）：
        # "3 1" 不等于 "31"，"10" 不等于 "1"；换行与空格统一当分隔符
        ok = str(user_answer).split() == str(ans).split()
    return ok, 100 if ok else 0
