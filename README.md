# C语言智能学习助手 (C-Language AI Tutor)

> 面向 C 语言初学者的「学 — 练 — 测」闭环助教：问知识点、录错题、按薄弱点出题、看掌握度。
> 基于 Dify 工作流编排 + 通义千问 + 自建判题沙箱，`docker compose up -d` 一键启动。

## 📖 项目简介

通用对话模型只能回答「这道题答案是什么」。本项目把范围收窄到 **C 语言一门课**，用知识点体系把四件事串成闭环：

1. **问知识**：限定学科的问答，带教材引用出处
2. **录错题**：一句话描述，模型抽取成结构化错题并归到知识点
3. **练弱项**：按掌握度最低的知识点出题，可判对错（选择题本地比对，代码题真编译运行）
4. **看进度**：掌握度、错题分布、7 日趋势、学习目标差距

## 🛠️ 技术栈与架构

| 层 | 选型 | 说明 |
|---|---|---|
| 编排 | Dify 1.19.0 | 9 类意图路由 + 会话变量，容器化部署（16 个容器） |
| 模型 | 通义千问 `qwen-plus` / `qwen-flash` | 通过 Dify 官方 `tongyi` 插件（0.2.27+）接入 |
| 检索 | Dify 知识库（RAG） | 语料为 `data/knowledge/chapter1-7.md`，共 7 章知识点卡片 |
| 判题 | 自建服务 `core/` + gcc 沙箱 | 每次判题启动一次性容器：禁网、限内存 256MB、限 CPU、超时 kill |
| 前端 | Streamlit（5 个页面） | 端口 8501，通过 Dify 应用 API 调用工作流 |
| 数据 | Dify 会话变量 | 错题、练习记录、掌握度、学习目标，按学生会话保存 |

**请求链路**：`浏览器(8501) → Streamlit 容器 → nginx → Dify api → 知识点检索 / 模型 / 判题服务(8001)`

## 📂 目录结构说明

```text
.
├── deploy/                  # Dify 部署配置（核心启动目录）
│   ├── docker-compose.yml   # Dify + 判题服务 + 前端 的编排
│   ├── .env.example         # 环境变量模板（复制成 .env 使用）
│   └── envs/                # 各类默认配置
├── dify_dsl/                # Dify 导出的应用与工作流
│   └── c_language_tutor_agent.yml   # 主工作流（唯一需要导入的文件）
├── core/                    # 判题服务
│   ├── grader.py            # 分级判题逻辑（选择/输出预测/编程）
│   ├── grader_server.py     # HTTP 服务，默认 8001
│   ├── runner.py            # 沙箱内执行脚本
│   ├── Dockerfile.judge     # 沙箱镜像（gcc + python3）
│   └── Dockerfile.grader    # 判题服务镜像
├── data/                    # 数据
│   ├── knowledge/           # 知识点卡片（chapter1-7.md）
│   └── question*.json       # 题库
├── pages/                   # 前端页面（Streamlit 多页面）
├── main.py / api.py / state.py / style.py / mock.py   # 前端入口与模块
├── docs/                    # 项目文档与答辩材料
├── tests/                   # 测试脚本
└── llm/                     # 早期自研模型客户端（不参与运行，过程留档）
```

## 🚀 环境搭建与启动

**环境要求**

- Docker Desktop 4.30+（含 Compose v2，`docker compose version` 可验证）
- 内存 8GB 以上（Dify 会同时跑 16 个容器）、磁盘 10GB 可用
- 无需本地安装 Python / Node，全部在容器内

> **首次启动请预留 30 分钟。** 第一次运行需要下载约 3GB 镜像（Dify 全家桶），
> 具体时间取决于网络；镜像下载完成后再次启动通常 1 分钟内完成。
> 如果命令行长时间停在 `Pulling` 或 `Downloading`，属于正常下载，不是卡死。

**一键启动（可选，推荐）**

克隆仓库后，在仓库根目录执行：

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

```bash
# macOS / Linux
bash start.sh
```

脚本做的事就是下面第一步里的两条命令：构建判题沙箱镜像、启动全部服务，然后打印服务状态。
想先看它要做什么、不实际执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1 -DryRun
```

如果脚本执行不顺利，按下面的手动步骤走一遍，更容易定位是哪一步出错。

**第一步：启动 Dify 底座**

```bash
git clone https://github.com/chenakan/language-learning-assistant.git
cd language-learning-assistant/deploy
cp .env.example .env

