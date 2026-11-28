# llm/ — 早期自研模型客户端（不参与运行，过程留档）

> ⚠️ 本目录为项目早期（第一周 D2~D5）自研的大模型客户端与 Prompt 原型，**不参与当前系统的运行**，仅作过程留档，供评委/同学了解演进过程。

## 为什么保留但不运行

当前系统已切换到 **Dify 工作流编排**（`dify_dsl/c_language_tutor_agent.yml`），模型调用由 Dify 的 LLM 节点完成，不再使用本目录的 Python 客户端。因此本目录的代码**不会**被主流程 import 或执行。

## 目录内容

| 文件 | 说明 |
|---|---|
| `client.py` | 统一 LLM 客户端（云端 OpenAI 兼容 / 本地 Ollama 切换） |
| `prompts/qa.py` | 早期「出题」场景 Prompt + Schema（含数学例题，已过时） |
| `prompts/wrong_question.py` | 早期「错题抽取」场景 Prompt + Schema（已过时） |
| `prompts/validate.py` | 结构化输出校验 + 失败自动重试 |
| `question_bank.py` | 题库兜底（加载 `data/question_reviewed_86.json` 真实 C 题库）、降级链（云端→本地→题库）、重试+指数退避 |
| `self_check.py` / `test_degradation.py` / `example.py` | 自检与示例脚本 |

## 说明

- 这些 Prompt 是**通用版**（含非 C 语言的数学示例），与最终交付的 C 语言助教 Prompt 不一致，仅作历史参考。
- 最终 Prompt 以 `dify_dsl/c_language_tutor_agent.yml` 中各 LLM 节点的 `prompt_template` 为准。
