"""结构化输出校验：通用字段/类型检查 + 校验失败重试。

供 qa / wrong_question 等场景复用，也可被上层生成流程调用。
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from ..client import LLMClient

logger = logging.getLogger(__name__)


def check_required(data: dict, required: list[str]) -> list[str]:
    """检查必填字段是否齐全。"""
    return [f"缺少必填字段: {f}" for f in required if f not in data]


def check_types(data: dict, properties: dict[str, dict]) -> list[str]:
    """按 Schema properties 做基础类型检查。"""
    errors: list[str] = []
    type_map = {"string": str, "array": list, "object": dict, "number": (int, float), "boolean": bool}
    for key, spec in properties.items():
        if key not in data:
            continue
        expected = spec.get("type")
        if expected not in type_map:
            continue
        if not isinstance(data[key], type_map[expected]):
            errors.append(f"字段 {key} 类型错误，期望 {expected}")
        # 枚举校验
        if "enum" in spec and data[key] not in spec["enum"]:
            errors.append(f"字段 {key} 取值非法，应在 {spec['enum']} 中")
    return errors


class ValidationError(Exception):
    """校验失败异常，携带错误明细。"""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def generate_validated(
    client: LLMClient,
    prompt: str,
    system: str,
    validator: Callable[[dict], list[str]],
    *,
    max_retries: int = 2,
    **kwargs: Any,
) -> dict:
    """生成结构化输出并校验，失败时自动重试。

    :param validator: 接收 dict，返回错误列表（空表示通过）
    :param max_retries: 校验失败后的最大重试次数
    """
    last_errors: list[str] = []
    for attempt in range(max_retries + 1):
        data = client.chat_json(prompt, system=system, **kwargs)
        if not isinstance(data, dict):
            data = {}  # 非对象一律判为失败
        errors = validator(data)
        if not errors:
            return data
        last_errors = errors
        logger.warning("第 %d 次校验失败: %s", attempt + 1, errors)
        # 重试时把错误反馈给模型，引导修正
        prompt = f"{prompt}\n\n上次输出校验未通过：{errors}。请修正后重新输出。"
    raise ValidationError(last_errors)


__all__ = [
    "check_required",
    "check_types",
    "ValidationError",
    "generate_validated",
]
