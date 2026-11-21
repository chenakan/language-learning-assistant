"""沙箱内执行器：由 grader.py 在 --network none 的一次性容器中调起。

stdin 收 JSON {code, cases:[{input, expected}]}，stdout 回 JSON 结果。
编译超时 10s、单用例运行超时 5s，输出截断 64KB。
"""

import json
import subprocess
import sys

COMPILE_TIMEOUT = 10
RUN_TIMEOUT = 5
MAX_OUTPUT = 65536


def main():
    req = json.load(sys.stdin)
    code = req.get("code", "")
    compare = req.get("compare", "strict")
    cases = req.get("cases") or [{"input": "", "expected": ""}]
    src, exe = "/tmp/main.c", "/tmp/main"
    with open(src, "w", encoding="utf-8") as f:
        f.write(code)
    try:
        c = subprocess.run(["gcc", "-std=c11", "-O0", src, "-o", exe],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=COMPILE_TIMEOUT)
    except subprocess.TimeoutExpired:
        print(json.dumps({"compile_ok": False,
                          "compile_error": f"编译超过 {COMPILE_TIMEOUT}s 被终止。"}))
        return
    if c.returncode != 0:
        print(json.dumps({"compile_ok": False, "compile_error": c.stderr[:4000]}))
        return
    out = {"compile_ok": True, "results": []}
    if req.get("compile_only"):
        print(json.dumps(out))
        return
    for tc in cases:
        expected = str(tc.get("expected", ""))
        try:
            r = subprocess.run([exe], input=str(tc.get("input", "")),
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=RUN_TIMEOUT)
            actual = r.stdout[:MAX_OUTPUT]
            outputs_match = (actual.split() == expected.split()) if compare == "tokens" \
                else (actual.strip() == expected.strip())
            out["results"].append({
                "expected": expected, "actual": actual,
                "stderr": r.stderr[:MAX_OUTPUT],
                "match": r.returncode == 0 and outputs_match,
                "exit_code": r.returncode, "timeout": False,
            })
        except subprocess.TimeoutExpired:
            out["results"].append({"expected": expected, "actual": "",
                                   "match": False, "exit_code": None, "timeout": True})
    print(json.dumps(out))


if __name__ == "__main__":
    main()