"""题库兜底：降级链的最后一级，不依赖模型。

当云端与本地模型都失败时，从本地题库做精确匹配返回结果。
作为 `Backend.FALLBACK` 使用，永远不应抛错（除非完全无匹配）。
"""

from __future__ import annotations

import json
from typing import Any, Optional


class QuestionBank:
    """一个极简本地题库，按「问题 → 答案」精确匹配。

    实际项目可替换为数据库 / 文件加载，这里用内存 dict 演示。
    """

    def __init__(self, bank: Optional[dict[str, Any]] = None) -> None:
        self._bank: dict[str, Any] = bank or {}
        if not self._bank:
            self._load_default()

    def _load_default(self) -> None:
        """加载内置示例题库。"""
        self._bank = {
            "水的沸点": "100°C（标准大气压下）",
            "光速在真空中的值": "约 300000 km/s",
            "1+1": "2",
        }

    def answer(self, prompt: str) -> str:
        """精确匹配 prompt 中是否包含题库关键词，返回兜底答案。

        找不到时返回一个明确标识，供上层判断。
        """
        for key, val in self._bank.items():
            if key in prompt:
                return val
        return ""  # 空串表示未命中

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
