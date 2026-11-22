"""判题器单测（方案 §9.4 D3：判题器 L1/L2）

L1 不依赖 docker；L2 需要 docker + c-judge:local 镜像，缺失时自动跳过。
运行：python -m unittest tests.test_grader -v
"""

import http.client
import json
import os
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "core"))
import grader
import grader_server

CORE_DIR = os.path.join(os.path.dirname(__file__), "..", "core")
SANDBOX_READY = grader.docker_available()


class TestL1(unittest.TestCase):
    def test_exact_match(self):
        self.assertTrue(grader.grade_choice("B", "B")["correct"])

    def test_case_and_whitespace(self):
        self.assertTrue(grader.grade_choice(" b \n", "B")["correct"])

    def test_wrong(self):
        r = grader.grade_choice("A", "C")
        self.assertFalse(r["correct"])
        self.assertIn("C", r["feedback"])

    def test_empty(self):
        self.assertFalse(grader.grade_choice("", "B")["correct"])

    def test_empty_expected_is_configuration_error(self):
        result = grader.grade_choice("A", "")
        self.assertIsNone(result["correct"])
        self.assertFalse(result["evaluated"])
        self.assertEqual(result["error_type"], "invalid_answer_key")
        self.assertIn("未提供标准答案", result["feedback"])
        self.assertNotIn("正确答案是 。", result["feedback"])


class TestValidation(unittest.TestCase):
    def test_empty_cases_rejected(self):
        r = grader.grade_code("int main(void){return 0;}", [], CORE_DIR)
        self.assertIsNone(r["correct"])
        self.assertFalse(r["evaluated"])
        self.assertIn("至少", r["feedback"])

    def test_invalid_sandbox_response_is_not_student_failure(self):
        with mock.patch.object(grader, "docker_available", return_value=True), \
                mock.patch.object(grader, "_run_sandbox", return_value={"compile_ok": True, "results": []}):
            result = grader.grade_code("int main(void){return 0;}",
                                       [{"input": "", "expected": ""}], CORE_DIR)
        self.assertIsNone(result["correct"])
        self.assertFalse(result["evaluated"])
        self.assertEqual(result["error_type"], "invalid_judge_response")


