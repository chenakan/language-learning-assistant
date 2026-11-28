"""题库兜底：降级链的最后一级，不依赖模型。

当云端与本地模型都失败时，从本地真实 C 语言题库做匹配返回结果。
作为 `Backend.FALLBACK` 使用，永远不应抛错（除非完全无匹配）。

题库来源：`data/question_reviewed_86.json`（二号位 chenakan 整理的 86 道 review 题，
覆盖 43 个标准知识点 ID，schema 见 docs/position4_agent_judge.md「二号位手写编程题题库契约」）。
"""

from __future__ import annotations

import json
import os
from typing import Any, Optional

# 默认题库文件（相对仓库根目录）
_DEFAULT_BANK_PATH = os.path.join("data", "question_reviewed_86.json")


def _resolve_bank_path(path: str) -> str:
    """把相对路径解析为绝对路径，优先仓库根、其次本文件所在目录向上回溯。"""
    if os.path.isabs(path):
        return path
    # 从本文件向上找仓库根（含 data/ 目录的那一层）
    cur = os.path.dirname(os.path.abspath(__file__))
    for _ in range(4):
        candidate = os.path.join(cur, path)
        if os.path.exists(candidate):
            return candidate
        cur = os.path.dirname(cur)
    # 兜底：按当前工作目录解析
    return os.path.abspath(path)


class QuestionBank:
    """本地 C 语言题库兜底，按题干关键词匹配真实题目。

    实际项目可替换为数据库，这里从 JSON 文件加载（默认 data/question_reviewed_86.json）。
    """

    def __init__(
        self,
        bank: Optional[dict[str, Any]] = None,
        path: Optional[str] = None,
    ) -> None:
        # 显式传入的 dict 优先（便于测试注入）；否则从文件加载。
        self._bank: dict[str, Any] = bank or {}
        if not self._bank:
            self._load_file(path)

    def _load_file(self, path: Optional[str]) -> None:
        """从 JSON 题库文件加载真实 C 题目。

        题目结构（选择题 / 编程题）：
            knowledge_id, type, stem, code, options, answer, explanation,
            difficulty, reviewer（编程题另有 ref_code / cases）。
        """
        resolved = _resolve_bank_path(path or _DEFAULT_BANK_PATH)
        try:
            with open(resolved, "r", encoding="utf-8") as f:
                questions = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            # 题库缺失或损坏时降级为空题库，未命中仍走「暂时无法作答」，
            # 不因此破坏降级链本身（兜底永远不应抛错）。
            self._bank = {}
            self._load_error = f"题库加载失败: {e}"
            return

        self._load_error = ""
        self._bank = {}
        for q in questions:
            stem = q.get("stem", "")
            if not stem:
                continue
            # 用题干作为匹配键，值保留完整题目，便于按需取 answer / explanation。
            self._bank[stem] = q

    @property
    def load_error(self) -> str:
        """题库加载是否失败（空串表示加载正常）。"""
        return getattr(self, "_load_error", "")

    def answer(self, prompt: str) -> str:
        """匹配 prompt 中是否包含某道题的关键信息，返回兜底答案。

        选择题：命中题干关键词 → 返回「答案 + 解析」。
        编程题：无法靠文本兜底（需运行代码），命中时仅返回解析 + 提示。

        找不到时返回空串（表示未命中），由上层判断并返回「暂时无法作答」。
        """
        for stem, q in self._bank.items():
            if stem in prompt or (stem and prompt and prompt in stem):
                return self._format_answer(q)
        return ""  # 空串表示未命中

    @staticmethod
    def _format_answer(q: dict[str, Any]) -> str:
        """把一条结构化题目格式化为可读的兜底答复文本。"""
        q_type = q.get("type", "choice")
        explanation = q.get("explanation", "").strip()
        if q_type == "programming":
            # 编程题需要运行 ref_code/cases 才能判对错，无法靠文本兜底，
            # 只返回解析作为参考，并提示需要提交代码实判。
            return (explanation or "该题需提交代码实判。") + "（编程题需提交代码由判题服务判定。）"

        answer = q.get("answer", "").strip()
        options = q.get("options") or []
        if options:
            options_text = "；".join(o for o in options if isinstance(o, str))
            base = f"正确答案：{answer}（{options_text}）"
        else:
            base = f"正确答案：{answer}"
        if explanation:
            base += f"。解析：{explanation}"
        return base

    def answer_json(self, prompt: str, system: Optional[str] = None) -> dict[str, Any]:
        """以结构化形式返回兜底结果，便于 chat_json 消费。"""
        ans = self.answer(prompt)
        return {
            "question": prompt,
            "answer": ans,
            "source": "question_bank",
            "matched": bool(ans),
        }

    def to_json_string(self, prompt: str) -> str:
        return json.dumps(self.answer_json(prompt), ensure_ascii=False)


# 全局默认题库实例
_default_bank = QuestionBank()


def get_default_bank() -> QuestionBank:
    return _default_bank
