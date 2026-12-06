# C语言学习辅导AI助教（4号位交付 · Dify 工作流 + 判题沙箱）

基于本地 Dify（1.19.0，Docker 自托管）编排的单智能体 Chatflow，实现《学习辅导AI助教-详细实施方案》§2.2 / §9.4 的 4号位职责：意图识别 → 选工具 → 校验 → 执行 → 组织回复，含分级判题器（§8.5）、掌握度实算（§8.4）、学习目标、学习报告、多轮记忆与异常兜底。学习报告最终回复为统一 JSON，内含可读文本 `reply` 与结构化 `report`，供五号位报告页直接解析复用。

> **交付边界**：本包是 Dify Chatflow 实现，不是原总方案中的 Streamlit + SQLite 完整网页。错题、作答、练习和学习目标保存在当前 Dify 会话变量中，不等于跨会话数据库持久化；合入团队总仓库前，需由 1 号位与 5 号位确认最终界面及持久化集成方式。

## 文件说明

| 文件 | 说明 |
|---|---|
| `dify_dsl/c_language_tutor_agent.yml` | Dify DSL（不含任何密钥、不含知识库文档内容） |
| `data/knowledge/chapter6.md` | 4号位知识卡（指针与内存章 8 张），符合制作要求的 8–10 张 |
| `core/grader.py` | 分级判题器：L1 精确匹配；L2/L3/L4 gcc 编译运行比对 stdout/测试用例；基础设施异常与学生答错分离，纯编译不计分 |
| `core/runner.py` | 沙箱内执行器（编译超时 10s、单用例运行超时 5s、输出截断 64KB） |
| `core/grader_server.py` | 判题 HTTP 服务（Dify HTTP 节点调用入口，默认 127.0.0.1:8001，请求体上限 1 MiB；不可用 503、超时 504、沙箱/响应异常 502） |
| `core/Dockerfile.judge` | 判题沙箱镜像（alpine + gcc + python3） |
| `tests/test_grader.py` | 判题器单测（19 项，其中 9 项需 Docker；含服务不可用、非法响应、动态超时、纯编译不计分与 HTTP 状态） |
| `tests/test_workflow_code.py` | DSL 代码节点回归测试（73 项，需 PyYAML，无需 Docker；含43个标准ID契约、外部输入选择器、结构化API契约、判题结构化 JSON v1.1（evaluated/compile_ok/retryable/error_type、非 200 响应体透出基础设施异常类型、异常零落库、掌握度前后值、错题交前端回流）、判题内联题目解析（方案A：JSON+五号位标记格式）、聊天错题引导不超claim、编译失败统一兜底与报错保留、多行代码块包裹、目标、报告、编程题 schema、判题四行反馈、错题解析、多题提交拦截、掌握度衰减与薄弱点排序） |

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
1. 知识库 → 创建知识库 → 导入已有文本 → 上传团队最终合入的 `data/knowledge/chapter*.md` 文件。四号位 `chapter6.md` 已在主分支完成 ID 标准化，本 PR 不重复覆盖知识卡；其他章节由对应负责人提供，不再重复提交汇总卡。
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

沙箱边界（§8.5）：`--network none` 禁网络、内存 256MB、0.5 CPU、进程数 64、/tmp 64MB；容器根文件系统只读、移除全部 capabilities、启用 no-new-privileges，并以非 root 用户运行；编译超时 10s、单用例运行超时 5s，外层按 `10s + min(用例数,20) × 5s + 20s` 动态兜底（30–130s）并强制清理容器；Dify HTTP 读取超时同步为 150s。返回输出截断 64KB、测试用例上限 20 个。程序非零退出会判为失败；输出预测题按空白分词比对（聊天输入不保留换行）；填空/编程题仍按忽略首尾空白后的文本精确比对。

