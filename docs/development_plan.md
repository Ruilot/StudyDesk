# StudyDesk 分阶段开发计划

- 文档版本：v1.6
- 对应阶段：CP6 最终工作台整合与验收
- 编写日期：2026-11-28
- 依据：[requirements.md](./requirements.md) v1.4、[acceptance.md](./acceptance.md) v1.4、[design.md](./design.md) v1.6

---

## 1. 总体路线

```mermaid
flowchart LR
    CP0[CP0 环境准备] --> CP1[CP1 需求与方案]
    CP1 --> CP2[CP2 骨架/数据库/布局/种子]
    CP2 --> CP3[CP3 课程基础 + 作业]
    CP3 --> CP4[CP4 章节/记录/进度]
    CP3 --> CP5[CP5 资料管理]
    CP4 --> CP6[CP6 首页汇总与优化]
    CP5 --> CP6
    CP6 --> CP7[CP7 测试与验收]
    CP7 --> CP8[CP8 GitHub → Gitee 与最终提交]
```

| 阶段 | 名称 | 核心产出 | 对应需求 |
|---|---|---|---|
| CP0 | 开发环境准备 | Python 环境、依赖清单、Git 仓库、TRAE 配置 | — |
| CP1 | 需求分析与系统方案设计 | 需求、验收标准、系统设计、开发计划 | 全部 |
| CP2 | Flask 骨架、数据库初始化、基础布局、种子脚本 | 可启动应用、五张表、导航布局、测试库与种子 | F05、N06、N10 |
| CP3 | 课程基础管理、作业管理及截止提醒 | 课程 CRUD、作业 CRUD、状态判定、首页作业区块 | F03-01、F02、F01-01～03 |
| CP4 | 学习章节、学习记录、学习进度 | 章节与记录 CRUD、进度计算、课程详情 | F03-02～11、F01-04 |
| CP5 | 学习资料管理与检索 | 资料 CRUD、搜索、课程筛选、URL 校验 | F04 |
| CP6 | 首页数据汇总与界面优化 | 首页全量区块、空状态、视觉统一 | F01 |
| CP7 | 调试测试、问题修复与最终验收 | P0 用例全通过、缺陷修复记录 | 全部 P0、N01～N05 |
| CP8 | GitHub 同步至 Gitee 及最终提交 | 双仓库同步、最终提交、README 定稿 | N05、N07 |

---

## 2. 各阶段详细计划

### CP0 开发环境准备

**目标**：本机可运行 Flask，Git 可用，后续阶段无需再折腾环境。

**涉及文件**

- `requirements.txt`（Flask、pytest）
- `.gitignore`（已存在，复核）
- `README.md`（环境说明占位）

**任务**

1. 创建虚拟环境 `venv`，安装 Flask 与 pytest。
2. 配置 Git 用户名、邮箱，关联 GitHub 与 Gitee 远端。
3. 在 TRAE 中确认项目根目录与 Python 解释器。
4. 验证 `python -c "import flask; print(flask.__version__)"` 可用。

**验收方法**

- `python --version` ≥ 3.10；`pip list` 能看到 Flask 与 pytest。
- `git status` 可正常执行，`.gitignore` 生效。

**建议提交信息**

```text
chore(cp0): 准备 Python 虚拟环境与依赖清单
```

---

### CP1 需求分析与系统方案设计

**目标**：形成可执行的需求、验收与设计基线，文档之间无冲突。

**涉及文件**

- `docs/requirements.md`（v1.3）
- `docs/acceptance.md`（v1.3）
- `docs/design.md`（v1.0）
- `docs/development_plan.md`（v1.0）
- `README.md`

**任务**

1. 完成 F01～F05 需求与非功能需求。
2. 编写验收用例并标注 P0/P1（现为 65 条：P0 61 条 + P1 4 条，见 acceptance.md v1.4）。
3. 固化测试模式、时长展示、种子脚本、学习记录编辑等规则。
4. 完成架构、数据库、页面、业务逻辑设计。

**验收方法**

- 文档版本、编号、规则一致性人工复核通过。
- 确认无阻塞项后进入 CP2。

**建议提交信息**

```text
docs(cp1): 完成需求分析、验收标准与系统设计
```

---

### CP2 Flask 骨架、数据库初始化、基础布局与种子脚本

**目标**：应用能启动并打开空首页；五张表可自动创建；能在独立测试库中一键生成基线数据。

**涉及文件**

