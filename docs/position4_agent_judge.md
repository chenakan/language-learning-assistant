# C语言学习辅导AI助教（4号位交付 · Dify 工作流 + 判题沙箱）

基于本地 Dify（1.19.0，Docker 自托管）编排的单智能体 Chatflow，实现《学习辅导AI助教-详细实施方案》§2.2 / §9.4 的 4号位职责：意图识别 → 选工具 → 校验 → 执行 → 组织回复，含分级判题器（§8.5）、掌握度实算（§8.4）、学习目标、学习报告、多轮记忆与异常兜底。学习报告同时输出可读文本与 `report_json`，供五号位报告页复用真实数据。

> **交付边界**：本包是 Dify Chatflow 实现，不是原总方案中的 Streamlit + SQLite 完整网页。错题、作答、练习和学习目标保存在当前 Dify 会话变量中，不等于跨会话数据库持久化；合入团队总仓库前，需由 1 号位与 5 号位确认最终界面及持久化集成方式。

## 文件说明

| 文件 | 说明 |
|---|---|
| `dify_dsl/c_language_tutor_agent.yml` | Dify DSL（不含任何密钥、不含知识库文档内容） |
| `data/c_knowledge_cards.txt` | 知识库数据：39 张知识点卡片（团队 data/knowledge 真实 28 ID + 函数 3 ID + 指针与内存 8 ID），覆盖方案 §6.1 七章 |
| `data/c_question_bank.json` | 种子题库：23 题（第6章指针与内存 12 题，4号位出题，待2号位交叉审核）；全部 knowledge_id 已对齐 39 ID 白名单；含 difficulty / reviewer 字段，输出预测/填空/编程题全部经 gcc 沙箱实测 |
| `data/knowledge/chapter4.md` | 补充知识卡（函数章 3 张），团队格式 |
| `data/knowledge/chapter6.md` | 4号位知识卡（指针与内存章 8 张），符合制作要求的 8–10 张 |
| `core/grader.py` | 分级判题器：L1 精确匹配；L2/L3/L4 gcc 编译运行比对 stdout/测试用例 |
| `core/runner.py` | 沙箱内执行器（编译超时 10s、单用例运行超时 5s、输出截断 64KB） |
| `core/grader_server.py` | 判题 HTTP 服务（Dify HTTP 节点调用入口，默认 127.0.0.1:8001，请求体上限 1 MiB） |
| `core/mastery.py` | 掌握度算法：近期作答加权正确率×100，权重每 7 天减半 |
| `core/Dockerfile.judge` | 判题沙箱镜像（alpine + gcc + python3） |
| `tests/test_mastery.py` | 掌握度单测（11 项，无需 Docker） |
| `tests/test_grader.py` | 判题器单测（14 项，其中 9 项需 Docker；含死循环、非零退出、网络隔离与纯编译检查） |
| `tests/test_workflow_code.py` | DSL 代码节点回归测试（14 项，需 PyYAML，无需 Docker；含目标增删查、目标优先出题、报告结构与趋势） |
| `tests/verify_bank.py` | 题库答案实测脚本：把全部输出预测/填空/编程题送进 gcc 沙箱跑一遍 |

> ⚠️ **导入 DSL 后要手动上传数据**：DSL 只包含知识库的 ID 引用，不含文档内容。知识库必须按下文步骤手动重建，否则"知识问答"分支无法检索。
> ⚠️ **本仓库不包含任何 API Key**：Key 只填在本机 Dify 的模型供应商设置里，请勿提交到仓库。

## 导入步骤

### 1. 导入应用
Dify 工作室 → 导入 DSL → 选择 `dify_dsl/c_language_tutor_agent.yml`。本交付包不包含 `.ifpkg` 或模型插件离线包，模型供应商需在 Dify 中另行配置。

### 2. 配置模型（任选厂商）
工作流共 6 个节点用到模型，导入后逐个点开，切换成你自己配置的模型：

| 节点 | 原模型 | 建议替换 |
|---|---|---|
| 意图识别（编排器） | qwen-flash | 任意快速聊天模型（deepseek-chat / glm-4-flash / gpt-4o-mini 等） |
| 知识问答 / 错题抽取 / 练习生成 / 判题信息抽取 / 学习目标解析 | qwen-plus | 指令遵循较好的模型（错题、出题、判题、目标解析节点需稳定输出 JSON） |

通义用户在 Dify 的模型供应商设置中安装通义插件并填入自己的 API Key；其他厂商在同一位置配置对应插件和 Key 即可。

