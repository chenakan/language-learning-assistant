"""判题 HTTP 服务（供 Dify HTTP 请求节点调用）。

POST /grade  {type: choice|output_predict|programming, ...}
GET  /health 存活与沙箱可用性检查

直接运行在宿主机：python grader_server.py
默认绑定 127.0.0.1:8001；Dify 容器经 host.docker.internal:8001 访问，
若不可达可设 JUDGE_HOST=0.0.0.0（依赖系统防火墙，勿暴露到公网）。
学生代码始终在 --network none 的一次性容器内编译运行。
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import grader

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
MAX_BODY_BYTES = 1024 * 1024
MAX_CODE_CHARS = 200_000
ERROR_STATUSES = {
    "judge_unavailable": 503,
    "sandbox_unavailable": 503,
    "judge_timeout": 504,
    "sandbox_error": 502,
    "invalid_judge_response": 502,
}


def grade_status(result):
    return ERROR_STATUSES.get(result.get("error_type"), 200)


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"ok": True, "docker": grader.docker_available(),
                             "image": grader.IMAGE})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/grade":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self._send(400, {"error": "Content-Length 不合法"})
            return
        if length <= 0:
            self._send(400, {"error": "请求体不能为空"})
            return
        if length > MAX_BODY_BYTES:
            self._send(413, {"error": "请求体超过 1 MiB 限制"})
            return
        try:
            req = json.loads(self.rfile.read(length))
        except ValueError:
            self._send(400, {"error": "请求体不是合法 JSON"})
            return
        if not isinstance(req, dict):
            self._send(400, {"error": "JSON 顶层必须是对象"})
            return
        t = req.get("type", "")
        if t == "choice":
            student_answer = req.get("student_answer", "")
            expected = req.get("answer", "")
            if not isinstance(student_answer, str) or not isinstance(expected, str):
                self._send(400, {"error": "选择题答案必须是字符串"})
                return
            res = grader.grade_choice(student_answer, expected)
            self._send(200, res)
            return
        if t not in ("compile_check", "output_predict", "fill_blank", "programming"):
            self._send(400, {"error": f"未知判题类型: {t}"})
            return
        code = req.get("code", "")
        if not isinstance(code, str):
            self._send(400, {"error": "code 必须是字符串"})
            return
        if len(code) > MAX_CODE_CHARS:
            self._send(413, {"error": "代码超过 200000 字符限制"})
            return
        if t == "compile_check":
            result = grader.grade_compile(code, CORE_DIR)
            self._send(grade_status(result), result)
            return
        cases = req.get("cases")
        if cases is None:
            cases = [{"input": req.get("input", ""), "expected": req.get("expected", "")}]
        if not isinstance(cases, list) or not 1 <= len(cases) <= grader.MAX_CASES:
            self._send(400, {"error": f"cases 必须包含 1–{grader.MAX_CASES} 个用例"})
            return
        for tc in cases:
            if not isinstance(tc, dict) or not isinstance(tc.get("input", ""), str) \
                    or not isinstance(tc.get("expected", ""), str):
                self._send(400, {"error": "每个用例的 input/expected 必须是字符串"})
                return
        compare = "tokens" if t == "output_predict" else "strict"
        res = grader.grade_code(code, cases, CORE_DIR, compare)
        res["level"] = {"output_predict": "L2", "fill_blank": "L3", "programming": "L4"}[t]
        self._send(grade_status(res), res)

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    host = os.environ.get("JUDGE_HOST", "127.0.0.1")
    port = int(os.environ.get("JUDGE_PORT", "8001"))
    ThreadingHTTPServer((host, port), Handler).serve_forever()