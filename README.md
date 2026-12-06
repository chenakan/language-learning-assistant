# C 语言智能学习助手

面向 C 语言初学者的「学 — 练 — 测」闭环助教：问知识点、录错题、按薄弱点出题、看掌握度。
基于 Dify 工作流编排、通义千问与自建判题沙箱，一条命令启动全套服务。

## 目录

- [项目简介](#项目简介)
- [技术栈与架构](#技术栈与架构)
- [目录结构](#目录结构)
- [环境搭建与启动](#环境搭建与启动)
- [功能清单与验证方式](#功能清单与验证方式)
- [学号与数据持久化](#学号与数据持久化)
- [常见问题](#常见问题)
- [已知问题与未完成部分](#已知问题与未完成部分)
- [团队分工](#团队分工)
- [文档与答辩材料](#文档与答辩材料)
- [测试](#测试)

<a id="项目简介"></a>

## 📖 项目简介

通用对话模型能回答「这道题的答案是什么」，但不会把学习过程串起来。本项目把范围收窄到 C 语言一门课，用知识点体系把四件事连成闭环。

- **问知识**：限定学科的问答，每条结论附教材引用出处。

- **录错题**：一句话描述，模型抽取成结构化错题，并归到具体知识点。

- **练弱项**：按掌握度最低的知识点出题，选择题本地比对，代码题真编译运行。

- **看进度**：掌握度、错题分布、七日趋势、学习目标差距。

四个功能共用一套数据：错题流入练习，练习结果回写掌握度，掌握度决定下一次出题。

<a id="技术栈与架构"></a>

## 🛠️ 技术栈与架构

| 层级 | 选型 | 说明 |
| --- | --- | --- |
| 编排 | Dify 1.19.0 | 九类意图路由与会话变量，容器化部署 |
| 模型 | 通义千问 qwen-plus / qwen-flash | 通过 Dify 官方 tongyi 插件接入 |
| 检索 | Dify 知识库 | 七章知识点卡片，覆盖 43 个知识点 |
| 判题 | 自建服务与 gcc 沙箱 | 每次判题启动一次性容器：禁网、限内存、限 CPU、超时终止 |
| 前端 | Streamlit 五个页面 | 端口 8501，通过 Dify 应用 API 调用工作流 |
| 数据 | SQLite 按学号分库 | 错题、作答、目标、掌握度，重建容器不丢 |

请求链路：

```
浏览器 8501 → Streamlit 容器 → nginx → Dify api → 知识点检索 / 模型生成 / 判题服务 8001
```

<a id="目录结构"></a>

## 📂 目录结构

```text
.
├── deploy/                   Dify 部署配置（核心启动目录）
│   ├── docker-compose.yml    Dify、判题服务、前端的编排
│   ├── .env.example          环境变量模板，复制成 .env 使用
│   └── envs/                 各类默认配置
├── dify_dsl/                 Dify 应用与工作流
│   └── c_language_tutor_agent.yml   主工作流，唯一需要导入的文件
├── core/                     判题服务
│   ├── grader.py             分级判题逻辑：选择、输出预测、编程
│   ├── grader_server.py      HTTP 服务，默认监听 8001
│   ├── runner.py             沙箱内执行脚本
│   ├── Dockerfile.judge      沙箱镜像，gcc 与 python3
│   └── Dockerfile.grader     判题服务镜像
├── data/                     数据
│   ├── knowledge/            知识点卡片，chapter1 至 chapter7
│   └── question_reviewed_86.json    题库，86 道
├── pages/                    前端页面，Streamlit 多页面
├── main.py                   前端入口
├── api.py                    与 Dify 的调用封装
├── state.py                  SQLite 读写
├── style.py                  页面样式
├── mock.py                   演示题库与知识点常量
├── docs/                     项目文档与答辩材料
├── tests/                    测试脚本
├── tools/                    自检与数据迁移脚本
├── start.ps1                 一键启动，Windows
├── start.sh                  一键启动，macOS 与 Linux
└── llm/                      早期自研模型客户端，不参与运行，过程留档
```

<a id="环境搭建与启动"></a>

## 🚀 环境搭建与启动

### 环境要求

- Docker Desktop 4.30 及以上，含 Compose v2，可用 docker compose version 验证。

- 内存 8GB 以上。整套服务共 18 个容器，其中 17 个常驻运行，另有 1 个一次性初始化容器（执行完即退出）。

- 磁盘预留 10GB 可用空间。

- 无需在本地安装 Python 或 Node，全部在容器内运行。

### 首次启动须知

第一次运行需要下载约 3GB 镜像，请预留 30 分钟。镜像就绪后再次启动通常在一分钟内完成。命令行长时间停在 Pulling 或 Downloading 属于正常下载，不是卡死。

### 一键启动

在仓库根目录执行，Windows 用 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

macOS 与 Linux 用终端：

```bash
bash start.sh
```

只想看脚本会做什么、不实际执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -DryRun
```

脚本等价于两步：构建判题沙箱镜像，启动全部服务。缺少配置文件时会自动从模板复制一份。

### 手动启动

一键脚本执行不顺利时，按下面的步骤逐条执行，更容易定位问题。

第一步，克隆仓库。

```bash
git clone https://github.com/chenakan/language-learning-assistant.git
```

第二步，进入部署目录。

```bash
cd language-learning-assistant/deploy
```

第三步，复制环境变量模板。

```bash
cp .env.example .env
```

第四步，构建判题沙箱镜像。compose 不会自动构建这一层。

```bash
docker build -f ../core/Dockerfile.judge -t c-judge:local ../core
```

第五步，启动全部服务。

```bash
docker compose up -d
```

第六步，确认服务状态。

```bash
docker compose ps
```

全部显示 Up，其中 db_postgres、api、grader 显示 healthy，即可进入下一步。

### 初始化 Dify

1. 打开 http://localhost:8080，创建管理员账号。

2. 设置 → 插件 → 市场，搜索 tongyi，安装 0.2.27 及以上版本。

3. 设置 → 模型供应商 → 通义千问，填入自己的 DashScope API Key。

4. 知识库 → 新建，上传 data/knowledge 目录下的七章卡片，嵌入模型选择 text-embedding-v4，等待索引完成。

5. 工作室 → 导入 DSL 文件，选择 dify_dsl/c_language_tutor_agent.yml。

6. 打开导入的应用，点【知识点检索】节点，重新选中刚建的知识库，然后发布。

7. 应用左侧【访问 API】→ 创建密钥，复制 app- 开头的字符串。

### 接上前端

用编辑器打开 deploy/.env，填入两行：

```ini
DIFY_API_KEY=app-你的密钥
USE_MOCK=0
```

重启前端容器：

```bash
docker compose up -d streamlit
```

打开 http://localhost:8501，即可看到五个页面。

端口说明：8080 为 Dify，8501 为前端，8001 为判题服务且仅绑定本机。端口冲突时，修改 deploy/.env 中的 EXPOSE_NGINX_PORT 或 EXPOSE_STREAMLIT_PORT。

<a id="功能清单与验证方式"></a>

## ✅ 功能清单与验证方式

### 问答与错题

| 功能 | 怎么验 | 预期结果 |
| --- | --- | --- |
| 知识点问答 | 在【智能答疑】问「指针和数组名有什么区别」 | 给出解释与代码示例，并列出引用来源 |
| 学科限定 | 问「今天天气怎么样」 | 明确说明只回答 C 语言相关问题 |
| 错题录入 | 在【错题本】填一道错题，点抽取 | 输出卡片：题目、我的答案、正确答案、知识点 |
| 错题确认 | 点确认入库 | 提示已保存，并计入一次错误作答 |

### 练习、判题与记录

| 功能 | 怎么验 | 预期结果 |
| --- | --- | --- |
| 针对性出题 | 在【针对性练习】选种子题库或 AI 出题 | 出真题，标注知识点与难度 |
| 选择题判题 | 选一个选项提交 | 立即判对错，掌握度随之变化 |
| 代码题判题 | 出一道编程题，粘贴完整 C 代码 | 真编译运行，用例全部通过或指出差异 |
| 编译失败保护 | 提交缺分号的代码 | 提示编译错误，本次不计成绩，不写错题本 |
| 学习报告与目标 | 打开【学习报告】与【学习目标】 | 数字与作答一致，目标设置后立即显示 |

作答说明：选择题回答选项字母；输出预测题回答程序输出结果；只有编程题才粘贴完整 C 代码。题目类型与提交内容不匹配时，系统提示重新作答，本次不计成绩。

### 自检命令

```bash
docker compose ps
```

```bash
curl http://127.0.0.1:8001/health
```

```bash
curl -o /dev/null -w "%{http_code}" http://localhost:8080
```

```bash
curl -o /dev/null -w "%{http_code}" http://localhost:8501
```

<a id="学号与数据持久化"></a>

## 💾 学号与数据持久化

### 学号输入

侧边栏顶部有「学号 / 昵称」输入框，五个页面共用。

- 填了学号 → 使用该学号独立的数据，文件在 data 目录下，名称为 xiaoyi_学号.db。

- 不填 → 使用默认库 xiaoyi.db，自带演示画像：

    演示画像无需手动导入。默认库 xiaoyi.db 首次启动时，会自动从内置的演示数据初始化：5 条错题、13 条作答、2 个学习目标。

    画像为「基础中等偏上、指针内存薄弱」：流程、函数、结构体满绿，基础语法与数组字符串 67%，指针内存 0%。

    数据库文件由容器数据卷在运行时生成，因此仓库不提交任何 .db 文件。

- 学号同时作为 Dify 请求的 user 字段。

- 上次使用的学号记录在 meta.db，关掉浏览器再打开会自动恢复。

一个学号一个 SQLite 文件，换学号即换库，互不串数据。

### 会话保持

conversation_id 三处同写：

```text
session_state → SQLite kv 表 → URL 参数 cid
```

读取顺序相反。刷新页面、关掉浏览器重新打开，只要学号不变，都能接回同一条 Dify 会话。会话失效时会自动丢弃旧 ID 重试一次，不会出现白屏。

### 每轮上报

每次对话请求自动带上三个入参，供工作流读取：

| 字段 | 内容 |
| --- | --- |
| mistakes_json | 最近 50 条错题 |
| records_json | 最近 100 条作答记录 |
| learning_goals_json | 当前学习目标 |

不依赖 Dify 会话变量，换会话、换设备都能读到。SQLite 是唯一数据源。

### 数据卷

data 目录必须落盘，否则重建容器会清零：

```yaml
volumes:
  - ./volumes/frontend-data:/app/frontend/data
```

容器内路径取决于 Dockerfile 的 WORKDIR。本项目为 /app/frontend，state.DATA_DIR 落在 /app/frontend/data，挂载点必须与之一致。

<a id="常见问题"></a>

## ❓ 常见问题

1. **容器一直显示 Restarting**

   deploy/.env 里的 DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN 为空。填任意非空字符串，再重新执行 docker compose up -d。模板中已预填占位值。

2. **页面 500，日志出现 relation dify_setups does not exist**

   首次建库的迁移被跳过，多个容器同时抢占迁移锁导致。补跑一次迁移命令：docker compose exec api flask upgrade-db。

3. **代码题提示判题服务暂时不可用**

   两个原因。一是沙箱镜像没有构建，执行手动启动的第四步。二是 Dify 的 SSRF 防护拦截了 host.docker.internal，确认 .env 中存在 SSRF_PROXY_ALLOW_PRIVATE_DOMAINS=host.docker.internal，然后重启该服务：docker compose up -d ssrf_proxy。

4. **端口被占用**

   修改 deploy/.env 里的 EXPOSE_NGINX_PORT 或 EXPOSE_STREAMLIT_PORT，再执行 docker compose up -d。

5. **镜像拉取很慢或失败**

   Dify 相关镜像体积较大，可在 Docker Desktop 中配置国内镜像加速器。前端镜像以 dify-api 为基础镜像，不额外拉取。

<a id="已知问题与未完成部分"></a>

## ⚠️ 已知问题与未完成部分

- **判题隔离边界**：学生代码在一次性容器中编译运行，禁网、限内存、限 CPU、超时终止，属于容器级隔离，未引入 gVisor 等内核级沙箱，适用于教学演示场景。

- **未部署公网地址**：整套服务依赖本地 Dify 与模型额度，演示以本地运行为准。

- **双模型暂缓**：云端模型与本地 Ollama 的降级链已完成设计，本轮未接入，答辩时按「后续规划」说明。

<a id="团队分工"></a>

## 👥 团队分工

| 号位 | 成员 | 负责内容 |
| --- | --- | --- |
| 1 号位 | 1jinsi2 | 架构与工程化：容器化部署、判题服务、README 与复现验证 |
| 2 号位 | chenakan | 数据与题库：知识点卡片、题库整理、仓库管理与合并 |
| 3 号位 | ellery789 | 模型与提示词：各场景 Prompt 设计、模型客户端、评测集 |
| 4 号位 | YJH2892 | Agent 与判题：工作流编排、意图路由、试卷质检、判题沙箱 |
| 5 号位 | hejunyu | 前端交互：五个页面、录入流程、图表与演示材料 |

<a id="文档与答辩材料"></a>

## 📚 文档与答辩材料

| 文件 | 内容 |
| --- | --- |
| docs/frontend.md | 前端开发手册：页面说明、数据契约、联调验证 |
| docs/interface-contract.md | 前后端数据契约 v1：入参、判题与报告字段定义 |
| docs/position4_agent_judge.md | 判题服务设计与沙箱边界 |
| docs/design.md | 方案设计与踩坑记录 |
| docs/evaluation.md | 功能自检与样例评测 |
| docs/evaluation_cases.md | 评测样例集：20 条意图验收用例 |
| docs/C语言智能助教-项目答辩-v6_20261206162600.pptx | 答辩 PPT（六分钟版） |
| docs/demo.mp4 | 演示视频，现场断网时备用 |
| docs/演示库说明.md | 演示数据说明：仓库为何不提交数据库、默认库如何初始化 |
| docs/题库来源说明.md | 题库素材来源与边界声明 |
| docs/题库审核记录.md | 86 道题的九项审核结果 |
| docs/README演示库补充段落.md | 演示数据说明的备用段落 |

<a id="测试"></a>

## 🧪 测试

工作流代码节点校验，需要 PyYAML：

```bash
python tests/test_workflow_code.py
```

判题服务测试，需要 Docker 与 c-judge:local 镜像：

```bash
python tests/test_grader.py
```

---

提交截止 2026-12-06 ｜ 仓库 https://github.com/chenakan/language-learning-assistant
