# CP5 学习资料管理模块 规格

## 1. 目标与范围

将 `/materials` 由占位页升级为可用的学习资料管理模块：列表、新增、详情、编辑、删除（含确认）、课程关联、名称/网址/笔记/标签字段、关键词搜索、课程筛选、组合筛选、持久化。

不做：文件上传、AI 助手、RAG、网页抓取、多用户、云同步、首页"最近资料"（CP6）、Markdown 渲染（需求 F04-07 明确纯文本）。

## 2. 需求依据

- requirements F04-01～F04-08。
- acceptance AC-F04-01～AC-F04-08。
- design 3.2.5（material 表）、5.5（检索 SQL）、5.6（字段校验）。

## 3. 数据与接口决策

数据库不变（不新增字段、不迁移）。

| 路由 | 方法 | 说明 |
|---|---|---|
| `/materials` | GET | 列表 + 搜索 + 课程筛选 + 统计 |
| `/materials/new` | GET/POST | 独立新增页；成功后 302 回列表 |
| `/materials/<id>` | GET | 详情页；不存在 404 |
| `/materials/<id>/edit` | GET/POST | 独立编辑页，回填；成功后 302 回详情 |
| `/materials/<id>/delete` | POST | 仅 POST，`data-confirm` 二次确认；成功后 302 回列表 |

- 所有写操作 `db.transaction()`；所有 POST 校验 `csrf_token`（沿用全局保护）。
- GET 删除不存在该路由 → 405。

## 4. 字段规则（services/validation.py :: validate_material）

| 字段 | 规则 | 错误文案 |
|---|---|---|
| title | strip 后 1～100 | 资料名称不能为空 / 资料名称不能超过 100 个字符 |
| course_id | 可选；非空必须存在 | 请选择有效的课程 |
| url | 可选；非空必须 http/https 且主机非空、不含空白 | 网址需以 http:// 或 https:// 开头并包含有效主机；超长：网址不能超过 500 个字符 |
| note | ≤5000 | 笔记内容不能超过 5000 字 |
| tags | ≤100 | 标签不能超过 100 字 |

返回值统一 `(values, cleaned, errors)`，`cleaned` 仅在校验通过时非 None；路由出错时 HTTP 200 并回填用户输入。

## 5. 检索行为

- 关键词范围：`title`、`note`、`tags`，忽略首尾空格；空关键词不追加条件。
- 转义：`\` → `\\`，`%` → `\%`，`_` → `\_`，用 `ESCAPE '\'`；`like = f"%{kw}%"`，全部参数化。
- 大小写：SQLite `LIKE` 对 ASCII 不敏感（由 `PRAGMA case_sensitive_like` 默认关闭保证），中文按原样匹配。
- 课程参数：空 / `all` / `0` / 非数字 / 不存在的课程 ID → 视为"全部课程"，不报错。
- 排序：`created_at DESC, id DESC`。
- 空态区分：`total_count == 0` → "还没有学习资料"；有数据但无匹配 → "未找到匹配资料" 并保留关键词。

## 6. 安全

- 网址白名单仅 `http` / `https`；`javascript:`、`data:`、`ftp:`、无协议均拒绝。
- 链接渲染 `target="_blank" rel="noopener noreferrer"`。
- 笔记与全部字段一律 Jinja2 自动转义，不使用 `|safe`；不渲染 Markdown；不引入新依赖（requirements.txt 不变）。
- 写操作参数化 SQL；删除仅 POST；删除确认由 `static/js/app.js` 的 `data-confirm` 处理。
- 标签拆分仅用于展示，搜索匹配原始 `tags` 文本。

## 7. 页面

沿用 CP2～CP4 风格：`page-head` + 右上 `＋ 添加资料`、`stat-grid` 统计、`filter-card` 搜索/筛选、`table-card`/`data-table` 列表、`empty-card` 空态、`form-card` 表单、`cell-title`、`link-inline`、`row-actions`、`link-btn`。

列表默认仅展示统计 + 搜索筛选 + 列表，不内嵌新增表单。

## 8. 变更文件

| 文件 | 变更 |
|---|---|
| `models.py` | 新增 material 检索与 CRUD（`_MATERIAL_SELECT`、`escape_like`、`list_materials`、`get_material`、`create_material`、`update_material`、`delete_material`） |
| `services/validation.py` | 新增 `validate_material` |
| `routes/materials.py` | 重写：index/new/create/detail/edit/update/delete |
| `templates/materials/list.html` | 重写为列表页 |
| `templates/materials/form.html` | 新建新增/编辑表单 |
| `templates/materials/detail.html` | 新建详情页 |
| `static/css/app.css` | 追加标签样式与资料笔记展示样式 |
| `tests/test_material_routes.py` | 新建 F04 全部用例 + 安全用例 |
| `tests/test_app.py` | 占位断言改为真实页面断言 |
| `README.md` `docs/design.md` `docs/development_plan.md` | 更新实际开发状态 |

## 9. 验证

- `python -m pytest -q` 全量通过（CP4 基线 157 项 + 本轮新增），测试库隔离、固定时钟。
- 人工验收按 AC-F04-01～08 步骤执行；AC-F04-07 第 3 条首页部分留 CP6（已确认）。

## 10. 需确认

- 规格与用户已下发的 CP5 指令一致，无新增需求变更；实现期间不 commit / push，不进入 CP6。