| 文件 | 工作 |
|---|---|
| `requirements.txt` | 锁定 Flask、pytest 版本 |
| `app.py` | `create_app()`、蓝图注册、错误处理、启动入口 |
| `config.py` | 读取 `STUDYDESK_DB` / `STUDYDESK_TEST_MODE` / `STUDYDESK_NOW` |
| `clock.py` | Asia/Shanghai 时钟、模拟时间校验、`ClockConfigError` |
| `db.py` | `get_db`、`close_db`、`transaction`、`ensure_schema` |
| `models.py` | 五张表的建表常量与最小查询封装 |
| `templates/base.html` | 左侧导航 + 右侧内容容器 |
| `templates/errors/{404,500}.html` | 友好错误页 |
| `static/css/app.css` | 设计令牌、布局、卡片、按钮、状态色 |
| `scripts/init_db.py` | 手动初始化（幂等） |
| `scripts/seed_test_data.py` | 测试种子：四重校验 + 清空 + 重建 |
| `tests/conftest.py` | `app` / `client` fixture，`tmp_path` 数据库 |
| `tests/test_clock.py` | 测试模式四场景 |

**具体任务**

1. 建立目录骨架（`routes/`、`services/`、`templates/`、`static/`、`scripts/`、`tests/`）。
2. 实现 `create_app` 工厂与配置读取，确保 `instance/` 自动创建。
3. 实现时钟：正常模式、测试模式合法/未设置/非法、非测试模式忽略并警告。
4. 实现 `ensure_schema()`，执行 design.md 3.3 的 DDL，每个连接 `PRAGMA foreign_keys=ON`。
5. 实现布局：左侧固定导航（工作台 / 作业管理 / 课程进度 / 学习资料），右侧内容区；定义 CSS 变量。
6. 实现 404 / 500 页面（不使用 Flask 默认堆栈页）。
7. 实现种子脚本的四重校验与"先清空业务表再重建"。
8. 编写 `conftest.py`，确保所有测试使用临时数据库与固定时间。
9. 手工验证：空库启动、测试库启动、种子重复执行。

**验收方法**

- 对应用例：AC-F05-01（重启保留，先手工造数据）、AC-F05-05（测试库隔离）、AC-F05-12（种子脚本）。
- 附加检查：`pytest -q` 全绿；`/`、`/homework`、`/courses`、`/materials` 返回 200 占位页；访问不存在路径返回自定义 404。
- 种子脚本连续执行两次，`SELECT COUNT(*)` 结果一致。

**建议提交信息**

```text
feat(cp2): 初始化 Flask 骨架、数据库表与基础布局
```

```text
feat(cp2): 增加测试数据库切换与种子数据脚本
```

---

### CP3 课程基础管理、作业管理及截止提醒

**目标**：课程与作业形成完整闭环；首页能看到真实的作业统计。

**涉及文件**

- `routes/courses.py`（仅课程部分）、`templates/courses/{list,form}.html`
- `routes/homework.py`、`templates/homework/{list,form}.html`
- `services/rules.py`、`services/format.py`、`services/validation.py`
- `routes/dashboard.py`、`templates/dashboard.html`（作业区块）
- `tests/test_homework_status.py`、`tests/test_homework_routes.py`

**任务**

1. 课程 CRUD：名称去空格、重名阻止（排除自身）、描述长度校验。
2. 删除课程前的关联检查：统计作业/章节/记录/资料四类，任一非空即拒绝并列出类型。
3. 作业 CRUD：课程下拉、截止时间解析（Asia/Shanghai）、优先级、备注。
4. 实现 `classify()` 与 `delta_minutes()`，首页与列表共用。
5. 列表状态筛选六项、排序升/降序、状态标签与剩余/逾期文案。
6. 首页：未完成数、即将截止、逾期三个区块与跳转入口。
7. 删除与取消完成加二次确认。

**验收方法**

- AC-F03-01（课程增删改与重名）
- AC-F03-10（有关联数据时阻止删除课程，此时仅有作业关联）
- AC-F02-01～AC-F02-09、AC-F02-10、AC-F02-11
- AC-F01-01～AC-F01-03、AC-F01-07、AC-F05-02
- 运行 `pytest -q`，状态边界用例全部通过。

**建议提交信息**

```text
feat(cp3): 实现课程基础管理与作业截止提醒
```

---

### CP4 学习章节、学习记录与学习进度

**状态**：已完成（2026-11-28），自动化测试 153 项全部通过，等待人工验收。

