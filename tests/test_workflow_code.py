import json
import os
import time
import unittest
from datetime import datetime, timezone

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "dify_dsl", "c_language_tutor_agent.yml"), encoding="utf-8") as f:
    APP = yaml.safe_load(f)

STANDARD_IDS = {
    "basics.data.type", "basics.variable.init", "basics.operator.precedence",
    "basics.integer.division", "basics.type.conversion", "basics.format.io",
    "control.if.else", "control.switch.break", "control.for.boundary",
    "control.while.do", "control.break.continue", "control.nested.loop",
    "array.basic", "array.out.of.bounds", "string.termination",
    "array.parameter.decay", "string.copy.compare",
    "func.declaration", "func.pass.by.value", "func.return", "func.local.scope",
    "func.recursion", "func.prototype.missing", "func.array.parameter",
    "struct.memory.alignment", "struct.pointer.access", "struct.array",
    "file.open.mode", "file.binary.io", "file.close",
    "pointer.basic", "pointer.array.relation", "pointer.dangling",
    "memory.malloc.free", "pointer.null", "pointer.const", "pointer.string",
    "memory.realloc", "preprocessor.macro", "preprocessor.header.guard",
    "preprocessor.conditional", "stdlib.formatted.io", "stdlib.dynamic.memory",
}
LEGACY_IDS = (
    "basics.data_type", "basics.variable_init", "basics.operator_precedence",
    "basics.integer_division", "basics.type_conversion", "basics.format_io",
    "control.if_else", "control.switch_break", "control.for_boundary",
    "control.while_do", "control.break_continue", "control.nested_loop",
    "array.out_of_bounds", "array.parameter_decay", "string.copy_compare",
    "func.basic", "func.params", "pointer.array_relation", "memory.malloc_free",
    "struct.memory_alignment", "struct.pointer_access", "file.open_mode",
    "file.binary_io", "preprocessor.header_guard", "stdlib.formatted_io",
    "stdlib.dynamic_memory",
)


def node_main(node_id):
    node = next(n for n in APP["workflow"]["graph"]["nodes"] if n["id"] == node_id)
    namespace = {}
    exec(node["data"]["code"], namespace)
    return namespace["main"]


