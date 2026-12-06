# C Tutor 数据契约 v1（四号位 · 契约源头）

- 维护：4 号位（Agent 逻辑与工具开发，YJH2892）
- 版本：v1.2 ｜ 更新日期：2026-12-06（v1 建档；v1.1 判题结构化 JSON + 半衰期定稿；v1.2 非 200 响应体透出基础设施 `error_type`，见文末变更记录）
- 权威实现：`dify_dsl/c_language_tutor_agent.yml`（32 节点 / 31 条边 / 9 类意图）
- 引用方：`api.py`、`mock.py`、`docs/frontend.md`、`tests/validate_report_contract.py`、`tests/test_workflow_code.py`
- 本文是前后端字段约定的唯一源头。实现与本文不一致时，以本文规定的契约为准并同步修改实现；改契约请先改本文（见 §7）。

---

## §0 知识点 ID 白名单（43 个）

权威源：`knowledge_ids.json`（43 条，含 `id` / `name` / `chapter`）。
DSL 各代码节点的 `WL`、`tests/test_workflow_code.py` 的 `STANDARD_IDS` 必须与之逐字一致（点分风格）。
校验：`python tools/check_ids.py`（43 知识点 / 86 道题）。

| 章节 | 知识点 ID |
|---|---|
| 基础语法（6） | `basics.data.type`、`basics.variable.init`、`basics.operator.precedence`、`basics.integer.division`、`basics.type.conversion`、`basics.format.io` |
| 流程控制（6） | `control.if.else`、`control.switch.break`、`control.for.boundary`、`control.while.do`、`control.break.continue`、`control.nested.loop` |
| 数组与字符串（5） | `array.basic`、`array.out.of.bounds`、`string.termination`、`array.parameter.decay`、`string.copy.compare` |
| 函数（7） | `func.declaration`、`func.pass.by.value`、`func.return`、`func.local.scope`、`func.recursion`、`func.prototype.missing`、`func.array.parameter` |
| 结构体与文件（6） | `struct.memory.alignment`、`struct.pointer.access`、`struct.array`、`file.open.mode`、`file.binary.io`、`file.close` |
| 指针与内存（8） | `pointer.basic`、`pointer.array.relation`、`pointer.dangling`、`memory.malloc.free`、`pointer.null`、`pointer.const`、`pointer.string`、`memory.realloc` |
| 预处理与标准库（5） | `preprocessor.macro`、`preprocessor.header.guard`、`preprocessor.conditional`、`stdlib.formatted.io`、`stdlib.dynamic.memory` |

规则：

- 白名单外的 ID 一律不计掌握度、不写入作答记录（判题分支返回「知识点未识别，本次不计成绩」）。
- 错题分布允许出现 `未归类`（错题缺 `knowledge_id` 时的兜底键），它不是知识点 ID。
- 历史下划线风格 ID（如 `basic.data_types`、`memory.malloc_free`、`pointer.array_relation`）已废弃，不得再出现在新数据中。
- 同步状态：`tests/validate_report_contract.py` 的 `WHITELIST` 已于 2026-12-06 由二号位同步为 43 个点分 ID（提交 `b3e3dcd`），与本表一致。建议后续改为从 `knowledge_ids.json` 动态读取，避免再次漂移。

---

## §1 学习报告契约 v1

### §1.0 传输形态

意图 4（学习报告）与前端前缀 `【学习报告】` 的 `answer` 是**一个完整 JSON 对象的字符串**，不是 Markdown、不带 ```json 代码块围栏。
前端：`JSON.parse(answer)` → 校验 `type === "learning_report"` 且 `version === 1` → 取 `report` 渲染，`reply` 作为可读文本兜底。

### §1.1 顶层字段

| 字段 | 类型 | 约定 |
|---|---|---|
| `type` | string | 固定 `"learning_report"` |
| `version` | number | 固定 `1` |
| `reply` | string | 人类可读报告文本，不得以 ``` 开头；数值须与 `report` 一致（§1.6） |
| `report` | object | 结构化数据，见 §1.2 |

