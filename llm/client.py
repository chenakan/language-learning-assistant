"""统一模型客户端：支持云端(OpenAI 兼容) 与 本地(Ollama) backend 动态切换。

D2 交付物：封装 client.py，支持 backend 切换。
D5 交付物：降级链（云端→本地→题库）+ 重试逻辑。

设计要点
--------
1. 一个 `LLMClient` 统一对外，内部根据 backend 分发到云端 / 本地 / 题库。
2. 云端走 OpenAI 兼容协议（base_url 可配，兼容 DeepSeek / 通义 / Moonshot / Kimi 等）。
3. 本地走 Ollama（Ollama 也提供 OpenAI 兼容端点，故复用同一套协议）。
4. Key 不写死在代码里，从环境变量读取（对应"常见坑：把 Key 写进代码"）。
5. 提供 `chat_json()` 结构化输出：自动提取花括号片段再解析（对应"常见坑：JSON 带多余文字"）。
6. 降级链：默认「云端→本地→题库」，每后端内部支持重试（次数 + 指数退避）。

用法
----
    from llm.client import LLMClient, Backend

    client = LLMClient(backend=Backend.CLOUD)      # 或 Backend.LOCAL
    text = client.chat("你好")
    data = client.chat_json("列出三个数字", model="...")
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

import httpx

from .question_bank import QuestionBank, get_default_bank

logger = logging.getLogger(__name__)


def _load_dotenv(path: str = ".env") -> None:
    """极简 .env 加载：读取 KEY=VALUE 行写入环境变量（不覆盖已存在的）。

    用于本地开发配置 API Key，避免写死在代码里。
    """
    if not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        logger.warning("读取 .env 文件失败: %s", path)


# 项目启动即加载一次 .env（优先项目根目录，其次 llm/ 目录）
_load_dotenv(".env")
_load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


class Backend(str, Enum):
    """后端类型。"""

    CLOUD = "cloud"       # 云端：OpenAI 兼容接口
    LOCAL = "local"       # 本地：Ollama
    FALLBACK = "fallback"  # 题库兜底：不依赖模型


class LLMError(Exception):
    """客户端统一异常，便于上层做降级判断。"""


@dataclass
class CloudConfig:
    """云端(OpenAI 兼容)配置。

    默认指向阿里云百炼(DashScope)的 OpenAI 兼容端点。
    base_url 可改，兼容 DeepSeek / 通义 / Moonshot / Kimi 等。
    """

    base_url: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None
    # 可选：额外 header / 自定义字段
    timeout: float = 60.0
    extra_headers: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        # 显式传参优先，未显式配置（None）时才回退到环境变量 / 内置默认值。
        # 变量名对齐团队 .env.example 标准：CLOUD_BASE_URL / CLOUD_API_KEY / CLOUD_MODEL
        if self.api_key is None:
            self.api_key = (
                os.environ.get("CLOUD_API_KEY")
                or os.environ.get("LLM_API_KEY")
                or os.environ.get("DASHSCOPE_API_KEY")
                or os.environ.get("OPENAI_API_KEY")
            )
        if self.base_url is None:
            self.base_url = os.environ.get("CLOUD_BASE_URL") or (
                "https://ws-14tkmo5tuom743xi.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
            )
        if self.model is None:
            self.model = os.environ.get("CLOUD_MODEL") or "qwen-plus"


@dataclass
class LocalConfig:
    """本地(Ollama)配置。

    Ollama 原生端点也能通过 /v1 走 OpenAI 兼容协议，
    这里统一用兼容端点，从而与云端共用同一套请求/解析逻辑。
    """

    base_url: Optional[str] = None
    model: Optional[str] = None
    timeout: float = 120.0

    def __post_init__(self) -> None:
        # 显式传参优先，未显式配置（None）时才回退到环境变量 / 内置默认值。
        # 变量名对齐团队 .env.example 标准：LOCAL_BASE_URL / LOCAL_MODEL
        if self.base_url is None:
            self.base_url = os.environ.get("LOCAL_BASE_URL") or "http://localhost:11434/v1"
        if self.model is None:
            self.model = os.environ.get("LOCAL_MODEL") or "qwen2.5-coder:7b"


class _OpenAICompatibleBackend:
    """基于 OpenAI 兼容协议的后端实现（云端与本地共用）。"""

    def __init__(self, base_url: str, api_key: Optional[str], model: str,
                 timeout: float, extra_headers: Optional[dict[str, str]] = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        if extra_headers:
            headers.update(extra_headers)
        self.headers = headers

    def chat(self, messages: list[dict[str, str]], model: Optional[str] = None,
             **kwargs: Any) -> str:
        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            **kwargs,
        }
        try:
            resp = httpx.post(url, json=payload, headers=self.headers, timeout=self.timeout)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPStatusError as e:
            raise LLMError(f"HTTP {e.response.status_code}: {e.response.text[:300]}") from e
        except httpx.HTTPError as e:
            raise LLMError(f"网络/请求失败: {e}") from e
        except httpx.InvalidURL as e:
            # httpx.InvalidURL 不属于 HTTPError，单独捕获以纳入降级链
            raise LLMError(f"URL 无效: {e}") from e

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f"响应格式异常: {data}") from e


class LLMClient:
    """统一模型客户端。

    backend 决定默认走哪条链路；也可在单次调用时用 ``backend=`` 临时覆盖。
    传入 ``fallback_backends`` 可启用降级链（D5 预留）。
    """

    # 所有后端（含题库兜底）均失败且题库未命中时，返回给用户的明确答复（F07）。
    UNAVAILABLE_REPLY = "暂时无法作答，请稍后再试或换个问题。"

    def __init__(
        self,
        backend: Backend = Backend.CLOUD,
        cloud: Optional[CloudConfig] = None,
        local: Optional[LocalConfig] = None,
        fallback_backends: Optional[list[Backend]] = None,
        retries: int = 2,
        retry_backoff: float = 1.0,
        question_bank: Optional[QuestionBank] = None,
    ) -> None:
        self._cloud_cfg = cloud or CloudConfig()
        self._local_cfg = local or LocalConfig()
        self.default_backend = backend
        # 降级链：默认失败时依次尝试这些后端；若未显式指定（None），则默认「云端→本地→题库」。
        # 注意：空列表 [] 表示「显式禁用降级链」，不能用 `or` 兜底，否则 [] 会被误判为 falsy。
        self.fallback_backends = (
            [Backend.LOCAL, Backend.FALLBACK] if fallback_backends is None else list(fallback_backends)
        )
        # 同一后端的重试次数与退避（秒）
        self.retries = max(0, retries)
        self.retry_backoff = retry_backoff
        # 题库兜底实例（显式传入的 QuestionBank 用 is not None 判断，避免空题库被 or 误判）
        self._bank = question_bank if question_bank is not None else get_default_bank()

        self._cloud_impl = _OpenAICompatibleBackend(
            self._cloud_cfg.base_url,
            self._cloud_cfg.api_key,
            self._cloud_cfg.model,
            self._cloud_cfg.timeout,
            self._cloud_cfg.extra_headers,
        )
        self._local_impl = _OpenAICompatibleBackend(
            self._local_cfg.base_url,
            None,  # 本地 Ollama 无需鉴权
            self._local_cfg.model,
            self._local_cfg.timeout,
        )

    # ------------------------------------------------------------------ #
    # 内部工具
    # ------------------------------------------------------------------ #
    def _impl(self, backend: Backend) -> _OpenAICompatibleBackend:
        if backend == Backend.CLOUD:
            return self._cloud_impl
        if backend == Backend.LOCAL:
            return self._local_impl
        raise LLMError(f"后端 {backend} 无对应的模型实现")

    def _chat_with_chain(
        self, messages: list[dict[str, str]], backend: Backend,
        model: Optional[str], **kwargs: Any
    ) -> str:
        """按「默认 backend → fallback 链」依次尝试，每后端内部带重试。

        顺序：先走指定 backend（重试 retries 次）→ 再逐个尝试 fallback 后端
        （同样各重试 retries 次）→ 题库兜底 → 全部失败抛 LLMError。
        """
        order = [backend] + [b for b in self.fallback_backends if b != backend]
        user_prompt = next((m["content"] for m in messages if m["role"] == "user"), "")

        last_err: Optional[Exception] = None
        for b in order:
            if b == Backend.FALLBACK:
                # 题库兜底：不依赖模型，直接匹配
                ans = self._bank.answer(user_prompt)
                if ans:
                    logger.info("题库兜底命中: %r -> %r", user_prompt[:30], ans)
                    return ans
                logger.warning("题库兜底未命中: %r", user_prompt[:30])
                # 未命中时明确返回「暂时无法作答」，而非抛异常或返回空串，
                # 让用户在模型全部失败时仍能得到一句确定的答复（F07）。
                return self.UNAVAILABLE_REPLY

            for attempt in range(self.retries + 1):
                try:
                    return self._impl(b).chat(messages, model=model, **kwargs)
                except LLMError as e:
                    last_err = e
                    if attempt < self.retries:
                        delay = self.retry_backoff * (2 ** attempt)
                        logger.warning(
                            "后端 %s 第 %d/%d 次失败: %s；%.1fs 后重试",
                            b.value, attempt + 1, self.retries + 1, e, delay,
                        )
                        time.sleep(delay)
                    else:
                        logger.warning("后端 %s 重试耗尽，降级到下一后端", b.value)

        raise LLMError(f"所有后端（含题库）均失败，最后错误: {last_err}")

    # ------------------------------------------------------------------ #
    # 对外 API
    # ------------------------------------------------------------------ #
    def chat(
        self,
        prompt: str,
        system: Optional[str] = None,
        *,
        backend: Optional[Backend] = None,
        model: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """单轮对话，返回文本。

        :param prompt: 用户输入
        :param system: 可选 system prompt
        :param backend: 临时指定后端，默认用构造时的 default_backend
        """
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self._chat_with_chain(messages, backend or self.default_backend, model, **kwargs)

    def chat_json(
        self,
        prompt: str,
        system: Optional[str] = None,
        *,
        backend: Optional[Backend] = None,
        model: Optional[str] = None,
        **kwargs: Any,
    ) -> Any:
        """对话并要求返回 JSON，自动提取花括号片段后解析。

        对应"常见坑"：AI 输出 JSON 前后带多余文字导致解析失败。
        这里先尝试整体解析，失败则提取第一个 ``{...}`` 块再解析。
        """
        text = self.chat(prompt, system=system, backend=backend, model=model, **kwargs)
        return self._extract_json(text)

    @staticmethod
    def _extract_json(text: str) -> Any:
        """从文本中稳健提取 JSON：整体解析 → 提取首个花括号块或方括号数组。"""
        text = text.strip()
        # 去掉可能的 markdown 代码块围栏
        if text.startswith("```"):
            lines = text.splitlines()
            # 去掉首行的 ```json 与末行的 ```
            if lines and lines[0].strip().startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # 先尝试提取花括号对象 {...}
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                try:
                    return json.loads(text[start:end + 1])
                except json.JSONDecodeError as e:
                    raise LLMError(f"无法解析 JSON 输出: {e}") from e
            # 再尝试提取方括号数组 [...]
            arr_start = text.find("[")
            arr_end = text.rfind("]")
            if arr_start != -1 and arr_end != -1 and arr_end > arr_start:
                try:
                    return json.loads(text[arr_start:arr_end + 1])
                except json.JSONDecodeError as e:
                    raise LLMError(f"无法解析 JSON 数组输出: {e}") from e
            raise LLMError("响应中未找到 JSON 对象或数组")


__all__ = [
    "LLMClient",
    "Backend",
    "CloudConfig",
    "LocalConfig",
    "LLMError",
    "QuestionBank",
]
