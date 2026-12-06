"""知识点 ID 迁移：把本地 SQLite 里的旧 ID 换成团队标准 ID。

用法：
    python tools/migrate_knowledge_ids.py            # 预演，只打印不改
    python tools/migrate_knowledge_ids.py --apply    # 真正执行

会扫描 app/data/ 下所有 xiaoyi*.db（默认库 + 各学号库），
更新 mistakes / practice / goals 三张表的 knowledge_id。

背景：v9 之前前端自拟了 23 个知识点 ID，v10 起对齐团队标准 43 个。
历史数据里的旧 ID 不迁移的话，报告页会全部显示「未归类」。
"""

import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import mock

# Windows 控制台默认 GBK，输出 emoji 会抛 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

_CANDIDATES = [
    os.path.join(ROOT, "deploy", "volumes", "frontend-data"),
    os.path.join(ROOT, "data"),
]
DATA_DIR = next((d for d in _CANDIDATES if os.path.isdir(d)), _CANDIDATES[0])
LEGACY = mock.LEGACY_ID_MAP


def _dbs():
    if not os.path.isdir(DATA_DIR):
        return []
    return [os.path.join(DATA_DIR, f) for f in os.listdir(DATA_DIR)
            if f.startswith("xiaoyi") and f.endswith(".db")]


def _tables(conn):
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {r[0] for r in rows}


def migrate(path: str, apply: bool) -> int:
    conn = sqlite3.connect(path)
    tables = _tables(conn)
    changed = 0

    for old, new in LEGACY.items():
        for table in ("mistakes", "practice"):
            if table not in tables:
                continue
            n = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE knowledge_id=?", (old,)).fetchone()[0]
            if n:
                changed += n
                print(f"  {os.path.basename(path)} · {table}: {old} → {new}（{n} 条）")
                if apply:
                    conn.execute(f"UPDATE {table} SET knowledge_id=? WHERE knowledge_id=?", (new, old))

        if "goals" in tables:
            n = conn.execute("SELECT COUNT(*) FROM goals WHERE knowledge_id=?", (old,)).fetchone()[0]
            if n:
                changed += n
                exists = conn.execute("SELECT 1 FROM goals WHERE knowledge_id=?", (new,)).fetchone()
                print(f"  {os.path.basename(path)} · goals: {old} → {new}（{n} 条"
                      + ("，目标已存在则删除旧行）" if exists else "）"))
                if apply:
                    if exists:
                        conn.execute("DELETE FROM goals WHERE knowledge_id=?", (old,))
                    else:
                        conn.execute("UPDATE goals SET knowledge_id=? WHERE knowledge_id=?", (new, old))

    if apply:
        conn.commit()
    conn.close()
    return changed


def main():
    apply = "--apply" in sys.argv
    dbs = _dbs()
    if not dbs:
        print(f"没找到数据库：{DATA_DIR}")
        return

    print(f"{'执行' if apply else '预演'}模式，共 {len(dbs)} 个库\n")
    total = 0
    for db in dbs:
        total += migrate(db, apply)

    print(f"\n{'✅ 已更新' if apply else 'ℹ️ 待更新'} {total} 条记录")
    if not apply and total:
        print("确认无误后执行：python tools/migrate_knowledge_ids.py --apply")


if __name__ == "__main__":
    main()