### §1.2 `report` 字段

| 字段 | 类型 | 约定 |
|---|---|---|
| `generated_ts` | number | 生成时刻 Unix 秒（`time.time()`，浮点） |
| `storage_scope` | string | 固定 `"conversation"`，语义见 §4 |
| `total_attempts` | int | 本轮输入 `records_json` 的条数 |
| `correct_attempts` | int | 其中 `correct == true` 的条数 |
| `mastery` | array | 已评估知识点，`{knowledge_id, score}`，按 `score` **升序** |
| `weak_points` | array | `mastery` 中 `score < 60` 的前 5 项（升序），最多 5 项 |
| `mistake_distribution` | object | 键为知识点 ID 或 `未归类`，值为 **int** 计数；合计等于错题条数 |
| `goals` | array | 学习目标快照，见 §1.4 |
| `trend` | object | 恰好三键：`recent_7d_accuracy`、`previous_7d_accuracy`、`change` |

### §1.3 掌握度与薄弱点

- `score` = 该知识点近期作答的**加权正确率 × 100**，`round(..., 1)`，取值 0–100，保留 1 位小数。
- 权重 `w = 0.5 ** (age_days / 7)`，`age_days = max(0, (now - ts) / 86400)`；即**每 7 天权重减半**（团队已定稿，见 §5）。
- 无任何记录的知识点**不出现在 `mastery` 中**（不是 0 分），由 `reply` 的「其余 N 个知识点：未评估」表达。
- `weak_points` 阈值严格 `< 60`；无薄弱点时为空数组，`reply` 写「暂无明显薄弱」。

### §1.4 学习目标 `goals[]`

| 字段 | 类型 | 约定 |
|---|---|---|
| `knowledge_id` | string | 必须在 §0 白名单内，否则该目标被丢弃 |
| `current_score` | number \| null | 该知识点当前掌握度；无作答记录时为 `null` |
| `target_score` | number | 目标分，输入缺省按 `80` |
| `gap` | number \| null | `current_score` 为 `null` 时**必须** `null`；否则 `round(max(target - current, 0), 1)` |
| `deadline_ts` | number | 截止 Unix 秒；输入缺省按 `now` |
| `status` | string | 枚举：`未评估` / `已达成` / `已逾期` / `进行中` |

判定顺序（与工作流一致，不可换序）：

1. `current_score == null` → `未评估`（此时 `gap` 必须为 `null`，前端显示「未评估」而不是 0 分）
2. `current_score >= target_score` → `已达成`
3. `deadline_ts < generated_ts` → `已逾期`
4. 其余 → `进行中`

### §1.5 趋势 `trend`

- `recent_7d_accuracy`：`0 <= age_days < 7` 的记录正确率 ×100，1 位小数；窗口内无记录 → `null`。
- `previous_7d_accuracy`：`7 <= age_days < 14` 同上；无记录 → `null`。
- `change`：两者均非 `null` 时为 `round(recent - previous, 1)`（**百分点**，不是百分比变化率）；任一为 `null` → `null`。
- `reply` 对应文案：`暂无记录` / `暂无可比数据`。

### §1.6 `reply` 与 `report` 的一致性（校验脚本逐项检查）

- 含 `总作答 {total_attempts} 次`。
- 含 `错题分布（共 {sum(mistake_distribution.values())} 条）`（有错题时）。
- `trend` 非空时，`reply` 中出现 `{recent:.1f}%`、`{previous:.1f}%`、`{change:.1f}`。
- 含 `其余 {N} 个知识点`，且 **N + len(mastery) == 43**（§0 白名单总数）。

### §1.7 空会话行为

无作答、无错题、无目标时：`mastery`/`weak_points`/`goals` 为 `[]`，`mistake_distribution` 为 `{}`，`trend` 三键均为 `null`，`total_attempts`/`correct_attempts` 为 `0`；`reply` 提示「当前无任何作答/错题记录 → 全部知识点"未评估"」。前端须按 null / 空数组友好降级，不得抛异常。

