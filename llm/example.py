"""示例：演示 backend 切换与结构化输出。"""

from llm.client import Backend, LLMClient
from llm.prompts.qa import QA_SCHEMA, QA_SYSTEM


def main() -> None:
    # 1) 云端调用
    cloud = LLMClient(backend=Backend.CLOUD)
    print("云端:", cloud.chat("你好，用一句话介绍你自己"))

    # 2) 本地调用（需 Ollama 已启动，D4 任务）
    local = LLMClient(backend=Backend.LOCAL)
    print("本地:", local.chat("你好，用一句话介绍你自己"))

    # 3) 结构化输出（含 JSON 提取兜底）
    schema_hint = f"输出 JSON，字段：{list(QA_SCHEMA['properties'].keys())}"
    data = cloud.chat_json(
        "以『水的沸点是多少』出一道单选题",
        system=QA_SYSTEM + "\n" + schema_hint,
    )
    print("结构化输出:", data)


if __name__ == "__main__":
    main()