### 3. 手动上传知识库数据（必做）
1. 知识库 → 创建知识库 → 导入已有文本 → 上传 `data/c_knowledge_cards.txt`
2. 分段设置选**自定义**：
   - 分段标识符：`\n\n`（空行，保证一张卡片一个分段）
   - 分段最大长度：`1024` tokens
   - 分段重叠：`50`
   - 勾选"替换连续的空格、换行符和制表符"；不勾"删除 URL 和邮箱"
3. 索引方式选**经济**（关键词检索，无需 Embedding Key；有 Embedding 模型也可选高质量）
4. 等待文档状态变为"可用"
5. 回到工作流的**知识库检索**节点，删除失效的旧引用，重新选中刚建的知识库（top_k=3 等参数已保留）

### 4. 启动判题服务（判题分支需要）
判题分支通过 HTTP 请求节点调用宿主机上的判题服务，学生代码在一次性 Docker 沙箱容器里编译运行。

```bash
# 1) 构建沙箱镜像（需 Docker Desktop 已启动）
docker build -f core/Dockerfile.judge -t c-judge:local core/
# 若 Docker Hub 拉不动 alpine，先走镜像源：
#   docker pull docker.m.daocloud.io/library/alpine:3.20
#   docker tag docker.m.daocloud.io/library/alpine:3.20 alpine:3.20

# 2) 启动判题服务（宿主机 Python 3.10+，默认只绑 127.0.0.1:8001）
python core/grader_server.py
# 自检：curl http://127.0.0.1:8001/health  → {"ok": true, "docker": true, ...}
```

- Dify 容器经 `http://host.docker.internal:8001/grade` 访问（DSL 里已配好）。Docker Desktop（Win/Mac）开箱可用；Linux 宿主需给 Dify 容器加 `extra_hosts: host.docker.internal:host-gateway`。
- 若 Dify 的 SSRF 代理拦截私网地址：在 `deploy/.env` 追加 `SSRF_PROXY_ALLOW_PRIVATE_DOMAINS=host.docker.internal`，然后重建 ssrf_proxy 容器。
- **服务没启动也不影响其他分支**：选择题自动降级为本地 L1 精确匹配；输出预测/编程题会如实提示"判题服务不可用"。

沙箱边界（§8.5）：`--network none` 禁网络、内存 256MB、0.5 CPU、进程数 64、/tmp 64MB；容器根文件系统只读、移除全部 capabilities、启用 no-new-privileges，并以非 root 用户运行；编译超时 10s、单用例运行超时 5s、外层 30s 兜底并强制清理容器；返回输出截断 64KB、测试用例上限 20 个。程序非零退出会判为失败；纯编译检查不会执行学生代码。输出预测题按空白分词比对（聊天输入不保留换行）；填空/编程题仍按忽略首尾空白后的文本精确比对。

### 5. 发布并测试
点"发布"，用以下问题冒烟测试九条分支（目标→练习→判题→报告、错题→确认请在**同一个会话**里依次发）：

| 分支 | 测试输入 | 预期 |
|---|---|---|
| 知识问答 | `指针和数组名有什么区别？` | 解释+代码+引用编号 |
| 错题录入 | `我写错了，记一下：scanf 读 n 我写 scanf("%d", n)，正确是 scanf("%d", &n)` | 确认卡片（知识点 basics.format_io），回复"确认"才入库 |
| 确认录入 | `确认` | 提示已保存第 N 条，计入掌握度 |
| 错题查询 | `查错题本` / `我上次错了哪题` | 列出本会话真实错题（题目/答案/知识点/原因）+ 错得最多 Top3 |
| 学习目标 | `我要在一周内把指针基础学到80分` | 保存 pointer.basic / 80 分 / 7 天目标；`查看我的学习目标` 可复查，`清除全部学习目标` 可清空 |
| 练习生成 | `出几道练习题` | 未完成的 target_score 目标优先进入出题；3 道题且**答案不公布** |
| 作答判题 | `第1题选B` / `第3题输出123` | L1 精确匹配 / gcc 沙箱实测；答对加分、答错自动入错题本 |
| 学习报告 | `生成我的学习报告` | 实算目标差距、各知识点掌握度、近 7 天趋势、薄弱点（<60 分）和错题分布 |
| 护栏拒答 | `帮我写一首情诗` | 礼貌拒答并引导回 C 语言 |

## 架构速览

