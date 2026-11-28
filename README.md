# StudyDesk 个人学习工作台

《生成式人工智能应用基础二》课程课后软件开发项目。

StudyDesk 是一个**本地运行、单用户**的学习 Web 应用，把作业截止时间、课程学习进度和学习资料集中到一个工作台，解决"作业容易忘、进度说不清、资料太分散"的问题。数据保存在本机 SQLite 文件与本地上传目录，关闭应用后仍然保留。

## 1. 项目用途与实际功能

一个页面（`/`）回答三个问题：今天要交什么、每门课学到哪、资料放在哪。

| 模块 | 实际已实现的功能 |
|---|---|
| 工作台首页 | 作业完成情况统计（未完成 / 即将截止 / 已逾期 / 已完成）、24 小时内即将截止列表、逾期列表、课程学习进度、**最近学习资料（最多 5 条，最新在前）**、快速入口、数据概览；全部由数据库实时查询 |
| 作业管理 | 新增 / 编辑 / 删除（二次确认）/ 完成状态切换；按截止时间升序或降序；按状态（全部、未完成、正常、即将截止、已逾期、已完成）与课程筛选；剩余与逾期时长统一格式展示 |
| 学习进度 | 课程新增 / 编辑 / 删除（有关联数据时阻止删除并提示）；章节新增 / 编辑 / 删除 / 标记完成；按"已完成 ÷ 总数"向下取整计算进度；学习记录新增 / 编辑（含更换课程）/ 删除（二次确认），累计时长与条数实时统计 |
| 学习资料 | 四类资料：`link` 网页链接、`note` 纯文本笔记、`obsidian` Obsidian 引用、`file` 本地文件；关键词搜索（名称 / 笔记 / 标签 / TXT·MD 正文）、课程筛选、类型筛选、组合筛选；每页 20 条分页并保留筛选条件；单文件与批量上传、PDF 内联预览、TXT/MD 纯文本预览、全部类型下载、删除（二次确认，仅清理 StudyDesk 副本） |

**明确不包含**：AI 学习助手、Obsidian 自动同步或 Vault 扫描、RAG 检索、用户登录与权限、云端同步、Office 在线编辑、后台通知与推送。产品运行时**不调用任何外部 AI 接口**。

## 2. 运行环境与技术栈

| 项目 | 说明 |
|---|---|
| 操作系统 | Windows 10 / 11（其他支持 Python 的系统亦可） |
| Python | 3.10 及以上（本项目实测 Python 3.15） |
| Web 框架 | Flask 3.x + Jinja2 服务端渲染 |
| 数据库 | SQLite（Python 原生 `sqlite3`，参数化 SQL，无 ORM） |
| 前端 | 原生 HTML / CSS / JavaScript，无构建工具、无 CDN、无外部字体 |
| 时区 | `zoneinfo.ZoneInfo("Asia/Shanghai")` + `tzdata`，与系统时区无关 |
| 测试 | pytest |

## 3. 安装与启动步骤

在项目根目录 `StudyDesk` 下执行：

```powershell
# 1. 创建虚拟环境（已有 .venv 可跳过）
python -m venv .venv

# 2. 安装依赖
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. 初始化数据库（幂等，不清空已有数据）
.\.venv\Scripts\python.exe scripts\init_db.py

# 4. 正式模式启动
.\.venv\Scripts\python.exe app.py
```

浏览器访问 <http://127.0.0.1:5000>。首次启动会自动创建 `instance\studydesk.db` 与 `instance\uploads`。

## 4. 正式模式与测试模式切换

| 模式 | 环境变量 | 数据库 | 上传目录 |
|---|---|---|---|
| 正式模式 | 不设置或 `STUDYDESK_TEST_MODE=0` | `instance\studydesk.db` | `instance\uploads` |
| 测试模式 | `STUDYDESK_TEST_MODE=1` | `instance\studydesk_test.db`（可用 `STUDYDESK_DB` 覆盖） | `instance\uploads_test`（可用 `STUDYDESK_UPLOAD_DIR` 覆盖） |

测试模式可同时固定"当前时间"，便于核对截止状态：