**目标**：课程详情页能管理章节与学习记录，进度与统计实时准确。

**涉及文件**

- `routes/courses.py`（章节、记录部分）
- `templates/courses/detail.html`、`templates/chapters/form.html`、`templates/records/form.html`
- `services/rules.py`（新增 `progress_percent`）
- `models.py`（章节、记录 SQL）
- `tests/test_progress.py`、`tests/test_course_routes.py`、`tests/test_record_routes.py`

**任务**

1. 章节 CRUD、排序（序号升序 → ID 升序）、完成切换与完成时间写入。
2. 进度计算 `(done * 100) // total`，零章节返回 0。
3. 课程详情：进度条、已完成/总数、累计时长、记录条数。
4. 学习记录新增/编辑/删除，日期不得晚于今天，时长 1～1440。
5. 编辑记录可更换课程：校验目标课程存在；两侧统计实时聚合（无需手工维护）。
6. 删除课程时补充章节、记录两类关联提示。
7. 首页课程进度区块接入真实聚合数据。

**实际落地**：上述 7 项均已完成；课程编辑 / 删除与四类关联阻止删除同步补齐，课程新增改为独立页面 `/courses/new`，课程列表、课程详情、首页共用 `rules.attach_progress()` 与 `progress_percent()`。

**验收方法**

- AC-F03-02、AC-F03-03、AC-F03-04、AC-F03-05、AC-F03-06、AC-F03-07、AC-F03-08、AC-F03-09
- AC-F01-04（33% / 66% / 0 章节）
- 记录改课程后 C1/C2 统计与 C1 进度不变。

**建议提交信息**

```text
feat(cp4): 实现章节、学习记录与学习进度管理
```

---

### CP5 学习资料管理与检索

**状态**：已完成（2026-11-28），自动化测试 206 项全部通过，等待人工验收。

**实际落地**：任务 1～5 已完成，资料新增 / 编辑使用独立页面 `/materials/new`、`/materials/<id>/edit`，列表页不内嵌表单；任务 6（首页“最近资料”）按下发范围留到 CP6，AC-F04-07 第 3 条中的首页断言随 CP6 一并验收。

**目标**：资料可增删改查，能按关键词与课程组合检索，外链可安全打开。

**涉及文件**

- `routes/materials.py`、`templates/materials/{list,form,detail}.html`
- `services/validation.py`（URL 校验）
- `models.py`（LIKE 检索封装）
- `tests/test_material_routes.py`

**任务**

1. 资料 CRUD，课程可选（未归类）。
2. 关键词搜索名称/笔记/标签，LIKE 通配符转义。
3. 课程筛选与关键词组合；无结果显示"未找到匹配资料"。
4. URL 校验：协议 + 有效主机；链接 `target="_blank" rel="noopener noreferrer"`。
5. 笔记按纯文本显示，依赖 Jinja2 自动转义，不使用 `|safe`。
6. 首页"最近资料"区块（5 条，`created_at DESC, id DESC`）。

**验收方法**

- AC-F04-01～AC-F04-08
- AC-F01-05（最近 5 条）
- 注入样例 `' OR 1=1 --` 不返回全表。

**建议提交信息**

```text
feat(cp5): 实现学习资料管理与检索
```

---

### CP5.1 学习资料库扩展与 Obsidian 集成

**状态**：已完成（2026-11-28），自动化测试 286 项全部通过，等待人工验收。

**背景**：人工提出在实际使用中需要管理大量本地学习文档（PDF / Word / PPT / Excel / TXT / Markdown）并关联 Obsidian 笔记，原资料模块仅支持链接与手写笔记。

**实现内容**

1. `material` 表增量扩展：`kind`、`obsidian_url`、文件元数据、`content_text`；`user_version` 迁移 + 自动备份 + 完整性 / 外键校验。
2. 单文件与批量导入：扩展名 + 格式标识双检、50 MiB / 10 个 / 100 MiB 限制、整批成功或整批失败、失败自动清理。
3. 受控访问：PDF 内联预览、TXT/MD 转义预览、全部类型下载、路径越界防护、`nosniff`。
4. Obsidian：仅 `obsidian://open` + `vault`/`file` 白名单参数，规范化重建 URL，提供"在 Obsidian 中打开"。
5. 列表：类型筛选、每页 20 条分页并保持筛选条件、类型徽标与紧凑表格、双空态。
6. 测试：新增迁移、上传、预览下载、Obsidian、分页、目录穿越、XSS、隔离与持久化用例，原 206 项全部回归。

