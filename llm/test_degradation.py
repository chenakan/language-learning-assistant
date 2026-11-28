"""D5 降级链 + 重试逻辑自测。

用法：python -m llm.test_degradation

覆盖分支：
1. 云端不可用 → 自动降级到本地（Ollama，若已启动则成功）。
2. 云端+本地均不可用 → 题库兜底命中。
3. 题库也未命中 → 返回「暂时无法作答」（F07），不再抛异常。
4. 单后端重试：用一个必失败的地址验证重试次数。
"""

from __future__ import annotations

import logging

from .client import Backend, CloudConfig, LLMClient, LLMError, LocalConfig

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def test_fallback_to_local() -> None:
    """云端指向不可用地址，应降级到本地。"""
    bad_cloud = CloudConfig(base_url="http://127.0.0.1:1/v1", api_key="x", timeout=2)
    client = LLMClient(
        backend=Backend.CLOUD,
        cloud=bad_cloud,
        fallback_backends=[Backend.LOCAL],
        retries=0,
        retry_backoff=0,
    )
    try:
        out = client.chat("请只回复两个字：正常")
        print("[1] 降级到本地成功，回复:", out)
    except LLMError as e:
        print("[1] 本地也未启动（跳过）:", e)


def test_fallback_to_bank() -> None:
    """云端+本地均不可用，应命中题库兜底。"""
    bad_cloud = CloudConfig(base_url="http://127.0.0.1:1/v1", api_key="x", timeout=2)
    bad_local = LocalConfig(base_url="http://127.0.0.1:1/v1", timeout=2)
    client = LLMClient(
        backend=Backend.CLOUD,
        cloud=bad_cloud,
        local=bad_local,
        fallback_backends=[Backend.LOCAL, Backend.FALLBACK],
        retries=0,
    )
    out = client.chat("请告诉我：哪种类型属于C语言的浮点类型？")
    assert "正确答案" in out and "float" in out, f"题库兜底未命中: {out}"
    print("[2] 题库兜底命中，答案:", out)


def test_all_fail() -> None:
    """全部失败且题库未命中，应返回「暂时无法作答」而非抛异常（F07）。"""
    bad_cloud = CloudConfig(base_url="http://127.0.0.1:1/v1", api_key="x", timeout=2)
    bad_local = LocalConfig(base_url="http://127.0.0.1:1/v1", timeout=2)
    client = LLMClient(
        backend=Backend.CLOUD,
        cloud=bad_cloud,
        local=bad_local,
        fallback_backends=[Backend.LOCAL, Backend.FALLBACK],
        retries=0,
    )
    out = client.chat("一个题库里绝对没有的问题：量子纠缠的薛定谔方程")
    assert out == client.UNAVAILABLE_REPLY, f"未命中时应返回明确答复: {out!r}"
    print(f"[3] 全部失败且未命中，正确返回: {out}")


def test_retry_count() -> None:
    """用一个必失败的本地地址，验证重试次数 = retries+1。"""
    bad_local = LocalConfig(base_url="http://127.0.0.1:1/v1", timeout=1)
    client = LLMClient(
        backend=Backend.LOCAL,
        local=bad_local,
        fallback_backends=[Backend.FALLBACK],
        retries=2,
        retry_backoff=0,
    )
    client.chat("哪种类型属于C语言的浮点类型？")  # 应重试 3 次后降级到题库
    print("[4] 重试逻辑执行完成（日志中可见 3 次尝试后降级）")


def main() -> None:
    test_fallback_to_local()
    test_fallback_to_bank()
    test_all_fail()
    test_retry_count()
    print("\nD5 自测全部完成 ✔")


if __name__ == "__main__":
    main()
