# -*- coding: utf-8 -*-
"""题库答案实测（实施方案 §9.6：输出预测/编程题审核时实际跑一遍）。

用法：先启动判题服务 python core/grader_server.py，再运行
    python tests/verify_bank.py
选择题校验选项合法性；输出预测/填空/编程题把参考代码送进 gcc 沙箱比对输出。
"""

import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = os.environ.get("JUDGE_URL", "http://127.0.0.1:8001")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")


def post(req):
    r = urllib.request.urlopen(urllib.request.Request(
        URL + "/grade", data=json.dumps(req).encode("utf-8"),
        headers={"Content-Type": "application/json"}), timeout=90)
    return json.loads(r.read().decode("utf-8"))


def main():
    bank = json.load(open(os.path.join(ROOT, "data", "c_question_bank.json"), encoding="utf-8"))
    failed = []
    for q in bank:
        qid, t = q["id"], q["type"]
        try:
            if t == "choice":
                opts = q.get("options") or []
                ok = q["answer"].strip().upper() in [chr(65 + i) for i in range(len(opts))]
                detail = "选项字母合法" if ok else f"答案 {q['answer']} 超出选项范围"
            elif t == "output_predict":
                res = post({"type": "output_predict", "code": q["code"], "expected": q["answer"]})
                ok, detail = res["correct"], res["feedback"]
            elif t in ("fill_blank", "programming"):
                code = q.get("code") or q.get("answer")
                res = post({"type": "programming", "code": code, "cases": q["test_cases"]})
                ok, detail = res["correct"], res["feedback"]
            else:
                ok, detail = False, f"未知题型 {t}"
        except Exception as e:
            ok, detail = False, str(e)
        print(f"{'PASS' if ok else 'FAIL'} {qid} [{t}] {detail.splitlines()[0][:80]}")
        if not ok:
            failed.append(qid)
    print(f"\n{len(bank) - len(failed)}/{len(bank)} passed")
    if failed:
        print("failed:", ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()