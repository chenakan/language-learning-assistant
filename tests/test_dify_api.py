"""联调用：在 streamlit 容器内部直接调用 Dify 应用 API，验证链路。

用法（在 app 目录或容器内）：
    DIFY_API_KEY=xxx python tests/test_dify_api.py ["你的测试问题"]

默认问题：指针和数组名有什么区别
正常应输出：HTTP 200 / ANSWER（Dify 真实回答）/ CONV_ID（会话 ID，
            说明 conversation_id 已返回，前端可保存复用）

这是 2026-11-22 联调通过的验证脚本（详见 docs/联调验证报告.md），
改了 DIFY_BASE_URL / 编排或部署后复跑一次即可。
"""
import json
import os
import sys
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

URL = os.environ.get("DIFY_BASE_URL", "http://nginx/v1").rstrip("/") + "/chat-messages"
QUERY = sys.argv[1] if len(sys.argv) > 1 else "指针和数组名有什么区别"

payload = {
    "inputs": {},
    "query": QUERY,
    "response_mode": "blocking",
    "user": "student-demo",
}

req = urllib.request.Request(
    URL,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": "Bearer " + os.environ.get("DIFY_API_KEY", ""),
        "Content-Type": "application/json",
    },
)

try:
    resp = urllib.request.urlopen(req, timeout=180)
    body = resp.read().decode("utf-8", "replace")
    print("HTTP", resp.status)
    data = json.loads(body)
    print("ANSWER:", (data.get("answer") or "")[:300])
    print("CONV_ID:", data.get("conversation_id", ""))
    resources = (data.get("metadata") or {}).get("retriever_resources") or []
    print("CITATIONS:", len(resources))
except urllib.error.HTTPError as exc:
    print("HTTP", exc.code)
    print("BODY:", exc.read().decode("utf-8", "replace")[:400])
except Exception as exc:  # noqa: BLE001
    print("ERR", type(exc).__name__, str(exc)[:300])
