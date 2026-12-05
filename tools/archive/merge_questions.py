#!/usr/bin/env python3
"""统一题库：以 data/question_reviewed_86.json 为基准，补齐根目录那份的代码。

规则：
- 以 data 那份为准（字段、顺序、2 号位的修改都保留）
- data 里某题缺 code、根目录那份有 code → 补 type / code / answer
- 只在根目录有的题 → 追加
- 只在 data 有的题 → 保留
- 原文件自动备份为 .bak

用法：python merge_questions.py
"""

import json
import os
import shutil

DATA = os.path.join("data", "question_reviewed_86.json")
ROOT = "questions.json"


def load(path):
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("questions") or []
    return data


def main():
    if not os.path.exists(DATA):
        print(f"❌ 找不到 {DATA}")
        return
    if not os.path.exists(ROOT):
        print(f"ℹ️ 没有 {ROOT}，无需合并。data 那份就是唯一题库。")
        return

    base = load(DATA)
    root = {str(q.get("id")): q for q in load(ROOT) if isinstance(q, dict)}
    by_id = {str(q.get("id")): q for q in base}
    order = [str(q.get("id")) for q in base]

    patched, added, kept_answer = [], [], []
    for qid, rq in root.items():
        if qid not in by_id:
            by_id[qid] = rq
            order.append(qid)
            added.append(qid)
            continue
        bq = by_id[qid]
        if not bq.get("code") and rq.get("code"):
            # 只补代码相关字段，题干/解析/难度保留 data 的
            bq["type"] = rq.get("type") or bq.get("type")
            bq["code"] = rq["code"]
            if rq.get("answer"):
                bq["answer"] = rq["answer"]
            patched.append(qid)
        elif bq.get("answer") != rq.get("answer"):
            kept_answer.append((qid, bq.get("answer"), rq.get("answer")))

    out = [by_id[i] for i in order]

    shutil.copy(DATA, DATA + ".bak")
    json.dump(out, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    types = {}
    for q in out:
        types[q.get("type")] = types.get(q.get("type"), 0) + 1
    print(f"✅ 已写入 {DATA}（原文件备份为 {os.path.basename(DATA)}.bak）")
    print(f"   总题数 {len(out)} | 类型 {types} | 含代码 {sum(1 for q in out if q.get('code'))}")
    if patched:
        print(f"   补齐代码 {len(patched)} 题：{patched[:5]}{'...' if len(patched) > 5 else ''}")
    if added:
        print(f"   从根目录追加 {len(added)} 题：{added[:5]}")
    if kept_answer:
        print(f"   ⚠️ {len(kept_answer)} 题答案两边不一致，已保留 data 的（请人工确认）：")
        for qid, a, b in kept_answer[:10]:
            print(f"      {qid}: data={a!r} 根目录={b!r}")


if __name__ == "__main__":
    main()
