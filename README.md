# StudyDesk 个人学习工作台

《生成式人工智能应用基础二》课程课后软件开发项目。

StudyDesk 是一个**本地运行的、单用户**学习 Web 应用，把作业截止时间、课程学习进度和学习资料集中到一个工作台，解决"作业容易忘、进度说不清、资料太分散"的问题。

## 功能规划

| 编号 | 功能 | 说明 | 状态 |
|---|---|---|---|
| F01 | 工作台首页 | 未完成作业数、24 小时内即将截止、逾期作业、课程进度、最近资料 | 作业与课程进度已完成，最近资料留 CP6 |
| F02 | 作业管理 | 作业增删改查、截止时间排序、状态筛选与提醒 | CP3 已完成 |
| F03 | 学习进度管理 | 课程 / 章节 / 学习记录管理、自动计算进度 | CP4 已完成 |
| F04 | 学习资料库 | 链接 / 笔记 / Obsidian 引用 / 本地文件管理、检索、筛选与分页 | CP5.1 已完成 |
| F05 | 数据持久化与校验 | SQLite 落盘、重启不丢数据、统一校验、测试库隔离 | 已覆盖作业、课程、章节、学习记录与资料 |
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
├── models.py                  # 五张表的 DDL、课程与作业 SQL
├── security.py                # 自研 session CSRF Token 校验
├── services/                  # 业务规则：状态判定、时长文案、表单校验
├── routes/                    # 页面蓝图：dashboard / homework / courses / materials
├── templates/                 # base、首页、作业列表/表单、课程页、错误页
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

**当前进度：CP5.1 学习资料库扩展与 Obsidian 集成 —— 已完成，等待人工验收。**

| 阶段 | 内容 | 状态 |
|---|---|---|
| CP0 | 开发环境准备 | 已完成 |
| CP1 | 需求分析、验收标准、系统设计 | 已完成 |
| CP2 | Flask 骨架、数据库初始化、统一时钟、基础布局、种子脚本、基础测试 | 已完成 |
| CP3 | 课程最小创建、作业管理及截止提醒、首页作业区块 | 已完成 |
| CP4 | 学习进度管理、章节管理、学习记录、首页课程进度 | 已完成 |
| CP5 | 学习资料管理与检索 | 已完成 |
| CP5.1 | 资料库扩展、文件上传与 Obsidian 集成 | 已完成 |
| CP6 | 首页数据汇总与界面优化 | 待开始 |
| CP7 | 调试测试、问题修复与最终验收 | 待开始 |
| CP8 | GitHub 同步至 Gitee 及最终提交 | 待开始 |

CP3 已实现：

1. 作业列表：状态筛选六项（全部 / 未完成 / 正常 / 即将截止 / 已逾期 / 已完成）、课程筛选、截止时间升/降序切换。
2. 作业新增、编辑、删除、完成 / 恢复未完成；删除与状态切换只允许 POST，并带二次确认。
3. 截止状态统一由 `services/rules.py` 判定：已完成优先 → 已逾期（含恰好到期）→ 即将截止（含恰好 24 小时）→ 正常。
4. 剩余 / 逾期时长由 `services/format.py` 统一格式化，列表页与首页文案一致。
5. 首页作业区块：未完成数、即将截止列表、逾期列表与跳转入口，全部来自数据库实时查询。
6. 最小课程创建：课程新增 + 列表，解除"作业必须关联课程"的阻塞；课程编辑/删除在 CP4 补充。
7. 表单校验：名称、课程外键、截止时间、优先级、备注长度；失败返回 200 并保留已填内容。
8. CSRF 防护：所有 POST 表单携带 session Token，缺失或不匹配返回 400。
9. pytest 自动化测试 106 项，覆盖作业 CRUD、状态边界、排序筛选、首页联动、课程最小创建、CSRF、SQL 注入样例与持久化。

CP4 已实现：

1. 课程管理完整化：课程列表 / 详情 / 新增 / 编辑 / 删除；新增课程使用独立页面 `GET /courses/new`，列表页右上角“＋ 添加课程”进入，重名与必填字段校验，编辑时排除自身重名。
2. 删除保护：删除前统计作业、章节、学习记录、资料四类关联，存在任意一类即拒绝并给出中文提示与数量，不做级联删除。
3. 章节管理：新增、编辑、删除、标记完成 / 恢复未完成；按「序号升序 → ID 升序」展示，完成时写入完成时间，恢复时清空。
4. 学习进度：统一由 `services/rules.progress_percent()` 计算 `(已完成 × 100) // 总章节`，零章节为 0%；增删章节或切换完成状态后实时重算，列表、详情、首页三处共用同一聚合结果。
5. 学习记录：新增、编辑、删除；支持补录过去日期，日期不得晚于今天，时长为 1～1440 的整数分钟，心得最多 1000 字；列表按日期倒序，累计时长与条数实时统计。
6. 更换记录所属课程：编辑时可切换课程，原课程与新课程统计同步变化，且不影响章节进度。
7. 首页课程进度区块接入真实聚合数据（百分比、已完成 / 总章节、累计学习时长）。
8. pytest 自动化测试 157 项，新增章节、记录、课程编辑 / 删除、独立新增课程页、进度边界、CSRF、XSS、SQL 注入与持久化覆盖。