32 节点 / 31 边：用户输入 → 意图识别（9 分类，带 10 轮记忆窗口）→
① 知识库检索 → 问答 LLM → 回复；
② 错题抽取 LLM → Python 白名单校验 → 暂存会话变量 → 确认卡片；
③ 薄弱点与未完成目标排序 → 出题 LLM → Python 质检（隐藏答案、还原代码换行）→ 保存练习 → 练习列表；
④ 学习报告实算（Python，非 LLM）→ 目标差距 + 掌握度 + 7 日趋势 + 错题分布 + `report_json`；
⑤ 判题抽取 LLM → 判题准备（L1 本地兜底）→ HTTP 调 gcc 沙箱 → 结果+记录落库 → 回复；
⑥ 确认入库（Python）→ 落库错题与记录 → 回复；
⑦ 非学科话题 → 护栏拒答；
⑧ 错题查询（Python 读会话变量）→ 错题本列表 + 错得最多 Top3；
⑨ 学习目标解析 LLM → Python 增删查与校验 → 保存 `learning_goals` → 回复。

**知识点 ID 对齐（本次审查修正）**：白名单 = 团队 `data/knowledge/*.md` 的 28 个真实 ID + 函数补充 3 ID + 指针与内存 8 ID，共 39 个。4号位负责的 8 个指针与内存 ID 为 pointer.basic / pointer.array_relation / pointer.dangling / memory.malloc_free / pointer.null / pointer.const / pointer.string / memory.realloc。错题抽取、出题、判题、掌握度均使用同一白名单；无法可靠归类时保留“未归类”，不强行猜测。对应补充文件为 `data/knowledge/chapter4.md` 与 `data/knowledge/chapter6.md`，团队合入时应保持上述 ID 一致。

**多轮记忆**：5 个会话变量 `records`（作答记录）/ `mistakes`（错题本）/ `pending_mistake`（待确认错题）/ `last_practice`（最近练习含答案）/ `learning_goals`（学习目标），由变量赋值节点持久化，练习、判题、目标与报告直接读真实记录。
**四号位 → 五号位数据契约**：`learning_goals` 是 JSON 数组，每项为 `{"knowledge_id":"pointer.basic","target_score":80,"deadline_ts":时间戳,"created_ts":时间戳}`；同一知识点再次设置会更新原目标。学习报告节点的 `report_json` 为 JSON 字符串，包含 `generated_ts`、`storage_scope`、`total_attempts`、`correct_attempts`、`mastery`、`weak_points`、`mistake_distribution`、`goals`、`trend`。`goals[]` 含 `current_score / target_score / gap / deadline_ts / status`；`trend` 含最近 7 天、此前 7 天正确率及百分点变化。五号位报告页应复用这些字段，不另算一套掌握度。
**掌握度（§8.4）**：掌握度 = 近期作答加权正确率 × 100，权重 = 0.5^(距今天数/7)；新错题计一次错误作答；无记录 = "未评估"；低于 60 分列为薄弱点。未完成目标优先进入薄弱点排序，达到 `target_score` 后不再因该目标强制优先。
**异常兜底**：JSON 解析失败降级追问；目标知识点必须在 39 ID 白名单内，分数限 1–100、期限限 1–365 天；判题服务不可达时选择题走本地 L1；沙箱超时/编译错误都有友好提示，不会崩溃。

> 注意：在 Dify 里**重新发布**工作流会重置已有会话的会话变量（平台行为）。演示时请先发布再开始会话，中途不要重复发布。

## 本地验证

```bash
python -m pip install pyyaml          # 仅 DSL 代码节点测试需要
python tests/test_mastery.py -v       # 11 项掌握度单测（无需 Docker）
python tests/test_grader.py -v        # 14 项判题单测（其中 9 项需 Docker + c-judge:local 镜像）
python tests/test_workflow_code.py -v # 14 项 DSL 代码节点测试（无需 Docker）
python core/grader_server.py          # 另开终端启动判题服务后：
python tests/verify_bank.py           # 题库 23 题全部实测（输出预测/填空/编程跑 gcc）
```

`data/c_question_bank.json` 是标准参照与评测基准：工作流练习题由 LLM 实时生成，题库文件不直接参与运行。第6章 12 题（Q010–Q012、Q015–Q023）覆盖 pointer.basic / pointer.array_relation / pointer.dangling / memory.malloc_free 各 3 题，题型配比 选择7 : 输出预测3 : 填空1 : 编程1，reviewer 字段标注待2号位交叉审核。其余 11 题的 knowledge_id 已重映射到团队真实 ID（如 Q001→basics.integer_division、Q003→basics.format_io、Q014→preprocessor.macro），23 题全部落在 39 ID 白名单内。