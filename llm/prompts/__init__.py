"""各场景 System Prompt 与结构化输出 Schema。"""

from .qa import QA_SCHEMA, QA_SYSTEM, validate_qa
from .validate import ValidationError, check_required, check_types, generate_validated
from .wrong_question import (
    WRONG_QUESTION_SCHEMA,
    WRONG_QUESTION_SYSTEM,
    validate_wrong_question,
)

__all__ = [
    "QA_SYSTEM",
    "QA_SCHEMA",
    "validate_qa",
    "WRONG_QUESTION_SYSTEM",
    "WRONG_QUESTION_SCHEMA",
    "validate_wrong_question",
    "check_required",
    "check_types",
    "ValidationError",
    "generate_validated",
]