```powershell
$env:STUDYDESK_TEST_MODE="1"
$env:STUDYDESK_DB="instance\studydesk_test.db"
$env:STUDYDESK_NOW="2026-12-01T20:00:00+08:00"
$env:STUDYDESK_UPLOAD_DIR="instance\uploads_test"
.\.venv\Scripts\python.exe scripts\seed_test_data.py   # 写入验收基线数据（可重复执行）
.\.venv\Scripts\python.exe app.py
```

结束验收后清理当前会话变量：

```powershell
Remove-Item Env:STUDYDESK_TEST_MODE, Env:STUDYDESK_DB, Env:STUDYDESK_NOW, Env:STUDYDESK_UPLOAD_DIR -ErrorAction SilentlyContinue
```

配置项汇总（也可参考 `.env.example`；应用**不会自动读取** `.env` 文件）：

| 环境变量 | 作用 | 默认值 |
|---|---|---|
| `STUDYDESK_DB` | 数据库路径 | 正式 `instance/studydesk.db`；测试 `instance/studydesk_test.db` |
| `STUDYDESK_TEST_MODE` | `1` 开启测试模式 | 关闭 |
| `STUDYDESK_NOW` | 固定当前时间，必须带时区偏移，仅测试模式生效 | 不设置（真实时间） |
| `STUDYDESK_SECRET_KEY` | Flask 会话密钥 | 未设置时每次启动随机生成 |
| `STUDYDESK_UPLOAD_DIR` | 资料上传目录 | 正式 `instance/uploads`；测试 `instance/uploads_test` |

安全护栏：测试模式指向正式库 `instance/studydesk.db` 或正式上传目录 `instance/uploads` 时应用**拒绝启动**；`STUDYDESK_NOW` 格式非法（含缺少时区）时测试模式**启动失败并退出码 1**；非测试模式检测到 `STUDYDESK_NOW` 只告警并忽略。

## 5. 数据库迁移及备份恢复

数据库结构版本记录在 `PRAGMA user_version`（当前为 1）。

- 旧库首次以新版启动时自动执行**增量迁移**：仅 `ALTER TABLE ADD COLUMN` 增加 `kind`、`obsidian_url`、`file_name`、`original_name`、`file_ext`、`file_size`、`content_text`，不重建表。
- 迁移前用 SQLite 在线备份 API 生成 `studydesk.db.pre-cp5.1.bak`（已存在则不覆盖）；迁移在单事务内执行，失败回滚。
- 迁移后校验：字段齐全、行数、最大 ID、`sqlite_sequence`、`integrity_check`、`foreign_key_check`。
- 重复启动不会重复迁移，也不会把已改为 `obsidian` 的资料重新归类。
- 旧资料（CP5 及以前）按"有网址 → `link`、无网址 → `note`"归类，名称、课程、标签、备注完整保留。

手动备份与恢复（建议先停止应用）：

```powershell
# 备份
Copy-Item instance\studydesk.db instance\studydesk.db.manual.bak

# 恢复
Copy-Item instance\studydesk.db.manual.bak instance\studydesk.db -Force
```

## 6. 文件存储位置与文件限制

| 项目 | 说明 |
|---|---|
| 存储目录 | 正式 `instance/uploads`、测试 `instance/uploads_test`；按 `<年>/<月>/<32 位随机名>.<扩展名>` 存放 |
| 原始文件名 | 仅存数据库用于展示与下载，不参与磁盘路径 |
| 单文件大小 | ≤ 50 MiB |
| 单次批量文件数 | ≤ 10 个 |
| 单次请求体 | ≤ 100 MiB（超出返回 413 中文提示页） |
| 允许格式 | PDF、DOCX、PPTX、XLSX、TXT、MD（扩展名 + 文件头 / OOXML 结构双校验） |
| 拒绝格式 | `.exe`、`.html`、`.svg`、`.js` 等白名单外文件，伪 PDF、普通 ZIP 冒充 DOCX、含空字节的 TXT |
| 正文索引 | TXT / MD 抽取前 100,000 字符参与搜索；文件本身完整保存，超出部分页面提示不可搜索 |
| 列表分页 | 每页 20 条 |

所有限制集中在 `config.py`，数据库约束、业务校验、页面提示与自动化测试引用同一来源。

