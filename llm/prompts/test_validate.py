"""校验逻辑自测：不依赖网络，验证 qa / wrong_question 校验器。

用法：python -m llm.prompts.test_validate
"""

from __future__ import annotations

import sys

# Windows GBK 控制台打印中文/符号会抛 UnicodeEncodeError，统一用 UTF-8 输出。
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (ValueError, OSError):
        pass

from .qa import validate_qa
from .wrong_question import validate_wrong_question


def main() -> None:
    # 合法问答
    ok_qa = {
        "question": "水的沸点是多少？",
        "options": ["80°C", "100°C", "120°C"],
        "answer": "100°C",
        "explanation": "标准大气压下为 100°C。",
        "difficulty": "easy",
    }
    assert validate_qa(ok_qa) == [], f"合法问答被误判: {validate_qa(ok_qa)}"

    # 非法问答：答案不在选项里 + difficulty 非法
    bad_qa = {
        "question": "水的沸点是多少？",
        "options": ["80°C", "100°C"],
        "answer": "120°C",
        "difficulty": "超难",
    }
    bad_qa_errs = validate_qa(bad_qa)
    assert bad_qa_errs, "非法问答未报错"
    print("qa 校验非法示例错误:", bad_qa_errs)

    # 合法错题
    ok_wq = {
        "question": "若 2x+3=7，求 x。",
        "wrong_answer": "1",
        "correct_answer": "2",
        "knowledge_point": "一元一次方程",
    }
    assert validate_wrong_question(ok_wq) == [], f"合法错题被误判: {validate_wrong_question(ok_wq)}"

    # 非法错题：缺少必填 knowledge_point
    bad_wq = {"question": "1+1=?", "wrong_answer": "3"}
    bad_wq_errs = validate_wrong_question(bad_wq)
    assert bad_wq_errs, "非法错题未报错"
    print("wrong_question 校验非法示例错误:", bad_wq_errs)

    print("全部校验自测通过 [PASS]")


if __name__ == "__main__":
    main()
