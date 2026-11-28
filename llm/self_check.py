"""连通性自检：验证云端与本地 backend 是否可用。

对应任务清单「连通性自检」。用法：

    python -m llm.self_check            # 检测默认（云端+本地）
    python -m llm.self_check --cloud    # 仅检测云端
    python -m llm.self_check --local    # 仅检测本地
"""

from __future__ import annotations

import argparse

from .client import Backend, LLMClient, LLMError


def check_cloud() -> bool:
    # 自检时禁用降级链，确保结果只反映云端后端真实状态，
    # 避免云端宕机但本地 Ollama 存活时误报 "[OK] 云端连通"。
    client = LLMClient(backend=Backend.CLOUD, fallback_backends=[])
    try:
        client.chat("请只回复两个字：正常", model=None)
        print("[OK] 云端 backend 连通")
        return True
    except LLMError as e:
        print(f"[FAIL] 云端 backend: {e}")
        return False


def check_local() -> bool:
    # 同理，本地自检也禁用降级链，仅反映本地 Ollama 真实状态。
    client = LLMClient(backend=Backend.LOCAL, fallback_backends=[])
    try:
        client.chat("请只回复两个字：正常", model=None)
        print("[OK] 本地 Ollama backend 连通")
        return True
    except LLMError as e:
        print(f"[FAIL] 本地 Ollama backend: {e}")
        print("      提示：请先启动 Ollama 并拉取模型（D4 任务）。")
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="LLM 后端连通性自检")
    parser.add_argument("--cloud", action="store_true", help="仅检测云端")
    parser.add_argument("--local", action="store_true", help="仅检测本地")
    args = parser.parse_args()

    if args.cloud:
        check_cloud()
    elif args.local:
        check_local()
    else:
        check_cloud()
        check_local()


if __name__ == "__main__":
    main()