**计分与异常边界**：Docker/镜像不可用返回结构化 `error_type=judge_unavailable`、`retryable=true`、`correct=null`、`evaluated=false`，HTTP 状态为 503；外层超时为 504，沙箱执行异常或非法响应为 502。Dify 只在收到已完成评估的布尔型 `correct` 时写入 `records/mistakes`；服务不可用、超时、非法响应、缺少标准答案均不增加记录。无合法用例的编程提交走 `compile_check`，无论编译通过与否都不计分、不改掌握度；提供合法 `cases` 的编程/填空题才走真实 `grade_code` 评价。选择题在判题服务不可达时仍走本地 L1。**编译失败统一兜底**：任意题型只要判题响应 `detail.compile_ok=false` 且无基础设施 `error_type`，工作流一律判为不计成绩、不写错题本，不再仅限输出预测题；这与判题服务侧"编译失败返回 `correct=null`、`evaluated=false`"保持一致，即使将来判题服务被替换也不会把编译失败误记为答错。回复保留 gcc 报错详情（`detail.compile_error`，截断 800 字符，前缀"编译器报错："），让学生看到具体哪一行出错；输出预测题另提示"题目代码未通过编译，请重新出题"。带 `error_type` 的超时/沙箱异常仍走各自的结构化提示，不会被误标为"编译没通过"。

**Markdown 换行**：回答按 Markdown 渲染，段落内单个换行会被压成空格。因此 gcc 报错、以及判题回复中多行的"题目/你的答案/正确答案"（含学生代码、参考代码、选择题选项）一律用三个反引号代码块包裹，保留分行；单行内容（如选择题答案"B"）保持原样不套代码块。

#### 二号位手写编程题题库契约

手写编程题的 `type` 固定为 **`programming`**，不新增 `code_write` 别名；测试用例字段固定为 **`cases`**，每项使用 **`input` / `expected`**，不是 `test_cases` 或 `expected_output`。完整示例：

```json
{
  "knowledge_id": "basics.format.io",
  "type": "programming",
  "stem": "输入两个整数 a、b，输出它们的和。",
  "code": "",
  "options": [],
  "answer": "",
  "explanation": "读入两个整数并求和",
  "difficulty": 1,
  "reviewer": "二号位",
  "ref_code": "#include <stdio.h>\nint main(void){int a,b;scanf(\"%d%d\",&a,&b);printf(\"%d\",a+b);return 0;}",
  "cases": [
    {"input": "1 2\n", "expected": "3"},
    {"input": "-5 8\n", "expected": "3"}
  ]
}
```

- `knowledge_id` 必须来自二号位标准化表的 43 个 ID；团队已决定不新增表外 ID，`basics.operator.arithmetic` 不能使用。编程题请选用表中语义匹配的标准 ID。
- `code` 固定为空字符串，学生提交的代码由判题信息抽取节点取得；`options=[]`，`answer=""`。`ref_code` 是必填的完整参考实现，供复核与错题参考，不在学生题面展示；质检会把内部 `answer` 规范化为该参考实现。
- 每题至少 1、至多 20 个用例，`input` 和 `expected` 必须都是字符串；无输入时显式写 `"input":""`。建议每题 3–8 个有区分度的用例，并自行用参考实现验证全部预期输出。
- F14 外层超时未对齐的问题已经修复：当前外层预算随用例数变化，上限 130 秒，Dify HTTP 读取超时为 150 秒，因此不需要通过减少用例规避旧问题。

### 5. 发布并测试
点"发布"，用以下问题冒烟测试九条分支（目标→练习→判题→报告、错题→确认请在**同一个会话**里依次发）：

