# StudyDesk 个人学习工作台

《生成式人工智能应用基础二》课程课后软件开发项目。

StudyDesk 是一个**本地运行的、单用户**学习 Web 应用，把作业截止时间、课程学习进度和学习资料集中到一个工作台，解决"作业容易忘、进度说不清、资料太分散"的问题。

## 功能规划

| 编号 | 功能 | 说明 | 状态 |
|---|---|---|---|
| F01 | 工作台首页 | 未完成作业数、24 小时内即将截止、逾期作业、课程进度、最近资料 | CP2 占位，CP6 完成 |
| F02 | 作业管理 | 作业增删改查、截止时间排序、状态筛选与提醒 | CP3 |
| F03 | 学习进度管理 | 课程 / 章节 / 学习记录管理、自动计算进度 | CP3–CP4 |
| F04 | 学习资料管理 | 资料增删改查、关键词搜索、课程筛选、URL 校验 | CP5 |
| F05 | 数据持久化与校验 | SQLite 落盘、重启不丢数据、统一校验、测试库隔离 | CP2 已完成基础设施 |
| F06 | 学习计划生成（扩展） | 调用 DeepSeek API，基于真实数据生成建议 | 不纳入核心验收 |

## 技术栈

| 层次 | 选型 |
|---|---|
| 语言 | Python 3.10+ |
| Web 框架 | Flask 3.x |
| 模板引擎 | Jinja2 |
| 数据库 | SQLite（原生 `sqlite3`，参数化 SQL） |
| 前端 | HTML、CSS、JavaScript（服务端渲染，无前端构建工具、无 CDN） |
| 时区 | `zoneinfo.ZoneInfo("Asia/Shanghai")` + `tzdata` |

## 目录结构

```text
StudyDesk/
├── app.py                     # 应用工厂 create_app() 与启动入口
├── config.py                  # 环境变量配置、数据库路径解析与模式校验
├── clock.py                   # 统一时钟（Asia/Shanghai / 固定测试时间）
├── db.py                      # 连接、事务、teardown、幂等建表
├── models.py                  # 五张表的 DDL 与最小查询封装
├── routes/                    # 页面蓝图：dashboard / homework / courses / materials
├── templates/                 # base、首页、占位页、errors/404、errors/500
├── static/                    # 本地 CSS 与 JS，无外部 CDN
├── scripts/
│   ├── init_db.py             # 手动初始化数据库（幂等，不清数据）
│   └── seed_test_data.py      # 仅测试库可用的基线数据种子脚本
├── tests/                     # pytest 自动化测试（临时数据库）
├── instance/                  # SQLite 数据库文件（已 gitignore）
├── docs/                      # 需求、验收、设计、开发计划
├── requirements.txt
├── .env.example               # 配置示例（仅说明，不会被自动读取）
├── pytest.ini
└── README.md
```

## 文档索引

- [需求分析](docs/requirements.md)：目标用户、场景、F01～F05 需求与非功能需求
- [验收标准](docs/acceptance.md)：49 条编号化验收用例（P0 / P1）
- [系统设计](docs/design.md)：架构、数据库、页面、业务规则、测试与安全设计
- [分阶段开发计划](docs/development_plan.md)：CP0～CP8 的目标、文件、验收与提交信息

## 开发状态

**当前进度：CP2 项目骨架与基础设施 —— 已完成，等待人工验收。**

| 阶段 | 内容 | 状态 |
|---|---|---|
| CP0 | 开发环境准备 | 已完成 |
| CP1 | 需求分析、验收标准、系统设计 | 已完成 |
| CP2 | Flask 骨架、数据库初始化、统一时钟、基础布局、种子脚本、基础测试 | 已完成 |
| CP3 | 课程基础管理、作业管理及截止提醒 | 待开始 |
| CP4 | 学习章节、学习记录及学习进度 | 待开始 |
| CP5 | 学习资料管理与检索 | 待开始 |
| CP6 | 首页数据汇总与界面优化 | 待开始 |
| CP7 | 调试测试、问题修复与最终验收 | 待开始 |
| CP8 | GitHub 同步至 Gitee 及最终提交 | 待开始 |

CP2 已实现：

