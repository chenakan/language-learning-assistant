"""掌握度算法（实施方案 §8.4，透明可解释）

掌握度 = 近期作答加权正确率 × 100
- 权重按时间指数衰减：每过 7 天权重减半（越近越重要）
- 新错题计入一次错误作答
- 无记录 → None（展示为"未评估"）
"""

import time

HALF_LIFE_DAYS = 7.0


def _weight(age_days: float) -> float:
    return 0.5 ** (max(0.0, age_days) / HALF_LIFE_DAYS)


def weighted_accuracy(records: list, now: float | None = None) -> float | None:
    """records: [{correct: bool, ts: epoch秒}]，返回加权正确率或 None。"""
    now = time.time() if now is None else now
    num = den = 0.0
    for r in records:
        w = _weight((now - float(r["ts"])) / 86400.0)
        den += w
        if r.get("correct"):
            num += w
    return None if den == 0 else num / den


def mastery_score(records: list, now: float | None = None) -> float | None:
    """掌握度 0–100（保留 1 位小数），无记录返回 None。"""
    acc = weighted_accuracy(records, now)
    return None if acc is None else round(acc * 100, 1)


def update_mastery(records: list, knowledge_id: str, is_correct: bool,
                   now: float | None = None) -> float | None:
    """落一条作答记录并返回该知识点最新掌握度（对应方案 update_mastery 骨架）。"""
    now = time.time() if now is None else now
    records.append({"knowledge_id": knowledge_id, "correct": bool(is_correct), "ts": now})
    return mastery_score([r for r in records if r["knowledge_id"] == knowledge_id], now)


def weak_points(records: list, knowledge_ids: list, k: int = 3,
                now: float | None = None) -> list:
    """薄弱点 Top-k：已评估按掌握度升序，未评估排其后（待摸底），
    同分按错题数（错误作答次数）多的优先。"""
    def stat(kid):
        rs = [r for r in records if r["knowledge_id"] == kid]
        score = mastery_score(rs, now)
        mistakes = sum(1 for r in rs if not r.get("correct"))
        return score, mistakes

    ranked = []
    for kid in knowledge_ids:
        score, mistakes = stat(kid)
        ranked.append((score is None, score if score is not None else 0.0, -mistakes, kid))
    ranked.sort()
    return [x[3] for x in ranked[:k]]