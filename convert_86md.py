#!/usr/bin/env python3
"""把审核版 86 题 Markdown 转成前端种子题库 questions.json。

用法：python3 convert_86md.py <源.md> <输出questions.json>

- 选择题（64 道）→ type "choice"，options 保留 A–D
- 编程题（22 道）→ type "output_predict"：
    题干 + 指定输入，让学生写出程序应输出的内容；
    参考代码与全部测试用例放 explanation，答错时看解析学。
"""

import json
import re
import sys


def parse(md_path: str) -> list:
    lines = open(md_path, encoding="utf-8").read().split("\n")
    questions, cur_kid, cur = [], "", None
    state = ""  # 选项 / 代码 / 测试用例

    for ln in lines:
        # 知识点标题：## 指针基础（`pointer.basic`）
        m = re.match(r"^## .+[（(]`([a-z0-9.]+)`[）)]\s*$", ln)
        if m:
            cur_kid = m.group(1)
            continue

        # 题目标题：### 12. xxx（目录里的 ### 全是纯词，带点号数字的才是题）
        m = re.match(r"^### (\d+)\. (.+)$", ln)
        if m:
            if cur:
                questions.append(cur)
            cur = {
                "id": f"q_{int(m.group(1)):03d}",
                "knowledge_id": cur_kid,
                "stem": m.group(2).strip(),
                "options": [], "code": "", "answer": "",
                "explanation": "", "difficulty": 2, "type": "choice",
                "_cases": [],
            }
            state = ""
            continue
        if not cur:
            continue

        # 题型与难度在同一行，先都取到再 continue
        m = re.search(r"题型\*\*：(选择题|编程题)", ln)
        if m:
            cur["type"] = "choice" if m.group(1) == "选择题" else "output_predict"
        # 难度（数实星，★☆☆=1 / ★★☆=2 / ★★★=3）
        if "难度" in ln and "★" in ln:
            cur["difficulty"] = ln.count("★")
            continue
        if m:
            continue
        # 选项：- A. xxx
        m = re.match(r"^- ([A-Z])\. (.+)$", ln)
        if m:
            cur["options"].append(m.group(2).strip())
            continue
        # 答案
        m = re.search(r"\*\*答案\*\*：`?([^`\n]+)`?", ln)
        if m:
            cur["answer"] = m.group(1).strip()
            continue
        # 代码块
        if ln.strip() == "```c":
            state = "code"
            continue
        if ln.strip() == "```" and state == "code":
            state = ""
            continue
        if state == "code":
            cur["code"] += ln + "\n"
            continue
        # 测试用例表行：| `输入` | `期望输出` |
        m = re.match(r"^\|\s*`([^`]*)`\s*\|\s*`([^`]*)`\s*\|$", ln)
        if m:
            cur["_cases"].append((m.group(1), m.group(2)))
            continue
        # 解析（一般一行到 --- 结束）
        m = re.match(r"^\*\*解析\*\*：(.*)$", ln)
        if m:
            cur["explanation"] = m.group(1).strip()
            continue

    if cur:
        questions.append(cur)
    return questions


def main():
    src, dst = sys.argv[1], sys.argv[2]
    qs = parse(src)
    out = []
    for q in qs:
        kid = q["knowledge_id"]
        if not kid:
            print("跳过（无知识点）：", q["id"])
            continue
        exp = q["explanation"]
        if q["type"] == "output_predict":
            cases = q["_cases"]
            # 取期望输出非空且输入带值的一个用例作为作答目标
            case = next((c for c in cases if c[1].strip()), ("", ""))
            inp, expect = case
            inp_disp = inp.replace("<br>", " ") if inp.strip() and inp != "（无）" else "（无输入）"
            stem = (
                f"{q['stem']}\n\n"
                f"🧪 假设程序输入为：`{inp_disp}`\n"
                f"请写出程序应输出的内容（按原样输出，多行用换行表示）。"
            )
            exp = (
                f"{exp}\n\n"
                f"📎 全部测试用例：\n"
                + "\n".join(f"- 输入 {i or '（无）'} → 输出 {o.replace('<br>', ' ⏎ ')}" for i, o in cases)
                + f"\n\n参考代码：\n{q['code'].rstrip()}"
            )
            out.append({
                "id": q["id"], "knowledge_id": kid, "type": "output_predict",
                "stem": stem, "code": "",
                "answer": expect.replace("<br>", "\n"), "explanation": exp,
                "difficulty": q["difficulty"],
            })
        else:
            if not q["options"] or not q["answer"]:
                print("跳过（选择题字段不全）：", q["id"])
                continue
            out.append({
                "id": q["id"], "knowledge_id": kid, "type": "choice",
                "stem": q["stem"], "options": q["options"],
                "answer": q["answer"][0].upper(), "explanation": exp,
                "difficulty": q["difficulty"],
            })

    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # 统计
    kids = {x["knowledge_id"] for x in out}
    types = {}
    for x in out:
        types[x["type"]] = types.get(x["type"], 0) + 1
    diffs = {}
    for x in out:
        diffs[x["difficulty"]] = diffs.get(x["difficulty"], 0) + 1
    print(f"共 {len(out)} 题 | 类型 {types} | 难度 {diffs} | 覆盖知识点 {len(kids)}")
    assert len(out) == 86, "应有 86 题"


if __name__ == "__main__":
    main()