| 分支 | 测试输入 | 预期 |
|---|---|---|
| 知识问答 | `指针和数组名有什么区别？` | 解释+代码+引用编号 |
| 错题录入 | `我写错了，记一下：scanf 读 n 我写 scanf("%d", n)，正确是 scanf("%d", &n)` | 确认卡片（知识点 basics.format.io），回复"确认"才入库 |
| 错题简述 | `帮我记录一道错题：我 if 后面多写了分号` | 整理完整题干；我的答案为“未提供”；AI 参考答案附“（AI 参考，请核对）”；确认后才入库 |
| 确认录入 | `确认` | 提示已保存第 N 条，计入掌握度 |
| 错题查询 | `查错题本` / `我上次错了哪题` | 列出本会话真实错题（完整题目与选项/答案/解析/知识点/原因）+ 错得最多 Top3 |
| 学习目标 | `我要在一周内把指针基础学到80分` | 保存 pointer.basic / 80 分 / 7 天目标；`查看我的学习目标` 可复查，`清除全部学习目标` 可清空 |
| 练习生成 | `出几道练习题` | 未完成的 target_score 目标优先进入出题；3 道题且**答案不公布** |
| 作答判题 | `第1题选B` / `第3题输出123` / 编程题提交完整 C 代码 | L1 精确匹配 / gcc 沙箱实测；编程题按 `cases` 运行 L4 判题；完成评估后显示题目/你的答案/正确答案/解析；答对加分、答错自动入错题本；服务异常不计成绩；无用例的纯编译检查不计分 |
| 一次多题作答 | `第一题选B，第二题不会，第三题选B` | 明确提示逐题分开提交，本次全部不判、不写成绩或错题，避免静默只处理第一题 |
| 结构化判题（API 前缀） | `【判题】` + 内联题目 JSON（含 `student_answer`） | `answer` 为 `grade_result` JSON：先读 `evaluated`；代码题遇服务停机时 `evaluated=false`、`correct=null`、`error_type=judge_unavailable`、`retryable=true`，不再误报「回答错误 ❌」（选择题此时仍本地判） |
| 学习报告 | `生成我的学习报告` | 最终 `answer` 为可解析 JSON；五号位只向用户渲染 `reply`，用 `report` 生成结构化页面 |
| 护栏拒答 | `帮我写一首情诗` | 礼貌拒答并引导回 C 语言 |

**判题与错题展示边界**：出题时 `explanation` 必填；判题准备保留完整题干、选择题全部选项及输出预测题代码（最多 4000 字符），并把解析传入结果节点。完成评估的回复统一包含“题目 / 你的答案 / 正确答案 / 解析”四项；答错自动入库时同时保存这些字段，错题本查询不再截断题目为 100 字符。当前判题设计为一次一题，抽取结果用 `answer_count` 标识消息涉及题数；大于 1 时全部拦截并提示分开提交，不支持静默只判第一题。若团队要求一次批量判多题，需要另行设计迭代判题与汇总落库，不能只改提示词。

**错题简述补全边界**：学生只描述错误现象时，模型可整理完整题干，并根据知识点补充参考答案；学生答案未明确提供时统一填“未提供”，不得把 AI 推测写成学生答案。AI 补充的参考答案会附“（AI 参考，请核对）”，该标注随待确认数据进入错题本；学生已提供的答案和正确答案不添加此标注。无法可靠给出正确答案时仍会拦截并要求核对，所有错题都必须经学生回复“确认”后才入库。

## 架构速览

32 节点 / 31 边：用户输入 → 意图识别（9 分类，带 10 轮记忆窗口）→
① 知识库检索 → 问答 LLM → 回复；
② 错题抽取 LLM → Python 白名单校验 → 暂存会话变量 → 确认卡片；
③ 薄弱点与未完成目标排序 → 出题 LLM → Python 质检（隐藏答案、还原代码换行）→ 保存练习 → 练习列表；
④ 学习报告实算（Python，非 LLM）→ 目标差距 + 掌握度 + 7 日趋势 + 错题分布 → 最终输出 `response_json`；
⑤ 判题抽取 LLM → 判题准备（L1 本地兜底）→ HTTP 调 gcc 沙箱 → 结果+记录落库 → 回复；
⑥ 确认入库（Python）→ 落库错题与记录 → 回复；
⑦ 非学科话题 → 护栏拒答；
⑧ 错题查询（Python 读会话变量）→ 错题本列表 + 错得最多 Top3；
⑨ 学习目标解析 LLM → Python 增删查与校验 → 保存 `learning_goals` → 回复。