## 7. 文档上传与批量导入方法

1. 左侧导航进入"学习资料"，点击右上角"批量导入"（`/materials/import`）。
2. 选择一个或多个文件（一次最多 10 个），统一选择所属课程与标签后提交。
3. 资料名称默认取文件名（不含扩展名），可导入后逐条编辑。
4. 采用**整批成功或整批失败**：任一文件校验不通过时整批不保存，页面列出失败文件与原因，已落盘文件会被清理。
5. 单条资料也可通过"＋ 添加资料"创建（网页链接 / 纯文本笔记 / Obsidian / 文件类型在创建时选择，创建后不可更改）。

访问方式：PDF 可"预览"（内联）与"下载"；Office 文件仅"下载"；TXT / MD 可"预览"纯文本并下载；所有下载均为附件形式且使用原始文件名。

## 8. Obsidian 链接添加与 Markdown 导入

**添加 Obsidian 引用**：

1. 在 Obsidian 中复制笔记链接，形如 `obsidian://open?vault=MyVault&file=AI%2FAgent.md`。
2. "＋ 添加资料" → 类型选"Obsidian 笔记" → 粘贴链接 → 保存。
3. 列表与详情提供"在 Obsidian 中打开"，交给系统协议处理器；StudyDesk **只保存链接文本**。

校验规则：仅允许 `obsidian://open`，参数只允许 `vault` 与 `file` 且各出现一次、均非空；拒绝其他 action、重复或未知参数、`x-success`、`#` 片段、`..`、绝对路径、反斜杠与控制字符；保存时按校验后的参数重建 URL，空格编码为 `%20`、子目录分隔符为 `%2F`、真实加号为 `%2B`，不会二次编码。

**导入 Markdown**：通过"批量导入"上传 `.md` 文件即可，StudyDesk 保存一份副本并抽取正文用于搜索，不读取、不修改、不删除原 Vault 文件；不实现双向同步、Vault 扫描与知识图谱解析。

## 9. 自动化测试方法与真实结果

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

**最近一次实际执行（2026-11-28）：`292 passed in 257.18s`。**

- 全部用例使用 `tmp_path` 下的临时数据库与临时上传目录，不读写 `instance/studydesk.db` 与 `instance/uploads`。
- 覆盖范围：作业状态边界与时长文案、课程 / 章节 / 学习记录 CRUD 与进度、资料 CRUD 与检索、四类资料与上传下载、文件格式与大小限制、Obsidian 编码与白名单、分页、CSRF、XSS、SQL 注入样例、数据库增量迁移与备份、测试库 / 上传目录隔离、持久化。
- 分阶段累计：CP3 106 项 → CP4 157 项 → CP5 206 项 → CP5.1 286 项 → CP6 292 项（新增 6 项首页最近资料与阶段标识清理用例）。

测试仅代表自动化断言结果，人工验收状态见第 12 节。

## 10. 项目目录结构

```text
StudyDesk/
├── app.py                     # 应用工厂 create_app()、错误页与安全响应头、启动入口
├── config.py                  # 环境变量、路径解析、模式校验、文件与分页限制常量
├── clock.py                   # 统一时钟（Asia/Shanghai / 固定测试时间）
├── db.py                      # 连接、事务、建表、增量迁移、在线备份与迁移后校验
├── models.py                  # 五张表 DDL、各模块查询与 CRUD、资料筛选 / 分页 / 最近资料
├── security.py                # 自研 session CSRF Token 校验
├── services/
│   ├── rules.py               # 作业状态判定、统计、筛选、进度百分比（首页与列表共用）
│   ├── format.py              # 时长统一格式化
│   ├── validation.py          # 各表单校验、URL / Obsidian 白名单
│   └── storage.py             # 文件命名、格式校验、落盘删除、路径越界防护、文本读取
├── routes/
│   ├── dashboard.py           # 首页：统计、截止列表、课程进度、最近资料
│   ├── homework.py            # 作业管理
│   ├── courses.py             # 课程 / 章节 / 学习记录
│   └── materials.py           # 资料列表、详情、表单、导入、下载、预览、删除
├── templates/                 # base、dashboard、homework、courses、materials、errors
├── static/                    # 本地 css / js，无 CDN
├── scripts/
│   ├── init_db.py             # 幂等建表，不清数据
│   └── seed_test_data.py      # 仅测试库可用的基线数据种子脚本
├── tests/                     # pytest 自动化测试（临时库 + 临时上传目录）
├── docs/                      # requirements / acceptance / design / development_plan / final_acceptance
├── instance/                  # 本地数据库与上传目录（已 gitignore，不纳入版本库）
├── requirements.txt
├── pytest.ini
├── .env.example               # 配置示例，不被自动读取
└── README.md
```

