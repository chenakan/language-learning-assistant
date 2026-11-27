"""分级判题器（实施方案 §8.5，4号位核心）

L1 选择/判断：精确匹配答案。
L2 输出预测 / L3 代码填空 / L4 编程题：gcc 编译运行，比对 stdout / 测试用例。

沙箱边界（如实说明）：
- 学生代码在一次性 Docker 容器中编译运行：--network none（禁网络）、
  --memory 256m --memory-swap 256m（限内存）、--cpus 0.5、--pids-limit 64、
  /tmp 为 64m tmpfs，容器只读挂载判题脚本。
- 编译超时 10s，单用例运行超时 5s（容器内 subprocess 强制），
  外层按编译时间、用例数和 20s 余量动态兜底（30–130s）并 docker kill 清理。
  死循环/内存滥用由超时与限额兜底。
- 输出截断 64KB，测试用例上限 20 个。
- 判题服务运行在宿主机（默认仅绑定 127.0.0.1），不对外网暴露。
"""

import json
import shutil
import subprocess
import uuid

IMAGE = "c-judge:local"
COMPILE_TIMEOUT = 10
RUN_TIMEOUT = 5
OUTER_BUFFER = 20
MAX_OUTPUT = 65536
MAX_CASES = 20


def outer_timeout(case_count: int, compile_only: bool = False) -> int:
    run_budget = 0 if compile_only else min(case_count, MAX_CASES) * RUN_TIMEOUT
    return COMPILE_TIMEOUT + run_budget + OUTER_BUFFER


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    try:
        subprocess.run(
            ["docker", "image", "inspect", IMAGE],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def _error(level: str, error_type: str, feedback: str, retryable: bool,
           detail: dict = None) -> dict:
    result = {
        "correct": None,
        "evaluated": False,
        "level": level,
        "error_type": error_type,
        "retryable": retryable,
        "feedback": feedback,
    }
    if detail is not None:
        result["detail"] = detail
    return result


def grade_choice(student_answer: str, expected: str) -> dict:
    """L1：精确匹配（忽略首尾空白与字母大小写）。"""
    if not (expected or "").strip():
        return _error("L1", "invalid_answer_key",
                      "判题配置错误：未提供标准答案，本次不计成绩。", False)
    s = (student_answer or "").strip().upper()
    e = expected.strip().upper()
    correct = s == e and s != ""
    return {
        "correct": correct,
        "evaluated": True,
        "feedback": "回答正确 ✅" if correct else f"回答错误 ❌ 正确答案是 {expected}。",
        "level": "L1",
    }


def _run_sandbox(code: str, cases: list, core_dir: str, compare: str = "strict",
                 compile_only: bool = False) -> dict:
    """在禁网络的一次性容器里编译并运行学生代码，返回结构化结果。"""
    name = "judge-" + uuid.uuid4().hex[:12]
    req = json.dumps({"code": code, "cases": cases[:MAX_CASES],
                      "compare": compare, "compile_only": compile_only})
    cmd = [
        "docker", "run", "--rm", "-i", "--name", name,
        "--network", "none",
        "--memory", "256m", "--memory-swap", "256m",
        "--cpus", "0.5", "--pids-limit", "64",
        "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--user", "65534:65534",
        "--tmpfs", "/tmp:rw,exec,nosuid,size=64m,mode=1777",
        # runner.py 已烘焙进 c-judge 镜像，不再挂载宿主机目录
        IMAGE, "python3", "/opt/judge/runner.py",
    ]
    try:
        r = subprocess.run(cmd, input=req, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=outer_timeout(len(cases), compile_only))
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        return {"compile_ok": False, "compile_error": "判题超时（外层兜底），已终止容器。",
                "error_type": "judge_timeout", "retryable": True}
    except OSError as exc:
        return {"compile_ok": False, "compile_error": f"无法启动沙箱：{exc}",
                "error_type": "sandbox_unavailable", "retryable": True}
    if r.returncode != 0:
        return {"compile_ok": False,
                "compile_error": f"沙箱执行异常：{r.stderr.strip()[:500]}",
                "error_type": "sandbox_error", "retryable": True}
    try:
        result = json.loads(r.stdout.strip().splitlines()[-1])
        if not isinstance(result, dict) or not isinstance(result.get("compile_ok"), bool):
            raise ValueError("invalid result schema")
        return result
    except (ValueError, IndexError):
        return {"compile_ok": False,
                "compile_error": f"沙箱输出无法解析：{r.stdout[:200]}",
                "error_type": "invalid_judge_response", "retryable": True}


def grade_compile(student_code: str, core_dir: str) -> dict:
    """L4 兜底：无测试用例时只做编译检查，不评价正确性、不计入掌握度。"""
    if not docker_available():
        return dict(_error("L4", "judge_unavailable",
                           "判题服务不可用（Docker 或判题镜像未就绪），本次不计成绩，请稍后重试。", True),
                    compile_ok=False)
    if not isinstance(student_code, str) or not student_code.strip():
        return dict(_error("L4", "invalid_submission",
                           "没有收到代码，请把完整代码发给我；本次不计成绩。", False),
                    compile_ok=False)
    res = _run_sandbox(student_code, [], core_dir, compile_only=True)
    if res.get("error_type"):
        return dict(_error("L4", res["error_type"],
                           (res.get("compile_error") or "判题未完成，请稍后重试。")
                           + " 本次不计成绩，请稍后重试。", True, res), compile_ok=False)
    if res.get("compile_ok"):
        return {"correct": None, "evaluated": False, "compile_ok": True, "level": "L4",
                "feedback": "编译通过 ✅ 本题无测试用例，仅检查能否编译，不评价运行正确性，本次不计成绩。",
                "detail": res}
    err = (res.get("compile_error") or "未知编译错误").strip()
    return {"correct": None, "evaluated": False, "compile_ok": False, "level": "L4",
            "feedback": "编译没通过 ❌ 看看报错（本次不计成绩）：\n" + err[:1500],
            "detail": res}


def grade_code(student_code: str, test_cases: list, core_dir: str, compare: str = "strict") -> dict:
    """L2/L3/L4：编译 + 逐用例比对。test_cases: [{input, expected}]
    compare="tokens" 按空白分词比对（输出预测题，聊天输入不保留换行）。"""
    if not isinstance(test_cases, list) or not test_cases or any(
            not isinstance(tc, dict) for tc in test_cases):
        return _error("L2", "invalid_test_cases",
                      "判题配置错误：至少需要一个合法测试用例，本次不计成绩。", False)
    if not docker_available():
        return _error("L2", "judge_unavailable",
                      "判题服务不可用（Docker 或判题镜像未就绪），本次不计成绩，请稍后重试。", True)
    if not isinstance(student_code, str) or not student_code.strip():
        return _error("L2", "invalid_submission",
                      "没有收到代码，请把完整代码发给我；本次不计成绩。", False)
    res = _run_sandbox(student_code, test_cases, core_dir, compare)
    if res.get("error_type"):
        return _error("L2", res["error_type"],
                      (res.get("compile_error") or "判题未完成，请稍后重试。") + " 本次不计成绩。",
                      True, res)
    if not res.get("compile_ok"):
        err = (res.get("compile_error") or "未知编译错误").strip()
        return {"correct": None, "evaluated": False, "compile_ok": False, "level": "L2",
                "feedback": "编译没通过 ❌ 看看报错（本次不计成绩）：\n" + err[:1500],
                "detail": res}
    results = res.get("results", [])
    expected_count = min(len(test_cases), MAX_CASES)
    if not isinstance(results, list) or len(results) != expected_count or any(
            not isinstance(x, dict) or not isinstance(x.get("match"), bool)
            or "expected" not in x or "actual" not in x for x in results):
        return _error("L2", "invalid_judge_response",
                      "判题服务返回了无效结果，本次不计成绩，请稍后重试。", True, res)
    failed = [x for x in results if not x.get("match")]
    if not failed:
        return {"correct": True, "evaluated": True, "level": "L2",
                "feedback": f"全部 {len(results)} 个用例通过 ✅ 输出与预期一致。",
                "detail": res}
    lines = []
    for i, x in enumerate(failed[:3], 1):
        if x.get("timeout"):
            lines.append(f"用例{i}：运行超过 {RUN_TIMEOUT}s 被终止（检查是否死循环）")
        elif x.get("exit_code") != 0:
            detail = (x.get("stderr") or "").strip()[:300]
            lines.append(f"用例{i}：程序异常退出（退出码 {x.get('exit_code')}）。{detail}")
        else:
            lines.append(f"用例{i}：预期 {x['expected']!r}，实际 {x['actual']!r}")
    return {"correct": False, "evaluated": True, "level": "L2",
            "feedback": "编译通过，但输出不对 ❌\n" + "\n".join(lines),
            "detail": res}