# 判题沙箱镜像（compose 不会自动构建这一层）
docker build -f ../core/Dockerfile.judge -t c-judge:local ../core

docker compose up -d
docker compose ps          # 全部 Up，db_postgres/api/local_sandbox 显示 healthy
```

**第二步：初始化 Dify（浏览器操作）**

1. 打开 `http://localhost:8080`，创建管理员账号
2. 设置 → 插件 → 市场 → 搜索 `tongyi` → 安装（0.2.27 及以上）
3. 设置 → 模型供应商 → 通义千问 → 填入你自己的 DashScope API Key
4. 知识库 → 新建 → 上传 `data/knowledge/chapter1-7.md`（选 `text-embedding-v4`），等待索引完成
5. 【导入 DSL 文件】→ 选 `dify_dsl/c_language_tutor_agent.yml`
6. 打开导入的应用 → 点【知识点检索（RAG）】节点 → 重新选中刚建的知识库 → 发布
7. 应用左侧【访问 API】→ 创建 API 密钥 → 复制 `app-` 开头的字符串

**第三步：接上前端**

```bash
# 在 deploy/.env 中填入密钥，并关闭演示模式
DIFY_API_KEY=app-你的密钥
USE_MOCK=0

docker compose up -d streamlit
```

打开 `http://localhost:8501` 即可看到五个页面。

> 端口说明：8080 Dify ／ 8501 前端 ／ 8001 判题服务（仅本机）。端口冲突时改 `.env` 里的 `EXPOSE_NGINX_PORT`、`EXPOSE_STREAMLIT_PORT`。

## ✅ 功能清单与验证方式

| 功能 | 怎么验 | 预期结果 |
|---|---|---|
| 知识点问答 | 在【智能答疑】问「指针和数组名有什么区别」 | 给出解释 + 代码示例，并列出引用来源 |
| 学科限定 | 问「2x+3=7 怎么解」 | 原则上引导回 C 语言问题 |
| 错题录入 | 说「帮我记录一道错题：我 if 后面多写了分号」 | 输出错题卡片（题目/我的答案/正确答案/知识点） |
| 错题确认 | 回「确认」 | 提示已保存，并计入一次错误作答 |
| 针对性出题 | 说「我指针学得不好，出 3 道练习题」 | 出 3 道题，标注知识点与难度 |
| 选择题判题 | 出题后回「第1题选B」 | 立即判对错，掌握度随之变化 |
| 代码题判题 | 说「出一道编程题，读两个整数输出和」，再贴完整 C 代码 | 真编译运行，用例全部通过或指出差异 |
| 成绩保护 | 提交编译不过的代码 | 提示编译错误，**本次不计成绩、不写错题本** |
| 学习目标 | 说「我要在一周内把指针基础学到80分」 | 保存目标并显示截止日期 |
| 前端五个页面 | 打开 8501 逐页点击 | 问答/错题本/练习/报告/目标均可打开 |

> 作答说明：选择题回选项字母；**输出预测题**回程序输出结果；只有**编程题**才贴完整 C 代码。
> 若题目类型与提交内容不匹配，系统会提示重新作答，且本次不计成绩。

**自检命令**

```bash
docker compose ps                                   # 服务是否齐全
curl http://127.0.0.1:8001/health                   # 判题服务
curl -o /dev/null -w "%{http_code}" http://localhost:8080   # Dify
curl -o /dev/null -w "%{http_code}" http://localhost:8501   # 前端
```
## 学号与数据持久化

### 学号输入

侧边栏顶部有「学号 / 昵称」输入框，所有页面共用。

- 填了学号 → 使用该学号独立的数据（`data/xiaoyi_<学号>.db`）
- 不填 → 使用默认库 `data/xiaoyi.db`（带演示画像）
- 学号同时作为 Dify 请求的 `user` 字段
- 上次使用的学号记在 `data/meta.db`，关掉浏览器再打开会自动恢复

一个学号一个 SQLite 文件，换学号即换库，互不串数据。

### 会话保持

`conversation_id` 三处同写：

```
session_state → SQLite kv 表 → URL ?cid=
```

读取顺序相反。所以刷新页面、关掉浏览器重新打开，只要学号不变，都能接回同一条 Dify 会话。
会话失效（被清理或工作流重新发布）时自动丢旧 ID 重试一次，不会白屏。

