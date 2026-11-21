import json
import os
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "dify_dsl", "c_language_tutor_agent.yml"), encoding="utf-8") as f:
    APP = yaml.safe_load(f)


def node_main(node_id):
    node = next(n for n in APP["workflow"]["graph"]["nodes"] if n["id"] == node_id)
    namespace = {}
    exec(node["data"]["code"], namespace)
    return namespace["main"]


class TestWorkflowCode(unittest.TestCase):
    def test_weak_points_have_deterministic_default(self):
        result = node_main("weak_calc")("[]", "[]")
        self.assertEqual(result["weak_ids"],
                         "pointer.basic,pointer.array_relation,memory.malloc_free")
        self.assertIn("暂无", result["weak_text"])

    def test_generator_rejects_unknown_knowledge_id(self):
        raw = json.dumps([{
            "knowledge_id": "not.exists", "type": "choice", "stem": "题",
            "options": ["A. 1", "B. 2", "C. 3", "D. 4"],
            "answer": "A", "explanation": "", "difficulty": 1, "code": "",
        }], ensure_ascii=False)
        result = node_main("gen_check")(raw)
        self.assertEqual(result["count"], "0")
        self.assertEqual(result["bank"], "[]")

    def test_generator_accepts_new_id_and_output_code(self):
        raw = json.dumps([{
            "knowledge_id": "pointer.string", "type": "output_predict",
            "stem": "以下代码输出什么？", "options": [], "answer": "3",
            "explanation": "a[2] 为 3", "difficulty": 1,
            "code": "#include <stdio.h>\nint main(void){int a[]={1,2,3};printf(\"%d\",a[2]);return 0;}",
        }], ensure_ascii=False)
        result = node_main("gen_check")(raw)
        self.assertEqual(result["count"], "1")
        self.assertIn("int main", json.loads(result["bank"])[0]["code"])
        self.assertIn("```c\n#include <stdio.h>", result["reply"])
        self.assertNotIn("答案：3", result["reply"])

    def test_grade_prep_uses_saved_output_code(self):
        code = "#include <stdio.h>\nint main(void){printf(\"20\");return 0;}"
        raw = json.dumps({"question_no": 1, "knowledge_id": "pointer.basic",
                          "type": "output_predict", "student_answer": "20", "code": ""})
        bank = json.dumps([{"knowledge_id": "pointer.basic", "type": "output_predict",
                            "stem": "输出什么？", "options": [], "answer": "20",
                            "code": code, "difficulty": 1}], ensure_ascii=False)
        result = node_main("grade_prep")(raw, bank)
        self.assertEqual(json.loads(result["body"])["code"], code)

    def test_grade_prep_honors_programming_submission(self):
        raw = json.dumps({"question_no": 1, "knowledge_id": "pointer.basic",
                          "type": "programming", "student_answer": "",
                          "code": "int main(void){return 0;}"})
        bank = json.dumps([{"knowledge_id": "pointer.basic", "type": "choice",
                            "stem": "题", "options": ["A", "B", "C", "D"],
                            "answer": "A", "difficulty": 1}], ensure_ascii=False)
        result = node_main("grade_prep")(raw, bank)
        self.assertEqual(result["ptype"], "programming")
        self.assertEqual(json.loads(result["body"])["type"], "compile_check")

    def test_invalid_generated_code_does_not_change_records(self):
        response = json.dumps({"correct": False, "feedback": "编译失败",
                               "detail": {"compile_ok": False}}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 200, "pointer.basic", "output_predict", "true",
            "20", "20", "题", "", "", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])
        self.assertIn("不计成绩", result["reply"])

    def test_real_wrong_answer_still_changes_records(self):
        response = json.dumps({"correct": False, "feedback": "输出不对",
                               "detail": {"compile_ok": True}}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 200, "pointer.basic", "output_predict", "true",
            "21", "20", "题", "", "", "[]", "[]")
        self.assertEqual(len(json.loads(result["new_records"])), 1)
        self.assertEqual(len(json.loads(result["new_mistakes"])), 1)


if __name__ == "__main__":
    unittest.main()
