"""掌握度算法单测（方案 §9.4 D4：掌握度算法 + 单测）"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))
import mastery

NOW = 1_700_000_000.0
DAY = 86400.0


def rec(correct, days_ago, kid="pointer.basic"):
    return {"knowledge_id": kid, "correct": correct, "ts": NOW - days_ago * DAY}


class TestMastery(unittest.TestCase):
    def test_no_records_unevaluated(self):
        self.assertIsNone(mastery.mastery_score([], NOW))
        self.assertIsNone(mastery.weighted_accuracy([], NOW))

    def test_all_correct_recent(self):
        rs = [rec(True, 0), rec(True, 1)]
        self.assertEqual(mastery.mastery_score(rs, NOW), 100.0)

    def test_all_wrong(self):
        self.assertEqual(mastery.mastery_score([rec(False, 0)], NOW), 0.0)

    def test_mixed_half(self):
        rs = [rec(True, 0), rec(False, 0)]
        self.assertEqual(mastery.mastery_score(rs, NOW), 50.0)

    def test_recent_outweighs_old(self):
        # 7 天前做对（权重 0.5），现在做错（权重 1）→ 1/3 ≈ 33.3
        rs = [rec(True, 7), rec(False, 0)]
        self.assertEqual(mastery.mastery_score(rs, NOW), 33.3)

    def test_wrong_then_correct_improves(self):
        rs = [rec(False, 0)]
        s1 = mastery.mastery_score(rs, NOW)
        rs.append(rec(True, 0))
        s2 = mastery.mastery_score(rs, NOW)
        self.assertLess(s1, s2)  # 做对一题分数可见变化（验收要求）

    def test_correct_then_wrong_drops(self):
        rs = [rec(True, 0)]
        s1 = mastery.mastery_score(rs, NOW)
        rs.append(rec(False, 0))
        self.assertGreater(s1, mastery.mastery_score(rs, NOW))

    def test_update_mastery_appends_and_scores(self):
        rs = []
        s = mastery.update_mastery(rs, "array.out_of_bounds", False, NOW)
        self.assertEqual(s, 0.0)
        self.assertEqual(len(rs), 1)
        s = mastery.update_mastery(rs, "array.out_of_bounds", True, NOW)
        self.assertEqual(s, 50.0)
        # 其他知识点不受影响
        self.assertIsNone(mastery.mastery_score(
            [r for r in rs if r["knowledge_id"] == "flow.loops"], NOW))

    def test_decay_half_life(self):
        self.assertAlmostEqual(mastery._weight(7), 0.5)
        self.assertAlmostEqual(mastery._weight(14), 0.25)
        self.assertAlmostEqual(mastery._weight(0), 1.0)

    def test_weak_points_order(self):
        rs = [rec(False, 0, "pointer.basic"),
              rec(True, 0, "basic.io"), rec(True, 0, "basic.io"),
              rec(False, 0, "memory.malloc_free"), rec(False, 0, "memory.malloc_free")]
        ids = ["basic.io", "pointer.basic", "memory.malloc_free", "flow.loops"]
        weak = mastery.weak_points(rs, ids, k=3, now=NOW)
        # memory(0分,2错) 先于 pointer(0分,1错)，basic.io(100分) 最后，未评估 flow.loops 排已评估之后
        self.assertEqual(weak, ["memory.malloc_free", "pointer.basic", "basic.io"])

    def test_weak_points_unevaluated_last(self):
        weak = mastery.weak_points([], ["a", "b"], k=2, now=NOW)
        self.assertEqual(set(weak), {"a", "b"})


if __name__ == "__main__":
    unittest.main()