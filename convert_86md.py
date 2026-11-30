#!/usr/bin/env python3
"""最终版 86 题 Markdown → questions.json。

适配最终版格式：
- 选择题（64）：标题即题干；选项行带 A./B. 前缀（转换时剥掉，页面加）
- 输出预测题（22）：标题为「输出预测题（`q_XXX`）」；题干取 > 引用行；
  ```c 块为完整自包含代码；**输出**：后 ```text 块为期望输出

用法：python3 convert_86md.py <源.md> <输出questions.json> [--run]
--run：用 gcc 实跑 22 段代码核对期望输出
"""

import json
import re
import subprocess
import sys
import tempfile


def parse(md_path: str) -> list:
    lines = open(md_path, encoding="utf-8").read().split("\n")
    questions, cur_kid, cur, state = [], "", None, ""

    for ln in lines:
        m = re.match(r"^## .+[（(]`([a-z0-9.]+)`[）)]\s*$", ln)
        if m:
            cur_kid = m.group(1)
            continue

        m = re.match(r"^### (\d+)\. (.+)$", ln)
        if m:
            if cur:
                questions.append(cur)
            m2 = re.match(r"^输出预测题[（(]`(q_\d+)`[）)]$", m.group(2))
            cur = {
                "id": m2.group(1) if m2 else f"q_{int(m.group(1)):03d}",
                "knowledge_id": cur_kid,
                "type": "output_predict" if m2 else "choice",
                "stem": "" if m2 else m.group(2).strip(),
                "options": [], "code": "", "answer": "",
                "explanation": "", "difficulty": 2,
            }
            state = ""
            continue
        if not cur:
            continue

        m = re.search(r"题型\*\*：(选择题|输出预测题)", ln)
        if m:
            cur["type"] = "choice" if m.group(1) == "选择题" else "output_predict"
        if "难度" in ln and "★" in ln:
            cur["difficulty"] = ln.count("★")
            continue
        if m:
            continue

        # 输出预测题题干（引用行）
        if cur["type"] == "output_predict" and not cur["stem"] and ln.startswith("> "):
            cur["stem"] = ln[2:].strip()
            continue

        m = re.match(r"^- ([A-Z])\. (.+)$", ln)
        if m:
            # 选项自带 A./B. 前缀，剥掉，页面渲染时统一加
            cur["options"].append(m.group(2).strip())
            continue

        m = re.search(r"\*\*答案\*\*：`?([^`\n]+)`?", ln)
        if m:
            cur["answer"] = m.group(1).strip()
            continue

        # ```c 代码块 / ```text 输出块
        if ln.strip() == "```c":
            state = "code"
            continue
        if ln.strip() == "```text":
            state = "answer_text"
            continue
        if ln.strip() == "```" and state:
            state = ""
            continue
        if state == "code":
            cur["code"] += ln + "\n"
            continue
        if state == "answer_text":
            cur["answer"] += ln + "\n"
            continue

        m = re.match(r"^\*\*解析\*\*：(.*)$", ln)
        if m:
            cur["explanation"] = m.group(1).strip()
            continue

    if cur:
        questions.append(cur)
    return questions


def run_check(questions: list) -> list:
    """gcc 实跑输出预测题代码，核对期望输出。返回问题清单。"""
    problems = []
    for q in questions:
        if q["type"] != "output_predict":
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".c", delete=False) as f:
            f.write(q["code"])
            path = f.name
        try:
            r = subprocess.run(["gcc", path, "-o", path + ".out"],
                               capture_output=True, text=True, timeout=15)
            if r.returncode != 0:
                problems.append(f"{q['id']} 编译失败：{r.stderr.strip()[:120]}")
                continue
            r = subprocess.run([path + ".out"], capture_output=True, text=True,
                               timeout=5, stdin=subprocess.DEVNULL)
            got = r.stdout.rstrip("\n")
            expect = q["answer"].rstrip("\n")
            # 分词比对（与判题口径一致：空白只作分隔符）
            if got.split() != expect.split():
                problems.append(f"{q['id']} 输出不符：期望 {expect!r}，实跑 {got!r}")
        finally:
            import os
            for p in (path, path + ".out"):
                try:
                    os.remove(p)
                except OSError:
                    pass
    return problems


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    run = "--run" in sys.argv
    src, dst = args
    qs = parse(src)
    out = []
    for q in qs:
        if not q["knowledge_id"]:
            print("跳过（无知识点）：", q["id"])
            continue
        if q["type"] == "choice":
            if not q["options"] or not q["answer"]:
                print("跳过（选择题字段不全）：", q["id"])
                continue
        else:
            if not q["stem"] or not q["code"].strip() or not q["answer"].strip():
                print("跳过（输出题字段不全）：", q["id"])
                continue
        out.append({
            "id": q["id"], "knowledge_id": q["knowledge_id"],
            "type": q["type"], "stem": q["stem"],
            "options": q["options"] or None, "code": q["code"].rstrip("\n") or None,
            "answer": q["answer"].rstrip("\n"), "explanation": q["explanation"],
            "difficulty": q["difficulty"],
        })

    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    if run:
        bad = run_check(out)
        print(f"实跑核对 {sum(1 for x in out if x['type']=='output_predict')} 段代码：",
              "全部一致" if not bad else "")
        for b in bad:
            print("  ❌", b)
        if bad:
            sys.exit(1)

    kids = {x["knowledge_id"] for x in out}
    types, diffs = {}, {}
    for x in out:
        types[x["type"]] = types.get(x["type"], 0) + 1
        diffs[x["difficulty"]] = diffs.get(x["difficulty"], 0) + 1
    print(f"共 {len(out)} 题 | 类型 {types} | 难度 {diffs} | 覆盖知识点 {len(kids)}")
    assert len(out) == 86, "应有 86 题"
    assert len(kids) == 43, "应覆盖 43 个知识点"


if __name__ == "__main__":
    main()
