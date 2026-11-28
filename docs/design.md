# StudyDesk 系统设计方案

- 文档版本：v1.6
- 对应阶段：CP6 最终工作台整合与验收
- 编写日期：2026-11-28
- 设计依据：[requirements.md](./requirements.md) v1.4、[acceptance.md](./acceptance.md) v1.4
- 说明：本文档只做设计，不含业务代码与真实数据库

---

## 1. 设计目标与约束

### 1.1 目标

1. 用最小的技术复杂度实现 F01～F05 全部 P0 需求。
2. 让编程基础较弱的开发者能读懂每一层在做什么、改一个功能该动哪几个文件。
3. 关键业务规则（作业状态、学习进度、时间处理、时长格式化）各自只有一份实现，页面只负责展示。
4. 正式数据与测试数据物理隔离，测试可重复、可自动化。

### 1.2 约束

| 约束 | 说明 |
|---|---|
| 形态 | 本地单用户 Web 应用，`http://127.0.0.1:5000` |
| 技术 | Python 3.10+、Flask、SQLite、Jinja2、原生 HTML/CSS/JS |
| 不引入 | 前端构建工具、ORM 之外的复杂框架、登录鉴权、消息队列、缓存服务 |
| 数据规模 | 课程 ≤20、作业 ≤300、章节 ≤500、记录 ≤2000、资料 ≤1000 |
| 时区 | 全链路 Asia/Shanghai，不依赖操作系统时区 |
| 安全 | 参数化 SQL、Jinja2 自动转义、敏感文件不入 Git |

---

## 2. 总体架构

### 2.1 分层与关系

```mermaid
flowchart LR
    B["浏览器<br/>HTML / CSS / 少量 JS"] -->|HTTP 请求| R["路由层 routes/<br/>参数收集 · 调用服务 · 渲染模板"]
    R --> S["业务规则层 services/<br/>状态判定 · 进度计算 · 时长格式化 · 校验"]
    R --> M["数据访问层 models.py<br/>参数化 SQL · 行 → 字典"]
    S --> M
    M --> D[("SQLite<br/>studydesk.db / studydesk_test.db")]
    R --> T["模板 templates/<br/>Jinja2 自动转义"]
    T --> B
    C["配置与时钟<br/>config.py · clock.py"] --> R
    C --> S
    C --> M
```

| 层 | 职责 | 不做什么 |
|---|---|---|
| 路由层 `routes/` | 接收请求、取表单、调用服务、给出重定向或渲染 | 不写 SQL、不重复实现状态判断 |
| 业务规则层 `services/` | 纯函数：状态分类、剩余分钟、进度、时长文案、输入校验 | 不直接接触数据库连接 |
| 数据访问层 `models.py` | 每条 SQL 一处定义，参数化执行，返回字典/列表 | 不做业务判断 |
| 模板层 `templates/` | 循环渲染、条件着色、空状态文案 | 不拼接时长文案、不做时间比较 |
| 基础设施 | 配置、连接生命周期、时钟、初始化与种子 | 不含页面逻辑 |

### 2.2 一次请求的流转

1. 浏览器请求 `/homework?status=overdue&sort=asc`。
2. `routes/homework.py` 读取查询参数，校验 `status` 在允许集合内。
3. 调用 `models.list_homeworks(conn, sort)` 取出作业及课程名。
4. 调用 `services.rules.annotate(homeworks, clock.now())`，为每条作业补充状态与剩余/逾期分钟。
5. 按状态过滤，得到列表；调用 `services.format.format_delta()` 生成文案。
6. 用 `templates/homework/list.html` 渲染，Jinja2 自动转义所有用户内容。
7. 若表单提交成功，重定向回列表页并 `flash` 成功提示（POST-Redirect-GET）。

### 2.3 Flask 应用初始化与配置

采用**应用工厂 + 单一配置类**，便于测试时替换配置。

```python
# 设计示意，非最终代码
def create_app(config: dict | None = None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=os.environ.get("STUDYDESK_DB"),   # 为空时按运行模式取默认库路径
        TEST_MODE=os.environ.get("STUDYDESK_TEST_MODE") == "1",
        NOW_OVERRIDE=os.environ.get("STUDYDESK_NOW"),
        # 未设置环境变量时由 secrets.token_hex(32) 生成一次性随机密钥
        SECRET_KEY=os.environ.get("STUDYDESK_SECRET_KEY") or secrets.token_hex(32),
        SECRET_KEY_GENERATED=not os.environ.get("STUDYDESK_SECRET_KEY"),
    )
    if config:
        app.config.update(config)
    validate_db_config(app)         # 测试模式禁止指向正式库
    clock.configure(app)            # 启动即校验模拟时间，非法则抛错
    db.init_app(app)                # 注册连接获取与 teardown
    db.ensure_schema(app)           # CREATE TABLE IF NOT EXISTS，可重复执行
    注册蓝图()
    注册错误处理()
    return app
```

配置来源与优先级：

| 配置项 | 来源 | 默认值 | 说明 |
|---|---|---|---|
| `DATABASE` | 环境变量 `STUDYDESK_DB` | 正式：`instance/studydesk.db`；测试模式：`instance/studydesk_test.db` | 路径统一转为绝对路径后比较；测试模式禁止指向正式库 |
| `TEST_MODE` | `STUDYDESK_TEST_MODE == "1"` | 关闭 | 唯一允许模拟时间的开关 |
| `NOW_OVERRIDE` | `STUDYDESK_NOW` | 空 | ISO 8601 且必须带时区偏移 |
| `SECRET_KEY` | `STUDYDESK_SECRET_KEY` | 未设置时用 `secrets.token_hex(32)` 生成一次性随机值 | 仅用于 flash 消息，不用于账号体系；重启后随机值改变 |

> 配置只从环境变量读取，不引入 `.env` 解析库；`.env` 与真实密钥仍被 `.gitignore` 排除。

### 2.4 数据库连接、初始化与事务

| 事项 | 设计 |
|---|---|
| 连接获取 | `db.get_db()`：从 `flask.g` 取连接，无则 `sqlite3.connect(app.config["DATABASE"], timeout=5)` |
| 行访问 | `conn.row_factory = sqlite3.Row`，查询结果转 `dict` 后交给模板 |
| 外键 | 每个连接创建后立即执行 `PRAGMA foreign_keys = ON`（SQLite 默认关闭） |
| 初始化 | `db.ensure_schema()` 执行 `CREATE TABLE IF NOT EXISTS` 与 `CREATE INDEX IF NOT EXISTS`，启动时调用，幂等 |
| 关闭 | `app.teardown_appcontext` 中 `conn.close()` |
| 读操作 | 直接查询，不开启显式事务 |
| 写操作 | 统一使用 `with db.transaction(conn):`（内部 `BEGIN` / `commit` / 异常 `rollback`） |
| 路径安全 | 连接前用 `Path.resolve()` 计算真实路径，供测试模式与种子脚本做"是否为正式库"的判断 |

### 2.5 业务模块职责