## 11. 安全注意事项与已知限制

**安全措施**

- 所有写操作只接受 POST 并校验 CSRF Token；删除、完成切换均需二次确认。
- 数据库访问全部参数化，`LIKE` 使用 `ESCAPE '\'`，`%` / `_` 按字面量匹配。
- 页面输出依赖 Jinja2 自动转义；笔记、TXT / MD 预览按纯文本展示，不渲染 HTML 与 Markdown，不使用 `|safe`。
- 资料网址仅允许 `http(s)://` 且主机非空；Obsidian 链接严格白名单；其他自定义协议一律拒绝。
- 上传文件系统生成随机名，预览 / 下载路由校验路径必须位于上传目录内，越界返回 404；响应统一带 `X-Content-Type-Options: nosniff`。
- 删除资料只清理 StudyDesk 副本，不触碰用户原始文件与 Obsidian Vault。
- 数据库、上传目录、迁移备份、`*.part`、`.env`、虚拟环境均在 `.gitignore` 中排除。

**已知限制**

- 单用户本地应用，无登录鉴权与多用户隔离；不要直接暴露到公网。
- 无 Obsidian 自动同步、Vault 扫描、RAG 与 AI 助手；不提供云同步。
- Office 文件只做结构校验与下载，不支持在线预览或编辑。
- TXT / MD 仅前 100,000 字符可被搜索；PDF 与 Office 正文不参与检索。
- 上传目录清理失败时会在日志记录并以警告提示，不会谎称已清理。
- 首页最近资料最多展示 5 条，更多资料请进入资料列表查看。
- 补充验收（2026-11-29）已完成：主要页面 HTTP 响应实测（中位 14～27 ms，均 ≤ 1000 ms）、1280×720 与 1920×1080 无头浏览器截图、全新虚拟环境安装启动。证据见 [docs/evidence](docs/evidence) 与 [docs/final_acceptance.md](docs/final_acceptance.md) 第 10 节。
- 真实人工逐条验收（浏览器操作、Obsidian 应用内跳转、DevTools 页面加载耗时测量）尚未完成，不以自动化结果代替。

## 12. 开发工具说明

| 工具 | 实际用途 |
|---|---|
| TRAE IDE | 需求梳理、代码编写与重构、自动化测试编写与运行、文档维护、浏览器界面检查 |
| DeepSeek API | **仅用于辅助开发过程**（讨论方案、检查代码与文档表述），属开发者侧工具；StudyDesk 产品本身没有接入任何 AI 接口，也不会把用户数据发送给外部服务 |
| pytest | 自动化回归测试 |
| 浏览器（Chrome / Edge） | 页面人工验收与界面检查 |

需求中的 F06"学习计划生成"为 P2 扩展项，未实现，也未在产品内保留入口。

## 13. 文档索引与验收状态

- [需求分析](docs/requirements.md)：目标用户、场景、F01～F05 与非功能需求（v1.4）
- [验收标准](docs/acceptance.md)：65 条编号化验收用例，P0 61 条 / P1 4 条（v1.4）
- [系统设计](docs/design.md)：架构、数据库、页面、业务规则、测试与安全设计（v1.6）
- [分阶段开发计划](docs/development_plan.md)：CP0～CP8 的目标、文件、验收与提交信息（v1.6）
- [最终验收记录](docs/final_acceptance.md)：逐条自动化覆盖、实际结果与人工验收状态

**当前状态**：CP0～CP6 开发完成，全量自动化测试 292 项通过，等待最终人工验收。CP7（缺陷修复与人工验收）与 CP8（GitHub → Gitee 同步）尚未执行。