**知识点 ID 对齐**：已按二号位标准化表逐字对齐 **43 个标准 ID**，全部使用点号风格；函数章为 `func.declaration / func.pass.by.value / func.return / func.local.scope / func.recursion / func.prototype.missing / func.array.parameter`，格式化输入输出为 `basics.format.io`。四号位 DSL 的 7 个白名单代码节点与分类提示均覆盖同一集合，回归测试直接校验集合相等且无旧 ID 残留。`data/knowledge/chapter6.md` 以主分支已标准化版本为准，本 PR 不重复覆盖知识卡；其中指针与内存 8 个 ID 为 pointer.basic / pointer.array.relation / pointer.dangling / memory.malloc.free / pointer.null / pointer.const / pointer.string / memory.realloc。错题抽取、出题、判题、目标与掌握度共用同一白名单，无法可靠归类时保留“未归类”。团队已决定不新增表外 ID（例如 `basics.operator.arithmetic`）。

**多轮记忆与外部数据源**：持久数据 `records` / `mistakes` / `learning_goals` 的读取已切换为开始节点隐藏输入 `start.records_json` / `start.mistakes_json` / `start.learning_goals_json`，由前端 SQLite 每轮传入；Dify 会话变量中的同名项仅保留为兼容缓存，不再是查询、报告、判题掌握度或目标的数据源。`pending_mistake`（待确认错题）和 `last_practice`（最近练习含答案）仍是会话内临时状态，用于同一会话里的确认与作答匹配。
**学习目标内部存储**：`learning_goals` 是 JSON 数组，每项为 `{"knowledge_id":"pointer.basic","target_score":80,"deadline_ts":时间戳,"created_ts":时间戳}`；同一知识点再次设置会更新原目标。该变量仅供工作流内部使用，五号位不直接读取。

### 前端 SQLite 唯一数据源输入契约（读取侧）

二号位提出前端 SQLite 与 Dify 会话变量两套数据互不相通、容器重建后 SQLite 清零的问题。四号位读取侧已改为：**持久数据由前端每轮通过 Dify Chatflow API 的 `inputs` 传入，Dify 不再依赖会话变量作为持久数据源**。

- 正确变量选择器是开始节点自定义输入：`start.mistakes_json`、`start.records_json`、`start.learning_goals_json`。**不是 `sys.inputs.mistakes_json`**；当前 Chatflow 系统变量没有 `sys.inputs`。
- 三个输入均为隐藏 paragraph 字段，默认 `"[]"`，接收 JSON 数组字符串。五号位调用 `chat-messages` 时每轮传入最新 SQLite 快照，例如：

```json
{
  "query": "查错题本",
  "conversation_id": "当前会话ID",
  "response_mode": "streaming",
  "user": "前端用户ID",
  "inputs": {
    "mistakes_json": "[{\"question\":\"...\",\"my_answer\":\"B\",\"correct_answer\":\"C\",\"explanation\":\"...\",\"knowledge_id\":\"pointer.basic\",\"ts\":1763856000}]",
    "records_json": "[{\"knowledge_id\":\"pointer.basic\",\"correct\":false,\"ts\":1763856000}]",
    "learning_goals_json": "[{\"knowledge_id\":\"pointer.basic\",\"target_score\":80,\"deadline_ts\":1764115200,\"created_ts\":1763856000}]"
  }
}
```

- 已切换读取源的节点：错题本查询、学习报告、薄弱点计算、判题结果落库、错题确认入库、学习目标增删查。`pending_mistake` / `last_practice` 仍保留为会话内临时状态。
- **写入侧仍需五号位闭环**：判题、确认入库、目标节点会输出 `new_records` / `new_mistakes` / `new_goals`，五号位必须把这些结果持久化到 SQLite，并在下一轮作为 inputs 传回。当前 DSL 的变量赋值节点仍写会话变量作为兼容缓存，不能把它当作唯一数据源。
- **一号位**：导入发布最新 DSL，验证 API `inputs` 每轮生效；若后续改为 Dify HTTP 节点直接读写前端状态服务，再配置网络/SSRF。
- **五号位**：SQLite 必须挂载持久卷，移除或明确标记演示数据；容器重建后不得回到 5 条演示错题。隐藏输入不是密钥通道，不要传 API Key。