| 模块 | 文件 | 职责 | 对应需求 |
|---|---|---|---|
| 首页 | `routes/dashboard.py` | 汇总未完成数、即将截止、逾期、课程进度、最近资料 | F01 |
| 作业 | `routes/homework.py` | 作业增删改查、完成切换、排序、状态/课程筛选 | F02 |
| 课程 | `routes/courses.py` | 课程增删改、课程详情、章节 CRUD、学习记录 CRUD | F03 |
| 资料 | `routes/materials.py` | 资料增删改查、关键词搜索、课程筛选 | F04 |
| 规则 | `services/rules.py` | 状态分类、剩余分钟、进度百分比 | F02-05、F03-04 |
| 格式化 | `services/format.py` | 时长与时间差文案、日期展示 | 4.7 |
| 校验 | `services/validation.py` | 统一字段校验与中文错误信息 | F05-03～05 |
| 时钟 | `clock.py` | 统一当前时间、模拟时间校验、日期解析 | F02-09、N09 |
| 数据访问 | `models.py` | 五类实体的 SQL | F05-06 |

### 2.6 正式模式与测试模式

| 维度 | 正式模式 | 测试模式 |
|---|---|---|
| 开启方式 | 默认 | `STUDYDESK_TEST_MODE=1` |
| 数据库 | `instance/studydesk.db`（可被 `STUDYDESK_DB` 覆盖，但不建议） | 默认 `instance/studydesk_test.db`，可由 `STUDYDESK_DB` 覆盖；解析后等于正式库则启动失败 |
| 当前时间 | Asia/Shanghai 真实时间 | 有 `STUDYDESK_NOW` 则用模拟时间，无则用真实时间 |
| `STUDYDESK_NOW` | 忽略，启动日志警告 | 读取；格式非法（含无时区偏移）→ 启动失败，退出码非 0 |
| 种子脚本 | **拒绝执行** | 允许，且必须先清空测试库业务数据 |
| 数据风险 | 用户真实数据 | 可随时清空重建 |

> 测试模式未设置 `STUDYDESK_DB` 时默认使用 `instance/studydesk_test.db`，不会触碰正式库；若显式指定的路径解析后等于正式库，则视为配置错误并停止启动。种子脚本则更严格：必须显式设置 `STUDYDESK_DB`（见 5.9）。

### 2.7 目录结构