**验收方法**：AC-F04-09～AC-F04-24 + 原 AC-F04-01～08；`pytest -q` 全量通过。

**建议提交信息**

```text
feat(cp5.1): 扩展资料库为多类型文件管理与 Obsidian 集成
```

---

### CP6 首页数据汇总与界面优化

**目标**：首页成为真正的行动入口，视觉统一，空状态完整。

**涉及文件**

- `routes/dashboard.py`、`templates/dashboard.html`
- `static/css/app.css`、`static/js/app.js`
- `templates/partials/*`

**任务**

1. 四个统计卡与三个列表区块全部来自数据库（课程进度已在 CP4 完成，CP6 补齐最近资料）。
2. 最近资料（P1）接入。
3. 补齐所有空状态文案。
4. 统一颜色语义：橙=即将截止、红=逾期、绿=已完成、蓝紫=主题。
5. 1280×720 与 1920×1080 下无横向滚动、无遮挡。
6. 删除确认、筛选条件保持等交互完善。

**实际落地（2026-11-28）**

1. `routes/dashboard.py` 新增 `recent_materials`，复用 `models.list_recent_materials()` 与 `routes.materials.material_view()`；模板统一使用 `type_badge()` 宏，最多展示 5 条，无资料时展示独立空状态。
2. 首页信息层级调整为"作业完成情况 → 即将截止 → 逾期 → 课程进度 → 最近资料 → 快速入口 → 数据概览"，删除"模块开发进度"卡片与全部 CP 阶段标识、"待开发"文案（含侧栏与课程页）。
3. 新增 6 项自动化测试：`test_dashboard_recent_materials_baseline`、`_limit_and_order`、`_tie_break_by_id`、`_empty_state`、`_reflect_crud`、`test_dashboard_has_no_stage_markers`。
4. 全量 `pytest -q` 结果 **292 passed**；以独立测试库与上传目录实际启动并检查 `/`、`/homework`、`/courses`、`/materials`、最近资料详情与批量导入页。
5. 未完成部分：1280×720 / 1920×1080 两种分辨率的界面人工对照、页面耗时测量，已记入 [final_acceptance.md](./final_acceptance.md) 的"待人工验收"。

**验收方法**

- AC-F01-05、AC-F01-06、AC-F01-07
- AC-F05-04（页面兼容）、AC-F05-09（≤1s）
- 空库启动检查空状态。

**建议提交信息**

```text
feat(cp6): 完成首页数据汇总与界面优化
```

---

### CP7 调试测试、问题修复与最终验收

**目标**：P0 用例全部通过，缺陷有记录，工程检查项达标。

**涉及文件**

- `tests/` 补齐
- 各业务文件（按缺陷修复）
- `docs/acceptance.md` 汇总表填写

**任务**

1. 按 acceptance 逐条执行 61 条 P0 用例并记录结果。
2. 运行 `pytest -q`，覆盖状态边界、进度、记录、资料、安全。
3. 代码审查：SQL 是否有拼接、模板是否有 `|safe`、是否有裸 `datetime.now()`。
4. 工程检查：`git ls-files` 无数据库/密钥；`.env.example` 无真实值；`pip install -r requirements.txt` 可重建。
5. 修复问题后复测，并在验收记录中注明。

**验收方法**

- 全部 P0 PASS；P1 未通过项如实记录。
- AC-F05-03、AC-F05-04、AC-F05-06、AC-F05-07、AC-F05-08、AC-F05-09、AC-F05-10、AC-F05-11。

**建议提交信息**

```text
fix(cp7): 修复验收问题并补全自动化测试
```

---

### CP8 GitHub 同步至 Gitee 及最终提交

**目标**：两个远端仓库内容一致，README 与文档定稿，提交历史清晰。

**涉及文件**

- `README.md`（状态、运行步骤、截图）
- `docs/*`（最终版本）

**任务**

1. 确认本地分支干净、测试全绿。
2. 推送 GitHub，再同步至 Gitee（镜像或双远端推送）。
3. 核对两端提交号与文件列表一致。
4. 更新 README 的开发状态与运行说明。
5. 打最终标签（可选）。

**验收方法**

- GitHub 与 Gitee 仓库均可访问，最新提交一致。
- `git ls-files` 中无 `instance/*.db`、`.env`、`__pycache__`、`venv`。

**建议提交信息**