### 结构化 API 模式（前端 api.py 直连契约）

前端 `api.py` 用同一个 Dify 应用的 `/chat-messages`（blocking）+ `_extract_json(answer)` 服务出题/错题/判题，**解析的是 answer 文本里的 JSON，拿不到节点输出**。因此主编排支持「结构化 API 模式」：意图分类器对开头前缀【AI 出题】/【错题抽取】/【判题】/【学习报告】优先路由到对应分支，各分支输出节点检测到前缀时把 answer 输出为前端约定字段的 JSON（自然语言聊天仍输出人话，不受影响）。

| 前端调用 | 触发前缀 | answer JSON 字段 |
|---|---|---|
| `generate_question(kid)` | 【AI 出题】 | `knowledge_id / type(choice\|output_predict) / stem / options / answer / explanation / difficulty / code(可选)`，单题对象；同时存入 `last_practice` 供判题上下文 |
| `grade(qid, answer)` | 【判题】 | **v1.1 结构化 JSON**：`type=grade_result / version=1 / evaluated(bool) / correct(bool\|null) / score(100\|0\|null) / compile_ok(bool\|null) / retryable(bool) / error_type(string\|null) / knowledge_id / question_type / mastery / mastery_before / record_written / mistake_written / student_answer / correct_answer / question_summary / feedback / analysis`；题目优先取请求内联JSON（种子题，方案A），否则读 `last_practice[0]`（AI题）；choice 本地比对、output_predict 进 gcc 沙箱。字段语义与异常枚举见 `docs/interface-contract.md` §3.5 |
| `extract_mistake(text)` | 【错题抽取】 | `question / my_answer / correct_answer / reason / error_type / knowledge_id` |
| `learning_report()` | 【学习报告】 | `type=learning_report / version=1 / reply / report`（见下节） |

判题上下文（两条路径，向后兼容）：
- **AI 题**：前端真实模式 `grade()` 不传正确答案、qid 为前端自造 id，Dify 靠同一会话里【AI 出题】存入的 `last_practice` 知道题目与正确答案；前端复用 `conversation_id`，链路成立。
- **种子题（方案A，五号位选定）**：练习页种子题不是【AI 出题】生成的，`last_practice` 里没有。前端判种子题时把题目信息**内联进【判题】请求**，判题准备节点优先解析内联题目，解析不到再回退 `last_practice`。前端练习页自行把作答/错题写 SQLite，写库依据是判题 JSON 的 `evaluated` + `correct`（v1.1 起 `correct` 可为 `null`，不能当答错）。已本地导入发布实测：【AI 出题】→【判题】→【错题抽取】均返回上述 JSON。

#### 判题结构化 JSON（v1.1 · 团队已授权，P0-02/03 关闭）