### 每轮上报

每次对话请求自动带上三个入参，供工作流读取：

| 字段 | 内容 |
| --- | --- |
| `mistakes_json` | 最近 50 条错题 |
| `records_json` | 最近 100 条作答记录 |
| `learning_goals_json` | 当前学习目标 |

不依赖 Dify 会话变量，换会话、换设备都能读到。SQLite 是唯一数据源。

### 数据卷

`data/` 必须落盘，否则重建容器清零：

```yaml
volumes:
  - ./volumes/frontend-data:/app/frontend/data
```

容器内路径取决于 Dockerfile 的 `WORKDIR`。团队版是 `/app/frontend`，
`state.DATA_DIR` 落在 `/app/frontend/data`，挂载点必须与之一致。

### 知识点迁移

知识点已对齐团队标准 43 个，数据源是 `knowledge_ids.json`。
旧库里的历史 ID 需要迁移：

```bash
python migrate_knowledge_ids.py            # 预演
python migrate_knowledge_ids.py --apply    # 执行
```
## ❓ 常见问题（FAQ）

**1. 容器一直 `Restarting`**
`deploy/.env` 里的 `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN` 为空。填任意非空字符串后 `docker compose up -d`。模板里已预填占位值。

**2. 页面 500，日志出现 `relation "dify_setups" does not exist`**
首次建库的迁移被跳过（多个容器抢迁移锁）。补跑一次：`docker compose exec api flask upgrade-db`。

**3. 代码题判题提示「判题服务暂时不可用」**
两个原因：① 沙箱镜像没构建 → 执行第一步的 `docker build`；② Dify 的 SSRF 防护拦截了 `host.docker.internal` → 确认 `.env` 里有 `SSRF_PROXY_ALLOW_PRIVATE_DOMAINS=host.docker.internal`，然后 `docker compose up -d ssrf_proxy`。

**4. 端口被占用**
改 `deploy/.env`：`EXPOSE_NGINX_PORT=8081`（或 `EXPOSE_STREAMLIT_PORT`），重新 `up -d`。

**5. 镜像拉取很慢或失败**
Dify 相关镜像体积较大，可在 Docker Desktop 里配置国内加速器；前端镜像复用 `dify-api` 作为基础镜像，不额外拉取。

## ⚠️ 已知问题与未完成部分

- **判题隔离边界**：学生代码在一次性容器中编译运行（禁网、限内存、限 CPU、超时终止），属于容器级隔离，未引入 gVisor 等内核级沙箱；适用于教学演示场景。
- **在线 Demo**：整套服务依赖本地 Dify 与模型额度，未部署公网地址，演示以本地运行为准。

> 使用提示：学习数据按对话保存。演示与试用时建议使用同一学号进入，数据可在该会话中持续累计。

## 👥 团队分工

| 号位 | 成员 | 负责内容 |
|---|---|---|
| 1 号位 | 1jinsi2 | 架构与工程化：Dify 容器化部署、判题服务容器化、README、复现验证 |
| 2 号位 | chenakan | 数据与题库：知识点卡片 7 章、题库整理、仓库管理与合并 |
| 3 号位 | ellery789 | 模型与提示词：各场景 Prompt 设计、模型客户端、评测集 |
| 4 号位 | YJH2892 | Agent 与判题：工作流编排、意图路由、试卷质检、判题沙箱与测试 |
| 5 号位 | hejunyu | 前端交互：Streamlit 五页面、录入流程、图表与演示材料 |

## 📚 文档与答辩材料

| 文件 | 内容 |
|---|---|
| `docs/frontend.md` | 前端开发手册：页面说明、数据契约、联调验证 |
| `docs/position4_agent_judge.md` | 判题服务设计与沙箱边界 |
| `docs/design.md` | 方案设计与踩坑记录 |
| `docs/evaluation.md` | 功能自检与样例评测 |
| `docs/答辩演示.pptx` | 答辩 PPT |
| `docs/demo.mp4` | 演示视频（现场断网时备用） |

## 🧪 测试

```bash
python tests/test_workflow_code.py   # 工作流代码节点校验（需 PyYAML）
python tests/test_grader.py          # 判题服务测试（需 Docker 与 c-judge:local 镜像）
```

---

**提交截止**：2026-12-06 ｜ **仓库**：https://github.com/chenakan/language-learning-assistant