```text
chore(cp8): 同步 GitHub 至 Gitee 并完成最终提交
```

---

## 3. 阶段完成定义（DoD）

每个阶段必须同时满足：

1. 功能可在浏览器中实际走通，不只是代码写完。
2. `pytest -q` 全绿（CP2 起）。
3. 对应 P0 验收用例自测通过并记录。
4. 文档中的状态、变更记录同步更新。
5. 仅提交本阶段相关改动，提交信息符合约定。

---

## 4. 阶段依赖与并行建议

| 关系 | 说明 |
|---|---|
| CP2 是硬前置 | 数据库、布局、时钟、种子未就绪，后续无法验证 |
| CP3 先于 CP4 | 作业依赖课程数据；课程基础管理在 CP3 完成 |
| CP4 与 CP5 可并行 | 章节/记录与资料互不依赖，但建议顺序完成以降低上下文切换 |
| CP6 依赖 CP3～CP5 | 首页汇总需要全部数据源 |
| CP7 依赖全部功能 | 按验收表执行 |
| CP8 最后 | 需在 CP7 通过后进行 |

---

## 5. 风险与应对

| 风险 | 阶段 | 应对 |
|---|---|---|
| 时间规则实现分散 | CP3 | 只允许 `services/rules.py` 做状态判断，模板不比较时间 |
| 种子脚本误伤正式库 | CP2 | 测试模式 + 显式 `STUDYDESK_DB` + 路径 resolve + `_test.db` 四重校验 |
| 课程删除限制导致测试阻塞 | CP3/CP4 | 测试夹具直接建数据；界面提供逐条删除入口 |
| SQL 手工拼接 | CP2～CP5 | 统一 `models.py`，代码审查 + 注入样例测试 |
| 首页与列表统计不一致 | CP3/CP6 | 共用 `annotate()`，CP7 用 AC-F05-02 核对 |
| 中文与转义问题 | 全程 | UTF-8；不使用 `|safe`；AC-F05-03 验证 |

---

## 6. 里程碑与检查点

| 检查点 | 判定条件 | 人工确认 |
|---|---|---|
| M1（CP2 结束） | 应用可启动、五表建成、种子可重复、404 正常 | 是 |
| M2（CP3 结束） | 课程+作业闭环、首页作业统计正确 | 是 |
| M3（CP4/CP5 结束） | 进度、记录、资料三个模块可用 | 是 |
| M4（CP6 结束） | 首页完整、空状态齐全、布局稳定 | 是 |
| M5（CP7 结束） | 61 条 P0 全 PASS、pytest 全绿 | 是 |
| M6（CP8 结束） | GitHub/Gitee 同步一致、无敏感文件 | 是 |

---

## 7. 变更记录

| 版本 | 日期 | 变更内容 |
|---|---|---|
| v1.0 | 2026-11-26 | 初版分阶段开发计划，覆盖 CP0～CP8 |
| v1.1 | 2026-11-26 | 同步 CP2 实现决策：种子脚本四重校验；设计文档版本更新为 v1.1 |
| v1.2 | 2026-11-28 | 同步 CP3 实际范围：课程只做新增 + 列表，课程编辑/删除留 CP4；首页仅接入作业三区块；补充 CSRF 防护 |
| v1.3 | 2026-11-28 | 同步 CP4 实际范围：课程编辑/删除、章节、学习记录与首页课程进度已完成；CP6 仅剩最近资料与整体优化 |
| v1.4 | 2026-11-28 | 同步 CP5 实际范围：资料 CRUD、关键词 / 课程 / 组合检索、URL 与笔记安全已完成；首页“最近资料”与 AC-F04-07 首页断言留 CP6 |
| v1.5 | 2026-11-28 | 新增 CP5.1：资料库扩展为 link / note / obsidian / file 四类，支持批量导入、受控预览下载、Obsidian 跳转、类型筛选与分页；数据库采用增量迁移并自动备份 |
| v1.6 | 2026-11-28 | 同步 CP6 实际范围：首页最近资料、最终工作台布局、CP 阶段标识清理已完成；新增 6 项测试，全量 292 passed；新增 docs/final_acceptance.md；CP7 / CP8 未执行 |
| v1.7 | 2026-11-29 | 补充验收：主要页面 HTTP 耗时实测、1280×720 / 1920×1080 布局截图、全新虚拟环境安装验证、Obsidian URI 编码实测与最终安全检查；修正文档中过时的用例数与测试数；功能范围冻结，未改业务代码 |
