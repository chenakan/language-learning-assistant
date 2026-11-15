# C语言智能学习助手 (C-Language AI Tutor)

## 📖 项目简介
本项目是一款专为 C 语言初学者设计的智能学习辅助工具。基于强大的 **Dify** 工作流引擎搭建，解决初学者“遇到报错看不懂、错题无法归类、复习没有针对性”的痛点。提供知识点问答、错题智能整理、薄弱点针对性练习等“学-练-测”闭环服务。

## 🛠️ 技术栈与架构简介
- **核心底座**：Dify (Docker 容器化部署)
- **大语言模型**：DeepSeek / 智谱 GLM (支持云端 API，通过环境变量注入 Key)
- **知识库**：RAG (检索增强生成) 技术，基于本地 C 语言教材与题库
- **开发工具**：Git, GitHub, VS Code, Docker

## 📂 目录结构说明
```text
├── assets/             # 存放 README 中引用的截图和图片（网页显示用）
├── data/               # 示例数据：C 语言知识点文档、题库文件（需导入 Dify）
├── deploy/             # Dify 的 Docker 部署配置（核心启动文件）
├── dify_dsl/           # Dify 导出的应用与工作流 .yml 配置文件
├── docs/               # 项目文档（方案设计、问题记录）、答辩 PPT 与演示视频
├── .gitignore          # Git 忽略文件配置
└── README.md           # 项目说明文档（本文件）

🚀 环境搭建与启动步骤
环境要求
操作系统：Windows / macOS / Linux

内存：至少 4GB（推荐 8GB，Dify 启动需要运行多个容器）

必备软件：Docker Desktop（请提前安装并启动）

步骤一：启动 Dify 平台底座
1：在终端中进入本项目的 deploy 目录：
cd deploy

2：复制环境变量模板（真实 .env 包含敏感信息，已被拦截，需自行生成）：
cp .env.example .env

3：一键启动所有 Dify 服务：
docker compose up -d

4：等待 2-5 分钟，直到终端显示所有服务 Started 或 Healthy。

5：打开浏览器，访问 http://localhost:8080，即可看到 Dify 的初始化界面。请设置您的管理员账号。
(注：容器内的数据持久化路径已通过 docker-compose.yml 映射到本地 deploy/volumes/ 目录，重启容器数据不丢失。)

步骤二：导入 AI 应用配置 (DSL)
1：登录 Dify 后，在主页点击 【导入 DSL 文件】。

2：选择本项目 dify_dsl/ 目录下的 .yml 文件完成导入。

步骤 3：配置大模型 API Key:
1：点击 Dify 右上角头像 -> 设置 -> 模型供应商。

2：填入您自己的 API Key（如 DeepSeek 或 智谱）。(注：项目严格遵守安全规范，未将真实 Key 提交至仓库)

步骤 4：导入示例数据与知识库（⚠️ 重要）
注意：Dify 导出的 DSL 文件不包含实际文档内容。

1：在 Dify 侧边栏点击 【知识库】 -> 【新建知识库】。

2：将本项目 data/ 目录下的示例题库文档上传。

3：回到导入的应用中，进入“知识库”节点，将其替换为您刚创建的知识库。

步骤 5：运行体验
返回应用首页，点击 “运行”，即可直接使用示例数据体验完整的问答与出题流程。

📝 项目文档与答辩材料
·详细方案设计、问题解决记录：请查阅 docs/ 目录下的 Markdown 文档。

·答辩演示 PPT：请查阅 docs/ 目录下的 PPT 文件。

·演示 Demo 视频：由于本项目依赖较重的本地容器化环境，未提供公网在线 Demo。但在 docs/ 目录下，我们准备了完整的系统运行演示视频（防答辩现场断网备用），评委可直接下载观看。

⚠️ 常见问题排查 (FAQ)
在实际部署和开发过程中，我们遇到了以下典型问题并已解决，供参考：

1. Docker 启动时报错 port is already allocated (端口被占用)

·原因：本机 8080 或 5003 端口被其他程序（或旧版残留容器）占用。

·解决方案：打开 deploy/.env 文件，将 EXPOSE_NGINX_PORT=8080 修改为其他空闲端口（如 8081）。然后重新执行 docker compose down 和 docker compose up -d。

2. Git 提交时出现数千个 volumes 文件变动

·原因：Docker 运行过程中会持续向 deploy/volumes 目录写入数据库和日志文件。若未正确配置 .gitignore，会导致仓库体积暴增。

·解决方案：已在 .gitignore 中严格配置 deploy/volumes/ 和 deploy/.env。若本地 Git 缓存已死锁，请执行 git rm -r -f --cached deploy/volumes 清理缓存后再提交。

3. Docker 镜像拉取缓慢或超时

·原因：国内网络访问 Docker Hub 受限。

·解决方案：在 Docker Desktop 的 Settings -> Docker Engine 中配置国内镜像加速器地址。

✅ 已验证的功能清单
☑ C语言知识点精准问答（带引用溯源）
☑ 错题录入与自动按知识点打标签归类
☑ 学习进度与掌握度百分比记录
☑ Dify 平台 Docker 环境一键复现

⚠️ 已知问题与降级方案（未完成部分及原因）
1：代码沙箱判题：受限于 Dify 平台特性与开发时间，当前编程题的判题采用大模型逻辑分析（LLM 校验）而非真实环境编译运行。未来计划通过 API 扩展接入真实的 gcc 编译沙箱。

2：联网搜索：为保证“限定学科、不跑题”的教学定位，暂未引入联网搜索工具。

👥 团队分工
1 号位：架构与工程化（Dify 部署、Docker 配置、README 编写、Git 管理）

2 号位：数据处理与 RAG 检索（C语言题库整理、知识库切分与构建）

3 号位：大模型与 Prompt 工程（API 接入、结构化输出校验）

4 号位：Agent 逻辑与工具开发（工作流编排、判题逻辑实现）

5 号位：前端交互、统筹与 PPT（界面体验、项目文档、demo视频录制）
