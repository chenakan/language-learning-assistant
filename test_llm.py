# -*- coding: utf-8 -*-
"""
test_llm.py — 验证大模型调用是否打通
支持两种后端：云端 API（cloud）和本地 Ollama（local），由 .env 里的 LLM_BACKEND 决定。

用法：
    1. 先装依赖：pip install openai python-dotenv
    2. 改 .env 里的 LLM_BACKEND = cloud 或 local
    3. 运行：python test_llm.py
    看到 AI 回答即成功。
"""
import os
from dotenv import load_dotenv
from openai import OpenAI

# 读取项目根目录的 .env 配置
load_dotenv()

backend = os.getenv("LLM_BACKEND", "cloud").lower()

# 根据后端选择 base_url / api_key / model
if backend == "local":
    base_url = os.getenv("LOCAL_BASE_URL", "http://localhost:11434/v1")
    api_key = "ollama"  # Ollama 本地不校验 key，随便填
    model = os.getenv("LOCAL_MODEL", "qwen2.5-coder:7b")
else:
    base_url = os.getenv("CLOUD_BASE_URL")
    api_key = os.getenv("CLOUD_API_KEY")
    model = os.getenv("CLOUD_MODEL", "qwen-plus")

print(f"[后端] {backend}")
print(f"[模型] {model}")
print(f"[地址] {base_url}")

if backend != "local" and (not api_key or "请在此填入" in api_key):
    print("\n❌ 错误：CLOUD_API_KEY 还是占位符，请先在 .env 里填入真实 Key")
    exit(1)

client = OpenAI(api_key=api_key, base_url=base_url)

try:
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "用一句话解释 C 语言的指针"}],
    )
    answer = resp.choices[0].message.content
    print("\n✅ 调用成功！AI 回答：")
    print("-" * 40)
    print(answer)
    print("-" * 40)
except Exception as e:
    print("\n❌ 调用失败：")
    print(e)
    print("\n提示：如果是 'AccessDenied/Unpurchased'，说明该模型未开通；")
    print("      如果是连接本地失败，请确认 Ollama 服务已启动（ollama serve）。")
