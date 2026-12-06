# C Tutor · C 语言智能助教 · 前端（五号位 · 联调验证版 v4）

五个页面（问答 / 错题本 / 针对性练习 / 学习报告 / 学习目标），对齐实施方案 §9.5 及四号位数据契约 v1。
四号位真实样例已通过 34/34 项契约校验，校验脚本可复跑。
**SQLite 本地持久化**（实施方案 §0.1「数据存在本地数据库里」），闭环完整可演示：
做错 → 自动回流错题本 → 掌握度下降 → 报告雷达图/热力图变化 → 目标进度更新。

## 启动

```bash
pip install -r requirements.txt
streamlit run main.py
```

在仓库根目录执行（`main.py` 就在根下）。浏览器打开 http://localhost:8501 。
数据落在 `data/xiaoyi.db`，跨会话保留；首页可一键「重置演示数据」。

## 切换到真实 Dify 后端

```bash
USE_MOCK=0 \
DIFY_API_KEY=your-app-api-key \
DIFY_BASE_URL=http://nginx/v1 \
streamlit run main.py
```

真实模式下**全部五个页面**（问答 / 错题本 / 出题 / 判题 / 报告 / 目标）都直连 Dify
对话 API（chat-messages，阻塞模式），不再需要早期自研后端。

**Dify 会话保持**：Dify 返回的 `conversation_id` 保存在 Streamlit session_state 中，
问答 / 错题抽取 / 出题 / 判题 / 报告 / 目标沿用同一条会话，「上次的错题」等上下文
才记得住；问答页「🧹 清空对话」会同时丢弃该会话、下次提问自动开新会话。

联调自检（容器内）：

```bash
DIFY_API_KEY=xxx python tests/test_dify_api.py "指针和数组名有什么区别"
# 期望：HTTP 200 + ANSWER + CONV_ID（conversation_id 非空）
```

## 目录说明

```
main.py 首页 / 学习进度 KPI / 闭环流程图 / 成就墙 / 重置演示数据
style.py 配色与公共样式（错误类型徽章/连击火焰/热力图/成就墙/建议卡）
api.py 统一接口层（Dify 对话 API 直连；USE_MOCK 双模式；Dify 会话保持）
state.py SQLite 持久化：错题本/练习记录/掌握度/连击/成就/学习目标
mock.py 假数据（C 语言知识点/题库/问答+追问/错题抽取/出题/学习建议/目标）
fixtures/ 四号位真实样例 learning_report_inputs.json / learning_report_sample.json（回归基准数据）
tests/ validate_report_contract.py 契约校验脚本（可复跑，退出码 0 = 通过）
 test_dify_api.py Dify 链路自检脚本（2026-11-22 联调通过，改部署后复跑）
pages/
 1_知识点问答.py 聊天 + 引用 + 智能追问 chips + 护栏拒答
 2_错题本.py 录入 → AI 抽取归类 + 错误类型识别 → 确认入库 → 一键去重练
 3_针对性练习.py 薄弱点推荐 → AI 出题/种子题库 → 判题 → 错题回流 + 连击
 4_学习报告.py 章节雷达(真实模式按 report.mastery 聚合) + 43 知识点热力图 + 趋势 + 目标进度 + 成就墙
 5_学习目标.py 设置/查看/清除目标，状态取四号位字段（报告快照补齐），前端零重算
```

## 五号位核心职责（与四号位边界）

| 职责 | 五号位 | 四号位 |
|------|--------|--------|
| 掌握度计算 | ❌ 只展示，不重算 | ✅ 工作流代码节点计算 |
| 学习报告 JSON | ❌ 只解析展示 | ✅ 工作流生成报告结构 |
| 学习目标存储 | ❌ 只展示交互 | ✅ 工作流维护 learning_goals |
| 前端页面 | ✅ 五个页面 | ❌ 不重复开发 |
| JSON 解析 | ✅ 处理 null/空数组/时间戳 | ❌ 不处理展示逻辑 |
| 接口联调 | ✅ 验证真实响应 | ✅ 提供机器可读输出 |

## 高级版特性

- **SQLite 持久化**：错题/练习/掌握度/连击/目标全部落库，重启不丢
- **学习目标管理**：设置定向目标 → 追踪进度 → 优先推荐薄弱点练习
- **错误类型识别**：概念混淆/审题不清/计算失误/方法选择错误/记忆偏差 五类徽章
- **一键去重练**：错题本选一条 → 直达练习页锁定该知识点
- **连击激励**：答对连击 +1（火焰动画），答错清零
- **43 知识点热力图**：绿 ≥70 / 黄 50–69 / 红 <50 / 灰未评估
- **AI 学习建议**：按薄弱点 + 错题归因生成下一步行动
- **成就系统**：6 枚成就（首战告捷/三连击/错题猎人/刻意练习/补短板/全章覆盖）
- **智能追问**：问答后推荐 3 条追问，点击即问
- **学习报告 JSON 解析**：严格校验 type/version，null 显示友好文本
- **判题结构化解析（契约 v1.1）**：先读 `evaluated`，未评估不落库、不当答错