---

## §2 前端结构化接口（四个前缀）

意图路由器最高优先级：按消息**开头前缀**直接路由，不走自然语言分类。

| 前缀 | 路由意图 | `answer` 形态 |
|---|---|---|
| `【AI 出题】` | 3 练习生成 | 单题 JSON 对象（§2.1） |
| `【错题抽取】` | 2 错题录入 | 错题 JSON 对象（§2.2），跳过确认卡片 |
| `【判题】` | 5 作答判题 | 判题结果 JSON 对象（§3.5），**v1.1 起由纯文本改为结构化** |
| `【学习报告】` | 4 学习报告 | §1 的完整 JSON 对象 |

普通聊天（不带前缀）仍返回自然语言 / Markdown，前端不得把普通文本交给报告解析器。

### §2.1 `【AI 出题】` 返回

只出 1 道题，`type` 仅 `choice` 或 `output_predict`：

```json
{"knowledge_id":"pointer.basic","type":"choice","stem":"题干","options":["A. …","B. …","C. …","D. …"],
 "answer":"B","explanation":"解析","difficulty":2}
```

- `choice` 必须恰好 4 个选项；`output_predict` 额外带 `code`（完整可编译 C 代码）。
- 会话变量 `last_practice` 同步写入该题（含答案），供后续判题兜底。

### §2.2 `【错题抽取】` 返回

```json
{"question":"题目","my_answer":"我的答案","correct_answer":"正确答案","reason":"错误原因",
 "error_type":"概念混淆","knowledge_id":"array.out.of.bounds"}
```

- `error_type` 枚举：`概念混淆` / `审题不清` / `计算失误` / `方法选择错误` / `记忆偏差` / `待分析`；越界值归一为 `待分析`。
- 该前缀直接返回抽取结果，不进入「确认卡片 → 回复确认」流程；聊天式错题录入仍走确认卡片（意图 6）。

### §2.3 每轮输入（前端 → 工作流）

`chat-messages` 的 `inputs` 每轮携带 SQLite 快照（字符串化 JSON 数组，缺省 `"[]"`）：

| start 变量 | 内容 | 元素字段 |
|---|---|---|
| `records_json` | 作答记录 | `knowledge_id`、`correct`(bool)、`ts`(Unix 秒) |
| `mistakes_json` | 已确认错题 | `question`、`my_answer`、`correct_answer`、`explanation`、`reason`、`knowledge_id`、`ts` |
| `learning_goals_json` | 学习目标 | `knowledge_id`、`target_score`、`deadline_ts`、`created_ts` |

---

## §3 判题契约

### §3.1 题目来源（三级优先）

1. **方案 A · 内联 JSON（推荐）**：`【判题】` 消息体内嵌一个 JSON 对象，`type` 为 `choice` / `output_predict` 且含 `student_answer`：
   `knowledge_id`、`type`、`stem`、`options`、`answer`、`code`、`explanation`、`student_answer`。
2. **五号位标记格式（兼容）**：`【题型】choice|output_predict`、`【知识点】<id>`、`【题目代码】\n<code>`、`【标准答案】<ans>`、`【学生作答】<ans>`（以 `请判分` 或消息结尾收束）。
3. **`last_practice` 兜底**：前两者都缺失时取会话变量 `last_practice[0]`，学生作答从 `学生作答：…` 片段解析；仍无题目 → 返回「没有待判的题目，请先出题。」，不计成绩。

聊天式判题（无前缀）由「判题信息抽取」LLM 输出 `{question_no, knowledge_id, type, student_answer, code, answer_count}`，再按 `question_no` 或 `knowledge_id` 在 `last_practice` 中定位题目。
`answer_count > 1` → 拦截：「检测到一次提交了多题…本次未判题、未记录成绩」。**每次只判一道题。**

### §3.2 沙箱请求体（`POST /grade`）

