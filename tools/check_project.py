"""项目结构自检 / 清理。

用途：Streamlit 报「两个页面都叫 /main」或页面进不去时，先跑这个。

    python check_project.py          # 只检查
    python check_project.py --fix    # 检查并清理可安全删除的产物

检查项：
1. 仓库里是否有多个 main.py（重复解压 / 手动复制导致入口冲突）
2. pages/ 下是否有重复页面（同名文件、副本文件）
3. 是否有嵌套的重复目录（AI学科助教/AI学科助教）
4. 是否有 __pycache__ / data / .pytest_cache 等产物
"""

import os
import shutil
import sys

# Windows 控制台默认 GBK，输出 emoji 会抛 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 脚本位于 tools/，仓库根目录是它的上一级
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = ROOT
APP = ROOT


def _walk(base):
    for dirpath, dirnames, filenames in os.walk(base):
        # 跳过版本库、依赖与容器运行数据，避免把运行时文件误判为项目文件
        dirnames[:] = [
            d for d in dirnames
            if d not in (".git", "node_modules", "volumes", ".venv", "venv", "site-packages")
        ]
        yield dirpath, dirnames, filenames


def check():
    problems = []

    # 1. 多个 main.py
    mains = []
    for dirpath, _, files in _walk(BASE):
        if "main.py" in files:
            mains.append(os.path.relpath(os.path.join(dirpath, "main.py"), BASE))
    if len(mains) > 1:
        problems.append(("重复入口", f"发现 {len(mains)} 个 main.py：{mains}\n"
                                   "Streamlit 会把它们都当入口，报「两个页面都叫 /main」。"
                                   "只保留根目录的 main.py，其余删除。"))

    # 2. pages 下重复页面
    pages_dir = os.path.join(APP, "pages")
    if os.path.isdir(pages_dir):
        names = [f for f in os.listdir(pages_dir) if f.endswith(".py")]
        stems = {}
        for f in names:
            stem = f.split("_", 1)[-1].replace(".py", "")
            stems.setdefault(stem, []).append(f)
        for stem, fs in stems.items():
            if len(fs) > 1:
                problems.append(("重复页面", f"pages/ 下「{stem}」有多个文件：{fs}"))
        if "main.py" in names:
            problems.append(("页面冲突", "pages/ 里不该有 main.py，会与入口冲突。"))

    # 3. 嵌套重复目录
    for dirpath, dirnames, _ in _walk(BASE):
        base = os.path.basename(dirpath)
        for d in list(dirnames):
            if d == base and d not in ("pages",):
                problems.append(("嵌套目录", f"{os.path.relpath(dirpath, BASE)}/"
                                          f"{d} 与父目录同名，疑似重复解压。"))

    # 4. 产物文件
    junk = []
    for dirpath, dirnames, _ in _walk(BASE):
        for d in list(dirnames):
            if d in ("__pycache__", ".pytest_cache"):
                junk.append(os.path.join(dirpath, d))
    if junk:
        problems.append(("可清理", f"{len(junk)} 个缓存/数据目录（不影响运行）："
                                + ", ".join(os.path.relpath(j, BASE) for j in junk[:5])))

    return problems, junk


def main():
    fix = "--fix" in sys.argv
    print(f"项目根：{BASE}")
    print(f"应用目录：{APP}")
    print("-" * 60)

    if not os.path.isdir(APP):
        print("❌ 找不到项目目录。请确认脚本位于仓库的 tools/ 下。")
        return

    problems, junk = check()
    blocking = [p for p in problems if p[0] != "可清理"]

    if not blocking:
        print("✅ 未发现入口冲突或重复页面，可以直接启动：")
        print("   streamlit run main.py")
    else:
        for kind, msg in blocking:
            print(f"❌ [{kind}] {msg}")
        print("\n处理建议：删除多余的 main.py / 重复页面 / 嵌套目录后重试。")

    if junk:
        print(f"\nℹ️  {len(junk)} 个缓存目录可安全删除。")
        if fix:
            for j in junk:
                shutil.rmtree(j, ignore_errors=True)
            print("🧹 已清理。")
        else:
            print("   加 --fix 自动清理。")


if __name__ == "__main__":
    main()
