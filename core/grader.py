"""分级判题器（实施方案 §8.5，4号位核心）

L1 选择/判断：精确匹配答案。
L2 输出预测 / L3 代码填空 / L4 编程题：gcc 编译运行，比对 stdout / 测试用例。

沙箱边界（如实说明）：
- 学生代码在一次性 Docker 容器中编译运行：--network none（禁网络）、
  --memory 256m --memory-swap 256m（限内存）、--cpus 0.5、--pids-limit 64、
  /tmp 为 64m tmpfs，容器只读挂载判题脚本。
- 编译超时 10s，单用例运行超时 5s（容器内 subprocess 强制），
  外层 30s 兜底并 docker kill 清理。死循环/内存滥用由超时与限额兜底。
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
OUTER_TIMEOUT = 30
MAX_OUTPUT = 65536
MAX_CASES = 20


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


def grade_choice(student_answer: str, expected: str) -> dict:
    """L1：精确匹配（忽略首尾空白与字母大小写）。"""
    s = (student_answer or "").strip().upper()
    e = (expected or "").strip().upper()
    correct = s == e and s != ""
    return {
        "correct": correct,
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
        "-v", f"{core_dir.replace(chr(92), '/')}:/opt/judge:ro",
        IMAGE, "python3", "/opt/judge/runner.py",
    ]
    try:
        r = subprocess.run(cmd, input=req, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=OUTER_TIMEOUT)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", name], capture_output=True)
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        return {"compile_ok": False, "compile_error": "判题超时（外层兜底），已终止容器。"}
    except OSError as exc:
        return {"compile_ok": False, "compile_error": f"无法启动沙箱：{exc}"}
    if r.returncode != 0:
        return {"compile_ok": False,
                "compile_error": f"沙箱执行异常：{r.stderr.strip()[:500]}"}
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"compile_ok": False,
                "compile_error": f"沙箱输出无法解析：{r.stdout[:200]}"}


def grade_compile(student_code: str, core_dir: str) -> dict:
    """L4 兜底：无测试用例时只做编译检查，如实说明判定边界。"""
    if not docker_available():
        return {"correct": False, "level": "L4", "feedback": "判题服务不可用（Docker 或判题镜像未就绪）。"}
    if not isinstance(student_code, str) or not student_code.strip():
        return {"correct": False, "level": "L4", "feedback": "没有收到代码，请把完整代码发给我。"}
    res = _run_sandbox(student_code, [], core_dir, compile_only=True)
    if res.get("compile_ok"):
        return {"correct": True, "level": "L4",
                "feedback": "编译通过 ✅（本题无测试用例，仅判定可编译；运行结果请自行核对）",
                "detail": res}
    err = (res.get("compile_error") or "未知编译错误").strip()
    return {"correct": False, "level": "L4",
            "feedback": "编译没通过 ❌ 看看报错：\n" + err[:1500], "detail": res}


def grade_code(student_code: str, test_cases: list, core_dir: str, compare: str = "strict") -> dict:
    """L2/L3/L4：编译 + 逐用例比对。test_cases: [{input, expected}]
    compare="tokens" 按空白分词比对（输出预测题，聊天输入不保留换行）。"""
    if not isinstance(test_cases, list) or not test_cases or any(
            not isinstance(tc, dict) for tc in test_cases):
        return {"correct": False, "level": "L2",
                "feedback": "判题配置错误：至少需要一个合法测试用例。"}
    if not docker_available():
        return {"correct": False, "level": "L2",
                "feedback": "判题服务不可用（Docker 或判题镜像未就绪），请改用选择/判断题。"}
    if not isinstance(student_code, str) or not student_code.strip():
        return {"correct": False, "level": "L2", "feedback": "没有收到代码，请把完整代码发给我。"}
    res = _run_sandbox(student_code, test_cases, core_dir, compare)
    if not res.get("compile_ok"):
        err = (res.get("compile_error") or "未知编译错误").strip()
        return {"correct": False, "level": "L2",
                "feedback": "编译没通过 ❌ 别灰心，看看报错：\n" + err[:1500],
                "detail": res}
    results = res.get("results", [])
    failed = [x for x in results if not x.get("match")]
    if not failed:
        return {"correct": True, "level": "L2",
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
    return {"correct": False, "level": "L2",
            "feedback": "编译通过，但输出不对 ❌\n" + "\n".join(lines),
            "detail": res}