| `type` | 请求体 |
|---|---|
| `choice` | `{type, student_answer, answer}`（本地 L1 精确匹配，忽略大小写、取首字母） |
| `output_predict` | `{type, code, expected}`（gcc 编译运行比对 stdout） |
| `programming` / `fill_blank` | `{type, code, cases}`，`cases` 为 1–20 条 `{input:string, expected:string}`；不合法则降级 `compile_check` |
| `compile_check` | `{type, code}`（**纯编译不计分**） |

服务：`core/grader_server.py`，默认只绑 `127.0.0.1:8001`，请求体上限 1 MiB；DSL HTTP 节点超时 connect 10s / read 150s、重试 1 次、失败走 default-value（`body="{}"`, `status_code=0`）。
沙箱：编译超时 10s、单用例运行超时 5s、输出截断 64KB。

### §3.3 异常与学生答错分离（零落库规则）

以下任一情况 → `correct = null`，**不写作答记录、不写错题本**，`reply` 追加「本次不计成绩，不会写入错题本。」：

- `ptype == "compile_check"`；
- 响应 `evaluated == false`；
- 响应 `error_type ∈ {judge_unavailable, sandbox_unavailable, judge_timeout, sandbox_error, invalid_judge_response}`；
- `detail.compile_ok == false` 且无 `error_type`（保留编译器报错前 800 字符；`output_predict` 提示「题目代码未通过编译…请重新出题后再作答」）；
- HTTP 非 200 / 响应非对象 / `correct` 非 bool（选择题此时可用 L1 本地判，文案带「（本地判题）」）；
- `knowledge_id` 不在 §0 白名单；
- `choice` 缺标准答案（「判题配置错误：未提供标准答案，本次不计成绩。」）。

基础设施异常状态码：不可用 503、超时 504、沙箱/响应异常 502。

### §3.4 判题反馈与落库

