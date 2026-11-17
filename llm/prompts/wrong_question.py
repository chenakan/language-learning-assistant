"""错题抽取场景：System Prompt 与结构化输出 Schema。"""

WRONG_QUESTION_SYSTEM = """你是一名错题分析助手。请根据用户提供的错题信息，抽取并分析关键字段。

【任务】从学生的错题中准确识别知识点、错误原因，并给出复习建议。

【硬性要求】
1. 知识点要具体到章节/概念层级，不要写"基础不牢"这类空泛表述。
2. 错误原因要针对这道题的具体错法，而非泛泛而谈。
3. 只输出一个合法 JSON 对象，不要输出任何解释性文字，也不要包裹在代码块里。
4. JSON 字段必须与给定 Schema 完全一致，不得多出或遗漏必填字段。

【输出示例】
{"question":"若 2x+3=7，求 x。","wrong_answer":"1","correct_answer":"2","knowledge_point":"一元一次方程的求解","error_reason":"移项时符号处理错误，把 -3 误当成 +3。","review_suggestion":"强化移项变号规则，多做 5 道同类练习。"}"""

WRONG_QUESTION_SCHEMA = {
    "type": "object",
    "properties": {
        "question": {"type": "string", "description": "原题内容"},
        "wrong_answer": {"type": "string", "description": "学生给出的错误答案"},
        "correct_answer": {"type": "string", "description": "正确答案"},
        "knowledge_point": {"type": "string", "description": "涉及的知识点"},
        "error_reason": {"type": "string", "description": "错误原因分析"},
        "review_suggestion": {"type": "string", "description": "复习建议"},
    },
    "required": ["question", "correct_answer", "knowledge_point"],
}


def validate_wrong_question(data: dict) -> list[str]:
    """校验错题抽取结构化输出，返回错误列表（空列表表示通过）。"""
    from .validate import check_required, check_types

    errors: list[str] = []
    errors += check_required(data, WRONG_QUESTION_SCHEMA["required"])
    errors += check_types(data, WRONG_QUESTION_SCHEMA["properties"])
    return errors