class TestWorkflowCode(unittest.TestCase):
    def test_weak_points_have_deterministic_default(self):
        result = node_main("weak_calc")("[]", "[]", "[]")
        self.assertEqual(result["weak_ids"],
                         "pointer.basic,pointer.array.relation,memory.malloc.free")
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

    def test_generator_accepts_programming_and_prepares_l4(self):
        ref_code = ('#include <stdio.h>\nint main(void){int a,b;scanf("%d%d",&a,&b);'
                    'printf("%d",a+b);return 0;}')
        cases = [{"input": "1 2\n", "expected": "3"},
                 {"input": "-5 8\n", "expected": "3"}]
        raw = json.dumps([{
            "knowledge_id": "basics.format.io", "type": "programming",
            "stem": "输入两个整数 a、b，输出它们的和。", "code": "",
            "options": [], "answer": "", "explanation": "读入两个整数并求和",
            "difficulty": 1, "reviewer": "二号位", "ref_code": ref_code,
            "cases": cases,
        }], ensure_ascii=False)
        generated = node_main("gen_check")(raw)
        self.assertEqual(generated["count"], "1")
        self.assertNotIn("#include", generated["reply"])
        self.assertNotIn("expected", generated["reply"])
        question = json.loads(generated["bank"])[0]
        self.assertEqual(question["type"], "programming")
        self.assertEqual(question["cases"], cases)
        self.assertEqual(question["answer"], ref_code)
        submission = json.dumps({
            "question_no": 1, "knowledge_id": "basics.format.io",
            "type": "programming", "student_answer": "",
            "code": "int main(void){return 0;}",
        })
        prepared = node_main("grade_prep")(submission, generated["bank"])
        body = json.loads(prepared["body"])
        self.assertEqual(prepared["ptype"], "programming")
        self.assertEqual(body["type"], "programming")
        self.assertEqual(body["code"], "int main(void){return 0;}")
        self.assertEqual(body["cases"], cases)
        self.assertEqual(prepared["correct_answer"], ref_code)
        response = json.dumps({"correct": False, "evaluated": True,
                               "feedback": "用例未通过", "detail": {"compile_ok": True}})
        graded = node_main("grade_result")(
            response, 200, prepared["knowledge_id"], prepared["ptype"], prepared["matched"],
            prepared["student_answer"], prepared["correct_answer"], prepared["question_summary"],
            prepared["l1_correct"], prepared["l1_feedback"], "[]", "[]")
        mistake = json.loads(graded["new_mistakes"])[0]
        self.assertEqual(mistake["my_answer"], "int main(void){return 0;}")
        self.assertEqual(mistake["correct_answer"], ref_code)

    def test_generator_rejects_invalid_programming_cases(self):
        question = {
            "knowledge_id": "basics.format.io", "type": "programming",
            "stem": "编写程序", "code": "", "options": [], "answer": "",
            "explanation": "程序应返回 0", "difficulty": 1,
            "ref_code": "int main(void){return 0;}",
            "cases": [{"input": "", "expected": ""}],
        }
        invalid_cases = [
            [],
            [{"input": "", "expected_output": ""}],
            [{"input": "", "expected": ""}] * 21,
        ]
        for cases in invalid_cases:
            with self.subTest(cases=len(cases)):
                result = node_main("gen_check")(json.dumps([dict(question, cases=cases)]))
                self.assertEqual(result["count"], "0")
                self.assertEqual(result["bank"], "[]")

    def test_generator_rejects_code_write_alias(self):
        raw = json.dumps([{
            "knowledge_id": "basics.format.io", "type": "code_write",
            "stem": "编写程序", "code": "", "options": [], "answer": "",
            "difficulty": 1, "ref_code": "int main(void){return 0;}",
            "cases": [{"input": "", "expected": ""}],
        }])
        result = node_main("gen_check")(raw)
        self.assertEqual(result["count"], "0")

    def test_choice_feedback_and_mistake_include_question_and_explanation(self):
        options = ["A. 指针总是占 8 字节", "B. 数组名永远可以自增",
                   "C. 数组名在多数表达式中会转换为指向首元素的指针",
                   "D. 指针和数组完全相同"]
        explanation = "数组名在多数表达式中会退化为首元素指针，但它不是可修改的指针变量。"
        bank = json.dumps([{
            "knowledge_id": "pointer.array.relation", "type": "choice",
            "stem": "以下关于指针的描述中，哪一项是正确的？",
            "options": options, "answer": "C", "explanation": explanation,
            "difficulty": 1, "code": "",
        }], ensure_ascii=False)
        raw = json.dumps({"question_no": 1, "knowledge_id": "pointer.array.relation",
                          "type": "choice", "student_answer": "B", "code": "",
                          "answer_count": 1})
        prepared = node_main("grade_prep")(raw, bank)
        self.assertIn(options[3], prepared["question_summary"])
        self.assertEqual(prepared["explanation"], explanation)
        server_response = json.dumps({"correct": False, "evaluated": True,
                                      "feedback": "回答错误 ❌ 正确答案是 C。"}, ensure_ascii=False)
        for status, http_body in ((200, server_response), (503, "{}")):
            with self.subTest(status=status):
                graded = node_main("grade_result")(
                    http_body, status, prepared["knowledge_id"], prepared["ptype"],
                    prepared["matched"], prepared["student_answer"], prepared["correct_answer"],
                    prepared["question_summary"], prepared["l1_correct"], prepared["l1_feedback"],
                    "[]", "[]", prepared["explanation"])
                reply = graded["reply"]
                for expected in ("题目：", "你的答案：B", "正确答案：C", "解析：" + explanation):
                    self.assertIn(expected, reply)
                self.assertNotIn("正确答案是 C。", reply)
                if status == 503:
                    self.assertIn("（本地判题）", reply)
                mistake = json.loads(graded["new_mistakes"])[0]
                self.assertEqual(mistake["explanation"], explanation)
                self.assertIn(options[3], mistake["question"])
                listed = node_main("mistake_list")(graded["new_mistakes"])["reply"]
                self.assertIn(options[3], listed)
                self.assertIn("解析：" + explanation, listed)

    def test_multiple_answers_are_not_partially_graded(self):
        bank = json.dumps([{
            "knowledge_id": "pointer.basic", "type": "choice", "stem": f"第{i}题",
            "options": ["A", "B", "C", "D"], "answer": "C", "difficulty": 1,
        } for i in range(1, 4)], ensure_ascii=False)
        raw = json.dumps({"question_no": 1, "knowledge_id": "pointer.basic",
                          "type": "choice", "student_answer": "B", "code": "",
                          "answer_count": 3})
        prepared = node_main("grade_prep")(raw, bank)
        self.assertEqual(prepared["matched"], "false")
        self.assertEqual(prepared["body"], "{}")
        result = node_main("grade_result")(
            "{}", 400, prepared["knowledge_id"], prepared["ptype"], prepared["matched"],
            prepared["student_answer"], prepared["correct_answer"], prepared["question_summary"],
            prepared["l1_correct"], prepared["l1_feedback"], "[]", "[]")
        self.assertIn("逐题分开提交", result["reply"])
        self.assertIn("未判题", result["reply"])
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])

    def test_generator_requires_explanation(self):
        raw = json.dumps([{
            "knowledge_id": "pointer.basic", "type": "choice", "stem": "题",
            "options": ["A", "B", "C", "D"], "answer": "A", "explanation": "",
            "difficulty": 1, "code": "",
        }])
        result = node_main("gen_check")(raw)
        self.assertEqual(result["count"], "0")

    def test_grade_prep_uses_saved_output_code(self):
        code = "#include <stdio.h>\nint main(void){printf(\"20\");return 0;}"
        raw = json.dumps({"question_no": 1, "knowledge_id": "pointer.basic",
                          "type": "output_predict", "student_answer": "20", "code": ""})
        bank = json.dumps([{"knowledge_id": "pointer.basic", "type": "output_predict",
                            "stem": "输出什么？", "options": [], "answer": "20",
                            "code": code, "difficulty": 1}], ensure_ascii=False)
        result = node_main("grade_prep")(raw, bank)
        self.assertEqual(json.loads(result["body"])["code"], code)
        self.assertIn(code, result["question_summary"])

    def test_grade_prep_honors_programming_submission(self):
        raw = json.dumps({"question_no": 1, "knowledge_id": "pointer.basic",
                          "type": "programming", "student_answer": "",
                          "code": "int main(void){return 0;}"})
        bank = json.dumps([{"knowledge_id": "pointer.basic", "type": "choice",
                            "stem": "题", "options": ["A", "B", "C", "D"],
                            "answer": "A", "difficulty": 1}], ensure_ascii=False)
        result = node_main("grade_prep")(raw, bank)
        self.assertEqual(result["ptype"], "compile_check")
        self.assertEqual(json.loads(result["body"])["type"], "compile_check")

    def test_programming_with_test_cases_uses_real_grading(self):
        raw = json.dumps({"question_no": 1, "knowledge_id": "pointer.basic",
                          "type": "programming", "student_answer": "",
                          "code": "int main(void){return 0;}"})
        bank = json.dumps([{"knowledge_id": "pointer.basic", "type": "programming",
                            "stem": "编写程序", "options": [], "answer": "", "difficulty": 1,
                            "cases": [{"input": "", "expected": "0"}]}], ensure_ascii=False)
        prepared = node_main("grade_prep")(raw, bank)
        body = json.loads(prepared["body"])
        self.assertEqual(prepared["ptype"], "programming")
        self.assertEqual(body["type"], "programming")
        self.assertEqual(body["cases"], [{"input": "", "expected": "0"}])
        response = json.dumps({"correct": True, "evaluated": True,
                               "feedback": "全部用例通过", "detail": {"compile_ok": True}})
        result = node_main("grade_result")(
            response, 200, prepared["knowledge_id"], prepared["ptype"], prepared["matched"],
            prepared["student_answer"], prepared["correct_answer"], prepared["question_summary"],
            prepared["l1_correct"], prepared["l1_feedback"], "[]", "[]")
        records = json.loads(result["new_records"])
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0]["correct"])
        self.assertEqual(json.loads(result["new_mistakes"]), [])

    def test_invalid_generated_code_does_not_change_records(self):
        response = json.dumps({"correct": False, "feedback": "编译失败",
                               "detail": {"compile_ok": False}}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 200, "pointer.basic", "output_predict", "true",
            "20", "20", "题", "", "", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])
        self.assertIn("不计成绩", result["reply"])

    def test_compile_failure_any_type_does_not_change_records(self):
        gcc_error = "main.c:3:12: error: expected ';' before '}' token"
        response = json.dumps({"correct": False, "evaluated": True, "feedback": "编译失败",
                               "detail": {"compile_ok": False, "compile_error": gcc_error}},
                              ensure_ascii=False)
        for ptype in ("programming", "fill_blank", "output_predict"):
            with self.subTest(ptype=ptype):
                result = node_main("grade_result")(
                    response, 200, "basics.format.io", ptype, "true",
                    "int main(void){return 0}", "", "题", "", "", "[]", "[]")
                self.assertEqual(json.loads(result["new_records"]), [])
                self.assertEqual(json.loads(result["new_mistakes"]), [])
                self.assertIn("不计成绩", result["reply"])
                self.assertIn(gcc_error, result["reply"])
                self.assertIn("```\n" + gcc_error, result["reply"])

    def test_multiline_answers_wrapped_in_code_block(self):
        student_code = "#include <stdio.h>\nint main(void){printf(\"1\");return 0;}"
        ref_code = "#include <stdio.h>\nint main(void){printf(\"2\");return 0;}"
        response = json.dumps({"correct": False, "evaluated": True, "feedback": "输出不对",
                               "detail": {"compile_ok": True}}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 200, "basics.format.io", "programming", "true",
            student_code, ref_code, "编写程序", "", "", "[]", "[]", "参考实现见正确答案")
        reply = result["reply"]
        self.assertIn("```\n" + student_code, reply)
        self.assertIn("```\n" + ref_code, reply)
        choice = node_main("grade_result")(
            json.dumps({"correct": False, "evaluated": True, "feedback": "回答错误 ❌ 正确答案是 C。"}),
            200, "pointer.basic", "choice", "true", "B", "C", "题干", "false", "回答错误", "[]", "[]")
        self.assertIn("你的答案：B", choice["reply"])
        self.assertNotIn("```\nB", choice["reply"])

    def test_infrastructure_error_not_labeled_as_compile_failure(self):
        response = json.dumps({"correct": None, "evaluated": False, "error_type": "judge_timeout",
                               "feedback": "判题超时，本次不计成绩。",
                               "detail": {"compile_ok": False, "compile_error": "判题超时（外层兜底）"}},
                              ensure_ascii=False)
        result = node_main("grade_result")(
            response, 200, "basics.format.io", "programming", "true",
            "int main(void){return 0}", "", "题", "", "", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertIn("判题超时", result["reply"])
        self.assertNotIn("编译没通过", result["reply"])

    def test_real_wrong_answer_still_changes_records(self):
        response = json.dumps({"correct": False, "feedback": "输出不对",
                               "detail": {"compile_ok": True}}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 200, "pointer.basic", "output_predict", "true",
            "21", "20", "题", "", "", "[]", "[]")
        self.assertEqual(len(json.loads(result["new_records"])), 1)
        self.assertEqual(len(json.loads(result["new_mistakes"])), 1)

    def test_judge_unavailable_does_not_change_records(self):
        response = json.dumps({"correct": None, "evaluated": False,
                               "error_type": "judge_unavailable", "retryable": True,
                               "feedback": "判题服务不可用"}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 503, "pointer.basic", "output_predict", "true",
            "20", "20", "题", "", "", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])
        self.assertIn("不计成绩", result["reply"])

    def test_judge_timeout_does_not_change_records(self):
        response = json.dumps({"correct": None, "evaluated": False,
                               "error_type": "judge_timeout", "retryable": True,
                               "feedback": "判题超时"}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 504, "pointer.basic", "programming", "true",
            "", "", "题", "", "", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])
        self.assertIn("不计成绩", result["reply"])

    def test_invalid_judge_response_does_not_change_records(self):
        response = json.dumps({"correct": "false", "feedback": "非法响应"})
        result = node_main("grade_result")(
            response, 200, "pointer.basic", "output_predict", "true",
            "20", "20", "题", "", "", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])
        self.assertIn("无法识别", result["reply"])

    def test_compile_check_pass_does_not_change_records_or_mastery(self):
        response = json.dumps({"correct": True, "feedback": "编译通过",
                               "detail": {"compile_ok": True}}, ensure_ascii=False)
        result = node_main("grade_result")(
            response, 200, "pointer.basic", "compile_check", "true",
            "", "", "题", "", "", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])
        self.assertIn("不计成绩", result["reply"])
        self.assertNotIn("掌握度", result["reply"])

    def test_choice_missing_answer_key_does_not_record_wrong_answer(self):
        result = node_main("grade_result")(
            "{}", 503, "pointer.basic", "choice", "true",
            "A", "", "题", "false", "回答错误", "[]", "[]")
        self.assertEqual(json.loads(result["new_records"]), [])
        self.assertEqual(json.loads(result["new_mistakes"]), [])
        self.assertIn("未提供标准答案", result["reply"])

    def test_mistake_prompt_supports_brief_error_description(self):
        node = next(n for n in APP["workflow"]["graph"]["nodes"] if n["id"] == "llm_extract")
        prompt = node["data"]["prompt_template"][0]["text"]
        self.assertIn('my_answer 填 "未提供"', prompt)
        self.assertIn("correct_answer_from_ai=true", prompt)
        self.assertIn("若学生只描述了错误现象", prompt)
        self.assertIn("不要直接置空", prompt)
        self.assertIn("不虚构学生未提供的代码", prompt)

    def test_mistake_brief_description_gets_ai_reference_and_persists(self):
        raw = json.dumps({
            "question": "if 语句后误加分号会怎样？",
            "my_answer": "",
            "correct_answer": "if 条件后的分号会形成空语句。",
            "correct_answer_from_ai": True,
            "reason": "学生只描述错误现象",
            "knowledge_id": "control.if.else",
        }, ensure_ascii=False)
        result = node_main("validate")(raw)
        self.assertEqual(result["valid"], "true")
        self.assertIn("if 语句后误加分号会怎样", result["reply"])
        self.assertIn("我的答案：未提供", result["reply"])
        self.assertIn("（AI 参考，请核对）", result["reply"])
        pending = json.loads(result["pending"])
        self.assertEqual(pending["my_answer"], "未提供")
        self.assertNotIn("correct_answer_from_ai", pending)
        committed = node_main("confirm_commit")("确认", result["pending"], "[]", "[]")
        saved = json.loads(committed["new_mistakes"])[0]
        self.assertTrue(saved["correct_answer"].endswith("（AI 参考，请核对）"))
        records = json.loads(committed["new_records"])
        self.assertEqual(records[0]["knowledge_id"], "control.if.else")
        self.assertFalse(records[0]["correct"])
        self.assertEqual(committed["new_pending"], "")

    def test_chat_mistake_confirm_guides_to_formal_page(self):
        # 第7项：聊天登记不声称已保存/已计入掌握度，引导到正式错题页
        pending = json.dumps({
            "question": "题", "my_answer": "A", "correct_answer": "B",
            "reason": "r", "knowledge_id": "control.if.else", "error_type": "待分析",
        }, ensure_ascii=False)
        committed = node_main("confirm_commit")("确认", pending, "[]", "[]")
        reply = committed["reply"]
        self.assertNotIn("已保存到错题本", reply)
        self.assertNotIn("已计入掌握度", reply)
        self.assertIn("错题本页", reply)

    def test_mistake_student_provided_answers_stay_unmodified(self):
        raw = json.dumps({
            "question": "if 语句后误加分号会怎样？",
            "my_answer": "if (x > 0);",
            "correct_answer": "去掉条件后的多余分号",
            "correct_answer_from_ai": False,
            "reason": "分号形成空语句",
            "knowledge_id": "control.if.else",
        }, ensure_ascii=False)
        result = node_main("validate")(raw)
        self.assertEqual(result["valid"], "true")
        mistake = json.loads(result["mistake"])
        self.assertEqual(mistake["my_answer"], "if (x > 0);")
        self.assertEqual(mistake["correct_answer"], "去掉条件后的多余分号")
        self.assertNotIn("AI 参考", result["reply"])

    def test_mistake_missing_correct_answer_still_needs_review(self):
        raw = json.dumps({
            "question": "if 语句后误加分号会怎样？",
            "my_answer": "",
            "correct_answer": "",
            "correct_answer_from_ai": True,
            "reason": "无法可靠给出参考答案",
            "knowledge_id": "control.if.else",
        }, ensure_ascii=False)
        result = node_main("validate")(raw)
        self.assertEqual(result["valid"], "false")
        self.assertEqual(result["pending"], "")
        self.assertIn("信息不全（缺：正确答案）", result["reply"])
        self.assertNotIn("缺：你的答案", result["reply"])
        self.assertEqual(json.loads(result["mistake"])["my_answer"], "未提供")

    def test_learning_goal_is_prioritized_for_practice(self):
        goals = json.dumps([{"knowledge_id": "file.open.mode", "target_score": 80,
                             "deadline_ts": time.time() + 86400, "created_ts": time.time()}])
        result = node_main("weak_calc")("[]", "[]", goals)
        self.assertEqual(result["weak_ids"], "file.open.mode")
        self.assertIn("优先完成学习目标", result["weak_text"])

    def test_set_learning_goal(self):
        raw = json.dumps({"action": "set", "knowledge_id": "pointer.basic",
                          "target_score": 80, "days": 7})
        result = node_main("goal_update")(raw, "[]")
        goal = json.loads(result["new_goals"])[0]
        self.assertEqual(goal["knowledge_id"], "pointer.basic")
        self.assertEqual(goal["target_score"], 80)
        self.assertAlmostEqual(goal["deadline_ts"] - goal["created_ts"], 7 * 86400)
        self.assertIn("已保存学习目标", result["reply"])

    def test_view_and_clear_learning_goal(self):
        goals = json.dumps([
            {"knowledge_id": "pointer.basic", "target_score": 80,
             "deadline_ts": time.time() + 86400, "created_ts": time.time()},
            {"knowledge_id": "file.open.mode", "target_score": 90,
             "deadline_ts": time.time() + 86400, "created_ts": time.time()},
        ])
        view = node_main("goal_update")(json.dumps({"action": "view"}), goals)
        self.assertIn("pointer.basic", view["reply"])
        self.assertIn("file.open.mode", view["reply"])
        cleared = node_main("goal_update")(json.dumps(
            {"action": "clear", "knowledge_id": "pointer.basic"}), goals)
        remaining = json.loads(cleared["new_goals"])
        self.assertEqual([g["knowledge_id"] for g in remaining], ["file.open.mode"])
        cleared_all = node_main("goal_update")(json.dumps(
            {"action": "clear", "knowledge_id": ""}), goals)
        self.assertEqual(json.loads(cleared_all["new_goals"]), [])

    def test_goal_dates_use_utc_plus_eight(self):
        deadline = datetime(2026, 1, 1, 16, 30, tzinfo=timezone.utc).timestamp()
        goals = json.dumps([{"knowledge_id": "pointer.basic", "target_score": 80,
                             "deadline_ts": deadline, "created_ts": deadline - 86400}])
        view = node_main("goal_update")(json.dumps({"action": "view"}), goals)
        self.assertIn("2026-01-02", view["reply"])
        report = node_main("mastery_report")("[]", "[]", goals)
        self.assertIn("2026-01-02", report["reply"])

    def test_unevaluated_goal_reply_is_not_repetitive(self):
        goals = json.dumps([{"knowledge_id": "pointer.dangling", "target_score": 75,
                             "deadline_ts": time.time() + 86400, "created_ts": time.time()}])
        result = node_main("mastery_report")("[]", "[]", goals)
        self.assertIn("尚未评估，目标", result["reply"])
        self.assertNotIn("当前未评估", result["reply"])
        self.assertNotIn("待评估", result["reply"])
        report = json.loads(result["report_json"])
        self.assertEqual(report["goals"][0]["status"], "未评估")
        self.assertIsNone(report["goals"][0]["current_score"])

    def test_goal_rejects_invalid_input(self):
        unknown = node_main("goal_update")(json.dumps(
            {"action": "set", "knowledge_id": "not.exists", "target_score": 80, "days": 7}), "[]")
        self.assertEqual(json.loads(unknown["new_goals"]), [])
        invalid_score = node_main("goal_update")(json.dumps(
            {"action": "set", "knowledge_id": "pointer.basic", "target_score": 101, "days": 7}), "[]")
        self.assertEqual(json.loads(invalid_score["new_goals"]), [])
        self.assertIn("1–100", invalid_score["reply"])

    def test_learning_report_has_goal_gap_and_trend(self):
        now = time.time()
        records = json.dumps([
            {"knowledge_id": "pointer.basic", "correct": True, "ts": now - 86400},
            {"knowledge_id": "pointer.basic", "correct": False, "ts": now - 86400},
            {"knowledge_id": "array.basic", "correct": True, "ts": now - 10 * 86400},
        ])
        goals = json.dumps([{"knowledge_id": "pointer.basic", "target_score": 80,
                             "deadline_ts": now + 3 * 86400, "created_ts": now}])
        result = node_main("mastery_report")(records, "[]", goals)
        report = json.loads(result["report_json"])
        self.assertEqual(report["goals"][0]["current_score"], 50.0)
        self.assertEqual(report["goals"][0]["gap"], 30.0)
        self.assertEqual(report["goals"][0]["status"], "进行中")
        self.assertEqual(report["trend"]["recent_7d_accuracy"], 50.0)
        self.assertEqual(report["trend"]["previous_7d_accuracy"], 100.0)
        self.assertEqual(report["trend"]["change"], -50.0)
        self.assertIn("🎯 学习目标", result["reply"])
        self.assertIn("📈 近7天趋势", result["reply"])

    def test_learning_report_response_envelope_contract(self):
        now = time.time()
        records = json.dumps([
            {"knowledge_id": "pointer.basic", "correct": True, "ts": now},
            {"knowledge_id": "pointer.basic", "correct": False, "ts": now},
        ])
        mistakes = json.dumps([{"knowledge_id": "pointer.basic"}])
        goals = json.dumps([{"knowledge_id": "pointer.basic", "target_score": 80,
                             "deadline_ts": now + 86400, "created_ts": now}])
        result = node_main("mastery_report")(records, mistakes, goals)
        payload = json.loads(result["response_json"])
        self.assertEqual(set(payload), {"type", "version", "reply", "report"})
        self.assertEqual(payload["type"], "learning_report")
        self.assertEqual(payload["version"], 1)
        self.assertEqual(payload["reply"], result["reply"])
        report = payload["report"]
        self.assertEqual(report, json.loads(result["report_json"]))
        self.assertEqual(set(report), {
            "generated_ts", "storage_scope", "total_attempts", "correct_attempts",
            "mastery", "weak_points", "mistake_distribution", "goals", "trend",
        })
        self.assertIsInstance(report["generated_ts"], float)
        self.assertEqual(report["storage_scope"], "conversation")
        self.assertEqual(report["total_attempts"], 2)
        self.assertEqual(report["correct_attempts"], 1)
        self.assertEqual(report["mastery"], [{"knowledge_id": "pointer.basic", "score": 50.0}])
        self.assertEqual(report["weak_points"], report["mastery"])
        self.assertEqual(report["mistake_distribution"], {"pointer.basic": 1})
        goal = report["goals"][0]
        self.assertEqual(set(goal), {
            "knowledge_id", "current_score", "target_score", "gap", "deadline_ts", "status",
        })
        self.assertEqual(goal["current_score"], 50.0)
        self.assertEqual(goal["target_score"], 80.0)
        self.assertEqual(goal["gap"], 30.0)
        self.assertIsInstance(goal["deadline_ts"], float)
        self.assertEqual(goal["status"], "进行中")
        self.assertEqual(report["trend"], {
            "recent_7d_accuracy": 50.0,
            "previous_7d_accuracy": None,
            "change": None,
        })

    def test_learning_report_uses_seven_day_time_decay(self):
        now = time.time()
        records = json.dumps([
            {"knowledge_id": "pointer.basic", "correct": True, "ts": now - 7 * 86400},
            {"knowledge_id": "pointer.basic", "correct": False, "ts": now},
        ])
        result = node_main("mastery_report")(records, "[]", "[]")
        report = json.loads(result["report_json"])
        self.assertEqual(report["mastery"][0]["score"], 33.3)

    def test_weak_points_prefer_more_frequent_mistakes(self):
        now = time.time()
        records = json.dumps([
            {"knowledge_id": "pointer.basic", "correct": False, "ts": now},
            {"knowledge_id": "memory.malloc.free", "correct": False, "ts": now},
            {"knowledge_id": "memory.malloc.free", "correct": False, "ts": now},
        ])
        result = node_main("weak_calc")(records, "[]", "[]")
        self.assertEqual(result["weak_ids"].split(",")[:2],
                         ["memory.malloc.free", "pointer.basic"])

    def test_empty_learning_report_is_structured(self):
        result = node_main("mastery_report")("[]", "[]", "[]")
        report = json.loads(result["report_json"])
        self.assertEqual(json.loads(result["response_json"])["report"], report)
        self.assertEqual(report["total_attempts"], 0)
        self.assertEqual(report["correct_attempts"], 0)
        self.assertEqual(report["mastery"], [])
        self.assertEqual(report["weak_points"], [])
        self.assertEqual(report["mistake_distribution"], {})
        self.assertEqual(report["goals"], [])
        self.assertEqual(report["trend"], {
            "recent_7d_accuracy": None,
            "previous_7d_accuracy": None,
            "change": None,
        })
        self.assertIn("未评估", result["reply"])

    def test_learning_goal_graph_and_report_contract(self):
        graph = APP["workflow"]["graph"]
        node_ids = {n["id"] for n in graph["nodes"]}
        self.assertTrue({"llm_goal_parse", "goal_update", "va_goal", "ans_goal"} <= node_ids)
        edge_pairs = {(e["source"], e["target"]) for e in graph["edges"]}
        self.assertIn(("intent", "llm_goal_parse"), edge_pairs)
        self.assertIn(("goal_update", "va_goal"), edge_pairs)
        variables = {v["name"] for v in APP["workflow"]["conversation_variables"]}
        self.assertIn("learning_goals", variables)
        report_node = next(n for n in graph["nodes"] if n["id"] == "mastery_report")
        self.assertIn("report_json", report_node["data"]["outputs"])
        self.assertIn("response_json", report_node["data"]["outputs"])
        answer_node = next(n for n in graph["nodes"] if n["id"] == "ans_progress")
        self.assertEqual(answer_node["data"]["answer"], "{{#mastery_report.response_json#}}")


    def test_code_whitelists_match_standard_ids(self):
        checked = 0
        for node in APP["workflow"]["graph"]["nodes"]:
            if node["data"].get("type") == "code" and "WL = " in node["data"]["code"]:
                namespace = {}
                exec(node["data"]["code"], namespace)
                self.assertEqual(len(namespace["WL"]), 43, node["id"])
                self.assertEqual(set(namespace["WL"]), STANDARD_IDS, node["id"])
                checked += 1
        self.assertEqual(checked, 7)

    def test_prompt_whitelists_match_standard_ids(self):
        checked = 0
        for node in APP["workflow"]["graph"]["nodes"]:
            if node["data"].get("type") != "llm":
                continue
            text = "\n".join(p.get("text", "") for p in node["data"].get("prompt_template", []))
            if "白名单" not in text:
                continue
            for knowledge_id in STANDARD_IDS:
                self.assertIn(knowledge_id, text, node["id"])
            checked += 1
        self.assertEqual(checked, 4)

    def test_dsl_has_no_legacy_knowledge_ids(self):
        with open(os.path.join(ROOT, "dify_dsl", "c_language_tutor_agent.yml"), encoding="utf-8") as f:
            text = f.read()
        for legacy_id in LEGACY_IDS:
            self.assertNotIn(legacy_id, text)
        self.assertNotIn("function.", text)


    def test_start_inputs_are_hidden_json_strings(self):
        start = next(n for n in APP["workflow"]["graph"]["nodes"] if n["id"] == "start")
        variables = {v["variable"]: v for v in start["data"]["variables"]}
        for name in ("mistakes_json", "records_json", "learning_goals_json"):
            self.assertIn(name, variables)
            self.assertEqual(variables[name]["type"], "paragraph")
            self.assertTrue(variables[name]["hide"])
            self.assertFalse(variables[name]["required"])
            self.assertEqual(variables[name]["default"], "[]")

    def test_persistent_state_reads_from_start_inputs(self):
        expected = {
            "records": ["start", "records_json"],
            "mistakes": ["start", "mistakes_json"],
            "learning_goals": ["start", "learning_goals_json"],
        }
        for node in APP["workflow"]["graph"]["nodes"]:
            if node["data"].get("type") != "code":
                continue
            for variable in node["data"].get("variables", []):
                name = variable["variable"]
                if name in expected:
                    self.assertEqual(variable["value_selector"], expected[name],
                                     f'{node["id"]}.{name}')


    def test_api_gen_outputs_single_question_json(self):
        raw = json.dumps([{
            "knowledge_id": "basics.format.io", "type": "choice",
            "stem": "scanf 读 int 漏了 & 会怎样？", "options": ["A. 正常", "B. 编译错误", "C. 运行时崩溃或未定义行为", "D. 自动补全"],
            "answer": "C", "explanation": "缺少地址导致未定义行为", "difficulty": 2, "code": "",
        }], ensure_ascii=False)
        result = node_main("gen_check")(raw, "【AI 出题】请针对知识点 basics.format.io 出一道题")
        payload = json.loads(result["reply"])
        self.assertEqual(payload["type"], "choice")
        self.assertEqual(payload["answer"], "C")
        self.assertEqual(payload["knowledge_id"], "basics.format.io")
        self.assertIn("stem", payload)
        self.assertIn("explanation", payload)
        self.assertEqual(len(json.loads(result["bank"])), 1)

    def test_api_grade_choice_returns_structured_json(self):
        raw = json.dumps([{
            "knowledge_id": "basics.format.io", "type": "choice", "stem": "题",
            "options": ["A. 1", "B. 2", "C. 3", "D. 4"], "answer": "C",
            "explanation": "解析", "difficulty": 1, "code": "",
        }], ensure_ascii=False)
        bank = node_main("gen_check")(raw, "【AI 出题】basics.format.io")["bank"]
        for answer, expect_correct in (("B. 2", False), ("C. 3", True)):
            with self.subTest(answer=answer):
                query = f"【判题】题目编号：AI·basics.format.io；学生作答：{answer}。"
                prep = node_main("grade_prep")("{}", bank, query)
                self.assertEqual(prep["ptype"], "choice")
                self.assertEqual(prep["matched"], "true")
                resp = json.dumps({"correct": expect_correct, "evaluated": True,
                                   "feedback": "回答正确 ✅" if expect_correct else "回答错误 ❌"})
                graded = node_main("grade_result")(
                    resp, 200, prep["knowledge_id"], prep["ptype"], prep["matched"],
                    prep["student_answer"], prep["correct_answer"], prep["question_summary"],
                    prep["l1_correct"], prep["l1_feedback"], "[]", "[]", prep["explanation"], query)
                payload = json.loads(graded["reply"])
                self.assertEqual(payload["type"], "grade_result")
                self.assertEqual(payload["version"], 1)
                self.assertTrue(payload["evaluated"])
                self.assertEqual(payload["correct"], expect_correct)
                self.assertEqual(payload["score"], 100 if expect_correct else 0)
                self.assertIsNone(payload["error_type"])
                self.assertIsNone(payload["compile_ok"])
                self.assertFalse(payload["retryable"])
                self.assertTrue(payload["record_written"])
                self.assertFalse(payload["mistake_written"])
                self.assertIn("feedback", payload)
                self.assertIn("analysis", payload)

    def test_api_grade_without_question_returns_json(self):
        query = "【判题】题目编号：AI·x；学生作答：B。"
        prep = node_main("grade_prep")("{}", "[]", query)
        self.assertEqual(prep["matched"], "false")
        graded = node_main("grade_result")(
            "{}", 503, prep["knowledge_id"], prep["ptype"], prep["matched"],
            prep["student_answer"], prep["correct_answer"], prep["question_summary"],
            prep["l1_correct"], prep["l1_feedback"], "[]", "[]", "", query)
        payload = json.loads(graded["reply"])
        self.assertFalse(payload["evaluated"])
        self.assertIsNone(payload["correct"])
        self.assertIsNone(payload["score"])
        self.assertEqual(payload["error_type"], "no_question")
        self.assertFalse(payload["retryable"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_mistake_outputs_structured_json(self):
        raw = json.dumps({
            "question": "if 后误加分号会怎样？", "my_answer": "未提供",
            "correct_answer": "形成空语句", "correct_answer_from_ai": True,
            "reason": "分号形成空语句", "error_type": "概念混淆", "knowledge_id": "control.if.else",
        }, ensure_ascii=False)
        result = node_main("validate")(raw, "【错题抽取】请分析错题：if 后面多写了分号")
        payload = json.loads(result["reply"])
        self.assertEqual(payload["question"], "if 后误加分号会怎样？")
        self.assertEqual(payload["error_type"], "概念混淆")
        self.assertEqual(payload["knowledge_id"], "control.if.else")
        self.assertIn("correct_answer", payload)
        self.assertIn("reason", payload)

    def test_api_grade_inline_choice_seed_no_last_practice(self):
        # 方案A：种子题不在 last_practice，判题请求内联题目JSON即可判
        question = {
            "knowledge_id": "basics.format.io", "type": "choice", "stem": "scanf 漏 &",
            "options": ["A. 1", "B. 2", "C. 3", "D. 4"], "answer": "C",
            "explanation": "解析", "difficulty": 2,
        }
        for answer, expect in (("C. 3", "true"), ("B. 2", "false")):
            with self.subTest(answer=answer):
                payload = dict(question, student_answer=answer)
                query = "【判题】" + json.dumps(payload, ensure_ascii=False)
                prep = node_main("grade_prep")("{}", "[]", query)
                self.assertEqual(prep["ptype"], "choice")
                self.assertEqual(prep["matched"], "true")
                self.assertEqual(prep["l1_correct"], expect)
                self.assertEqual(json.loads(prep["body"])["answer"], "C")

    def test_api_grade_inline_output_predict_preserves_code(self):
        code = '#include <stdio.h>\nint main(){\n  int a=12,b=5;\n  printf("%d\\n",a/b);\n  return 0;\n}'
        payload = {
            "knowledge_id": "basics.integer.division", "type": "output_predict",
            "stem": "预测输出", "code": code, "answer": "2",
            "student_answer": "2", "explanation": "整除",
        }
        query = "【判题】" + json.dumps(payload, ensure_ascii=False)
        prep = node_main("grade_prep")("{}", "[]", query)
        self.assertEqual(prep["ptype"], "output_predict")
        self.assertEqual(prep["matched"], "true")
        body = json.loads(prep["body"])
        self.assertEqual(body["type"], "output_predict")
        self.assertEqual(body["expected"], "2")
        self.assertEqual(body["code"], code)  # 换行与花括号完整保留

    def test_api_grade_inline_output_predict_full_chain(self):
        code = '#include <stdio.h>\nint main(){\n  printf("6\\n");\n  return 0;\n}'
        payload = {
            "knowledge_id": "basics.integer.division", "type": "output_predict",
            "stem": "预测输出", "code": code, "answer": "6",
            "student_answer": "6", "explanation": "解析",
        }
        query = "【判题】" + json.dumps(payload, ensure_ascii=False)
        prep = node_main("grade_prep")("{}", "[]", query)
        resp = json.dumps({"correct": True, "evaluated": True,
                           "feedback": "全部 1 个用例通过 ✅", "detail": {"compile_ok": True}})
        graded = node_main("grade_result")(
            resp, 200, prep["knowledge_id"], prep["ptype"], prep["matched"],
            prep["student_answer"], prep["correct_answer"], prep["question_summary"],
            prep["l1_correct"], prep["l1_feedback"], "[]", "[]", prep["explanation"], query)
        out = json.loads(graded["reply"])
        self.assertTrue(out["correct"])
        self.assertEqual(out["score"], 100)
        records = json.loads(graded["new_records"])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["knowledge_id"], "basics.integer.division")

    def test_api_grade_inline_takes_precedence_over_last_practice(self):
        # 内联题目优先于 last_practice，避免种子题误判成上一道AI题
        bank = json.dumps([{
            "knowledge_id": "basics.format.io", "type": "choice", "stem": "旧AI题",
            "options": ["A. 1", "B. 2", "C. 3", "D. 4"], "answer": "A", "explanation": "",
        }], ensure_ascii=False)
        inline = {
            "knowledge_id": "control.if.else", "type": "choice", "stem": "种子题",
            "options": ["A. 1", "B. 2", "C. 3", "D. 4"], "answer": "D",
            "student_answer": "D. 4", "explanation": "",
        }
        query = "【判题】" + json.dumps(inline, ensure_ascii=False)
        prep = node_main("grade_prep")("{}", bank, query)
        self.assertEqual(prep["knowledge_id"], "control.if.else")
        self.assertEqual(prep["correct_answer"], "D")
        self.assertEqual(prep["l1_correct"], "true")

    def test_api_grade_marker_choice_seed(self):
        # 五号位前端标记格式（keep_session=False，last_practice 为空）
        tail = "\n请判分并只输出一个 JSON 对象，字段：score（0-100）/ correct（true 或 false）。"
        for answer, expect in (("C. 3", "true"), ("B. 2", "false")):
            with self.subTest(answer=answer):
                query = ("【判题】题目编号：Q1\n【题型】choice\n【标准答案】C\n"
                         f"【学生作答】{answer}" + tail)
                prep = node_main("grade_prep")("{}", "[]", query)
                self.assertEqual(prep["ptype"], "choice")
                self.assertEqual(prep["matched"], "true")
                self.assertEqual(prep["l1_correct"], expect)
                self.assertEqual(json.loads(prep["body"])["answer"], "C")

    def test_api_grade_marker_output_predict_preserves_code(self):
        code = '#include <stdio.h>\nint main(){\n  int a=12,b=5;\n  printf("%d\\n",a/b);\n  return 0;\n}'
        query = ("【判题】题目编号：Q2\n【题型】output_predict\n【题目代码】\n" + code +
                 "\n【标准答案】2\n【学生作答】2\n请判分并只输出一个 JSON 对象。")
        prep = node_main("grade_prep")("{}", "[]", query)
        self.assertEqual(prep["ptype"], "output_predict")
        self.assertEqual(prep["matched"], "true")
        body = json.loads(prep["body"])
        self.assertEqual(body["expected"], "2")
        self.assertEqual(body["code"], code.strip())

    def test_api_grade_marker_optional_knowledge_id(self):
        query = ("【判题】题目编号：Q2\n【知识点】basics.integer.division\n"
                 "【题型】choice\n【标准答案】C\n【学生作答】C\n请判分。")
        prep = node_main("grade_prep")("{}", "[]", query)
        self.assertEqual(prep["knowledge_id"], "basics.integer.division")
        self.assertEqual(prep["l1_correct"], "true")

    # ---------- 【判题】结构化 JSON：异常与学生答错分离（P0-02/03） ----------

    def _api_grade(self, resp, status=200, ptype="choice", kid="basics.format.io",
                   matched="true", student_answer="C", correct_answer="C",
                   l1_correct="true", l1_feedback="回答正确 ✅", records="[]",
                   mistakes="[]", explanation="解析"):
        query = "【判题】" + json.dumps(
            {"type": ptype, "student_answer": student_answer}, ensure_ascii=False)
        body = resp if isinstance(resp, str) else json.dumps(resp, ensure_ascii=False)
        return node_main("grade_result")(
            body, status, kid, ptype, matched, student_answer, correct_answer, "题干",
            l1_correct, l1_feedback, records, mistakes, explanation, query)

    def test_api_grade_infra_anomaly_is_not_a_wrong_answer(self):
        graded = self._api_grade({}, status=503, ptype="output_predict",
                                 l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertFalse(out["evaluated"])
        self.assertIsNone(out["correct"])
        self.assertIsNone(out["score"])
        self.assertEqual(out["error_type"], "judge_unavailable")
        self.assertTrue(out["retryable"])
        self.assertIn("不计成绩", out["feedback"])
        self.assertEqual(json.loads(graded["new_records"]), [])
        self.assertEqual(json.loads(graded["new_mistakes"]), [])

    def test_api_grade_compile_failure_exposes_compile_ok(self):
        graded = self._api_grade(
            {"evaluated": False, "correct": None, "feedback": "编译没通过",
             "detail": {"compile_ok": False, "compile_error": "error: expected ';'"}},
            ptype="output_predict", l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertFalse(out["evaluated"])
        self.assertIs(out["compile_ok"], False)
        self.assertEqual(out["error_type"], "compile_failed")
        self.assertFalse(out["retryable"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_output_predict_success_exposes_compile_ok(self):
        graded = self._api_grade(
            {"correct": True, "evaluated": True, "feedback": "输出一致 ✅",
             "detail": {"compile_ok": True}},
            ptype="output_predict", l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertTrue(out["evaluated"])
        self.assertIs(out["compile_ok"], True)
        self.assertEqual(out["score"], 100)
        self.assertIsNone(out["error_type"])
        self.assertEqual(out["question_type"], "output_predict")

    def test_api_grade_timeout_is_retryable(self):
        graded = self._api_grade(
            {"evaluated": False, "error_type": "judge_timeout", "retryable": True,
             "feedback": "判题超时，本次不计成绩。", "detail": {"compile_ok": False}},
            ptype="output_predict", l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertEqual(out["error_type"], "judge_timeout")
        self.assertTrue(out["retryable"])
        self.assertFalse(out["evaluated"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_non_200_body_keeps_infra_error_type(self):
        for status, et, fb in ((504, "judge_timeout", "判题超时"),
                               (502, "sandbox_error", "沙箱执行异常"),
                               (503, "sandbox_unavailable", "Docker 未运行"),
                               (502, "invalid_judge_response", "响应非法")):
            with self.subTest(status=status, error_type=et):
                graded = self._api_grade(
                    {"evaluated": False, "correct": None, "error_type": et,
                     "retryable": True, "feedback": fb},
                    status=status, ptype="output_predict", l1_correct="", l1_feedback="")
                out = json.loads(graded["reply"])
                self.assertEqual(out["error_type"], et)
                self.assertTrue(out["retryable"])
                self.assertFalse(out["evaluated"])
                self.assertIsNone(out["correct"])
                self.assertIsNone(out["score"])
                self.assertIsNone(out["mastery"])
                self.assertIn(fb, out["feedback"])
                self.assertIn("不计成绩", out["feedback"])
                self.assertEqual(json.loads(graded["new_records"]), [])
                self.assertEqual(json.loads(graded["new_mistakes"]), [])

    def test_api_grade_non_200_empty_body_falls_back_to_judge_unavailable(self):
        for status in (0, 502, 503, 504):
            with self.subTest(status=status):
                graded = self._api_grade("{}", status=status, ptype="output_predict",
                                         l1_correct="", l1_feedback="")
                out = json.loads(graded["reply"])
                self.assertEqual(out["error_type"], "judge_unavailable")
                self.assertTrue(out["retryable"])
                self.assertFalse(out["evaluated"])

    def test_api_grade_choice_without_local_answer_keeps_body_error_type(self):
        graded = self._api_grade(
            {"evaluated": False, "correct": None, "error_type": "sandbox_unavailable",
             "retryable": True, "feedback": "Docker 未运行"},
            status=503, ptype="choice", l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertEqual(out["error_type"], "sandbox_unavailable")
        self.assertFalse(out["evaluated"])
        self.assertTrue(out["retryable"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_compile_check_only_never_scores(self):
        graded = self._api_grade(
            {"correct": None, "evaluated": False, "compile_ok": True,
             "feedback": "编译通过 ✅ 仅检查能否编译"},
            ptype="compile_check", l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertEqual(out["error_type"], "compile_check_only")
        self.assertFalse(out["evaluated"])
        self.assertIs(out["compile_ok"], True)
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_choice_local_fallback_when_service_down(self):
        graded = self._api_grade({}, status=503, l1_correct="true", l1_feedback="回答正确 ✅")
        out = json.loads(graded["reply"])
        self.assertTrue(out["evaluated"])
        self.assertTrue(out["correct"])
        self.assertIn("（本地判题）", out["feedback"])
        self.assertIsNone(out["compile_ok"])
        self.assertEqual(len(json.loads(graded["new_records"])), 1)

    def test_api_grade_unknown_knowledge_id_is_not_evaluated(self):
        graded = self._api_grade({"correct": True, "evaluated": True}, kid="memory.malloc_free")
        out = json.loads(graded["reply"])
        self.assertFalse(out["evaluated"])
        self.assertEqual(out["error_type"], "unknown_knowledge_id")
        self.assertEqual(out["knowledge_id"], "")
        self.assertIsNone(out["mastery"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_missing_standard_answer_is_not_evaluated(self):
        graded = self._api_grade({}, status=503, correct_answer="",
                                 l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertEqual(out["error_type"], "missing_answer")
        self.assertFalse(out["evaluated"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_invalid_response_is_retryable(self):
        graded = self._api_grade({"foo": 1}, ptype="output_predict",
                                 l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertEqual(out["error_type"], "invalid_judge_response")
        self.assertTrue(out["retryable"])
        self.assertFalse(out["evaluated"])

    def test_api_grade_anomaly_overrides_sandbox_correct_flag(self):
        graded = self._api_grade(
            {"correct": True, "evaluated": False, "error_type": "sandbox_error",
             "feedback": "沙箱异常"},
            ptype="output_predict", l1_correct="", l1_feedback="")
        out = json.loads(graded["reply"])
        self.assertFalse(out["evaluated"])
        self.assertIsNone(out["correct"])
        self.assertEqual(out["error_type"], "sandbox_error")
        self.assertTrue(out["retryable"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_multi_question_interception_is_not_evaluated(self):
        graded = self._api_grade(
            {}, status=503, matched="false", l1_correct="",
            l1_feedback="检测到一次提交了多题。当前每次只判一道，本次未判题、未记录成绩。")
        out = json.loads(graded["reply"])
        self.assertEqual(out["error_type"], "multi_question")
        self.assertFalse(out["evaluated"])
        self.assertEqual(json.loads(graded["new_records"]), [])

    def test_api_grade_reports_mastery_before_and_after(self):
        history = json.dumps([{"knowledge_id": "basics.format.io", "correct": False,
                               "ts": time.time() - 86400}])
        graded = self._api_grade({"correct": True, "evaluated": True}, records=history)
        out = json.loads(graded["reply"])
        self.assertEqual(out["mastery_before"], 0.0)
        self.assertGreater(out["mastery"], 0.0)
        self.assertTrue(out["record_written"])
        self.assertEqual(len(json.loads(graded["new_records"])), 2)

    def test_api_grade_wrong_answer_leaves_mistake_flow_to_frontend(self):
        graded = self._api_grade({"correct": False, "evaluated": True},
                                 student_answer="B", l1_correct="false")
        out = json.loads(graded["reply"])
        self.assertTrue(out["evaluated"])
        self.assertFalse(out["correct"])
        self.assertEqual(out["score"], 0)
        self.assertIsNone(out["error_type"])
        self.assertFalse(out["mistake_written"])
        self.assertEqual(json.loads(graded["new_mistakes"]), [])
        self.assertEqual(len(json.loads(graded["new_records"])), 1)

    def test_api_grade_keeps_legacy_frontend_keys(self):
        out = json.loads(self._api_grade({"correct": True, "evaluated": True})["reply"])
        for key in ("score", "correct", "error_type", "mastery", "feedback", "analysis"):
            self.assertIn(key, out)
        for key in ("type", "version", "evaluated", "compile_ok", "retryable",
                    "knowledge_id", "question_type", "mastery_before",
                    "record_written", "mistake_written"):
            self.assertIn(key, out)

    def test_chat_grade_still_returns_readable_text(self):
        graded = node_main("grade_result")(
            json.dumps({"correct": True, "evaluated": True, "feedback": "回答正确 ✅"}),
            200, "basics.format.io", "choice", "true", "C", "C", "题干",
            "true", "回答正确 ✅", "[]", "[]", "解析", "第1题选C")
        self.assertFalse(graded["reply"].strip().startswith("{"))
        self.assertIn("题目：", graded["reply"])
        self.assertIn("掌握度", graded["reply"])


if __name__ == "__main__":
    unittest.main()