1. 应用工厂、环境变量配置与启动入口（默认 `127.0.0.1:5000`）。
2. SQLite 五张业务表（course / chapter / homework / study_record / material）与启动时自动建表，重复启动不清空数据。
3. 统一时钟：Asia/Shanghai 真实时间；仅测试模式允许 `STUDYDESK_NOW`，非法配置直接停止启动。
4. 正式库与测试库隔离：测试模式默认 `instance/studydesk_test.db`，禁止指向正式库。
5. 左侧导航 + 右侧内容区的 Dashboard 基础布局，作业 / 学习进度 / 学习资料为明确标注"待开发"的占位页。
6. 自定义 404、500 错误页面。
7. `scripts/seed_test_data.py`：四重安全校验 + 可重复执行的验收基线数据。
8. pytest 基础测试，覆盖初始化、导航、建表、外键、隔离、时钟、种子脚本与 404/500。

> 首页四个统计卡直接查询数据库计数，不使用硬编码示例数据；作业状态、进度百分比等业务规则将在 CP3 起按设计文档实现。

## 环境要求

- Windows 10 / 11（也在其他支持 Python 的系统上运行）
- Python 3.10 及以上
- 项目已内置 `.venv` 虚拟环境（若缺失，按下方步骤自行创建）

## 安装与启动（Windows PowerShell）

在项目根目录 `StudyDesk` 下执行：

```powershell
# 1. 创建虚拟环境（已有 .venv 时跳过）
python -m venv .venv

# 2. 安装依赖
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. 启动正式模式（首次启动自动创建 instance\studydesk.db 与五张表）
.\.venv\Scripts\python.exe app.py
```

浏览器访问 <http://127.0.0.1:5000>。

测试模式启动（使用独立测试库，并固定当前时间）：

```powershell
$env:STUDYDESK_TEST_MODE="1"
$env:STUDYDESK_DB="instance\studydesk_test.db"
$env:STUDYDESK_NOW="2026-12-01T20:00:00+08:00"
.\.venv\Scripts\python.exe app.py
```

停止后清理当前会话的环境变量：

```powershell
Remove-Item Env:STUDYDESK_TEST_MODE, Env:STUDYDESK_DB, Env:STUDYDESK_NOW -ErrorAction SilentlyContinue
```

## 配置说明

| 环境变量 | 作用 | 默认值 |
|---|---|---|
| `STUDYDESK_DB` | 数据库路径 | 正式模式 `instance/studydesk.db`；测试模式 `instance/studydesk_test.db` |
| `STUDYDESK_TEST_MODE` | 设为 `1` 开启测试模式 | 关闭 |
| `STUDYDESK_NOW` | 固定当前时间，仅测试模式生效，必须带时区偏移 | 不设置（使用真实时间） |
| `STUDYDESK_SECRET_KEY` | Flask 会话密钥 | 未设置时用 `secrets` 生成一次性随机值 |

- 非测试模式检测到 `STUDYDESK_NOW` 时只输出警告并忽略。
- 测试模式下 `STUDYDESK_NOW` 格式非法（含缺少时区偏移）时，应用**停止启动**并以退出码 1 结束。
- 测试模式若把 `STUDYDESK_DB` 指向正式库 `instance/studydesk.db`，应用**停止启动**。
- `.env.example` 仅作为配置示例，应用不会自动读取 `.env` 文件。

## 测试数据种子脚本

脚本只允许操作测试数据库，必须同时满足：开启测试模式、显式设置 `STUDYDESK_DB`、目标路径不是正式库、文件名以 `_test.db` 结尾。

```powershell
$env:STUDYDESK_TEST_MODE="1"
$env:STUDYDESK_DB="instance\studydesk_test.db"
.\.venv\Scripts\python.exe scripts\seed_test_data.py
```

重复执行会先清空测试库业务数据再重建，结果保持一致：2 门课程、3 个章节（1 个已完成）、4 条作业、1 条学习记录、2 条资料，截止时间基于 `2026-12-01 20:00`。

手动初始化数据库（幂等，不清空数据）：

```powershell
.\.venv\Scripts\python.exe scripts\init_db.py
```

## 运行自动化测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

测试全部使用 `tmp_path` 下的临时测试数据库，不读取真实用户数据，也不会修改 `instance/studydesk.db`。

## 数据与安全说明

- 正式数据库 `instance/studydesk.db`、测试数据库、`.env`、`.venv`、日志均已在 `.gitignore` 中排除。
- 所有 SQL 使用参数化查询，页面输出依赖 Jinja2 自动转义。
- 本项目为本地单用户课程作业，不包含登录鉴权、云端同步与平台数据抓取。
