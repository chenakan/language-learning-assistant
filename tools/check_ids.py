"""知识点 ID 一致性自检。

用途：knowledge_ids.json 被人手工改过之后，确认 mock.py 里引用的
所有 ID 都还能在 json 里找到，避免出题被白名单过滤、错题归不了类。

用法（在仓库根目录下）：
    python tools/check_ids.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
KB_FILE = os.path.join(ROOT, "knowledge_ids.json")

if not os.path.exists(KB_FILE):
    print(f"❌ 找不到 {KB_FILE}")
    sys.exit(1)

with open(KB_FILE, encoding="utf-8") as f:
    kb = json.load(f)

ids = [x.get("id") for x in kb]
id_set = set(ids)

problems = []

# 1. json 自身：重复 ID / 缺字段
if len(ids) != len(id_set):
    dup = [i for i in id_set if ids.count(i) > 1]
    problems.append(f"json 里有重复 ID：{dup}")

for i, item in enumerate(kb):
    for key in ("id", "name", "chapter"):
        if not item.get(key):
            problems.append(f"json 第 {i + 1} 条缺字段 {key}：{item}")

# 2. mock.py 引用
try:
    import mock
except Exception as exc:
    print(f"❌ 导入 mock.py 失败：{exc}")
    sys.exit(1)

def check_refs(name, refs):
    bad = sorted({r for r in refs if r and r not in id_set})
    if bad:
        problems.append(f"{name} 引用了 json 里不存在的 ID：{bad}")

check_refs("题库 QUESTIONS", [q.get("knowledge_id") for q in mock.QUESTIONS])

for attr in ("DEMO_MISTAKES", "DEMO_GOALS", "DEMO_PRACTICE"):
    data = getattr(mock, attr, None)
    if isinstance(data, list):
        check_refs(attr, [x.get("knowledge_id") for x in data if isinstance(x, dict)])

for attr in ("SUGGESTIONS", "KNOWLEDGE_HINTS", "MOCK_HINTS"):
    hints = getattr(mock, attr, None)
    if isinstance(hints, dict):
        check_refs(f"{attr} 学习建议", list(hints.keys()))

legacy = getattr(mock, "LEGACY_ID_MAP", {})
check_refs("LEGACY_ID_MAP 映射目标", list(legacy.values()))

# 3. 新旧 ID 撞车：旧 ID 恰好也是某个新 ID
clash = sorted(set(legacy.keys()) & id_set)
if clash:
    problems.append(f"LEGACY_ID_MAP 的旧 ID 与新 ID 重名：{clash}")

# ---------- 输出 ----------
print(f"知识点总数：{len(kb)}")
from collections import Counter

# Windows 控制台默认 GBK，输出 emoji 会抛 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
for ch, n in Counter(x.get("chapter") for x in kb).items():
    print(f"  {ch}：{n}")

print(f"题库题目数：{len(mock.QUESTIONS)}")

if problems:
    print("\n❌ 发现 %d 个问题：" % len(problems))
    for p in problems:
        print("  -", p)
    sys.exit(1)

print("\n✅ 全部一致：json 结构正常，mock.py 引用的 ID 全部命中")