```text
StudyDesk/
├── app.py                     # 入口：create_app()，供 flask run / python app.py 使用
├── config.py                  # 配置读取与路径解析
├── db.py                      # 连接、teardown、事务、ensure_schema
├── clock.py                   # 统一时钟与模拟时间校验
├── models.py                  # 五类实体的参数化 SQL
├── services/
│   ├── rules.py               # 作业状态、剩余分钟、学习进度
│   ├── format.py              # 时长/时间差/日期格式化
│   └── validation.py          # 表单校验与错误文案
├── routes/
│   ├── dashboard.py           # 首页
│   ├── homework.py            # 作业
│   ├── courses.py             # 课程、章节、学习记录
│   └── materials.py           # 学习资料
├── templates/
│   ├── base.html              # 左侧导航 + 内容容器
│   ├── dashboard.html
│   ├── homework/{list,form}.html
│   ├── courses/{list,detail,form}.html
│   ├── chapters/form.html
│   ├── records/form.html
│   ├── materials/{list,form,detail}.html
│   ├── errors/{404,500}.html
│   └── partials/{flash,empty_state,progress_bar,status_badge}.html
├── static/
│   ├── css/app.css            # 设计令牌、布局、组件样式
│   └── js/app.js              # 删除确认、筛选联动（无框架）
├── scripts/
│   ├── init_db.py             # 手动初始化数据库（可重复）
│   └── seed_test_data.py      # 测试数据种子（仅测试模式 + 测试库）
├── tests/
│   ├── conftest.py
│   ├── test_clock.py
│   ├── test_homework_status.py
│   ├── test_progress.py
│   ├── test_homework_routes.py
│   ├── test_course_routes.py
│   ├── test_record_routes.py
│   ├── test_material_routes.py
│   ├── test_persistence.py
│   └── test_security.py
├── instance/                  # 数据库文件（被 .gitignore 排除）
├── docs/
│   ├── requirements.md
│   ├── acceptance.md
│   ├── design.md
│   └── development_plan.md
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 3. 数据库设计

### 3.1 ER 关系

```mermaid
erDiagram
    COURSE ||--o{ CHAPTER : "1:N 拥有章节"
    COURSE ||--o{ HOMEWORK : "1:N 拥有作业"
    COURSE ||--o{ STUDY_RECORD : "1:N 拥有记录"
    COURSE ||--o{ MATERIAL : "1:N 可归类"

    COURSE {
        INTEGER id PK
        TEXT name UK
        TEXT teacher
        TEXT description
        TEXT created_at
    }
    CHAPTER {
        INTEGER id PK
        INTEGER course_id FK
        TEXT title
        INTEGER sort_order
        INTEGER is_done
        TEXT completed_at
        TEXT created_at
    }
    HOMEWORK {
        INTEGER id PK
        INTEGER course_id FK
        TEXT title
        TEXT due_at
        TEXT priority
        INTEGER is_done
        TEXT note
        TEXT created_at
    }
    STUDY_RECORD {
        INTEGER id PK
        INTEGER course_id FK
        TEXT study_date
        INTEGER duration_min
        TEXT note
        TEXT created_at
    }
    MATERIAL {
        INTEGER id PK
        INTEGER course_id FK
        TEXT title
        TEXT url
        TEXT note
        TEXT tags
        TEXT created_at
    }
```

关系说明：

- 五张表均为"课程 1 : N 子表"，不设多对多，符合当前需求边界。
- 资料表中的 `course_id` 允许为 `NULL`，表示"未归类"。
- 所有外键 `ON DELETE RESTRICT`，不级联删除。

### 3.2 表设计

#### 3.2.1 course（课程）

用途：保存课程元信息，是其余四张表的父表；课程进度不落库，由章节实时聚合。

| 字段 | 类型 | 必填 | 约束 / 默认值 | 说明 |
|---|---|---|---|---|
| id | INTEGER | 是 | 主键，自增 | |
| name | TEXT | 是 | 唯一；应用层 `strip()` 后长度 1～50 | 课程名称 |
| teacher | TEXT | 否 | ≤ 50 | 授课教师 |
| description | TEXT | 否 | ≤ 200 | 课程描述 |
| created_at | TEXT | 是 | ISO 8601 带 `+08:00`，由应用写入 | 创建时间 |

索引：`UNIQUE(name)`（重名阻止的数据库兜底）。对应需求：F03-01、F05-03、4.6。

#### 3.2.2 chapter（学习章节）

用途：描述课程的章节清单及完成状态，是学习进度的唯一数据来源。

| 字段 | 类型 | 必填 | 约束 / 默认值 | 说明 |
|---|---|---|---|---|
| id | INTEGER | 是 | 主键，自增 | |
| course_id | INTEGER | 是 | 外键 → course(id)，RESTRICT | 所属课程 |
| title | TEXT | 是 | 长度 1～100 | 章节名称 |
| sort_order | INTEGER | 是 | `1 ≤ sort_order ≤ 999`，允许重复 | 排序序号 |
| is_done | INTEGER | 是 | `0/1`，默认 0 | 是否完成 |
| completed_at | TEXT | 否 | ISO 8601 带偏移；未完成时为 `NULL` | 完成时间 |
| created_at | TEXT | 是 | 由应用写入 | 创建时间 |

索引：`idx_chapter_course_sort ON chapter(course_id, sort_order)`。对应需求：F03-02～04。

#### 3.2.3 homework（作业）

用途：保存作业基本信息与截止时间；状态、剩余时长均在查询时计算，不落库。

| 字段 | 类型 | 必填 | 约束 / 默认值 | 说明 |
|---|---|---|---|---|
| id | INTEGER | 是 | 主键，自增 | |
| course_id | INTEGER | 是 | 外键 → course(id)，RESTRICT | 所属课程 |
| title | TEXT | 是 | 长度 1～100 | 作业名称 |
| due_at | TEXT | 是 | ISO 8601 带 `+08:00` | 截止时间 |
| priority | TEXT | 是 | `高/中/低`，默认 `中`，CHECK 限定 | 优先级 |
| is_done | INTEGER | 是 | `0/1`，默认 0 | 完成状态 |
| note | TEXT | 否 | ≤ 500 | 备注 |
| created_at | TEXT | 是 | 由应用写入 | 创建时间 |

索引：

- `idx_homework_due ON homework(due_at)`：按截止时间排序。
- `idx_homework_course ON homework(course_id)`：按课程筛选。
- `idx_homework_done ON homework(is_done)`：未完成统计。

**不存储** `status`、`remaining_minutes` 字段。对应需求：F02、F01-01～03。

#### 3.2.4 study_record（学习记录）

用途：记录每次学习的日期、时长与心得；累计时长与条数通过聚合查询得出。

| 字段 | 类型 | 必填 | 约束 / 默认值 | 说明 |
|---|---|---|---|---|
| id | INTEGER | 是 | 主键，自增 | |
| course_id | INTEGER | 是 | 外键 → course(id)，RESTRICT | 所属课程，可随编辑变更 |
| study_date | TEXT | 是 | `YYYY-MM-DD` | 学习日期 |
| duration_min | INTEGER | 是 | `1 ≤ duration_min ≤ 1440` | 学习时长（整数分钟） |
| note | TEXT | 否 | ≤ 1000 | 学习心得 |
| created_at | TEXT | 是 | 由应用写入 | 创建时间 |

索引：`idx_record_course_date ON study_record(course_id, study_date DESC)`。对应需求：F03-06～08、F03-10、F03-11。

#### 3.2.5 material（学习资料）

用途：保存网页链接、纯文本笔记、Obsidian 笔记引用与本地文件副本元数据，支撑关键词 / 正文检索、课程与类型筛选、分页。

| 字段 | 类型 | 必填 | 约束 / 默认值 | 说明 |
|---|---|---|---|---|
| id | INTEGER | 是 | 主键，自增 | |
| course_id | INTEGER | 否 | 外键 → course(id)，RESTRICT；`NULL` 表示未归类 | 所属课程 |
| kind | TEXT | 是 | `link` / `note` / `obsidian` / `file`，默认 `link` | 资料类型，创建后不可更改 |
| title | TEXT | 是 | 长度 1～100 | 资料名称 |
| url | TEXT | 否 | ≤ 500；应用层校验 http(s) | 网页链接 |
| obsidian_url | TEXT | 否 | ≤ 500；应用层严格校验 | Obsidian 链接（规范化后） |
| file_name | TEXT | 否 | ≤ 200，唯一 | 受控目录内的相对存储路径 |
| original_name | TEXT | 否 | ≤ 255 | 原始文件名（仅展示与下载） |
| file_ext | TEXT | 否 | ≤ 10 | 小写扩展名 |
| file_size | INTEGER | 否 | 0～52428800（50 MiB） | 文件字节数 |
| content_text | TEXT | 否 | ≤ 100000 | TXT/Markdown 正文索引，仅用于检索 |
| note | TEXT | 否 | ≤ 5000，纯文本 | 笔记内容 |
| tags | TEXT | 否 | ≤ 100，英文逗号分隔 | 标签 |
| created_at | TEXT | 是 | 由应用写入 | 创建时间 |

索引：

- `idx_material_course ON material(course_id)`。
- `idx_material_created ON material(created_at DESC, id DESC)`：列表与首页"最近资料"。
- `idx_material_kind ON material(kind)`：类型筛选。
- `idx_material_file_name UNIQUE ON material(file_name)`：防止存储文件覆盖。

文件大小与正文索引上限由 `config.MAX_FILE_BYTES`、`config.CONTENT_INDEX_CHARS` 生成到 DDL，保证数据库约束、业务校验、前端提示与测试同源。

对应需求：F04、F01-05。

### 3.3 建表 SQL 设计方案

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS course (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE
                CHECK (length(trim(name)) BETWEEN 1 AND 50),
    teacher     TEXT CHECK (teacher IS NULL OR length(teacher) <= 50),
    description TEXT CHECK (description IS NULL OR length(description) <= 200),
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chapter (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id    INTEGER NOT NULL
                 REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    title        TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    sort_order   INTEGER NOT NULL CHECK (sort_order BETWEEN 1 AND 999),
    is_done      INTEGER NOT NULL DEFAULT 0 CHECK (is_done IN (0, 1)),
    completed_at TEXT,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS homework (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id  INTEGER NOT NULL
               REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    title      TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    due_at     TEXT NOT NULL,
    priority   TEXT NOT NULL DEFAULT '中'
               CHECK (priority IN ('高', '中', '低')),
    is_done    INTEGER NOT NULL DEFAULT 0 CHECK (is_done IN (0, 1)),
    note       TEXT CHECK (note IS NULL OR length(note) <= 500),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_record (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id    INTEGER NOT NULL
                 REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    study_date   TEXT NOT NULL
                 CHECK (study_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    duration_min INTEGER NOT NULL CHECK (duration_min BETWEEN 1 AND 1440),
    note         TEXT CHECK (note IS NULL OR length(note) <= 1000),
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS material (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id     INTEGER
                  REFERENCES course(id) ON DELETE RESTRICT ON UPDATE CASCADE,
    kind          TEXT NOT NULL DEFAULT 'link'
                  CHECK (kind IN ('link', 'note', 'obsidian', 'file')),
    title         TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    url           TEXT CHECK (url IS NULL OR length(url) <= 500),
    obsidian_url  TEXT CHECK (obsidian_url IS NULL OR length(obsidian_url) <= 500),
    file_name     TEXT CHECK (file_name IS NULL OR length(file_name) <= 200),
    original_name TEXT CHECK (original_name IS NULL OR length(original_name) <= 255),
    file_ext      TEXT CHECK (file_ext IS NULL OR length(file_ext) <= 10),
    file_size     INTEGER
                  CHECK (file_size IS NULL OR
                         (file_size >= 0 AND file_size <= 52428800)),
    content_text  TEXT
                  CHECK (content_text IS NULL OR length(content_text) <= 100000),
    note          TEXT CHECK (note IS NULL OR length(note) <= 5000),
    tags          TEXT CHECK (tags IS NULL OR length(tags) <= 100),
    created_at    TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_material_file_name ON material(file_name);
CREATE INDEX IF NOT EXISTS idx_material_kind ON material(kind);

CREATE INDEX IF NOT EXISTS idx_chapter_course_sort  ON chapter(course_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_homework_due         ON homework(due_at);
CREATE INDEX IF NOT EXISTS idx_homework_course      ON homework(course_id);
CREATE INDEX IF NOT EXISTS idx_homework_done        ON homework(is_done);
CREATE INDEX IF NOT EXISTS idx_record_course_date   ON study_record(course_id, study_date DESC);
CREATE INDEX IF NOT EXISTS idx_material_course      ON material(course_id);
CREATE INDEX IF NOT EXISTS idx_material_created     ON material(created_at DESC, id DESC);
```

说明：

- `created_at` 由应用层写入（不依赖 SQLite 默认值），以便测试模式下生成确定的时间。
- `completed_at` 在标记完成时写入、取消完成时置 `NULL`。
- 时间统一存为带偏移的 ISO 8601 字符串，读取时用 `datetime.fromisoformat()` 还原为带时区对象。
- SQLite 的 `CHECK` 与 `UNIQUE` 是最后一道防线，正常错误提示由应用层给出。

### 3.4 需求与表字段映射

| 需求 | 主要字段 / 表 | 实现方式 |
|---|---|---|
| F01-01～03 | homework.is_done、due_at | 查询后在 `services/rules.py` 计算并统计 |
| F01-04 | chapter.is_done、course | `GROUP BY course` 聚合后算百分比 |
| F01-05 | material.created_at、id | `ORDER BY created_at DESC, id DESC LIMIT 5` |
| F02-01～06 | homework 全字段 | CRUD + 完成切换 |
| F02-07 | 无新增字段 | 由 `classify()` 结果过滤，不建 status 列 |
| F02-09 | 无 | `clock.py` 统一时间入口 |
| F03-01 | course.name 唯一 | 应用校验 + UNIQUE 兜底 |
| F03-02～05 | chapter.sort_order、is_done | 排序与进度实时计算 |
| F03-06～11 | study_record 全字段 | CRUD；统计用 `SUM(duration_min)` |
| F04-01～08 | material 全字段 | CRUD + LIKE 检索 + URL 校验 |
| F05-01～08 | 全部表 | 连接管理、校验、参数化、种子脚本 |

---

## 4. 页面及交互设计

### 4.1 视觉规范

| 令牌 | 值 | 用途 |
|---|---|---|
| `--bg` | `#f5f7fb` | 页面浅灰背景 |
| `--card` | `#ffffff` | 信息卡片 |
| `--primary` | `#4f6ef7` | 主题蓝紫（按钮、激活导航、进度条） |
| `--primary-soft` | `#eef1ff` | 导航悬停、标签底色 |
| `--due-soon` | `#f59e0b` | 即将截止（橙色） |
| `--overdue` | `#ef4444` | 已逾期（红色） |
| `--done` | `#22c55e` | 已完成（绿色） |
| `--text` | `#1f2937` | 主文本 |
| `--muted` | `#6b7280` | 次要文本 |
| 圆角 | `12px` | 卡片与按钮 |
| 阴影 | `0 1px 3px rgba(16,24,40,.08)` | 卡片 |

字体使用系统字体栈；不使用外部图标库，状态用"圆点 + 文字标签"表示。

### 4.2 整体布局

```text
┌──────────────┬────────────────────────────────────────────────────────────┐
│  StudyDesk   │  页面标题                                    [ 新增作业 ]  │
│              ├────────────────────────────────────────────────────────────┤
│  ▸ 工作台    │                                                            │
│  ▸ 作业管理  │   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐   │
│  ▸ 课程进度  │   │ 卡片          │  │ 卡片          │  │ 卡片          │   │
│  ▸ 学习资料  │   │              │  │              │  │              │   │
│              │   └──────────────┘  └──────────────┘  └──────────────┘   │
│              │                                                            │
│  ──────────  │   ┌────────────────────────────────────────────────────┐   │
│  本地 · 单用户│   │ 区块标题                              [ 查看全部 ] │   │
│              │   │ 列表 / 空状态                                       │   │
│              │   └────────────────────────────────────────────────────┘   │
└──────────────┴────────────────────────────────────────────────────────────┘
```

- 左侧导航固定宽度 `220px`，`position: sticky; top: 0`，高度 `100vh`。
- 右侧内容区 `max-width: 1200px`，内边距 `24px`，窄屏（≥1280px 验收范围内）不出现横向滚动。
- 当前页导航项高亮使用 `--primary-soft` 背景 + `--primary` 文字。

### 4.3 页面清单

| 页面 | 路由 | 主要组件 | 对应需求 |
|---|---|---|---|
| 工作台首页 | `GET /` | 4 个统计卡、即将截止列表、逾期列表、课程进度列表、最近资料 | F01 |
| 作业列表 | `GET /homework` | 状态筛选条、课程筛选、排序切换、作业表格、空状态 | F02 |
| 作业表单 | `GET/POST /homework/new`、`/homework/<id>/edit` | 名称、课程下拉、截止时间、优先级、备注、错误提示 | F02-01/02 |
| 课程列表 | `GET /courses` | 课程卡片（进度条、章节数、累计时长）、空状态 | F03-01/04 |
| 课程表单 | `GET/POST /courses/new`、`/courses/<id>/edit` | 名称、教师、描述 | F03-01 |
| 课程详情 | `GET /courses/<id>` | 进度概览、章节列表、学习记录列表、累计统计 | F03-02～08 |
| 章节表单 | `GET/POST /courses/<id>/chapters/new`、`/chapters/<id>/edit` | 名称、序号 | F03-02 |
| 学习记录表单 | `GET/POST /courses/<id>/records/new`、`/records/<id>/edit` | 课程、日期、时长、心得 | F03-06/10 |
| 资料列表 | `GET /materials` | 搜索、课程/类型筛选、分页、紧凑表格、空状态 | F04 |
| 资料表单 | `GET/POST /materials/new`、`/materials/<id>/edit` | 类型、名称、课程、网址 / Obsidian 链接、笔记、标签 | F04-01/06/07 |
| 资料详情 | `GET /materials/<id>` | 类型、元数据、笔记、预览 / 下载 / 打开入口 | F04-09～19 |
| 批量导入 | `GET/POST /materials/import` | 多文件、课程、标签、整批校验与回滚 | F04-10～13 |
| 文件下载 / 预览 | `GET /materials/<id>/download`、`/preview` | 受控路由、路径越界防护、PDF 内联、文本转义 | F04-12/19 |
| 404 / 500 | 全局 | 提示语 + 返回首页按钮 | N04 |

> CP4 实际范围：课程、章节、学习记录与学习进度全部实现；课程新增为独立页面，课程列表页不再内嵌新增表单。
> CP5.1 实际范围：资料四类型、单/批上传、受控下载与预览、Obsidian 白名单与 URL 重建、正文索引、类型 / 课程 / 关键词组合筛选与分页。
> CP6 实际范围：首页补齐"最近学习资料"（最多 5 条，`created_at DESC, id DESC`），整合为"作业统计 → 即将截止 → 逾期 → 课程进度 → 最近资料 → 快速入口 → 数据概览"的信息层级；界面移除 CP 阶段标识与"待开发"提示。

### 4.4 首页线框

```text
工作台                                      2026-12-01 20:00
┌───────────────┐ ┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│ 未完成作业     │ │ 24 小时内截止  │ │ 已逾期        │ │ 进行中课程     │
│      3        │ │      1        │ │      1        │ │      2        │
└───────────────┘ └───────────────┘ └───────────────┘ └───────────────┘

即将截止                                     [ 查看全部作业 ]
┌──────────────────────────────────────────────────────────────────┐
│ ● 实验报告1        数据结构      12-01 22:00      剩余 2 小时     │
└──────────────────────────────────────────────────────────────────┘

已逾期                                       [ 查看全部作业 ]
┌──────────────────────────────────────────────────────────────────┐
│ ● 习题3            数据结构      11-30 20:00      逾期 1 天       │
└──────────────────────────────────────────────────────────────────┘

课程进度                                     [ 查看全部课程 ]
┌──────────────────────────────────────────────────────────────────┐
│ 数据结构   1/3   ████████░░░░░░░░░░░░░░  33%                      │
│ 大学英语   0/0   尚未添加章节                               0%    │
└──────────────────────────────────────────────────────────────────┘

最近资料                                     [ 查看全部资料 ]
┌──────────────────────────────────────────────────────────────────┐
│ 四级词汇整理   大学英语   11-30 21:10                             │
│ Flask 官方教程 数据结构   11-30 20:05                             │
└──────────────────────────────────────────────────────────────────┘
```

**最近学习资料实现约定（CP6）**

- 数据来源：`models.list_recent_materials()` → 复用 `models.list_materials(limit=5)`，排序与资料列表完全一致（`created_at DESC, id DESC`），不新增第二套 SQL。
- 展示字段：名称、所属课程（空为"未归类"）、添加时间、资料类型；文件类额外显示原始文件名。展示字段由 `routes.materials.material_view()` 统一补齐，与列表 / 详情同源。
- 类型标识：模板统一调用 `templates/materials/_macros.html` 的 `type_badge()`，图标与文案在四类资料间保持一致。
- 交互：名称链接进入 `/materials/<id>`；卡片头部提供"查看全部资料"；无资料时展示独立空状态（"还没有学习资料" + 添加 / 导入入口）。
- 边界：只展示摘要信息，不展示笔记正文、文件内容或 Markdown 全文；新增 / 编辑 / 删除资料后刷新首页立即反映。

### 4.5 作业列表线框

```text
作业管理                                            [ + 新增作业 ]

状态： [全部] [未完成] [正常] [即将截止] [已逾期] [已完成]     排序：截止时间 ↑ ↓
课程： [全部课程 ▾]

┌──────────┬────────────┬──────────────────┬────────┬──────┬────────────┐
│ 状态      │ 作业名称    │ 所属课程          │ 截止时间│ 优先级│ 操作        │
├──────────┼────────────┼──────────────────┼────────┼──────┼────────────┤
│ ● 已逾期  │ 习题3      │ 数据结构          │ 11-30  │ 中   │ 完成 编辑 删除│
│ ● 即将截止│ 实验报告1  │ 数据结构          │ 12-01  │ 高   │ 完成 编辑 删除│
│ ● 正常    │ 读书笔记   │ 大学英语          │ 12-06  │ 中   │ 完成 编辑 删除│
│ ● 已完成  │ 随堂测验   │ 大学英语          │ 12-01  │ 中   │ 取消完成 删除 │
└──────────┴────────────┴──────────────────┴────────┴──────┴────────────┘
```

交互要点：

- 状态筛选与排序通过 URL 查询参数表达（`?status=overdue&sort=asc`），刷新后保持。
- 删除、取消完成均需 `confirm()` 二次确认。
- 已完成行的状态标签为绿色，且不显示任何剩余/逾期文案。

### 4.6 课程详情线框

```text
‹ 返回课程列表
数据结构                                    王老师          [ 编辑课程 ] [ 删除 ]

进度  ████████░░░░░░░░░░░░░░   33%（1/3）
累计学习  3 小时 20 分钟 · 4 条记录

章节                                              [ + 添加章节 ]
┌────┬────────────────────────┬──────┬────────────┬──────────────┐
│ 序号│ 章节名称                │ 状态  │ 完成时间    │ 操作          │
│ 1  │ 第1章 绪论              │ 已完成│ 11-28 20:00│ 取消完成 编辑 删除│
│ 2  │ 第2章 线性表            │ 未完成│ —          │ 标记完成 编辑 删除│
└────┴────────────────────────┴──────┴────────────┴──────────────┘

学习记录                                          [ + 添加记录 ]
┌────────────┬──────────┬──────────────┬──────────────────────┐
│ 日期        │ 时长      │ 心得          │ 操作                  │
│ 2026-12-01 │ 1 小时   │ 链表基础      │ 编辑 删除             │
└────────────┴──────────┴──────────────┴──────────────────────┘
```

CP4 实现说明：

- 课程列表 `/courses` 同时承载课程进度条与操作入口；新增课程使用独立页面 `GET /courses/new`（复用 `templates/courses/form.html`），列表页右上角与空状态均提供“＋ 添加课程”入口；详情页为 `templates/courses/detail.html`，章节 / 记录表单分别为 `templates/chapters/form.html`、`templates/records/form.html`。
- 删除课程前先查询作业、章节、学习记录、资料四类关联数量；存在关联时 `flash` 提示 `无法删除课程：请先处理关联数据（作业 X 条、章节 X 个、学习记录 X 条、资料 X 条）` 并重定向回详情页，不触发数据库级联。
- 章节表按「序号升序 → ID 升序」渲染；完成时间只在标记完成时写入，恢复未完成时置为 `NULL`。
- 课程列表、课程详情、首页进度区块共用同一进度函数与聚合查询，统计全部实时计算，不落库、不硬编码。

### 4.7 资料列表线框

```text
学习资料                                            [ + 新增资料 ]

[ 搜索名称 / 笔记 / 标签… ]  课程： [全部课程 ▾]   [ 搜索 ]

┌────────────────────────────────────────────────────────────────────┐
│ Flask 官方教程         数据结构   #Flask  #后端                     │
│ https://flask.palletsprojects.com ↗                                │
│ # 快速入门                                                          │
│                                          编辑  删除                 │
└────────────────────────────────────────────────────────────────────┘
```

### 4.8 空状态

| 场景 | 文案 | 是否提供操作 |
|---|---|---|
| 无作业 | "还没有作业，点击右上角新增" | 新增按钮 |
| 无即将截止 | "暂无即将截止的作业" | 无 |
| 无逾期 | "暂无逾期作业" | 无 |
| 无课程 | "尚未添加课程，先创建一门课程吧" | 新增按钮 |
| 无章节 | "尚未添加章节" | 添加章节 |
| 无学习记录 | "还没有学习记录" | 添加记录 |
| 无资料 | "还没有学习资料" | 新增按钮 |
| 搜索无结果 | "未找到匹配资料" | 清空筛选 |
| 统计为 0 | 显示 `0`，不显示空白 | 无 |

### 4.9 主要操作流程

1. **新增作业**：进入作业列表 → 点"新增作业" → 填写并提交 → 校验失败则留在表单显示错误 → 成功则重定向回列表并提示。
2. **处理逾期作业**：首页点击"已逾期"条目 → 进入作业列表（`?status=overdue`）→ 完成或编辑截止时间。
3. **推进课程进度**：课程列表 → 课程详情 → 标记章节完成 → 进度条与百分比立即变化。
4. **记录学习**：课程详情 → "添加记录" → 选择日期/时长/心得 → 保存后出现在倒序列表，累计时长更新。
5. **更换记录所属课程**：记录行"编辑" → 切换课程下拉 → 保存 → 原课程与新课程的统计同步变化。
6. **查找资料**：资料列表输入关键词 → 可叠加课程筛选 → 点击链接在新标签页打开。
7. **删除课程**：点"删除" → 若存在关联数据，提示先清理并列出类型；清理完毕后再次删除成功。

> 所有写操作均采用 POST-Redirect-GET，避免刷新重复提交。

---

## 5. 核心业务逻辑设计

### 5.1 作业状态判定（唯一实现）

```python
# services/rules.py（设计示意）
DONE, OVERDUE, DUE_SOON, NORMAL = "done", "overdue", "due_soon", "normal"

def classify(is_done: bool, due_at: datetime, now: datetime) -> str:
    if is_done:                    # 规则 1：已完成优先
        return DONE
    delta = due_at - now
    if delta <= timedelta(0):      # 规则 2：now >= due → 逾期（含恰好相等）
        return OVERDUE
    if delta <= timedelta(hours=24):   # 规则 3：0 < 剩余 <= 24h
        return DUE_SOON
    return NORMAL
```

| 边界 | 判定 | 展示 |
|---|---|---|
| now == due | 已逾期 | 逾期 0 分钟 |
| 剩余 24h00m00s | 即将截止 | 剩余 1 天 |
| 剩余 24h00m01s | 正常 | 剩余 1 天（无警告样式） |
| 剩余 59s | 即将截止 | 剩余不足 1 分钟 |
| 已完成且已过期 | 已完成 | 无警告文案 |

时间差分钟数：

```python
def delta_minutes(delta: timedelta) -> int:
    return max(int(delta.total_seconds() // 60), 0)   # 向下取整
```

同一函数同时供首页统计、列表标签、状态筛选使用；模板只读取 `row["status"]` 与 `row["delta_text"]`。

### 5.2 排序与筛选

| 项 | 实现 |
|---|---|
| 排序 | SQL `ORDER BY due_at ASC/DESC, id ASC`；参数只接受 `asc` / `desc` |
| 状态筛选 | 取全部作业 → 统一 `annotate()` → 按 `status` 过滤；`incomplete` = 非 DONE |
| 课程筛选（P1） | SQL `WHERE course_id = ?`（与状态筛选可叠加） |
| 首页统计 | 同一批 `annotate()` 结果做计数，不再写第二套条件 |
| 性能 | 数据量 ≤300，Python 过滤足够；避免为"状态"建冗余列 |

### 5.3 学习进度

```python
def progress_percent(done: int, total: int) -> int:
    if total <= 0:
        return 0
    return (done * 100) // total      # 向下取整：2/3 → 66
```

聚合 SQL：

```sql
SELECT c.id, c.name,
       COUNT(ch.id) AS total,
       COALESCE(SUM(ch.is_done), 0) AS done
FROM course c
LEFT JOIN chapter ch ON ch.course_id = c.id
GROUP BY c.id, c.name
ORDER BY c.id;
```

课程详情、课程列表、首页进度均通过 `services/rules.attach_progress()` 调用同一函数与聚合结果，进度条宽度也使用该整数百分比，不出现第二套算法。

### 5.4 学习记录的新增与编辑

| 操作 | 处理 |
|---|---|
| 新增 | 校验课程存在、日期 ≤ 今天、时长 1～1440、心得长度 |
| 编辑 | 同一套校验；允许改 `course_id`；提交前确认目标课程存在 |
| 改课程 | 只 `UPDATE study_record SET course_id = ?`；两侧统计均为实时聚合，因此无需手工维护计数 |
| 删除 | 二次确认后 `DELETE`；统计同样实时聚合 |
| 列表顺序 | `ORDER BY study_date DESC, id DESC`，最新日期在前 |
| 章节 / 进度 | 记录操作**不触碰** chapter 表，进度天然不变 |
| 今日判定 | `clock.today()`，即 Asia/Shanghai 或测试模拟时间的日期 |

统计 SQL：

```sql
SELECT COUNT(*) AS record_count,
       COALESCE(SUM(duration_min), 0) AS total_minutes
FROM study_record
WHERE course_id = ?;
```

### 5.5 资料搜索与组合筛选

```python
# 关键词转义后拼进参数，不拼 SQL
kw = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
like = f"%{kw}%"

sql = """
SELECT m.*, c.name AS course_name
FROM material m
LEFT JOIN course c ON c.id = m.course_id
WHERE (m.title LIKE ? ESCAPE '\\'
    OR m.note  LIKE ? ESCAPE '\\'
    OR m.tags  LIKE ? ESCAPE '\\')
"""
params = [like, like, like]
if course_id is not None:
    sql += " AND m.course_id = ?"
    params.append(course_id)
sql += " ORDER BY m.created_at DESC, m.id DESC"
```

- 空关键词不追加关键词条件，仅按课程筛选。
- 课程筛选传 `0` 或 `all` 视为"全部课程"。
- 标签按英文逗号拆分展示，搜索仍匹配原始 `tags` 文本。

### 5.6 输入校验

统一由 `services/validation.py` 返回 `(cleaned, errors)`，路由只负责渲染错误。

| 字段 | 规则 | 错误文案示例 |
|---|---|---|
| 课程名称 | strip 后 1～50；重名校验（排除自身） | "课程名称不能为空""课程名称已存在" |
| 章节名称 | strip 后 1～100 | "章节名称不能为空" |
| 排序序号 | 整数且 1～999 | "排序序号需为 1～999 的整数" |
| 作业名称 | strip 后 1～100 | "作业名称不能为空" |
| 所属课程 | 必须存在 | "请选择有效的课程" |
| 截止时间 | 可解析的日期时间；无时区时按 Asia/Shanghai 解释 | "截止时间格式不正确" |
| 优先级 | 高 / 中 / 低 | "优先级取值不正确" |
| 学习日期 | `YYYY-MM-DD` 且 ≤ 今天 | "学习日期不能晚于今天" |
| 学习时长 | 整数且 1～1440 | "学习时长需为 1～1440 的整数分钟" |
| 资料名称 | strip 后 1～100 | "资料名称不能为空" |
| 网址 | 空或 http(s) + 有效主机 | "网址需以 http:// 或 https:// 开头并包含有效主机" |
| 笔记 | ≤ 5000 | "笔记内容不能超过 5000 字" |
| 标签 | ≤ 100 | "标签不能超过 100 字" |

表单提交失败时：返回原模板、保留已填内容、逐字段显示错误，HTTP 状态保持 200（避免浏览器替换页面）。

### 5.6.1 文件存储、Obsidian 校验与增量迁移（CP5.1）

**存储布局**

- 正式目录 `instance/uploads/`，测试目录默认 `instance/uploads_test/`，可用 `STUDYDESK_UPLOAD_DIR` 覆盖；测试模式禁止指向正式目录。
- 实际路径 `uploads/<YYYY>/<MM>/<32 位随机 hex>.<ext>`；数据库 `file_name` 只保存相对路径。
- 原始文件名去除路径与控制字符后仅用于展示和 `send_file(download_name=...)`。
- 受控访问：下载 / 预览先校验 `kind='file'`，再 `resolve()` 并与上传根目录做包含关系判断，越界一律 404。
- 上传目录不作为静态资源暴露；全局响应头 `X-Content-Type-Options: nosniff`。

**格式校验**

| 类型 | 校验 |
|---|---|
| PDF | 文件头 `%PDF-` |
| DOCX / PPTX / XLSX | ZIP 标识 + 必备 `[Content_Types].xml` 与对应主部件；只用 `namelist()`，不解压 |
| TXT / MD | 前 4 KiB 不含空字节；按 UTF-8 → GB18030 → 替换解码建立正文索引 |

**一致性策略**

1. 批量导入先完成全部文件校验，任一失败则整批不保存。
2. 校验通过后逐个落盘，再在单个事务中写入全部记录；任一步失败都删除本次已写文件。
3. 删除资料：事务内删除记录，提交后尽力删除文件副本；删除失败记录 warning 日志并明确提示，不声称已清理。

**Obsidian 校验**

- `urlsplit` 后要求 scheme=`obsidian`、host=`open`、path ∈ {`""`,`/`}、无 fragment。
- `parse_qsl(strict_parsing=True)` 结果必须恰好是 `vault` 与 `file` 各一次且非空。
- `vault` 禁止 `/`、`\`、`..`、控制字符；`file` 禁止绝对路径、反斜杠、`//`、`..` 段、控制字符。
- 通过后以 `urlencode(..., quote_via=quote, safe="")` 重新拼装并入库：空格 → `%20`、`/` → `%2F`、真实加号 → `%2B`、中文按 UTF-8 百分号编码，模板渲染时再经 Jinja2 转义。

**增量迁移（v0 → v1）**

1. `PRAGMA user_version` 落后时触发；`material` 表不存在（全新库）则直接标记版本。
2. 仅对缺失列执行 `ALTER TABLE ADD COLUMN`，不重建表；`kind` 默认 `link`。
3. 加列前使用 SQLite 在线备份 API 生成 `<db>.pre-cp5.1.bak`（已存在则不覆盖）。
4. 迁移在一个事务内完成；按 `url` 是否为空回填 `note`，其余保持 `link`。
5. 校验字段、行数、最大 id、`sqlite_sequence`、`foreign_key_check`、`integrity_check`；失败回滚。
6. 版本写入后创建 `idx_material_kind` 与唯一索引 `idx_material_file_name`，避免旧库提前执行依赖新列的索引。

**备份与恢复**

- 升级前可手动复制 `instance/studydesk.db`；应用在首次迁移时也会自动生成 `.pre-cp5.1.bak`。
- 恢复：停止应用 → 删除新库 → 将备份重命名为 `studydesk.db` → 重新启动（会再次执行迁移）。
- 备份、上传目录、`*.part` 等已在 `.gitignore` 中排除。

### 5.7 时间与时钟机制

```python
# clock.py（设计示意）
TZ = ZoneInfo("Asia/Shanghai")

class ClockConfigError(RuntimeError):
    pass

def configure(app):
    raw = app.config["NOW_OVERRIDE"]
    if raw and not app.config["TEST_MODE"]:
        app.logger.warning("STUDYDESK_NOW 已忽略：未开启 STUDYDESK_TEST_MODE")
        app.config["NOW_OVERRIDE"] = None
        return
    if raw:
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError as e:
            raise ClockConfigError("STUDYDESK_NOW 格式非法，应为 ISO 8601 且包含时区，如 2026-12-01T20:00:00+08:00") from e
        if dt.tzinfo is None:
            raise ClockConfigError("STUDYDESK_NOW 必须包含时区偏移（如 +08:00）")
        app.config["NOW_OVERRIDE"] = dt.astimezone(TZ)

def now() -> datetime:
    fixed = current_app.config.get("NOW_OVERRIDE")
    return fixed or datetime.now(TZ)

def today():
    return now().date()
```

- `app.py` 启动时捕获 `ClockConfigError`，打印中文原因并 `sys.exit(1)`。
- 所有截止判断、剩余时间、日期校验只调用 `clock.now()` / `clock.today()`，禁止裸用 `datetime.now()`。
- 存储时用 `dt.isoformat(timespec="seconds")`，保留 `+08:00`。
- 用户输入无时区的日期时间，视为 Asia/Shanghai 本地时间再补偏移。

### 5.8 正式库与测试库隔离

```python
def resolve_db_path(app) -> Path:
    raw = app.config.get("DATABASE")
    if not raw:
        filename = "studydesk_test.db" if app.config["TEST_MODE"] else "studydesk.db"
        raw = str(Path(app.instance_path) / filename)
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path(app.root_path) / path
    return path.resolve()

def validate_db_config(app):
    path = resolve_db_path(app)
    prod = (Path(app.root_path) / "instance" / "studydesk.db").resolve()
    if app.config["TEST_MODE"] and path == prod:
        raise ConfigError("测试模式禁止使用正式数据库 instance/studydesk.db")
    return path
```

| 规则 | 说明 |
|---|---|
| 测试模式未指定 `STUDYDESK_DB` 时使用 `instance/studydesk_test.db` | 与 acceptance AC-F02-11 一致，不触碰正式库 |
| 测试模式显式指向正式库时启动失败 | 防止误连；路径比较使用 `resolve()` |
| 路径比较使用 `resolve()` | 防止 `./instance/../instance/studydesk.db` 绕过 |
| 正式模式允许 `STUDYDESK_DB` | 便于临时切换，但不建议 |
| 测试库文件被 `.gitignore` 的 `instance/` 规则覆盖 | 已确认 |
| 种子脚本比应用更严格：必须显式设置 `STUDYDESK_DB` | 见 5.9，避免"默认路径"带来的误操作空间 |

### 5.9 种子脚本设计

```text
scripts/seed_test_data.py
  1. 读取环境变量
  2. 校验：STUDYDESK_TEST_MODE == "1"            → 否则退出码 1，提示"必须开启测试模式"
  3. 校验：STUDYDESK_DB 已设置                    → 否则退出码 1
  4. 校验：resolve(STUDYDESK_DB) != 正式库路径     → 否则退出码 1，提示"禁止操作正式数据库"
  5. 校验：目标文件名以 _test.db 结尾（强制）       → 否则退出码 1
  6. ensure_schema()
  7. 事务内按子表顺序 DELETE：
       study_record → homework → chapter → material → course
  8. 插入基线数据（BASE_NOW = 2026-12-01T20:00:00+08:00）
  9. commit，打印各表条数
```

基线数据（与 acceptance 1.3 完全一致）：

| 对象 | 内容 |
|---|---|
| C1 | 数据结构 / 王老师 |
| C2 | 大学英语 |
| C1 章节 | 第1章（完成）、第2章、第3章 |
| 作业 A/B/C/D | 截止 12-01 22:00 / 11-30 20:00 / 12-06 20:00 / 12-01 18:00（D 已完成） |
| 学习记录 R1 | C1，2026-12-01，60 分钟 |
| 资料 M1/M2 | 见验收 1.3 |

> 脚本只导入数据，不修改任何规则；重复执行先清空业务表，因此结果可重复。

---

## 6. 测试与安全设计

### 6.1 自动化测试分层

| 层级 | 测试对象 | 文件 |
|---|---|---|
| 纯函数 | 状态分类、分钟取整、进度、格式化、URL 校验 | `test_homework_status.py`、`test_progress.py`、`test_clock.py` |
| 路由 | 表单提交、重定向、筛选、404 | `test_*_routes.py` |
| 数据 | 持久化、外键、删除限制 | `test_persistence.py` |
| 安全 | XSS 转义、SQL 注入样例 | `test_security.py` |

### 6.2 测试夹具

```python
# tests/conftest.py（设计示意）
@pytest.fixture
def app(tmp_path):
    db_path = tmp_path / "studydesk_test.db"
    app = create_app({
        "TESTING": True,
        "DATABASE": str(db_path),
        "TEST_MODE": True,
        "NOW_OVERRIDE": datetime(2026, 12, 1, 20, 0, tzinfo=ZoneInfo("Asia/Shanghai")),
    })
    with app.app_context():
        db.ensure_schema(app)
        seed(seed_baseline)          # 复用 scripts 中可导入的种子函数
    yield app

@pytest.fixture
def client(app):
    return app.test_client()
```

- 每个测试使用 `tmp_path` 下的独立数据库，天然隔离。
- 时间通过 `NOW_OVERRIDE` 固定，不在测试中 `sleep`。
- 测试不读取 `STUDYDESK_NOW` 环境变量，避免机器环境干扰。

### 6.3 必测清单

| 类别 | 用例 |
|---|---|
| 状态边界 | 19:59 / 20:00 / 20:01 / 剩余 23h59m / 恰好 24h / 24h+1m / 已完成 |
| 状态筛选 | 全部、未完成、正常、即将截止、已逾期、已完成的数量关系 |
| 进度 | 0/0、1/3=33、2/3=66、2/4=50、3/3=100；增删章节后重算 |
| 课程 | 新增/编辑/删除、重名与必填校验、四类关联阻止删除、不存在 ID 返回 404 |
| 章节 | 新增/编辑/删除、重复序号排序、完成与恢复、完成时间写入 |
| 记录 | 新增校验、改课程后两侧统计、删除后统计、未来日期拒绝、非法时长与课程 |
| 资料 | 关键词命中名称/笔记/标签、课程筛选、组合筛选、URL 七组输入 |
| 关联 | 有关联数据时删除课程被拒绝；删完记录后可删课程 |
| 持久化 | 关闭应用后用同一数据库重新 `create_app`，数据仍在 |
| 安全 | `<script>` 转义、`' OR 1=1 --` 不返回全表、表结构完好 |
| 时钟 | 非测试模式忽略 `STUDYDESK_NOW`；非法值抛 `ClockConfigError` |

### 6.4 回归策略

- 每个 CP 结束前运行 `pytest -q`，要求全绿。
- CP7 再按 `acceptance.md` 手工执行 P0 用例，结果记入汇总表。
- 新增规则时先补测试，再改实现，避免旧行为回退。

### 6.5 安全设计

| 风险 | 对策 |
|---|---|
| SQL 注入 | 全部参数化；LIKE 通配符转义；禁止 f-string 拼 SQL |
| XSS | Jinja2 自动转义；不提供 `|safe`；笔记按纯文本渲染 |
| 敏感信息 | `.env`、`*.db`、`uploads/`、`venv/` 已在 `.gitignore` |
| API 密钥 | 本期不调用 DeepSeek；扩展阶段也必须从环境变量读取 |
| 误删数据 | 课程删除前检查关联；所有删除二次确认；测试库与正式库隔离 |
| CSRF | 所有写操作只接受 POST；`security.py` 使用 session 内随机 Token + `hmac.compare_digest` 校验，Token 缺失或不匹配返回 400 |
| 错误暴露 | 注册 404/500 处理器，生产模式 `debug=False` |

---

## 7. 技术决策与理由

| 决策 | 备选 | 选择理由 |
|---|---|---|
| 原生 `sqlite3` + 手写 SQL | SQLAlchemy ORM | 代码量可控、SQL 透明，便于课程讲解参数化查询；5 张表无需 ORM |
| 应用工厂 | 全局 `app` | 测试时可用不同配置创建实例，天然支持独立测试库 |
| 状态/进度实时计算 | 存 status、progress 字段 | 避免数据不一致，减少更新遗漏；数据量小，性能足够 |
| 时间存 ISO 8601 文本 | 时间戳整数 / UTC | 可直接阅读、天然带偏移；SQLite 无原生时区类型 |
| 状态筛选在 Python 层 | SQL 拼多个时间条件 | 保证首页与列表共用同一判定函数；避免把"24 小时"写成两处 SQL |
| 删除课程前检查 | 级联删除 | 防止误删，符合需求 4.6 |
| 无前端框架 | Vue / React | 页面交互简单，服务端渲染即可，降低维护成本 |
| CSS 变量 | Sass | 无需构建步骤，改主题只改 `:root` |

---

## 8. 风险与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| 时间处理写错（时区/取整） | 状态与统计全错 | 所有判断走 `clock` + `rules`，用固定时间参数化测试 |
| 状态逻辑在两处重复 | 首页与列表不一致 | 只保留 `services/rules.py` 一份，代码审查检查模板中无时间比较 |
| 课程删除限制导致数据堆积 | 无法清理课程 | 提供章节/记录/作业/资料的独立删除，先清理再删课程 |
| 种子脚本误伤正式库 | 数据丢失 | 四重校验：测试模式、显式 `STUDYDESK_DB`、路径 resolve、文件名 `_test.db` |
| 初学者改错 SQL 造成注入 | 安全风险 | 统一 `models.py`，所有参数用占位符，测试含注入样例 |
| 模板中直接算时间 | 规则分散 | 视图层只传已格式化的 `status` / `delta_text` |

---

## 9. 课程知识关联

| 思想 | 在本项目中的落地 | 备注 |
|---|---|---|
| Vibe Coding | 用自然语言描述需求 → 生成代码 → 人工审查与运行验证；每轮指令明确"只改哪些文件" | 不把 AI 输出直接当作完成 |
| Context | `requirements.md` 与 `acceptance.md` 作为唯一事实来源；每轮先读文档再改代码；把规则、编号、字段约束写进上下文 | 避免使用废弃规则 |
| Harness | 项目骨架、`create_app`、测试夹具、种子脚本、统一时钟，构成可重复运行的开发支架 | 让每次改动都能被快速验证 |
| Workflow | CP0～CP8 检查点，每阶段"目标—文件—验收—提交信息"闭环 | 阶段之间不跳步 |
| 评测/测试 | 验收用例编号化 + pytest 自动化；固定时间与独立测试库保证可重复 | P0 全通过才算核心验收通过 |

明确说明：**本项目当前未使用也未声称已实现 RAG、MCP、多智能体或 AI 学习助手**。DeepSeek 学习计划生成属于 P2 扩展，核心验收通过后再评估。

---

## 10. 变更记录

| 版本 | 日期 | 变更内容 |
|---|---|---|
| v1.0 | 2026-11-26 | 初版系统设计方案：架构、数据库、页面、业务规则、测试安全、课程知识关联 |
| v1.1 | 2026-11-26 | CP2 实现决策同步：SECRET_KEY 改为环境变量优先、缺省用 `secrets` 生成一次性随机值；明确测试模式默认测试库与种子脚本必须显式设置 `STUDYDESK_DB`；种子脚本文件名后缀校验改为强制（四重校验） |
| v1.2 | 2026-11-28 | CP3 实现同步：明确课程仅做“新增 + 列表”、首页仅接入作业三区块；补充 CSRF Token 防护设计 |
| v1.3 | 2026-11-28 | CP4 实现同步：补充课程编辑/删除与关联阻止、章节完成切换、统一进度函数、学习记录排序与换课程、首页课程进度区块；更新必测清单 |
| v1.4 | 2026-11-28 | CP5 实现同步：资料列表 / 详情 / 新增 / 编辑 / 删除按已定表结构落地；确认 `course_id` 允许为空（未归类）、网址仅 http(s)+有效主机、笔记纯文本不渲染 Markdown；LIKE 使用 `ESCAPE '\'` 且 `%`/`_` 按字面量匹配；首页“最近资料”仍归 CP6 |
| v1.5 | 2026-11-28 | CP5.1 实现同步：material 增加类型、Obsidian 链接、文件元数据与正文索引；新增文件存储、格式校验、整批回滚、受控下载预览、路径越界防护；Obsidian 严格白名单；`user_version` 增量迁移 + 自动备份 + 完整性与外键校验；列表增加类型筛选与每页 20 条分页 |
| v1.6 | 2026-11-28 | CP6 实现同步：首页新增"最近学习资料"区块（复用 `models.list_materials` 与 `routes.materials.material_view`、类型徽标宏，最多 5 条、无资料独立空态、不展示正文）；首页信息层级按"待处理优先"重排并移除模块开发进度卡；界面移除 CP 阶段标识与"待开发"文案；补充 6 项首页最近资料自动化测试 |