**聊天模式（无前缀）**的 `reply` 是人类可读文本，固定结构：判定行（`回答正确 ✅` / `回答错误 ❌`）→ `题目：` → `你的答案：` → `正确答案：` → `解析：` → `📊 <id> 掌握度：<before> → <after>`；答错再加 `❌ 已自动记入错题本。`。多行内容用 ``` 围栏包裹。此模式由工作流自行追加作答记录与错题。

**API 模式（`【判题】` 前缀）**的 `reply` 是 §3.5 的 JSON 对象，可读文本放在 `feedback` 字段里。落库分工：

- 作答记录：工作流在有效判题时追加 `{knowledge_id, correct, ts}` 到 `new_records`（会话侧遗留字段，不作为读取源）；**前端仍须自行把本次作答写入 SQLite，且只写一次**。
- 错题回流：API 模式 `new_mistakes` 恒等于输入、`mistake_written` 恒为 `false`，**由前端在 `evaluated == true && correct == false` 时写入 SQLite**，字段为 `{question, my_answer, correct_answer, explanation, reason:"练习判题判定错误，自动回流错题本", knowledge_id, ts}`。
- `evaluated == false` 时前端**不得**写入作答记录、错题、掌握度或连击变化。

### §3.5 `【判题】` 结构化 JSON（v1.1，P0-02/03 已实现）

`answer` 是一个 JSON 对象字符串（无代码块围栏）。前端 `JSON.parse(answer)` 后**先读 `evaluated`**，再读其余字段。

| 字段 | 类型 | 约定 |
|---|---|---|
| `type` | string | 固定 `"grade_result"` |
| `version` | number | 固定 `1` |
| `evaluated` | bool | **是否完成有效判题**。`false` = 基础设施异常/题目缺失/配置错误/知识点未识别 → 不计成绩、零落库 |
| `correct` | bool \| null | 学生是否答对；`evaluated == false` 时**必须为 `null`**（不得当作答错） |
| `score` | number \| null | 答对 100、答错 0；`evaluated == false` 时为 `null`（不再是 0） |
| `compile_ok` | bool \| null | 代码题编译是否通过；`choice` 恒为 `null`；服务不可用未知时为 `null` |
| `retryable` | bool | 是否值得重试：基础设施异常 `true`；编译失败/题目缺失/配置错误/答对答错 `false`；`evaluated == true` 时恒 `false` |
| `error_type` | string \| null | **判题异常类型**（不是错题归因五类）；`evaluated == true` 时为 `null`（不再是 `"无"`/`"待分析"`） |
| `knowledge_id` | string | 白名单内 ID；未识别时为 `""` |
| `question_type` | string | `choice` / `output_predict` / `programming` / `fill_blank` / `compile_check` |
| `mastery` | number \| null | 判题**后**该知识点掌握度（1 位小数）；未落库时 `null` |
| `mastery_before` | number \| null | 判题**前**掌握度；此前无记录为 `null` |
| `record_written` | bool | 工作流是否已追加作答记录（等于 `evaluated`） |
| `mistake_written` | bool | 恒 `false`，API 模式错题由前端回流（§3.4） |
| `student_answer` / `correct_answer` / `question_summary` | string | 原样回传，供前端展示与错题入库 |
| `feedback` | string | 人类可读点评；异常时含「本次不计成绩，不会写入错题本。」 |
| `analysis` | string | 题目解析 |

`error_type` 枚举：

| 值 | 含义 | `retryable` |
|---|---|---|
| `judge_unavailable` | 判题服务不可用 / HTTP 非 200（代码题） | true |
| `sandbox_unavailable` | 沙箱无法启动（Docker 未运行等） | true |
| `judge_timeout` | 判题超时 | true |
| `sandbox_error` | 沙箱执行异常 | true |
| `invalid_judge_response` | 响应缺失或 `correct` 非 bool | true |
| `compile_failed` | 代码未通过编译（题目代码或学生代码） | false |
| `compile_check_only` | 纯编译题，只检查能否编译，不评价正确性 | false |
| `not_evaluated` | 沙箱返回 `evaluated=false` 且未给出上述原因 | false |
| `no_question` | 没有待判题目（未出题 / 内联与标记格式都缺失） | false |
| `multi_question` | 一次提交多题被拦截 | false |
| `parse_failed` | 作答解析失败 | false |
| `missing_answer` | 选择题缺标准答案（判题配置错误） | false |
| `unknown_knowledge_id` | 知识点不在 §0 白名单 | false |

基础设施异常的透出规则（v1.2）：判题服务对基础设施异常返回**非 200 + 结构化响应体**（503 不可用/沙箱未启动、504 超时、502 沙箱异常/非法响应）。工作流按响应体的 `error_type` 原值透出（`judge_timeout` / `sandbox_error` / `sandbox_unavailable` / `invalid_judge_response`），`retryable` 恒 `true`、零落库；响应体为空或无法识别（含 Dify HTTP 节点 default-value `status_code=0`、`body="{}"`）时统一 `judge_unavailable`。选择题在服务不可达且本地有标准答案时仍走 L1 本地判（见下方前端规则 5），不受本条影响。

四个实测样例（本机执行 DSL `grade_result` 节点产出，下列为关键字段节选，完整对象含上表全部字段）：

```json
// ① 选择题答对（服务正常）
{"type":"grade_result","version":1,"evaluated":true,"correct":true,"score":100,
 "compile_ok":null,"retryable":false,"error_type":null,"knowledge_id":"basics.format.io",
 "question_type":"choice","mastery":100.0,"mastery_before":null,
 "record_written":true,"mistake_written":false,"feedback":"回答正确 ✅","analysis":"解析"}

// ② 代码题判题服务不可用（异常，零落库）
{"evaluated":false,"correct":null,"score":null,"compile_ok":null,"retryable":true,
 "error_type":"judge_unavailable","feedback":"判题服务暂时不可用，选择题可本地判，代码判题请稍后重试。\n本次不计成绩，不会写入错题本。"}

