"""学习报告契约校验脚本（五号位 · 联调回归用）。

用法：
    python tests/validate_report_contract.py [样例JSON路径]

不带参数时默认校验 fixtures/learning_report_sample.json（四号位 2026-11-22 真实样例）。
退出码 0 = 全部通过；1 = 存在失败项。联调时四号位每发一版新样例，重跑一次本脚本即可。

校验依据：学习报告核心契约 v1，字段说明见 docs/interface-contract.md §1。
"""

import json
import os
import re
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SAMPLE = os.path.join(BASE_DIR, "fixtures", "learning_report_sample.json")

# 与契约 §0 完全一致的知识点白名单
WHITELIST = [
    
  "basics.data.type", "basics.variable.init", "basics.operator.precedence", "basics.integer.division", "basics.type.conversion", "basics.format.io",
  "control.if.else", "control.switch.break", "control.for.boundary", "control.while.do", "control.break.continue", "control.nested.loop",
  "array.basic", "array.out.of.bounds", "string.termination", "array.parameter.decay", "string.copy.compare",
  "func.declaration", "func.pass.by.value", "func.return", "func.local.scope", "func.recursion", "func.prototype.missing", "func.array.parameter",
  "struct.memory.alignment", "struct.pointer.access", "struct.array", "file.open.mode", "file.binary.io", "file.close",
  "pointer.basic", "pointer.array.relation", "pointer.dangling", "memory.malloc.free", "pointer.null", "pointer.const", "pointer.string", "memory.realloc",
  "preprocessor.macro", "preprocessor.header.guard", "preprocessor.conditional", "stdlib.formatted.io", "stdlib.dynamic.memory"


]

STATUS_ENUM = {"未评估", "已达成", "已逾期", "进行中"}

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))


def validate(sample: dict):
    # ---------- 顶层结构 ----------
    check("type == \"learning_report\"", sample.get("type") == "learning_report")
    check("version == 1 且为 number",
          sample.get("version") == 1 and isinstance(sample.get("version"), (int, float)))
    reply = sample.get("reply")
    check("reply 为字符串、非 JSON 代码块",
          isinstance(reply, str) and not reply.strip().startswith("```"))

    report = sample.get("report")
    check("report 为对象", isinstance(report, dict))
    if not isinstance(report, dict):
        return
    check("generated_ts 为 number", isinstance(report.get("generated_ts"), (int, float)))
    check("storage_scope == \"conversation\"", report.get("storage_scope") == "conversation")
    check("total_attempts 为整数", isinstance(report.get("total_attempts"), int))
    check("correct_attempts 为整数", isinstance(report.get("correct_attempts"), int))

    # ---------- mastery ----------
    mastery = report.get("mastery", [])
    check("mastery 为数组", isinstance(mastery, list))
    check("mastery[].knowledge_id 全部在白名单",
          all(m.get("knowledge_id") in WHITELIST for m in mastery))
    check("mastery 按分数升序",
          all(mastery[i]["score"] <= mastery[i + 1]["score"] for i in range(len(mastery) - 1)))
    check("mastery[].score 在 0-100 且保留 1 位小数",
          all(isinstance(m.get("score"), (int, float)) and 0 <= m["score"] <= 100
              and round(m["score"], 1) == m["score"] for m in mastery))

    # ---------- weak_points ----------
    wp = report.get("weak_points", [])
    check("weak_points[].score 全部 < 60", all(w.get("score", 60) < 60 for w in wp))
    check("weak_points 最多 5 项", len(wp) <= 5)

    # ---------- mistake_distribution ----------
    md = report.get("mistake_distribution", {})
    check("mistake_distribution 为对象、值为整数",
          isinstance(md, dict) and all(isinstance(v, int) for v in md.values()))

    # ---------- goals ----------
    goals = report.get("goals", [])
    check("goals 为数组", isinstance(goals, list))
    check("goals[].status 全部在枚举内", all(g.get("status") in STATUS_ENUM for g in goals))
    gen_ts = report.get("generated_ts", 0)
    for g in goals:
        kid = g.get("knowledge_id", "?")
        check(f"goal {kid} knowledge_id 在白名单", kid in WHITELIST)
        check(f"goal {kid} deadline_ts 为 number", isinstance(g.get("deadline_ts"), (int, float)))
        cur, tgt, gap, dl, status = (g.get("current_score"), g.get("target_score"),
                                     g.get("gap"), g.get("deadline_ts"), g.get("status"))
        if cur is None:
            # 契约 §1.4：有目标无作答时 current_score=null, gap=null, status=未评估
            check(f"goal {kid} 空值规则（null/null/未评估）",
                  gap is None and status == "未评估")
        else:
            check(f"goal {kid} gap == max(target-current, 0)",
                  gap is not None and abs(gap - max(round(tgt - cur, 1), 0.0)) < 0.06)
            if cur >= tgt:
                check(f"goal {kid} 已达成规则", status == "已达成")
            elif isinstance(dl, (int, float)) and dl < gen_ts:
                check(f"goal {kid} 已逾期规则", status == "已逾期")
            else:
                check(f"goal {kid} 进行中规则", status == "进行中")

    # ---------- trend ----------
    t = report.get("trend", {})
    check("trend 三字段齐全",
          isinstance(t, dict) and set(t.keys()) == {"recent_7d_accuracy",
                                                    "previous_7d_accuracy", "change"})
    if t.get("recent_7d_accuracy") is not None and t.get("previous_7d_accuracy") is not None:
        expect = round(t["recent_7d_accuracy"] - t["previous_7d_accuracy"], 1)
        check("change == recent - previous（百分点）",
              t.get("change") is not None and abs(t["change"] - expect) < 0.06,
              f"change={t.get('change')}，期望≈{expect}")

    # ---------- reply 与结构化数据一致性 ----------
    if isinstance(reply, str):
        check("reply 作答次数与 total_attempts 一致",
              f"总作答 {report.get('total_attempts')} 次" in reply)
        m = re.search(r"错题分布（共 (\d+) 条）", reply)
        check("reply 错题总数与 mistake_distribution 合计一致",
              m is not None and int(m.group(1)) == sum(md.values()),
              f"reply={m.group(1) if m else '未找到'}，合计={sum(md.values())}")
        if t.get("recent_7d_accuracy") is not None:
            check("reply 趋势数值与 trend 一致",
                  f"{t['recent_7d_accuracy']:.1f}%" in reply
                  and f"{t['previous_7d_accuracy']:.1f}%" in reply
                  and f"{t['change']:.1f}" in reply)
        m2 = re.search(r"其余 (\d+) 个知识点", reply)
        check("reply 未评估知识点数 + 已评估数 == 白名单总数(43)",
              m2 is not None and int(m2.group(1)) + len(mastery) == len(WHITELIST),
              f"其余 {m2.group(1) if m2 else '?'} + 已评估 {len(mastery)}，白名单 {len(WHITELIST)}")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SAMPLE
    with open(path, encoding="utf-8") as f:
        sample = json.load(f)
    validate(sample)

    print(f"校验文件：{path}\n")
    print(f"{'检查项':<46}{'结果'}")
    failed = 0
    for name, ok, detail in results:
        mark = "✅" if ok else f"❌ {detail}"
        print(f"{name:<46}{mark}")
        if not ok:
            failed += 1
    print(f"\n通过 {len(results) - failed}/{len(results)}")
    if failed:
        print("存在失败项，请对照学习报告契约与 docs/frontend.md 排查。")
        sys.exit(1)
    print("全部通过。")


if __name__ == "__main__":
    main()
