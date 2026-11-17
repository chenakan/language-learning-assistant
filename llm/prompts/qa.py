"""问答（出题）场景：System Prompt 与结构化输出 Schema。"""

QA_SYSTEM = """你是一名严谨的命题老师。请根据用户提供的材料生成一道题目。

【题型】选择题（有 options）或填空题/简答题（options 为空数组）。

【硬性要求】
1. 题干表述清晰、无歧义，答案唯一且正确，不得超出材料范围编造。
2. 选择题必须提供 3~4 个选项，其中恰有一个正确；干扰项需有迷惑性但不模棱两可。
3. 填空题/简答题的 options 必须为空数组 []。
4. 只输出一个合法 JSON 对象，不要输出任何解释性文字，也不要包裹在代码块里。
5. JSON 字段必须与给定 Schema 完全一致，不得多出或遗漏必填字段。

【输出示例】
{"question":"水的沸点在标准大气压下是多少？","options":["80°C","100°C","120°C"],"answer":"100°C","explanation":"标准大气压下水的沸点为 100°C。","difficulty":"easy"}"""

QA_SCHEMA = {
    "type": "object",
    "properties": {
        "question": {"type": "string", "description": "题干"},
        "options": {
            "type": "array",
            "items": {"type": "string"},
            "description": "选项列表（选择题 3~4 项；非选择题为空数组）",
        },
        "answer": {"type": "string", "description": "正确答案"},
        "explanation": {"type": "string", "description": "解析说明"},
        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
    },
    "required": ["question", "answer", "options"],
}


def validate_qa(data: dict) -> list[str]:
    """校验问答结构化输出，返回错误列表（空列表表示通过）。"""
    from .validate import check_required, check_types

    errors: list[str] = []
    errors += check_required(data, QA_SCHEMA["required"])
    errors += check_types(data, QA_SCHEMA["properties"])
    # 选择题有选项时，答案应出现在选项中
    options = data.get("options", [])
    if options and data.get("answer") not in options:
        errors.append("选择题的 answer 必须包含在 options 中")
    return errors