## 掌握度公式（答辩可讲）

```
掌握度 = 时间衰减加权正确率 × 100
权重 w = 0.5 ^ (距今天数 ÷ 7)，即每 7 天权重减半，越新越重要
新错题计入一次错误作答；无记录标「未评估」
```

**注意**：掌握度由四号位工作流计算并随报告/判题返回（契约 v1.1 的 `mastery` 字段），
五号位只展示不复算。演示模式下本地 SQLite 按同一公式兜底，口径与工作流一致。

## 判题契约 v1.1（2026-12 升级）

`【判题】` 的 `answer` 是一个 `grade_result` JSON（无围栏），`type=grade_result`、`version=1`。
解析顺序：**先读 `evaluated`**。

| evaluated | correct / score / mastery | 落库 | 按钮 |
|---|---|---|---|
| `false` | 全为 `null`（不是 0、不是答错） | **零落库**：不写作答、不写错题、不更新掌握度、不清连击 | `retryable=true` → 重试；`false` → 重新出题 |
| `true` | `correct` 布尔，`score` 100/0，`mastery` 取判题后值 | 写作答记录；`correct=false` 时**由前端回流错题本** | 再来一题 |

- `error_type` 是**判题异常类型**（`judge_unavailable` / `sandbox_unavailable` / `judge_timeout` /
  `sandbox_error` / `invalid_judge_response` / `compile_failed` / `compile_check_only` /
  `not_evaluated` / `no_question` / `multi_question` / `parse_failed` / `missing_answer` /
  `unknown_knowledge_id`），**不是**错题归因五类，两者不可混用。
- `compile_ok`：代码题编译是否通过，`choice` 恒 `null`。
- 判题服务不可用时，**选择题仍会本地判**（`evaluated=true`，feedback 带「（本地判题）」），代码题不本地判。

## 演示画像

演示数据刻意造出「指针/内存弱、基础语法强」：
- 错题 5 条（3 条在指针与内存，错误类型覆盖 4 类）
- 练习记录 13 条（指针/内存全错）
- 学习目标 2 个（pointer.basic → 80 分，memory.malloc_free → 75 分）
- 报告页雷达图与热力图一眼看出短板，目标页显示「进行中」状态

## 接口契约

见 `docs/interface-contract.md`（与四号位契约对齐 v1，字段与智能体编排一致）。
判题部分见 §3.5「判题结构化 JSON（v1.1）」。

关键约定：
- 学习报告：`JSON.parse(answer)` → 检查 `type === "learning_report"` → 取 `report` 对象
- 判题：`JSON.parse(answer)` → 先读 `evaluated` → 再读 `correct` / `score` / `mastery`
- 学习目标：通过 Dify 对话意图触发，数据存于会话变量 `learning_goals`
- 存储范围：当前 conversation，不等于跨会话数据库

## 3 分钟演示脚本（对应实施方案 §14）

1. 问答页问「指针和数组名有什么区别」→ 带代码 + 引用 + 点一条智能追问
2. 问「帮我写情书」→ 拒答（护栏）
3. 错题本录一道数组越界错题 → 自动归类 + 错误类型徽章 → 确认入库
4. 学习目标页设置目标：pointer.basic → 80 分，期限 7 天
5. 针对性练习 → 推荐薄弱点（指针/内存）→ 出题 → 故意做错 → 连击清零
6. 报告页 → 热力图/雷达图变化、错题 +1、掌握度下降、目标进度更新、AI 建议（闭环讲完）
7. 收尾：首页成就墙 + 「数据存 SQLite，重启不丢」

## 联调清单（与四号位）

- [x] 四号位真实样例 JSON 契约校验通过（34/34，I-012 reply 计数问题已修复）
- [x] 前端真实模式目标状态取四号位字段（含报告快照补齐路径），已用样例模拟验证
- [x] 判题契约 v1.1 前端解析改造（evaluated 闸门 + 零落库 + 前端回流错题）
- [ ] 确认 Dify 应用已导入并发布提交 6283027 对应的新 DSL
- [ ] 在同一会话先产生作答或错题，再请求学习报告，确认完整 answer 能一次解析为对象
- [ ] 核对 type = learning_report、version = 1，reply 与 report 同时存在
- [ ] 核对 total_attempts、correct_attempts、mastery、weak_points 和 mistake_distribution 与会话操作一致
- [ ] 设置一个学习目标，核对 current_score、target_score、gap、deadline_ts 和 status
- [ ] 新建空会话请求报告，核对空数组、空对象和 trend 的 null 行为
- [ ] 设置一个从未作答的目标，确认界面显示「未评估」而不是 0 分
- [ ] 分别构造最近 7 天和此前 7 天记录，核对趋势百分比和百分点变化
- [ ] 测试知识问答、练习等其他意图，确认没有把普通文本误交给学习报告解析器
- [ ] 判题服务断开时答一道题，确认显示「本题未评估」且练习记录条数不变
- [ ] 如需跨会话报告，先完成后端持久化方案，再单独验收