CP5 已实现：

1. 资料列表：默认只展示统计、关键词搜索、课程筛选与资料表格；右上角“＋ 添加资料”进入独立新增页 `GET /materials/new`，不在列表内嵌表单。
2. 资料新增 / 编辑 / 详情 / 删除：详情页展示名称、所属课程、网址、标签与纯文本笔记；删除仅允许 POST，并带二次确认。
3. 课程关联：`course_id` 可选，未选择时显示“未归类”；提交不存在的课程会被拒绝。资料存在时对应课程的删除会被阻止，并提示“资料 N 条”。
4. 关键词搜索：范围覆盖资料名称、笔记、标签；忽略首尾空格，空关键词不参与筛选；ASCII 大小写不敏感，中文按原样匹配；`%`、`_`、`\` 通过 `ESCAPE '\'` 按字面量匹配。
5. 课程筛选与组合筛选：课程参数为空 / `all` / `0` / 非法数字 / 不存在 ID 时视为“全部课程”，不报错。
6. 空状态区分：数据库无资料显示“还没有学习资料”，有数据但筛选无匹配显示“未找到匹配资料”并保留关键词。
7. 网址安全：仅接受 `http://` / `https://` 且主机非空、不含空白；`javascript:`、`data:`、`ftp:`、无协议、缺主机一律拒绝并提示“网址需以 http:// 或 https:// 开头并包含有效主机”。合法链接使用 `target="_blank" rel="noopener noreferrer"`。
8. 笔记安全：按纯文本保存与展示，`<script>`、`**粗体**`、`# 标题` 均原样显示，不使用 `|safe`，不渲染 Markdown，未引入新依赖。
9. pytest 自动化测试 206 项，新增 F04 全部验收场景、CSRF、SQL 注入、LIKE 通配符字面量、XSS 转义与持久化覆盖。

CP5.1 已实现：

1. 四类资料：`link` 网页链接、`note` 纯文本笔记、`obsidian` Obsidian 引用、`file` 本地文件（PDF / DOCX / PPTX / XLSX / TXT / MD）；旧资料按“有网址 → link、无网址 → note”自动迁移，备注与标签不丢失。
2. 批量导入：`GET/POST /materials/import` 支持一次最多 10 个文件，统一课程与标签，资料名称默认取文件名；先整批校验再落盘入库，任一文件失败则整批不保存。
3. 文件限制：单文件 ≤ 50 MiB、请求体 ≤ 100 MiB；扩展名白名单 + 文件头 / OOXML 结构检查；数据库约束、业务校验、页面提示与测试共用 `config.py` 常量。
4. 受控访问：PDF 内联预览、TXT/MD 纯文本预览（HTML 转义）、全部类型下载；路径必须位于上传目录内，越界与非法类型一律 404；响应带 `X-Content-Type-Options: nosniff`。
5. Obsidian：仅允许 `obsidian://open`，参数限 `vault` 与 `file` 且必填；拒绝重复 / 未知参数、控制字符、片段、路径穿越与其他协议；保存时按校验结果重建 URL，详情与列表提供“在 Obsidian 中打开”。
6. 正文检索：TXT/Markdown 导入时抽取前 100,000 字符建立索引，超出部分完整保存在文件中但不可搜索，页面明确提示。
7. 列表管理：类型筛选 + 课程筛选 + 关键词组合，每页 20 条分页并保留筛选条件，稳定的 `created_at DESC, id DESC` 排序。
8. 数据库升级：`PRAGMA user_version` + `ALTER TABLE ADD COLUMN` 增量迁移，迁移前自动备份为 `studydesk.db.pre-cp5.1.bak`，迁移中事务保护，迁移后校验行数 / 主键 / 自增序列 / 完整性 / 外键，重复启动不重复迁移。
9. pytest 自动化测试 277 项，新增迁移、上传、格式校验、预览下载、Obsidian、分页、目录穿越、XSS、上传目录隔离与持久化覆盖，原 206 项全部回归。