// ③ 题目代码编译失败（异常，零落库，不可重试）
{"evaluated":false,"correct":null,"score":null,"compile_ok":false,"retryable":false,
 "error_type":"compile_failed","feedback":"题目代码未通过编译，本次不计成绩。请重新出题后再作答。"}

// ④ 选择题答错（有效判题，前端负责错题回流）
{"evaluated":true,"correct":false,"score":0,"compile_ok":null,"retryable":false,
 "error_type":null,"mastery":0.0,"record_written":true,"mistake_written":false}
```

前端处理规则（五号位）：

1. `evaluated == false` → 只展示 `feedback`，按 `retryable` 决定「重试」还是「重新出题/检查输入」；**不写错题、不更新掌握度与连击**。
2. `evaluated == true` → 按 `correct` 更新连击与掌握度（取 `mastery`），`correct == false` 时自行回流错题本。
3. `error_type` 是判题异常类型，**不要**把它当作错题归因五类（概念混淆/审题不清/计算失误/方法选择错误/记忆偏差）；归因仍来自 `【错题抽取】` 或前端按 `reason` 推断。
4. 兼容：`score`/`correct`/`error_type`/`mastery`/`feedback`/`analysis` 六键保留，但 `correct`/`score` 现在可为 `null`、`error_type` 正常时为 `null`。`bool(payload.get("correct"))` 与 `int(score)` 这类写法必须改（`api.py` 判题解析处）。
5. 服务不可用时选择题仍会本地判（`feedback` 带「（本地判题）」，`evaluated == true`），代码题不会本地判。

---

## §4 数据源与存储范围

- **SQLite 是唯一持久数据源**（仓库根目录 `data/`：默认演示库 `xiaoyi.db`，填学号时用 `xiaoyi_<学号>.db`）。所有持久读取都来自 §2.3 的 start 输入快照，工作流不再从会话变量读取历史记录。
- 会话变量仅保留两项过程态：`last_practice`（最近一次出题，含答案）、`pending_mistake`（待确认错题）。`conversation.records` / `conversation.mistakes` 仍被 assigner 写入，但**不作为读取源**，属遗留字段。
- `report.storage_scope = "conversation"` 的含义：本次报告基于**本轮传入的会话快照**计算，不代表工作流侧跨会话持久化。跨会话能力由前端 SQLite 提供；如需工作流侧跨会话报告，须先完成后端持久化方案再单独验收。
- 前端职责边界：掌握度、报告结构、目标状态一律由工作流计算，前端**只解析展示、零重算**。

---

## §5 掌握度公式（答辩口径）

```
掌握度 = 近期作答加权正确率 × 100
权重 w = 0.5 ^ (age_days / 7)      # 每 7 天减半，越新越重要
新错题计入一次错误作答；无记录 → 未评估（null，不是 0 分）
```

- 半衰期 **7 天**已由团队于 2026-12-06 确认为最终口径（原 P1-01 关闭）。`mastery_report` 与 `grade_result` 两处 `score()` 均为 `0.5 ** (age_days / 7)`，测试有对应断言；若日后调整，须同步 DSL、`tests/test_workflow_code.py`、本文与前端文案。
- `docs/frontend.md`「掌握度公式」章节现写「每 5 条历史记录权重减半」，与实现不符，属五号位文案待更新项。

---

## §6 回归样例与复跑方法

| 文件 | 说明 |
|---|---|
| `fixtures/learning_report_sample.json` | 四号位真实样例（回归基准），2026-12-06 按 43 ID 体系重生成 |
| `fixtures/learning_report_inputs.json` | 生成该样例所用的输入快照（`records` 8 条 / `mistakes` 4 条 / `learning_goals` 3 条，含相对天数偏移），保证样例可复现 |
| `tests/validate_report_contract.py` | 五号位契约校验脚本，34 项检查，退出码 0 = 通过 |

重生成方法（不手改样例）：读取 DSL 中 `id == mastery_report` 的代码节点，用 `fixtures/learning_report_inputs.json` 的三项输入执行 `main(records, mistakes, learning_goals)`，取 `response_json` 写入样例文件。样例中的 `generated_ts` 与相对时间偏移随重生成时刻变化，属预期。

当前样例关键值：`total_attempts=8`、`correct_attempts=4`、已评估 4 个知识点（`memory.malloc.free` 12.1、`pointer.basic` 33.3、`array.basic` 35.6、`pointer.array.relation` 100.0）、`其余 39 个知识点：未评估`（39 + 4 = 43）、错题合计 4 条、`trend = {20.0, 100.0, -80.0}`、目标状态覆盖 `进行中` / `已达成` / `未评估`。

校验现状（2026-12-06 实测，合并 main `77fc81e` 后）：

- `python tests/validate_report_contract.py` → **34/34 全通过**（二号位已把 `WHITELIST` 同步为 43 个点分 ID，样例为本分支实跑重生成版）。
- 对照记录：main `77fc81e` 上手改的那份样例（只把 reply 的「其余 35」改成「其余 39」，`mastery`/`goals` 仍是 `memory.malloc_free`、`pointer.array_relation` 等旧下划线 ID 与旧数值）实测 **32/34**，失败项为 mastery 白名单与 goal 白名单；本分支样例已取代该版本，合并时以本分支为准。
- 复跑：`python tests/validate_report_contract.py`（Windows 控制台建议 `PYTHONIOENCODING=utf-8`）。
- 工作流回归：`python tests/test_workflow_code.py` → **73 项全通过**（原 55 项 + 判题结构化 JSON 15 项 + 非 200 响应体透出基础设施 `error_type` 3 项）。

---

## §7 变更流程

1. 先改本文（标注版本与日期），再改 DSL 代码节点 / 测试 / 样例，最后通知五号位同步前端解析。
2. 涉及 §0 ID 变更：同步 `knowledge_ids.json`、DSL 全部 `WL`、`tests/test_workflow_code.py STANDARD_IDS`、`tests/validate_report_contract.py WHITELIST`，跑 `tools/check_ids.py`。
3. 涉及 §1 字段变更：重生成 §6 两个 fixtures，跑契约校验脚本至全通过，并更新 `docs/frontend.md` 中的数字。
4. 提交走个人分支 → PR，不直接推 main；样例与文档不得包含任何真实 API Key。

---

## 变更记录

| 版本 | 日期 | 变更 | 影响方 |
|---|---|---|---|
| v1 | 2026-12-06 | 建档：§0 43 ID 白名单、§1 学习报告契约、§2 四前缀接口、§3 判题契约、§4 数据源、§5 公式、§6 样例复跑、§7 变更流程；样例按 43 ID 实跑重生成 | 五号位（引用不再悬空）、二号位（白名单口径） |
| v1.1 | 2026-12-06 | 团队授权后：`【判题】` 前缀改为结构化 JSON，新增 `evaluated`/`compile_ok`/`retryable` 与机器可读 `error_type`（§3.5）；`correct`/`score` 异常时为 `null`，`error_type` 正常时为 `null`；明确 API 模式错题由前端回流（§3.4）。半衰期 7 天定稿（§5）。二号位白名单已同步，契约校验 34/34；工作流回归 70 项 | **五号位必须改判题解析**（`api.py` 判题处先读 `evaluated`，勿把 `null` 当答错、勿把异常 `error_type` 当归因五类）；一号位需重新导入发布 DSL |
| v1.2 | 2026-12-06 | 跨侧实跑复核发现：判题服务对基础设施异常返回非 200 + 结构化响应体，原实现只读 200 响应体，导致 504/502/503 一律标 `judge_unavailable`，`judge_timeout`/`sandbox_error`/`sandbox_unavailable`/`invalid_judge_response` 四个枚举在 API 模式不可达。现按响应体原值透出（§3.5），空体/无法识别仍 `judge_unavailable`；选择题本地 L1 兜底与零落库不变。工作流回归 70 → **73 项** | 五号位无需改解析（字段与语义不变，只是异常类型更精确）；一号位需重新导入发布 DSL |