class TestInfrastructure(unittest.TestCase):
    def test_docker_unavailable_is_retryable_and_not_evaluated(self):
        with mock.patch.object(grader, "docker_available", return_value=False):
            results = [
                grader.grade_code("int main(void){return 0;}",
                                  [{"input": "", "expected": ""}], CORE_DIR),
                grader.grade_compile("int main(void){return 0;}", CORE_DIR),
            ]
        for result in results:
            self.assertIsNone(result["correct"])
            self.assertFalse(result["evaluated"])
            self.assertEqual(result["error_type"], "judge_unavailable")
            self.assertTrue(result["retryable"])

    def test_outer_timeout_scales_with_case_count(self):
        self.assertEqual(grader.outer_timeout(0, compile_only=True), 30)
        self.assertEqual(grader.outer_timeout(1), 35)
        self.assertEqual(grader.outer_timeout(20), 130)
        self.assertEqual(grader.outer_timeout(21), 130)
        self.assertEqual(grader_server.grade_status({"error_type": "judge_timeout"}), 504)

    def test_server_returns_503_when_judge_unavailable(self):
        server = grader_server.ThreadingHTTPServer(("127.0.0.1", 0), grader_server.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            unavailable = {"correct": None, "evaluated": False,
                           "error_type": "judge_unavailable", "retryable": True,
                           "feedback": "判题服务不可用"}
            with mock.patch.object(grader_server.grader, "grade_code", return_value=unavailable):
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                connection.request("POST", "/grade", body=json.dumps({
                    "type": "output_predict", "code": "int main(void){return 0;}", "expected": "",
                }), headers={"Content-Type": "application/json"})
                response = connection.getresponse()
                payload = json.loads(response.read())
                connection.close()
            self.assertEqual(response.status, 503)
            self.assertEqual(payload["error_type"], "judge_unavailable")
            self.assertIsNone(payload["correct"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


@unittest.skipUnless(SANDBOX_READY, "Docker 或 c-judge:local 镜像不可用，跳过沙箱判题测试")
class TestL2Sandbox(unittest.TestCase):
    def test_output_predict_correct(self):
        code = '#include <stdio.h>\nint main(void){printf("%d\\n",5/2);return 0;}'
        r = grader.grade_code(code, [{"input": "", "expected": "2"}], CORE_DIR)
        self.assertTrue(r["correct"], r["feedback"])

    def test_output_predict_wrong(self):
        code = '#include <stdio.h>\nint main(void){printf("%d\\n",5/2);return 0;}'
        r = grader.grade_code(code, [{"input": "", "expected": "2.5"}], CORE_DIR)
        self.assertFalse(r["correct"])

    def test_compile_error_friendly(self):
        r = grader.grade_code("int main(void){ return 0 }", [{"input": "", "expected": ""}], CORE_DIR)
        self.assertFalse(r["correct"])
        self.assertIn("编译", r["feedback"])

    def test_infinite_loop_timeout(self):
        code = "int main(void){for(;;){}return 0;}"
        r = grader.grade_code(code, [{"input": "", "expected": "x"}], CORE_DIR)
        self.assertFalse(r["correct"])
        self.assertTrue(r["detail"]["results"][0]["timeout"])

    def test_stdin_testcase(self):
        code = ('#include <stdio.h>\nint main(void){int a,b;scanf("%d %d",&a,&b);'
                'printf("%d\\n",a+b);return 0;}')
        r = grader.grade_code(code, [{"input": "3 4", "expected": "7"},
                                     {"input": "10 20", "expected": "30"}], CORE_DIR)
        self.assertTrue(r["correct"], r["feedback"])

    def test_network_isolated(self):
        # 沙箱内无网络：尝试连接必然失败（getaddrinfo/连接错误），不会真正出网
        code = ('#include <stdio.h>\n#include <sys/socket.h>\n#include <netinet/in.h>\n'
                'int main(void){int s=socket(AF_INET,SOCK_STREAM,0);'
                'struct sockaddr_in a={0};a.sin_family=AF_INET;a.sin_port=htons(80);'
                'a.sin_addr.s_addr=htonl(0x08080808);'
                'int r=connect(s,(struct sockaddr*)&a,sizeof(a));'
                'printf("%d\\n",r<0);return 0;}')
        r = grader.grade_code(code, [{"input": "", "expected": "1"}], CORE_DIR)
        self.assertTrue(r["correct"], r["feedback"])

    def test_output_predict_token_compare(self):
        # 输出预测题：聊天作答不保留换行，按空白分词比对
        code = '#include <stdio.h>\nint main(void){printf("1 2\\n3 4\\n");return 0;}'
        r = grader.grade_code(code, [{"input": "", "expected": "1 2 3 4"}], CORE_DIR, "tokens")
        self.assertTrue(r["correct"], r["feedback"])
        r2 = grader.grade_code(code, [{"input": "", "expected": "1 2 3 4"}], CORE_DIR)
        self.assertFalse(r2["correct"])

    def test_nonzero_exit_is_not_correct(self):
        r = grader.grade_code("int main(void){return 3;}", [{"input": "", "expected": ""}], CORE_DIR)
        self.assertFalse(r["correct"])
        self.assertIn("异常退出", r["feedback"])

    def test_compile_check_does_not_execute(self):
        r = grader.grade_compile("int main(void){for(;;){}return 0;}", CORE_DIR)
        self.assertIsNone(r["correct"], r["feedback"])
        self.assertFalse(r["evaluated"])
        self.assertTrue(r["compile_ok"])
        self.assertIn("不计成绩", r["feedback"])
        self.assertEqual(r["detail"]["results"], [])


if __name__ == "__main__":
    unittest.main()