> 首页与作业列表的所有统计数字均由数据库实时查询得出，不使用硬编码示例数据；最近资料仍为 CP6 范围。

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
$env:STUDYDESK_UPLOAD_DIR="instance\uploads_test"
.\.venv\Scripts\python.exe app.py
```

停止后清理当前会话的环境变量：

```powershell
Remove-Item Env:STUDYDESK_TEST_MODE, Env:STUDYDESK_DB, Env:STUDYDESK_NOW, Env:STUDYDESK_UPLOAD_DIR -ErrorAction SilentlyContinue
```

## 配置说明

| 环境变量 | 作用 | 默认值 |
|---|---|---|
| `STUDYDESK_DB` | 数据库路径 | 正式模式 `instance/studydesk.db`；测试模式 `instance/studydesk_test.db` |
| `STUDYDESK_TEST_MODE` | 设为 `1` 开启测试模式 | 关闭 |
| `STUDYDESK_NOW` | 固定当前时间，仅测试模式生效，必须带时区偏移 | 不设置（使用真实时间） |
| `STUDYDESK_SECRET_KEY` | Flask 会话密钥 | 未设置时用 `secrets` 生成一次性随机值 |
| `STUDYDESK_UPLOAD_DIR` | 资料文件上传目录 | 正式模式 `instance/uploads`；测试模式 `instance/uploads_test` |

- 非测试模式检测到 `STUDYDESK_NOW` 时只输出警告并忽略。
- 测试模式下 `STUDYDESK_NOW` 格式非法（含缺少时区偏移）时，应用**停止启动**并以退出码 1 结束。
- 测试模式若把 `STUDYDESK_DB` 指向正式库 `instance/studydesk.db`，应用**停止启动**。
- 测试模式若把 `STUDYDESK_UPLOAD_DIR` 指向 `instance/uploads`，应用**停止启动**。
- `.env.example` 仅作为配置示例，应用不会自动读取 `.env` 文件。

## 数据库升级、备份与恢复

首次以新版启动旧数据库时会自动执行增量迁移（只加列，不重建表）：

1. 迁移前自动生成备份 `instance/studydesk.db.pre-cp5.1.bak`（已存在则不覆盖）。
2. 迁移在单个事务中执行，失败自动回滚，原数据不变。
3. 迁移后校验字段、行数、最大 ID、自增序列、`foreign_key_check` 与 `integrity_check`。
4. `PRAGMA user_version` 记录结构版本，重复启动不会重复迁移，也不会重新归类新类型资料。

手动备份与恢复：

```powershell
# 备份（应用停止时执行最稳妥）
Copy-Item instance\studydesk.db instance\studydesk.db.manual.bak

# 恢复：先停止应用，再用备份覆盖
Copy-Item instance\studydesk.db.manual.bak instance\studydesk.db -Force
```

数据库备份、上传目录（`instance/uploads`、`instance/uploads_test`）与 `*.part` 临时文件均已加入 `.gitignore`。

## 测试数据种子脚本

脚本只允许操作测试数据库，必须同时满足：开启测试模式、显式设置 `STUDYDESK_DB`、目标路径不是正式库、文件名以 `_test.db` 结尾。

```powershell
$env:STUDYDESK_TEST_MODE="1"
$env:STUDYDESK_DB="instance\studydesk_test.db"
.\.venv\Scripts\python.exe scripts\seed_test_data.py
```

重复执行会先清空测试库业务数据再重建，结果保持一致：2 门课程、3 个章节（1 个已完成）、4 条作业、1 条学习记录、2 条资料，截止时间基于 `2026-12-01 20:00`。脚本同时清理测试库资料引用的测试上传副本，若目标目录指向 `instance/uploads` 会直接拒绝执行。

手动初始化数据库（幂等，不清空数据）：

```powershell
.\.venv\Scripts\python.exe scripts\init_db.py
```

## 运行自动化测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

测试全部使用 `tmp_path` 下的临时测试数据库与临时上传目录，不读取真实用户数据，也不会修改 `instance/studydesk.db` 或 `instance/uploads`。当前共 277 项测试。

## 数据与安全说明

- 正式数据库 `instance/studydesk.db`、测试数据库、`.env`、`.venv`、日志均已在 `.gitignore` 中排除。
- 所有 SQL 使用参数化查询，页面输出依赖 Jinja2 自动转义。
- 所有写操作只接受 POST，并校验 session CSRF Token；缺失或不匹配返回 400。
- 删除作业、切换完成状态、删除资料与课程均需二次确认，且不会通过 GET 请求修改数据。
- 资料网址仅允许 `http://` / `https://` 且主机非空；Obsidian 链接仅允许 `obsidian://open` 的 `vault` / `file` 参数；其他自定义协议一律拒绝。
- 上传文件保存到受控目录，存储文件名由系统随机生成；预览 / 下载路由会校验路径必须位于上传目录内。
- 拒绝可执行文件与 HTML / 脚本文件；Office 文件仅校验 ZIP 结构，不做解压或内容执行。
- 资料笔记、TXT / Markdown 预览均按纯文本转义展示，不渲染 HTML 或 Markdown。
- 迁移前的数据库备份、上传目录与临时文件均在 Git 忽略范围内。
- 本项目为本地单用户课程作业，不包含登录鉴权、云端同步与平台数据抓取；不会向外部 API 传输笔记内容。