`【判题】` 前缀的 `answer` 由纯文本改为**一个 JSON 对象字符串**（无 ```json 围栏），把「学生答错」与「基础设施异常」彻底分开；聊天模式（无前缀）回复保持原样，仍是判定行 + 题目/你的答案/正确答案/解析 + 掌握度前后值，由工作流自行落库。

- **先读 `evaluated`**：`false` = 未完成有效判题（服务不可用/超时/沙箱异常/非法响应/编译失败/纯编译题/题目缺失/多题拦截/解析失败/缺标准答案/知识点不在白名单），此时 `correct`、`score`、`mastery`、`mastery_before` 一律 `null`，`error_type` 给出机器可读原因，`retryable` 指示是否值得重试；**零落库**：不写作答记录、不写错题、不更新掌握度与连击。
- `evaluated == true` 时 `error_type` 恒 `null`（不再是 `"无"`/`"待分析"`），`score` 为 100 或 0，`mastery`/`mastery_before` 为判题后/前掌握度（此前无记录则 before 为 `null`）。
- `compile_ok`：代码题编译是否通过；`choice` 恒 `null`，服务不可用导致未知时也为 `null`。
- **基础设施异常类型按响应体透出（v1.2）**：判题服务对不可用/超时/沙箱异常返回非 200（503/504/502）+ 结构化响应体，工作流原样透出 `judge_timeout` / `sandbox_error` / `sandbox_unavailable` / `invalid_judge_response`；响应体为空或无法识别（含 HTTP 节点 default-value `status=0`、`body="{}"`）时统一 `judge_unavailable`。四者 `retryable` 均为 `true`、零落库，选择题本地 L1 兜底不受影响。
- **落库分工**：API 模式 `mistake_written` 恒 `false`、`new_mistakes` 恒等于输入，错题由前端在 `evaluated && !correct` 时回流 SQLite；作答记录前端仍自行写一次（`record_written` 只表示工作流侧会话遗留字段已追加，不是读取源）。
- `error_type` 是**判题异常类型**（13 个枚举值），不是错题归因五类（概念混淆/审题不清/计算失误/方法选择错误/记忆偏差）；归因仍来自【错题抽取】或前端按 `reason` 推断。
- 判题服务不可用时选择题仍走本地 L1（`evaluated=true`，`feedback` 带「（本地判题）」），代码题不本地判。
- 权威字段表、`error_type` 枚举与四个实测样例见 `docs/interface-contract.md` §3.5；五号位 `api.py` 判题解析处的 `bool(payload["correct"])`、`int(score)`、`error_type` 白名单需同步修改。

#### 判题内联题目契约（方案A · 五号位前端实现）

判题准备节点（`grade_prep`）API 分支按三级顺序取题：① 内联 JSON 题目（`type∈{choice,output_predict}` 且含 `student_answer`）；② 五号位前端标记格式（`【题型】/【题目代码】/【标准答案】/【学生作答】`，可选 `【知识点】`）；③ 回退「自由文本 + `last_practice`」。命中①或②即不依赖 `last_practice`（前端 `keep_session=False` 独立会话下 `last_practice` 恒为空，故种子题必须走①或②）。

**格式一（内联 JSON，推荐）**：整条查询写成 `【判题】` + `json.dumps(payload)`（payload 为题目对象 + `student_answer`），例如：

```python
payload = {
    "knowledge_id": kid, "type": q["type"], "stem": q["stem"],
    "options": q.get("options", []), "answer": q["answer"],
    "code": q.get("code", ""), "explanation": q.get("explanation", ""),
    "student_answer": user_answer,
}
prompt = "【判题】" + json.dumps(payload, ensure_ascii=False)
```

字段约定：
- `choice`：`answer` 为标准答案字母，`student_answer` 为学生选项（取首字母比对，忽略大小写）；`code` 可空。
- `output_predict`：`code` 为**完整可运行、自包含、无 scanf/stdin 输入**的 C 代码（沙箱用空输入运行），`answer` 为实跑核对过的预期输出，`student_answer` 为学生预测输出（按空白分词比对）；`options=[]`。
- `knowledge_id` 必须在 43 ID 白名单内，否则不计成绩。
- 内联 JSON 经 `json.dumps` 序列化，代码中的换行/花括号被正确转义，节点解析后原样还原，无需前端额外处理换行。
- 兼容性：查询不含合法内联题目 JSON 时，先尝试五号位标记格式，再回退原有「自由文本 + `last_practice`」路径，AI 题链路不受影响。

**格式二（五号位标记格式，PR#39 现用，已兼容）**：与五号位 `api.grade()` 现有提示词一致，无需前端改动：

```text
【判题】题目编号：{qid}
【知识点】{kid}            ← 可选，缺省则 Dify 侧不更新掌握度（前端自行写 SQLite）
【题型】choice|output_predict
【题目代码】
{code}                    ← 仅 output_predict，完整自包含无 scanf 的 C 代码
【标准答案】{correct_answer}
【学生作答】{student_answer}
请判分并只输出一个 JSON 对象，字段：…
```

解析规则：`【题型】` 定题型；`【题目代码】…\n【标准答案】` 取代码；`【标准答案】…\n【学生作答】` 取标准答案；`【学生作答】…\n请判分` 取学生作答（支持多行输出）。choice 取首字母比对；output_predict 代码进 gcc 沙箱空输入实跑、按空白分词比对。

**22 道编程题转填输出（与2号位确认）**：转换后 `type=output_predict`、`code` 必须自包含无 scanf（原 `scanf` 输入改硬编码值）、`answer` 为参考代码实跑输出、`options=[]`、原 `ref_code` 作为展示给学生的 `code`。转换版 JSON 需提交进仓库（当前 `data/question_reviewed_86.json` 仍为 64 choice + 22 programming）。

**聊天错题引导（最小清单第7项）**：聊天里的错题登记为会话内记录，确认回复不再声称"已保存到错题本/已计入掌握度"，改为引导到 ② 错题本页 正式保存入库（保存后才计入一次错误作答、掌握度下降）；开场白同步改为"正式保存请到 ② 错题本页"。正式错题入口（pages/2）保存即写 practice 记录，保证薄弱点与掌握度真实反映。

### 四号位 → 五号位学习报告响应契约（v1）

学习报告分支成功执行时，最终 Answer 节点输出 `mastery_report.response_json`，因此 Dify 对话响应的完整 `answer` 是一个 JSON 文本。五号位在流式响应结束后对完整 `answer` 做一次 JSON 解析，取得 `reply` 和 `report`；`report` 已经是对象，不需要再次解析。其他意图的 `answer` 仍是普通文本。旧 `report_json` 仅保留为工作流内部兼容输出，不是五号位取数入口。

**一号位预览说明**：Dify 原生聊天预览会原样显示这个 JSON，这是机器接口而不是最终学生界面。五号位应只把 `reply` 渲染为可读文本，并用 `report` 渲染图表，不能把整个 `answer` 直接展示给用户。不要在未与五号位升级契约的情况下把 Answer 改成纯 `reply`，否则前端将失去结构化取数入口；若团队决定改用 Dify 原生界面作为学生入口，需另行约定 v2 或双入口方案。

```json
{
  "type": "learning_report",
  "version": 1,
  "reply": "学习报告（可读文本）",
  "report": {
    "generated_ts": 1763856000.0,
    "storage_scope": "conversation",
    "total_attempts": 2,
    "correct_attempts": 1,
    "mastery": [
      {"knowledge_id": "pointer.basic", "score": 50.0}
    ],
    "weak_points": [
      {"knowledge_id": "pointer.basic", "score": 50.0}
    ],
    "mistake_distribution": {"pointer.basic": 1},
    "goals": [
      {
        "knowledge_id": "pointer.basic",
        "current_score": 50.0,
        "target_score": 80.0,
        "gap": 30.0,
        "deadline_ts": 1764115200.0,
        "status": "进行中"
      }
    ],
    "trend": {
      "recent_7d_accuracy": 50.0,
      "previous_7d_accuracy": null,
      "change": null
    }
  }
}
```

| 字段路径 | JSON 类型 | 准确含义与空值规则 |
|---|---|---|
| `type` | string | 固定为 `learning_report`，前端先据此识别报告响应。 |
| `version` | number（整数） | 当前固定为 `1`；后续不兼容变更应提升版本。 |
| `reply` | string | 原有可读学习报告，可含 Markdown 换行；不是 JSON 代码块。 |
| `report` | object | 始终存在，包含下列全部字段。 |
| `report.generated_ts` | number | 报告生成时间，Unix 秒时间戳，可带小数；JavaScript 转日期时乘 1000。 |
| `report.storage_scope` | string | 当前固定为 `conversation`，表示数据仅来自当前 Dify 会话。 |
| `report.total_attempts` | number（整数） | 当前会话纳入统计的作答记录数，空报告为 `0`。 |
| `report.correct_attempts` | number（整数） | 其中正确记录数，空报告为 `0`。 |
| `report.mastery` | array | 只包含有作答记录的知识点；按分数升序。未评估知识点不占数组项。 |
| `report.mastery[].knowledge_id` | string | 工作流白名单中的知识点 ID。 |
| `report.mastery[].score` | number | 时间衰减加权掌握度，范围 0–100，保留 1 位小数。 |
| `report.weak_points` | array | 从 `mastery` 中选取低于 60 分的知识点，最多 5 项；元素结构与 `mastery[]` 相同，空报告为 `[]`。 |
| `report.mistake_distribution` | object | 动态键值对象；键为知识点 ID 或 `未归类`，值为错题条数（整数），空报告为 `{}`。 |
| `report.goals` | array | 当前有效学习目标报告，顺序与内部目标列表一致，空报告为 `[]`。 |
| `report.goals[].knowledge_id` | string | 目标知识点 ID。 |
| `report.goals[].current_score` | number 或 null | 当前掌握度；该知识点没有作答记录时为 `null`。 |
| `report.goals[].target_score` | number | 目标分数，范围 1–100。 |
| `report.goals[].gap` | number 或 null | 距目标还差多少分，最低为 0；未评估时为 `null`。 |
| `report.goals[].deadline_ts` | number | 目标截止时间，Unix 秒时间戳；JavaScript 转日期时乘 1000。 |
| `report.goals[].status` | string | 仅可能为 `未评估`、`已达成`、`已逾期`、`进行中`。 |
| `report.trend` | object | 始终存在，包含下列 3 个字段。 |
| `report.trend.recent_7d_accuracy` | number 或 null | 最近 7 天普通正确率，单位 %；该窗口无记录时为 `null`。 |
| `report.trend.previous_7d_accuracy` | number 或 null | 此前 7 天（第 7～14 天）普通正确率，单位 %；该窗口无记录时为 `null`。 |
| `report.trend.change` | number 或 null | 最近 7 天减此前 7 天，单位为百分点；任一窗口无记录时为 `null`。 |

空报告时，`total_attempts=0`、`correct_attempts=0`、`mastery=[]`、`weak_points=[]`、`mistake_distribution={}`、`goals=[]`，`trend` 的三个字段全部为 `null`。前端应校验 `type` 和 `version`；JSON 解析失败或工作流未成功执行时按服务异常处理，不要把其他意图的普通文本当成报告。五号位报告页直接复用上述字段，不另算一套掌握度；如需跨会话历史，必须另接持久化后端。
**掌握度（§8.4）**：掌握度 = 近期作答加权正确率 × 100，权重 = 0.5^(距今天数/7)；新错题计一次错误作答；无记录 = "未评估"；低于 60 分列为薄弱点。**半衰期 7 天已由团队于 2026-12-06 确认为最终口径**（原 P1-01 关闭），`mastery_report` 与 `grade_result` 两处 `score()` 一致，回归测试有对应断言；日后调整须同步 DSL、测试、`docs/interface-contract.md` §5 与前端文案。未完成目标优先进入薄弱点排序，达到 `target_score` 后不再因该目标强制优先。算法只保留 DSL 节点内这一套实现，回归测试直接执行节点代码，避免独立副本与线上逻辑不一致。
**异常兜底**：JSON 解析失败降级追问；目标知识点必须在 43 ID 白名单内，分数限 1–100、期限限 1–365 天；目标与报告中的截止日期固定按 UTC+8 显示，未评估目标的可读文案不重复堆叠状态。判题服务不可达时选择题走本地 L1，代码判题提示重试且记录零增长；沙箱超时、非法响应和编译错误都有友好提示，纯编译不提升掌握度。

> 注意：在 Dify 里**重新发布**工作流会重置已有会话的会话变量（平台行为）。演示时请先发布再开始会话，中途不要重复发布。

## 本地验证

```bash
python -m pip install pyyaml          # 仅 DSL 代码节点测试需要
python tests/test_grader.py -v        # 19 项判题单测（其中 9 项需 Docker + c-judge:local 镜像）
python tests/test_workflow_code.py -v # 73 项 DSL 代码节点测试（无需 Docker）
python tests/validate_report_contract.py # 学习报告契约校验 34 项（读 fixtures 样例，需 43 ID 白名单）
python tools/check_ids.py             # 43 知识点 / 86 道题 ID 一致性
```