# StudyDesk 最终验收记录（CP6）

- 文档版本：v1.1（2026-11-29 补充验收证据）
- 编写日期：2026-11-28，补充日期：2026-11-29
- 验收依据：[acceptance.md](./acceptance.md) v1.4（AC-F01-01～07、AC-F02-01～12、AC-F03-01～10、AC-F04-01～24、AC-F05-01～12，共 65 条，其中 P0 61 条、P1 4 条）
- 关联文档：[requirements.md](./requirements.md)、[design.md](./design.md)、[development_plan.md](./development_plan.md)、[README.md](../README.md)
- 补充验收范围：AC-F05-09 页面性能、AC-F05-10 页面布局、AC-F05-11 全新环境安装、Obsidian URI 编码复核、最终安全与交付检查（详见第 10 节）

---

## 1. 验收方法与状态定义

### 1.1 本轮实际执行内容

| 项目 | 实际执行情况 |
|---|---|
| 自动化测试 | 在项目根目录执行 `.venv\Scripts\python.exe -m pytest -q`，**292 passed**（257.18s），详见 EV-01 |
| 实际服务检查 | 以测试模式 + 独立测试库 `instance/studydesk_cp6_test.db` + 独立上传目录 `instance/uploads_cp6_test` 启动 `app.py`，逐页检查，详见 EV-02、EV-03 |
| 浏览器界面验证 | 使用浏览器自动化打开首页、资料详情、资料列表，完成点击跳转与类型标识核对，详见 EV-04 |
| 人工验收 | **本轮未进行真实人工浏览器逐条操作**，涉及人工判断的项一律标记"待人工验收"，未伪造截图 |

### 1.2 状态取值

| 状态 | 含义 |
|---|---|
| 自动化通过 · 待人工验收 | 已有自动化测试覆盖并通过，但尚未由本人在真实浏览器按 acceptance.md 步骤逐条操作 |
| 自动化通过（人工同项已浏览器抽查） | 自动化通过，且本轮浏览器验证覆盖了该条的展示或跳转部分 |
| 待人工验收 | 该项依赖人工判断（性能、布局、代码审查、Git 审查等），本轮未实际操作 |

### 1.3 证据编号

| 证据编号 | 内容 | 位置 / 说明 |
|---|---|---|
| EV-01 | 全量 pytest 结果：`292 passed in 257.18s`（2026-11-28）、`292 passed in 97.22s`（2026-11-29 复跑） | 命令 `.venv\Scripts\python.exe -m pytest -q` |
| EV-02 | 实际服务启动信息：测试模式、数据库 `instance\studydesk_cp6_test.db`、上传目录 `instance\uploads_cp6_test`、当前时间 2026-12-01 20:00 | 终端输出（见第 3 节） |
| EV-03 | HTTP 逐页检查：`/`、`/homework`、`/courses`、`/materials`、`/materials/1`、`/materials/2`、`/materials/import` 全部 200，关键字全部命中；`/not-exist` 返回 404 中文页 | PowerShell `Invoke-WebRequest` 输出 |
| EV-04 | 浏览器截图 3 张：工作台首页、资料详情 `/materials/2`、资料列表 `/materials` | `C:\Users\Lenovo\.trae-cn\trae-browser-screenshots\6b0700f9081f05b8a8523e83\` 下 `shot-20261128-154037`（首页）、`shot-20261128-154044`（详情）、`shot-20261128-154053`（列表） |
| EV-05 | Git 跟踪文件审查：`git ls-files` 无 `instance/`、`.env`、`uploads/`、`__pycache__`、`.venv`；`git check-ignore -v instance/studydesk_test.db` 命中 `.gitignore:21:instance/` | 2026-11-28 执行 |
| EV-06 | 密钥扫描：仓库内 `sk-…`、`api_key=…`、`API_KEY=…` 均无命中；`.env.example` 仅占位 | 正则扫描 + 人工查看 |
| EV-07 | 首页最近资料专项测试：`test_dashboard_recent_materials_baseline`、`_limit_and_order`、`_tie_break_by_id`、`_empty_state`、`_reflect_crud`、`test_dashboard_has_no_stage_markers` 全部通过 | 含在 EV-01 内 |
| EV-PENDING | 人工截图与逐条操作记录 | **待补充**（本轮未人工操作） |
| EV-08 | 页面性能实测：`/`、`/homework`、`/courses`、`/materials`（含 28 条资料的分页页）各 10 次 HTTP 耗时 | 见第 10.1 节；数据量为基线 2 课程 / 3 章节 / 4 作业 / 1 记录，资料扩至 28 条以覆盖分页 |
| EV-09 | 布局截图 10 张：1280×720 与 1920×1080 各 5 页（首页、作业、进度、资料第 1 页、资料第 2 页） | `docs/evidence/1280x720-*.png`、`docs/evidence/1920x1080-*.png`，见第 10.2 节 |
| EV-10 | 全新虚拟环境安装与启动记录：Python 3.15.2、`pip install -r requirements.txt` 退出码 0、`init_db.py` / `seed_test_data.py` / `app.py` 均成功、6 个页面 200、冒烟 16 passed | 临时目录 `%TEMP%\studydesk_fresh_20261129003857`（未使用正式库与正式上传目录），见第 10.3 节 |
| EV-11 | Obsidian URI 编码实测：6 类输入在数据库与详情页 href 中的实际编码结果 | 临时数据库，见第 10.4 节 |
| EV-12 | 最终安全与交付检查：正式库 SHA256、`.gitignore`、`git ls-files`、占位文案与 `\|safe` 扫描 | 见第 10.5 节 |

> 说明：EV-04 为浏览器自动化截图，属于"界面自动验证"，不等同于本人人工验收，因此不将相关条目直接判为人工 PASS。

---

## 2. F01 工作台首页

### AC-F01-01 未完成作业数量正确
- 优先级：P0
- 功能名称：首页未完成作业统计与列表口径一致
- 测试操作：首页读取"未完成作业"数字 → 作业列表按"未完成"逐条清点 → 将作业 C 标记完成后再看首页
- 预期结果：首次 3；与列表一致；标记后 2 且无需重启；页面无写死数字
- 对应自动化测试：`test_dashboard_homework_summary`、`test_dashboard_updates_after_complete`、`test_dashboard_shows_real_counts`
- 实际测试结果：自动化通过（首页 3、列表 3；完成后 2）
- 人工验收方法：按 acceptance.md 1.3 重置基线后，首页与 `/homework?status=incomplete` 对照清点，再点击作业 C 的完成按钮
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-03；人工记录 EV-PENDING

### AC-F01-02 24 小时内即将截止列表正确
- 优先级：P0
- 功能名称：即将截止区块内容与剩余时长
- 测试操作：打开首页查看"24 小时内即将截止"，核对名称、课程、截止时间、剩余时间
- 预期结果：仅含《实验报告1》；课程"数据结构"；截止 2026-12-01 22:00；剩余"2 小时"
- 对应自动化测试：`test_dashboard_due_soon_and_overdue_lists`、`test_dashboard_and_list_use_same_delta_text`
- 实际测试结果：自动化通过（仅 A，剩余 2 小时）
- 人工验收方法：固定时间模式启动，肉眼核对区块条目与时长文案
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-03；人工记录 EV-PENDING

### AC-F01-03 逾期列表正确且排除已完成
- 优先级：P0
- 功能名称：逾期区块与已完成排除
- 测试操作：查看"已逾期"区块，确认作业 D 是否出现
- 预期结果：仅含《习题3》；逾期"1 天"；已完成的 D 不出现在任何截止警告区块
- 对应自动化测试：`test_dashboard_due_soon_and_overdue_lists`、`test_completed_homework_shows_no_deadline_warning`
- 实际测试结果：自动化通过（仅 B，逾期 1 天，D 不出现）
- 人工验收方法：固定时间模式启动后核对首页逾期区块
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-04（首页截图可见"逾期 1 天"）；人工记录 EV-PENDING

### AC-F01-04 课程进度展示正确
- 优先级：P0
- 功能名称：首页课程学习进度
- 测试操作：查看 C1/C2 进度 → 将 C1 第 2 章标记完成 → 刷新首页
- 预期结果：C1 1/3 33%，C2 0% 且提示"尚未添加章节"；操作后 C1 2/3 **66%**；进度条宽度一致
- 对应自动化测试：`test_dashboard_course_progress`、`test_dashboard_course_progress_updates`、`test_full_progress_flow_matches_acceptance`
- 实际测试结果：自动化通过（33%→66%，向下取整）
- 人工验收方法：首页与课程详情对照百分比与进度条宽度
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-04（首页截图可见 33% / 0%）；人工记录 EV-PENDING

### AC-F01-05 最近资料默认展示 5 条
- 优先级：P1
- 功能名称：首页"最近学习资料"数量、排序与类型标识
- 测试操作：基线 2 条资料外再新增资料至 6 条 → 打开首页"最近学习资料" → 与资料列表创建时间对照
- 预期结果：最多 5 条；最新在前，创建时间相同则 ID 大者在前；最旧一条不出现
- 对应自动化测试：`test_dashboard_recent_materials_limit_and_order`、`test_dashboard_recent_materials_tie_break_by_id`、`test_dashboard_recent_materials_baseline`
- 实际测试结果：自动化通过（6 条数据仅显示最新 5 条，倒序正确；同刻数据按 ID 倒序）
- 人工验收方法：新增至 6 条后在首页与 `/materials` 首列比对顺序与条数
- 当前验收状态：自动化通过（浏览器已抽查区块渲染、类型标识与点击跳转；"6 条只显示 5 条"仍待人工）
- 证据编号：EV-01、EV-04、EV-07；人工记录 EV-PENDING

### AC-F01-06 空数据状态
- 优先级：P0
- 功能名称：首页空状态与 0 值展示
- 测试操作：使用空测试数据库打开首页
- 预期结果：各区块中文空文案；无报错/500/空白/`None`/`[]`；统计数字显示 0
- 对应自动化测试：`test_empty_dashboard_counts_zero`、`test_empty_dashboard_homework_states`、`test_dashboard_recent_materials_empty_state`
- 实际测试结果：自动化通过（8 个统计位均显示 0；最近资料显示"还没有学习资料"）
- 人工验收方法：删除或新建空测试库启动后逐区块查看
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-07；人工记录 EV-PENDING

### AC-F01-07 首页数据实时更新
- 优先级：P0
- 功能名称：首页联动（新增 / 编辑 / 删除后即时反映）
- 测试操作：记录未完成数 → 新增"当前 + 1 小时"作业 → 仅刷新首页；另新增 / 编辑 / 删除资料后刷新首页
- 预期结果：未完成数 +1 且出现在"即将截止"；资料区块随增删改同步变化；无缓存滞后
- 对应自动化测试：`test_dashboard_updates_after_complete`、`test_create_homework`、`test_dashboard_recent_materials_reflect_crud`
- 实际测试结果：自动化通过（作业与资料增删改后首页立即变化）
- 人工验收方法：页面操作后仅按 F5，不重启应用
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-07；人工记录 EV-PENDING

---

## 3. F02 作业管理

### AC-F02-01 新增作业成功并入库
- 优先级：P0
- 功能名称：作业新增与持久化
- 测试操作：新增作业（名称 / 课程 / 截止 / 优先级 / 备注）→ 刷新 → 重启应用 → 查数据库
- 预期结果：提交成功回列表并提示；字段与输入一致；重启后仍在；数据库可还原时间
- 对应自动化测试：`test_create_homework`、`test_persistence_across_app_restart`
- 实际测试结果：自动化通过
- 人工验收方法：界面新增后重启应用复查列表
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-02 必填校验
- 优先级：P0
- 功能名称：作业必填字段校验
- 测试操作：名称空 / 名称仅空格 / 不选课程 / 截止为空，逐项提交
- 预期结果：四次均不写库；停留表单并保留其他字段；错误提示指向具体字段
- 对应自动化测试：`test_create_validation`（参数化 4 组）
- 实际测试结果：自动化通过
- 人工验收方法：逐项提交并核对条数与提示文案
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-03 编辑作业
- 优先级：P0
- 功能名称：作业编辑与回填
- 测试操作：编辑作业 A，查看回填 → 改名与优先级 → 保存 → 再次进入编辑
- 预期结果：回填全部字段且时间为 `YYYY-MM-DD HH:MM`；保存后新值生效；再次进入为修改后内容
- 对应自动化测试：`test_edit_form_prefilled`、`test_edit_homework`
- 实际测试结果：自动化通过
- 人工验收方法：界面编辑并二次进入核对
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-04 删除需确认
- 优先级：P0
- 功能名称：作业删除二次确认
- 测试操作：删除作业 C → 确认框取消 → 再次删除并确认
- 预期结果：确认提示含作业名称；取消后仍存在；确认后消失且刷新不再出现
- 对应自动化测试：`test_delete_requires_post`、`test_delete_confirm_contains_title`
- 实际测试结果：自动化通过（仅 POST 可删除，确认文案含名称）
- 人工验收方法：界面点击删除并分别选择取消 / 确定
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-05 完成状态切换与统计联动
- 优先级：P0
- 功能名称：完成状态切换与首页联动
- 测试操作：标记作业 B 完成 → 查看列表样式与首页 → 取消完成
- 预期结果：完成后无逾期样式；首页未完成 3→2，逾期不含 B；取消后恢复
- 对应自动化测试：`test_toggle_done_and_back`、`test_completed_homework_shows_no_deadline_warning`、`test_dashboard_updates_after_complete`
- 实际测试结果：自动化通过
- 人工验收方法：界面切换后对比首页与列表
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-06 状态判定边界（固定时间）
- 优先级：P0
- 功能名称：七种截止边界判定
- 测试操作：固定时间 2026-12-01 20:00，分别创建 a～g 七种截止时间作业
- 预期结果：a 逾期、b 逾期、c 即将截止、d 即将截止、e 即将截止、f 正常、g 已完成无警告
- 对应自动化测试：`test_classify_boundaries`、`test_completed_takes_priority_over_overdue`、`test_delta_text`
- 实际测试结果：自动化通过（含恰好到期与恰好 24 小时）
- 人工验收方法：按 acceptance.md 表格逐条创建并观察颜色 / 标签
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-07 按截止时间排序
- 优先级：P0
- 功能名称：列表截止时间升降序
- 测试操作：默认查看顺序 → 切换降序 → 刷新
- 预期结果：升序 B→D→A→C；降序相反；刷新后顺序稳定或明确体现当前排序
- 对应自动化测试：`test_list_default_ascending_order`、`test_list_descending_order`
- 实际测试结果：自动化通过
- 人工验收方法：界面切换排序并刷新
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-08 非法时间输入
- 优先级：P0
- 功能名称：非法截止时间拒绝
- 测试操作：提交 `2026-13-45`、`abc`、空值
- 预期结果：均被阻止不写库；中文提示；无 500 与堆栈
- 对应自动化测试：`test_create_validation`（非法 due_at 参数组）
- 实际测试结果：自动化通过
- 人工验收方法：界面逐项提交非法值
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-09 按状态筛选
- 优先级：P0
- 功能名称：六种状态筛选
- 测试操作：依次筛选全部 / 未完成 / 正常 / 即将截止 / 已逾期 / 已完成
- 预期结果：4 / 3 / 1 / 1 / 1 / 1；未完成 = 三者之和；与首页一致；筛选状态在 URL 体现
- 对应自动化测试：`test_status_filter`、`test_invalid_query_params_fallback`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐个筛选并清点
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-10 剩余与逾期时长显示精度
- 优先级：P0
- 功能名称：统一时长文案
- 测试操作：创建剩余 90 分钟、逾期 1410 分钟、剩余 1500 分钟、恰好到期四类作业
- 预期结果："1 小时 30 分钟"、"23 小时 30 分钟"、"1 天 1 小时"、"逾期 0 分钟"；首页与列表一致
- 对应自动化测试：`test_format_minutes`、`test_delta_text`、`test_delta_text_consistent_between_list_and_dashboard`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐条对照文案
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F02-11 时区一致性与时间基准
- 优先级：P0
- 功能名称：统一时钟与测试模式规则
- 测试操作：检查时间调用点；测试模式合法 / 缺省 / 非法时间启动；非测试模式设置模拟时间；查存储值
- 预期结果：无裸调用系统时间；固定时间生效；非法格式启动失败退出码非 0；非测试模式忽略并告警；存储带 `+08:00`
- 对应自动化测试：`test_fixed_now`、`test_invalid_now_stops_startup`、`test_now_without_timezone_is_rejected`、`test_non_test_mode_ignores_now`、`test_test_mode_without_now_uses_real_time`、`test_to_iso_keeps_offset`
- 实际测试结果：自动化通过
- 人工验收方法：按步骤设置环境变量启动 / 停止观察输出
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-02（启动输出显示测试模式与固定时间）；人工记录 EV-PENDING

### AC-F02-12 按课程筛选作业
- 优先级：P1
- 功能名称：作业按课程筛选
- 测试操作：筛选"数据结构"→"大学英语"→清空
- 预期结果：2 条（A、B）→ 2 条（C、D）→ 恢复 4 条
- 对应自动化测试：`test_course_filter`、`test_course_filter_without_homework_shows_filtered_empty`
- 实际测试结果：自动化通过
- 人工验收方法：界面切换课程筛选
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

---

## 4. F03 学习进度管理

### AC-F03-01 课程增删改与重名阻止
- 优先级：P0
- 功能名称：课程 CRUD 与重名校验
- 测试操作：新增"操作系统"→ 编辑教师 → 新增同名带空格课程 → 原名保存 → 删除无关联课程
- 预期结果：均按预期保存 / 阻止；重名提示"课程名称已存在"；与自身同名可保存；无关联课程删除成功
- 对应自动化测试：`test_create_course`、`test_duplicate_course_name_blocked`、`test_edit_course`、`test_edit_course_keeps_own_name`、`test_edit_course_duplicate_other_name_blocked`、`test_delete_course_without_relations`、`test_course_name_required`
- 实际测试结果：自动化通过
- 人工验收方法：界面重复上述五步
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-02 章节管理与进度计算
- 优先级：P0
- 功能名称：章节增删与进度百分比
- 测试操作：完成第 2 章 → 新增第 4 章 → 删除第 1 章 → 全部完成
- 预期结果：33% → 66% → 50% → 33% → 100%；首页同步；进度条宽度一致
- 对应自动化测试：`test_toggle_chapter_and_completed_at`、`test_add_chapter`、`test_delete_chapter_recalculates_progress`、`test_full_progress_flow_matches_acceptance`
- 实际测试结果：自动化通过
- 人工验收方法：界面操作四步并对照首页进度
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-03 零章节课程
- 优先级：P0
- 功能名称：零章节进度与提示
- 测试操作：新建课程不加章节，查看课程卡片与首页
- 预期结果：0% 无异常；显示"尚未添加章节"
- 对应自动化测试：`test_zero_chapter_course`、`test_empty_course_page`
- 实际测试结果：自动化通过
- 人工验收方法：界面新建空课程查看
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-04（首页 C2 显示"尚未添加章节"）；人工记录 EV-PENDING

### AC-F03-04 新增学习记录与校验
- 优先级：P0
- 功能名称：学习记录新增与范围校验
- 测试操作：新增合法记录 → 时长 0 → 1441 → 未来日期 → `abc` → 过去日期
- 预期结果：合法保存并计入累计；非法四项被拒并提示；条数不变；过去日期允许
- 对应自动化测试：`test_add_record_and_stats`、`test_add_record_validation`、`test_past_date_allowed`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐项提交
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-05 历史记录与累计统计
- 优先级：P0
- 功能名称：记录倒序与累计时长
- 测试操作：新增多条不同日期记录，查看历史列表与累计值
- 预期结果：按日期倒序；累计分钟与条数实时正确；时长按统一格式展示
- 对应自动化测试：`test_record_order_and_cumulative_stats`
- 实际测试结果：自动化通过
- 人工验收方法：界面新增两条记录后核对
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-06 章节序号重复时的排序
- 优先级：P0
- 功能名称：章节排序稳定性
- 测试操作：为同一课程添加序号相同的多个章节
- 预期结果：按"序号升序 → ID 升序"；进度不受序号影响
- 对应自动化测试：`test_chapter_order_with_duplicate_sort`
- 实际测试结果：自动化通过
- 人工验收方法：界面添加同序号章节观察顺序
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-07 编辑学习记录（含更换课程）
- 优先级：P0
- 功能名称：记录编辑与换课程重算
- 测试操作：编辑记录改日期 / 时长 / 心得；再改所属课程
- 预期结果：字段更新；两门课程统计同步重算；章节进度不受影响
- 对应自动化测试：`test_edit_record_and_change_course`、`test_edit_record_invalid_course_and_duration`
- 实际测试结果：自动化通过
- 人工验收方法：界面编辑后对比两门课程累计
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-08 删除学习记录
- 优先级：P0
- 功能名称：记录删除与统计重算
- 测试操作：删除一条记录并确认
- 预期结果：二次确认；删除后累计与条数重算
- 对应自动化测试：`test_delete_record_and_stats`
- 实际测试结果：自动化通过
- 人工验收方法：界面删除后查看累计值
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-09 删除记录后解除课程删除阻塞
- 优先级：P0
- 功能名称：记录删除后课程可删
- 测试操作：删除某课程最后一条学习记录 → 再删除该课程
- 预期结果：记录删除成功后课程删除不再被记录阻塞
- 对应自动化测试：`test_delete_record_unblocks_course_deletion`
- 实际测试结果：自动化通过
- 人工验收方法：界面顺序删除并观察提示
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F03-10 有关联数据时阻止删除课程
- 优先级：P0
- 功能名称：课程删除保护
- 测试操作：对含作业 / 章节 / 记录 / 资料的课程执行删除
- 预期结果：拒绝删除并提示"请先处理关联数据"，说明关联类别与数量；数据不变
- 对应自动化测试：`test_delete_course_with_relations_blocked`、`test_course_with_relations_cannot_be_deleted`、`test_course_with_materials_cannot_be_deleted`
- 实际测试结果：自动化通过
- 人工验收方法：界面删除含关联数据课程并阅读提示
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

---

## 5. F04 学习资料管理

### AC-F04-01 新增资料
- 优先级：P0
- 功能名称：资料新增与标签拆分
- 测试操作：新增"Flask 官方教程"（课程 / 网址 / 笔记 / 标签 `Flask,后端`）→ 查看列表
- 预期结果：保存成功；标签拆为两个；`#` 原样保留
- 对应自动化测试：`test_create_material_valid`、`test_materials_index_lists_baseline`、`test_create_material_length_boundaries_accepted`
- 实际测试结果：自动化通过
- 人工验收方法：界面新增后查看列表与详情
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-02 URL 格式与主机校验
- 优先级：P0
- 功能名称：网页链接校验
- 测试操作：依次提交 7 种网址（无协议、ftp、javascript、`http://`、`https:///path`、空白主机、合法 https）
- 预期结果：前 6 项拒绝并提示；第 7 项成功；无 500
- 对应自动化测试：`test_url_rejects_unsafe_values`、`test_url_accepts_https_example`、`test_url_length_limit`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐项提交
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-03 链接打开方式
- 优先级：P0
- 功能名称：外链新标签打开
- 测试操作：列表点击 M1 链接
- 预期结果：新标签打开；当前页保持
- 对应自动化测试：`test_external_link_opens_in_new_tab`
- 实际测试结果：自动化通过（`target="_blank"` + `rel="noopener noreferrer"`）
- 人工验收方法：真实浏览器点击并观察标签页
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-04 关键词搜索
- 优先级：P0
- 功能名称：关键词搜索范围与空结果
- 测试操作：搜索 `Flask`、`abandon`、`英语`、`zzzz`
- 预期结果：分别命中 M1、M2、M2；无结果显示"未找到匹配资料"；搜索框保留关键词
- 对应自动化测试：`test_keyword_search_fields`、`test_keyword_search_case_insensitive_for_ascii`、`test_keyword_no_result_keeps_keyword`、`test_like_wildcards_are_literal`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐个关键词搜索
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-05 课程筛选
- 优先级：P0
- 功能名称：资料按课程筛选
- 测试操作：筛选 C2 → C1 → 清空
- 预期结果：C2 仅 M2；C1 仅 M1；清空恢复全部
- 对应自动化测试：`test_course_filter`、`test_invalid_course_param_ignored`
- 实际测试结果：自动化通过
- 人工验收方法：界面切换课程下拉
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-06 关键词与课程组合筛选
- 优先级：P1
- 功能名称：组合筛选
- 测试操作：课程 C2 + 关键词 `Flask`
- 预期结果：结果为空并提示；清空关键词后恢复 M2
- 对应自动化测试：`test_combined_keyword_and_course_filter`
- 实际测试结果：自动化通过
- 人工验收方法：界面组合条件筛选
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-07 编辑与删除资料
- 优先级：P0
- 功能名称：资料编辑、删除与首页联动
- 测试操作：编辑 M2 名称 → 删除 M1 并确认 → 回首页查看最近资料
- 预期结果：名称更新其余不变；删除二次确认；首页"最近资料"不再包含 M1
- 对应自动化测试：`test_edit_form_prefilled_and_update_keeps_other_fields`、`test_delete_material`、`test_delete_confirm_prompt_present`、`test_dashboard_recent_materials_reflect_crud`
- 实际测试结果：自动化通过（第 3 条首页断言已由本轮新增用例覆盖）
- 人工验收方法：界面编辑、删除后返回首页核对
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-07；人工记录 EV-PENDING

### AC-F04-08 笔记纯文本与安全显示
- 优先级：P0
- 功能名称：笔记 XSS 防护与纯文本展示
- 测试操作：笔记填写 `<script>alert('x')</script>`、`**粗体**`、`# 标题` → 列表与详情查看 → 查看源码
- 预期结果：不弹窗；原样显示；不渲染 Markdown；源码为转义实体
- 对应自动化测试：`test_note_is_plain_text_and_escaped`
- 实际测试结果：自动化通过
- 人工验收方法：真实浏览器输入后观察是否弹窗
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-09 类型体系与旧数据兼容
- 优先级：P0
- 功能名称：四类资料与旧数据归类
- 测试操作：列表查看 M1/M2 类型 → 打开详情 → 打开编辑页
- 预期结果：M1"网页链接"、M2"纯文本笔记"且旧字段不变；详情显示类型；编辑页类型只读并提示"资料类型创建后不可更改"
- 对应自动化测试：`test_legacy_database_migrates_without_data_loss`、`test_list_shows_type_badges`、`test_obsidian_edit_keeps_type`
- 实际测试结果：自动化通过
- 人工验收方法：用 CP5 旧库副本启动后对照
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-04（列表与详情类型标识）；人工记录 EV-PENDING

### AC-F04-10 单文件上传
- 优先级：P0
- 功能名称：单文件导入
- 测试操作：批量导入页选择 1 个 PDF + 课程 + 标签提交
- 预期结果：成功新增 1 条；名称取文件名；标签课程正确；详情有下载与预览
- 对应自动化测试：`test_upload_single_pdf`
- 实际测试结果：自动化通过
- 人工验收方法：界面真实上传一个 PDF
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-11 批量上传与整批回滚
- 优先级：P0
- 功能名称：批量导入与失败整批回滚
- 测试操作：一次上传 PDF/TXT/DOCX → 再上传含 `.exe` 的一批
- 预期结果：第一批 3 条；第二批列出失败文件、整批不保存、条数与上传目录不变
- 对应自动化测试：`test_batch_upload_three_files`、`test_unsupported_type_rejects_whole_batch`、`test_database_failure_cleans_saved_files`
- 实际测试结果：自动化通过
- 人工验收方法：界面两批上传并核对条数与目录
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-12 文件类型与格式拒绝
- 优先级：P0
- 功能名称：扩展名白名单与格式签名校验
- 测试操作：提交 `.exe`、`.html`、`.svg`、伪 PDF、普通 ZIP 冒充 DOCX、含空字节 TXT 及合法 Office 文件
- 预期结果：非法文件全部拒绝且不写库不落盘；合法 DOCX/PPTX/XLSX 可上传；无 500
- 对应自动化测试：`test_script_and_html_files_rejected`、`test_content_signature_checks`、`test_valid_office_variants_accepted`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐个上传非法文件
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-13 大小与数量限制
- 优先级：P0
- 功能名称：文件大小、数量与请求体限制
- 测试操作：上传超 50 MiB 文件、一次 11 个文件、总大小超 100 MiB 请求
- 预期结果：分别提示单文件上限、"一次最多导入 10 个文件"、413 中文页；均不写库
- 对应自动化测试：`test_file_size_limit_uses_configuration`、`test_import_file_count_limit`、`test_request_body_limit_returns_413`、`test_database_constraint_matches_config`
- 实际测试结果：自动化通过
- 人工验收方法：界面构造超限文件上传
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-14 重复文件名不覆盖
- 优先级：P0
- 功能名称：同名文件独立存储
- 测试操作：两次上传同名不同内容文件
- 预期结果：两条记录、两个系统文件名、内容各自独立
- 对应自动化测试：`test_duplicate_names_get_distinct_storage`
- 实际测试结果：自动化通过
- 人工验收方法：界面两次上传同名文件并分别下载核对
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-15 PDF 预览与下载
- 优先级：P0
- 功能名称：PDF 内联预览与附件下载
- 测试操作：打开 PDF 资料"预览"与"下载"
- 预期结果：预览 `inline`、下载 `attachment` 且文件名为原始名；响应带 `nosniff`
- 对应自动化测试：`test_pdf_preview_and_download`
- 实际测试结果：自动化通过
- 人工验收方法：浏览器打开预览与下载并查看响应头
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-16 Office 仅下载
- 优先级：P0
- 功能名称：Office 文件仅下载
- 测试操作：打开 DOCX/PPTX/XLSX 的预览入口与下载
- 预期结果：预览不存在或 404；下载内容与上传一致
- 对应自动化测试：`test_office_only_download`
- 实际测试结果：自动化通过
- 人工验收方法：界面确认无预览按钮并下载核对
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-17 TXT / Markdown 预览与正文检索
- 优先级：P0
- 功能名称：文本预览、正文索引与截断提示
- 测试操作：上传含脚本与独有词的 Markdown → 预览 → 搜索该词；再上传超 100,000 字符文件
- 预期结果：预览转义纯文本；搜索命中；超限仅索引前 100,000 字符且页面提示
- 对应自动化测试：`test_text_preview_escaped_and_body_search`、`test_markdown_keeps_full_copy_but_index_truncated`
- 实际测试结果：自动化通过
- 人工验收方法：界面预览与搜索，查看截断提示
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-18 Obsidian 合法链接
- 优先级：P0
- 功能名称：Obsidian 链接保存、规范化与入口
- 测试操作：新增 Obsidian 资料，链接 `obsidian://open?vault=MyVault&file=AI%2FAgent.md`，保存并打开详情
- 预期结果：保存成功并标记类型；详情提供"在 Obsidian 中打开"；说明仅为引用不改 Vault
- 对应自动化测试：`test_valid_obsidian_link_saved_and_linked`、`test_obsidian_link_is_rebuilt_canonically`、`test_obsidian_encoding_matches_spec`、`test_obsidian_href_in_list_and_detail`
- 实际测试结果：自动化通过；并已用临时数据库实测 6 类链接（空格 Vault、空格笔记、中文、中文多级目录、真实加号、旧 `+` 链接），数据库保存值与详情页 href 中空格均为 `%20`、目录分隔为 `%2F`、真实加号为 `%2B`，旧 `+` 链接重新保存后修复为 `%20`（EV-11）。真实 Obsidian 应用跳转仍未由本人操作
- 人工验收方法：在真实 Obsidian 应用中点击"在 Obsidian 中打开"验证跳转
- 当前验收状态：编码实测通过 · 真实应用跳转待人工验收
- 证据编号：EV-01、EV-11；应用跳转 EV-PENDING

### AC-F04-19 Obsidian 非法链接拒绝
- 优先级：P0
- 功能名称：Obsidian 协议与参数白名单
- 测试操作：依次提交 `obsidian://new`、缺 `file`、重复 `vault`、`x-success`、`../x.md`、`/etc/passwd`、`#fragment`、`javascript:`、`https://example.com`
- 预期结果：全部拒绝并提示统一文案；不写库；已有资料链接不变
- 对应自动化测试：`test_invalid_obsidian_links_rejected`、`test_obsidian_link_required`、`test_obsidian_edit_rejects_unsafe_link`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐条提交
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-20 类型筛选与组合筛选
- 优先级：P0
- 功能名称：类型筛选、组合与非法参数
- 测试操作：筛选各类型 → 叠加课程与关键词 → 传非法类型参数
- 预期结果：类型过滤正确；组合生效；无匹配显示提示；非法类型按"全部"处理
- 对应自动化测试：`test_type_filter`、`test_type_filter_combines_with_course_and_keyword`
- 实际测试结果：自动化通过
- 人工验收方法：界面逐项筛选
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-21 分页与条件保持
- 优先级：P0
- 功能名称：20 条分页、条件保持与越界回落
- 测试操作：准备 21 条以上资料 → 带条件翻到第 2 页 → 访问越界页码
- 预期结果：首页 20 条并显示页码总数；翻页保留条件且排序稳定；越界回落最后一页
- 对应自动化测试：`test_pagination_default_page_size`、`test_pagination_keeps_search_and_filters`、`test_pagination_page_out_of_range_clamped`
- 实际测试结果：自动化通过
- 人工验收方法：界面构造 21 条数据后翻页
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-22 删除资料与源文件保护
- 优先级：P0
- 功能名称：删除副本与保护用户源文件
- 测试操作：删除文件类资料（确认）→ 检查存储目录与电脑原文件 → 删除 Obsidian 资料
- 预期结果：记录与副本删除；源文件与 Vault 笔记不受影响；Obsidian 仅移除引用
- 对应自动化测试：`test_delete_removes_copy_but_not_source`、`test_delete_cleanup_failure_reports_warning`
- 实际测试结果：自动化通过（清理失败时明确提示，不谎称成功）
- 人工验收方法：界面删除后检查本机文件与 Vault
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-23 目录穿越与越权访问
- 优先级：P0
- 功能名称：路径越界与非文件类型访问防护
- 测试操作：构造 `../` 路径下载、请求非 file 类型下载 / 预览、请求不存在 ID
- 预期结果：一律 404；不返回目录外内容；无 500 与堆栈
- 对应自动化测试：`test_download_rejects_traversal`、`test_non_file_material_has_no_download`、`test_detail_unknown_id_404`
- 实际测试结果：自动化通过
- 人工验收方法：浏览器手动拼 URL 观察 404
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F04-24 无损迁移与上传目录隔离
- 优先级：P0
- 功能名称：增量迁移、备份与目录隔离
- 测试操作：旧库启动 → 重复启动 → 检查备份与 `user_version` / `integrity_check` / `foreign_key_check` → 测试模式上传
- 预期结果：数据一致且未重建表；仅首次备份；版本 1、完整性 ok、外键无异常；测试上传不写正式目录
- 对应自动化测试：`test_legacy_database_migrates_without_data_loss`、`test_migration_creates_backup_of_old_database`、`test_migration_is_idempotent_and_keeps_new_kinds`、`test_migration_does_not_touch_production_database`、`test_upload_directory_is_isolated`、`test_test_mode_refuses_production_upload_dir`
- 实际测试结果：自动化通过（全部在 `tmp_path` 临时库执行）
- 人工验收方法：用旧库副本启动一次并核对备份文件与 PRAGMA 输出
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-02（独立测试库与上传目录）；人工记录 EV-PENDING

---

## 6. F05 数据持久化、校验与工程检查

### AC-F05-01 重启后业务数据保留
- 优先级：P0
- 功能名称：SQLite 持久化
- 测试操作：记录条数 / 统计 / 进度 → 停止应用 → 重启刷新
- 预期结果：全部一致；无"表不存在"；无需重新初始化
- 对应自动化测试：`test_persistence_across_app_restart`、`test_material_persists_across_app_restart`、`test_uploaded_file_persists_across_restart`、`test_record_persistence`
- 实际测试结果：自动化通过
- 人工验收方法：界面新增数据后 Ctrl+C 停止并重启核对
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F05-02 首页与列表页口径一致
- 优先级：P0
- 功能名称：统计口径一致性
- 测试操作：核对首页未完成 / 逾期 / 即将截止与作业列表筛选结果
- 预期结果：三组数字逐一对齐（3 / 1 / 1）
- 对应自动化测试：`test_dashboard_homework_summary`、`test_dashboard_and_list_use_same_delta_text`、`test_delta_text_consistent_between_list_and_dashboard`
- 实际测试结果：自动化通过
- 人工验收方法：首页与列表页并列对照
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-03；人工记录 EV-PENDING

### AC-F05-03 中文与特殊字符
- 优先级：P0
- 功能名称：中文与特殊字符存取
- 测试操作：录入 `数据结构·第3章 <测试> & "引号"` → 保存 → 查看 → 重启复查
- 预期结果：原样显示无乱码；`<测试>` 转义；重启后不变
- 对应自动化测试：`test_special_characters_and_sql_injection`、`test_course_name_xss_escaped`、`test_chapter_title_xss_escaped`、`test_note_is_plain_text_and_escaped`
- 实际测试结果：自动化通过
- 人工验收方法：界面录入特殊字符并查看源码
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F05-04 异常访问不崩溃
- 优先级：P0
- 功能名称：404 / 500 友好页面
- 测试操作：访问 `/homework/99999`、缺少 ID 的删除接口、把资料 ID 改为 `abc`
- 预期结果：友好 404，无堆栈；进程存活；无误删误改
- 对应自动化测试：`test_404_page`、`test_500_page`、`test_missing_homework_returns_404`、`test_detail_unknown_id_404`、`test_missing_course_returns_404`
- 实际测试结果：自动化通过；实际服务 `/not-exist` 返回 404 中文页（EV-03）
- 人工验收方法：浏览器手动输入异常 URL
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-03；人工记录 EV-PENDING

### AC-F05-05 测试数据库隔离
- 优先级：P0
- 功能名称：测试库与正式库隔离
- 测试操作：用 `STUDYDESK_DB=instance/studydesk_test.db` 启动；记录正式库信息；在测试库增删并重启；复查正式库
- 预期结果：仅测试库生成与变化；数据来自测试库；正式库未被修改
- 对应自动化测试：`test_test_mode_rejects_production_db`、`test_default_paths_are_separated`、`test_test_mode_default_db_name`、`test_test_mode_can_use_custom_test_db`、`test_upload_directory_is_isolated`
- 实际测试结果：自动化通过；本轮实际服务使用 `instance/studydesk_cp6_test.db`，未触碰 `instance/studydesk.db`
- 人工验收方法：启动前记录正式库大小与修改时间，操作后再对比
- 当前验收状态：自动化通过 · 待人工验收
- 证据编号：EV-01、EV-02；人工记录 EV-PENDING

### AC-F05-06 参数化查询代码审查
- 优先级：P0
- 功能名称：SQL 参数化与注入防护
- 测试操作：全局检查 SQL 拼接；在资料搜索框输入 `' OR 1=1 --` 与 `'; DROP TABLE material; --`
- 预期结果：全部使用占位符；注入串按字面匹配；资料表完好；无 SQL 错误日志
- 对应自动化测试：`test_sql_injection_attempt_is_harmless`、`test_course_name_sql_injection_is_stored_as_text`、`test_like_wildcards_are_literal`
- 实际测试结果：自动化通过；代码审查确认 `models.py` 全部使用 `?` 占位符（另见第 4 节 SQL 常量）
- 人工验收方法：按 acceptance.md 步骤在界面输入注入串并检查日志
- 当前验收状态：自动化通过 · 待人工验收（代码审查部分已完成）
- 证据编号：EV-01；人工记录 EV-PENDING

### AC-F05-07 已跟踪文件审查
- 优先级：P0
- 功能名称：Git 跟踪与忽略规则
- 测试操作：`git ls-files`、`git status --short`、`git check-ignore -v instance/studydesk_test.db`
- 预期结果：无数据库 / `.env` / 缓存 / 虚拟环境 / 上传目录；status 干净；忽略规则命中
- 对应自动化测试：无（工程检查项）
- 实际测试结果：**已实际执行并通过**：跟踪文件无 `instance/`、`.env`、`__pycache__`、`.venv`、`uploads/`；`git check-ignore` 命中 `.gitignore:21:instance/`；`git status` 仅显示本轮源码改动
- 人工验收方法：本人重复执行上述三条命令
- 当前验收状态：已实测通过（工程检查）· 待人工复核
- 证据编号：EV-05

### AC-F05-08 真实 API 密钥扫描
- 优先级：P0
- 功能名称：密钥与敏感配置扫描
- 测试操作：搜索 `sk-` 长串与 `api_key` / `API_KEY` 赋值；检查 `.env` 等是否被跟踪；查看 `.env.example`
- 预期结果：无真实密钥；敏感文件未跟踪；示例为空或占位
- 对应自动化测试：无（工程检查项）
- 实际测试结果：**已实际扫描，无命中**；`.env.example` 仅注释与空值；产品未接入任何 AI 接口，无 API Key 需求
- 人工验收方法：本人重复正则扫描与查看 `.env.example`
- 当前验收状态：已实测通过（工程检查）· 待人工复核
- 证据编号：EV-06

### AC-F05-09 页面响应性能
- 优先级：P0
- 功能名称：页面响应 ≤ 1 秒
- 测试操作：DevTools Network 面板刷新首页 / 作业 / 课程 / 资料各 5 次并记录耗时
- 预期结果：每次 ≤ 1000 ms；无 5 秒以上等待
- 对应自动化测试：无（性能需真实服务测量）
- 实际测试结果：**已实测通过**。独立测试库启动真实 Flask 服务，每页预热后连续 10 次测量 HTTP 完整响应：首页中位 26.8 ms、作业 14.0 ms、进度 15.0 ms、资料（20 条）15.0 ms、资料第 2 页 15.9 ms，最大值 34.5 ms，远低于 1000 ms（EV-08）。注意：该数据是 **HTTP 响应耗时**，不含浏览器解析、CSS/JS 下载与渲染，浏览器完整加载耗时仍待人工在 DevTools 采集
- 人工验收方法：浏览器开发者工具 Network 面板逐页刷新 5 次，记录 document 请求耗时与 Finish 时间
- 当前验收状态：HTTP 响应实测通过 · 浏览器完整加载待人工验收
- 证据编号：EV-08、EV-12（测试环境与数据量）；浏览器加载数据 EV-PENDING

### AC-F05-10 页面兼容
- 优先级：P0
- 功能名称：1280×720 与 1920×1080 布局
- 测试操作：调整窗口尺寸，查看首页、作业列表、课程详情、资料列表
- 预期结果：无横向滚动条；无重叠遮挡；内容可读
- 对应自动化测试：无（需真实浏览器尺寸验证）
- 实际测试结果：**已实测**。使用本机 Microsoft Edge 无头模式按 1280×720 与 1920×1080 实际渲染并截图，两尺寸下工作台、作业管理、学习进度、学习资料（第 1 / 2 页）均无横向滚动条、无内容遮挡，资料表格 7 列与分页控件完整可见（EV-09）。浏览器自动化工具默认视口仅 380×462，无法直接设为桌面尺寸，另用 1280×720 iframe 测量 `scrollWidth ≤ clientWidth`（首页 1265/1265、作业 1265/1265、进度 1280/1280、资料 1265/1265）作为补充，不替代截图为最终依据
- 人工验收方法：将浏览器窗口调整为 1280×720 与 1920×1080，逐页检查滚动条、遮挡与可点击性
- 当前验收状态：无头浏览器实拍通过 · 待本人目视复核
- 证据编号：EV-09（`docs/evidence/` 下 10 张 PNG）；若需人工截图则 EV-PENDING

### AC-F05-11 分层结构与依赖可重建
- 优先级：P1
- 功能名称：分层目录与全新环境安装
- 测试操作：检查 `routes/`、`models.py`、`templates/`、`static/`；全新虚拟环境 `pip install -r requirements.txt` 后启动
- 预期结果：目录与 README 一致；业务规则不在模板中；安装成功可启动
- 对应自动化测试：无（工程检查项）
- 实际测试结果：**已实测通过**。在独立临时目录 `%TEMP%\studydesk_fresh_20261129003857` 用 Python 3.15.2 创建全新 venv，仅按 README 执行 `pip install -r requirements.txt`（退出码 0，安装 Flask 3.1.3 / tzdata 2026.6 / pytest 9.2.0 等 13 个包），随后 `scripts/init_db.py`、`scripts/seed_test_data.py` 成功，`app.py` 正常启动，`/`、`/homework`、`/courses`、`/materials`、`/materials/2`、`/materials/import` 均 200，`tests/test_app.py` 冒烟 16 passed（EV-10）。未使用正式数据库与正式上传目录，原有 `.venv` 未改动
- 人工验收方法：在另一台或全新目录重复上述步骤
- 当前验收状态：全新环境安装实测通过 · 待人工复核
- 证据编号：EV-10

### AC-F05-12 测试数据种子脚本
- 优先级：P0
- 功能名称：种子脚本安全校验与可重复执行
- 测试操作：缺测试模式运行 → 测试模式正常运行 → 重复运行 → 指向正式库运行 → 核对条数与字段
- 预期结果：前两处非法用法拒绝执行；基线条数与字段一致；重复执行不翻倍；正式库不变
- 对应自动化测试：`test_requires_test_mode`、`test_requires_explicit_database`、`test_refuses_production_database`、`test_requires_test_filename_suffix`、`test_script_refuses_without_test_mode`、`test_script_refuses_production_db_untouched`、`test_seed_is_repeatable`、`test_seed_cleanup_only_touches_test_uploads`、`test_seed_cleanup_refuses_production_dir`
- 实际测试结果：自动化通过；本轮实际执行一次，输出 2 门课程 / 3 章节 / 4 作业 / 1 记录 / 2 资料（EV-02）
- 人工验收方法：按 acceptance.md 步骤 1～6 手动执行
- 当前验收状态：自动化通过 + 脚本实跑通过 · 待人工验收
- 证据编号：EV-01、EV-02；人工记录 EV-PENDING

---

## 7. 覆盖汇总

| 项目 | 数量 | 说明 |
|---|---|---|
| 验收条目总数 | 65 | P0 61 条 + P1 4 条（AC-F01-05、AC-F02-12、AC-F04-06、AC-F05-11） |
| 有自动化测试覆盖 | 63 | 仅 AC-F05-07、AC-F05-08 为纯工程检查（已实际执行） |
| 本轮实际执行并通过 | 63（自动化）+ 2（工程检查） | 见 EV-01、EV-05、EV-06 |
| 已浏览器界面验证（部分条目） | 8 | AC-F01-02/03/04/05、AC-F03-03、AC-F04-09、AC-F05-02、AC-F04-18（首页与资料页展示、类型标识、详情跳转） |
| 补充验收实测通过（2026-11-29） | 4 | AC-F05-09（HTTP 响应）、AC-F05-10（两尺寸截图）、AC-F05-11（全新环境）、AC-F04-18（URI 编码） |
| 待人工验收 | 65 条均需本人复核 | 无一条被标注为"人工 PASS"；浏览器自动化、无头截图、HTTP 测量均不等同人工验收 |

### 7.1 CP6 新增自动化测试与验收编号对应

| 用例 | 覆盖验收编号 |
|---|---|
| `test_dashboard_recent_materials_baseline` | AC-F01-05、AC-F04-09、AC-F04-07（首页展示部分） |
| `test_dashboard_recent_materials_limit_and_order` | AC-F01-05（5 条上限与倒序） |
| `test_dashboard_recent_materials_tie_break_by_id` | AC-F01-05（同时间按 ID 倒序） |
| `test_dashboard_recent_materials_empty_state` | AC-F01-06 |
| `test_dashboard_recent_materials_reflect_crud` | AC-F01-07、AC-F04-07 第 3 条 |
| `test_dashboard_has_no_stage_markers` | 界面无 CP 阶段标识与"待开发"提示（CP6 范围要求） |

---

## 8. 本轮实际服务检查记录

| 检查项 | 结果 |
|---|---|
| 启动方式 | `STUDYDESK_TEST_MODE=1`、`STUDYDESK_DB=instance\studydesk_cp6_test.db`、`STUDYDESK_UPLOAD_DIR=instance\uploads_cp6_test`、`STUDYDESK_NOW=2026-12-01T20:00:00+08:00` |
| 启动前确认 | 端口 5000 无旧进程占用；服务日志显示数据库为上表路径，确保来自最新项目目录 |
| `/` | 200，含"最近学习资料""Flask 官方教程""四级词汇整理""课程学习进度""24 小时内即将截止""已逾期" |
| `/homework` | 200，含"作业管理""实验报告1""新增作业" |
| `/courses` | 200，含"学习进度""数据结构""33%" |
| `/materials` | 200，含"学习资料""type-badge""四级词汇整理" |
| `/materials/1`、`/materials/2` | 200，详情含类型"网页链接"/"纯文本笔记" |
| `/materials/import` | 200，含"批量导入"与数量限制提示 |
| `/not-exist` | 404 中文错误页 |
| 最近资料详情跳转 | 浏览器点击"四级词汇整理"进入 `/materials/2`，类型显示"纯文本笔记"；"查看全部资料"进入 `/materials` 且列出 2 条 |
| 正式数据影响 | 全程未读写 `instance/studydesk.db`，未写 `instance/uploads`，未访问任何 Obsidian Vault |

---

## 9. 结论与后续

1. 本轮完成 CP6 开发：首页"最近学习资料"区块、最终工作台布局、界面阶段标识清理，并补齐对应自动化测试。
2. 全量自动化测试 **292 passed**，CP1～CP5.1 原有 286 项全部保留并通过，新增 6 项首页最近资料专项用例。
3. 65 条验收标准全部有明确归属：63 条有自动化或实跑证据，2 条为工程检查并已实际执行。
4. 2026-11-29 补充验收新增：页面 HTTP 性能实测、两种分辨率的无头浏览器截图、全新虚拟环境安装、Obsidian URI 编码实测、最终安全与交付检查（见第 10 节）。
5. **尚未进行真实人工逐条验收**，所有条目仍保留"待人工验收"；浏览器自动化、无头截图、HTTP 计时均不冒充本人手工结论。
6. 人工验收时按 [acceptance.md](./acceptance.md) 第 1.4 节重置独立测试库，逐条执行并在第 7 节汇总表填写"实际结果 / 结论"，同时把截图等材料补入 EV-PENDING。
7. 本轮未修改业务代码与前端资源，功能范围已冻结；仅在测试库 `instance/studydesk_cp6_test.db` 中临时增加 26 条资料用于分页检查（属测试数据，非正式库）。

---

## 10. 补充验收证据（2026-11-29）

### 10.1 AC-F05-09 页面性能实测

**测试环境**

| 项目 | 值 |
|---|---|
| 服务 | 项目最新代码，`python app.py`，Flask 开发服务器，`debug=False`，单进程 |
| 模式 | 测试模式（`STUDYDESK_TEST_MODE=1`），固定时间 2026-12-01 20:00 |
| 数据库 | `instance\studydesk_cp6_test.db`（77,824 字节），基线 2 课程 / 3 章节 / 4 作业 / 1 学习记录；资料先为基线 2 条，后临时增加 26 条至 28 条以覆盖分页 |
| 上传目录 | `instance\uploads_cp6_test` |
| 客户端 | 本机 Windows，PowerShell 5，`Invoke-WebRequest` 同步请求，`System.Diagnostics.Stopwatch` 计时 |
| 方法 | 每页先预热 1 次，再连续测量 10 次；计时包含连接、请求、服务端处理、完整响应体下载；不含浏览器解析、CSS/JS 下载与渲染 |

**实测数据（毫秒）**

| 页面 | 数据量 | 状态 | 响应体 | 最小 | 中位 | 平均 | 最大 | ≤1000 ms |
|---|---|---|---|---|---|---|---|---|
| `/`（基线 2 条资料） | 2 课程 / 4 作业 / 2 资料 | 200 | 7,127 B | 20.7 | 26.8 | 27.2 | 34.5 | 是 |
| `/homework` | 4 条作业 | 200 | 9,842 B | 11.6 | 14.0 | 13.8 | 17.0 | 是 |
| `/courses` | 2 课程 / 3 章节 | 200 | 4,758 B | 14.0 | 15.0 | 15.0 | 16.3 | 是 |
| `/materials`（28 条，第 1 页 20 条） | 28 条资料 | 200 | 27,303 B | 12.6 | 15.0 | 15.0 | 17.4 | 是 |
| `/materials?page=2` | 28 条资料 | 200 | 13,311 B | 11.7 | 15.9 | 15.9 | 17.2 | 是 |
| `/`（28 条资料） | 2 课程 / 4 作业 / 28 资料 | 200 | 8,061 B | 13.4 | 20.3 | 20.6 | 34.5 | 是 |

**结论**：HTTP 响应耗时全部 ≤ 35 ms，远低于 1000 ms 标准；**该结果不等于浏览器完整页面加载时间**，浏览器端 document 加载与渲染耗时仍需本人在 DevTools Network 面板采集（待人工）。

### 10.2 AC-F05-10 页面布局实测

**测试方法**：本机 Microsoft Edge（`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`）无头模式 `--headless=new --window-size=W,H --screenshot`，按 1280×720 与 1920×1080 实际渲染并截图，共 10 张，保存于 `docs/evidence/`。**测试对象为无头浏览器的窗口尺寸（等价视口），不是显示器屏幕分辨率**。另有浏览器自动化工具默认视口仅 380×462，无法设为桌面尺寸，因此额外用 1280×720 iframe 测量 `scrollWidth / clientWidth` 作为补充，不作为最终依据。

| 尺寸 | 页面 | 截图文件 | 横向溢出 | 导航 / 卡片 / 表格 | 分页 |
|---|---|---|---|---|---|
| 1280×720 | 工作台 `/` | `docs/evidence/1280x720-dashboard.png` | 无 | 导航、4 张统计卡、截止列表、课程进度、最近资料完整 | 不适用 |
| 1280×720 | 作业 `/homework` | `docs/evidence/1280x720-homework.png` | 无 | 5 张统计卡 + 表格 7 列完整 | 不适用 |
| 1280×720 | 进度 `/courses` | `docs/evidence/1280x720-courses.png` | 无 | 课程表格完整 | 不适用 |
| 1280×720 | 资料 `/materials` | `docs/evidence/1280x720-materials.png` | 无 | 筛选栏 + 表格 7 列完整 | 首屏下方，可滚动到达 |
| 1280×720 | 资料第 2 页 | `docs/evidence/1280x720-materials-page2.png` | 无 | 表格完整 | "上一页 / 第 2 / 2 页 · 共 28 条" 完整 |
| 1920×1080 | 工作台 `/` | `docs/evidence/1920x1080-dashboard.png` | 无 | 全部区块完整 | 不适用 |
| 1920×1080 | 作业 `/homework` | `docs/evidence/1920x1080-homework.png` | 无 | 表格与操作列完整 | 不适用 |
| 1920×1080 | 进度 `/courses` | `docs/evidence/1920x1080-courses.png` | 无 | 表格完整 | 不适用 |
| 1920×1080 | 资料 `/materials` | `docs/evidence/1920x1080-materials.png` | 无 | 筛选栏、表格、操作按钮完整 | 完整可见 |
| 1920×1080 | 资料第 2 页 | `docs/evidence/1920x1080-materials-page2.png` | 无 | 表格完整 | "上一页 / 第 2 / 2 页" 完整 |

补充宽度测量（iframe，1280×720）：首页 `1265/1265`、作业 `1265/1265`、进度 `1280/1280`、资料 `1265/1265`，均无横向溢出。截图目视检查未发现按钮、文字、表单被遮挡；页面纵向可正常滚动。

**结论**：两种尺寸下渲染正常，未发现需要修复的布局问题，因此本轮**未改动任何 CSS / 模板**。

### 10.3 AC-F05-11 全新环境安装实测

| 步骤 | 实际执行与结果 |
|---|---|
| Python 版本 | 系统 `python --version` → **Python 3.15.2** |
| 全新 venv | `C:\Users\Lenovo\AppData\Local\Temp\studydesk_fresh_20261129003857\venv`（项目内 `.venv` 未删除、未改动） |
| 依赖安装 | 仅执行 README 中的 `python -m pip install -r requirements.txt`，退出码 **0**；安装 Flask 3.1.3、Werkzeug 3.1.9、Jinja2 3.1.6、tzdata 2026.6、pytest 9.2.0 等 13 个包，无缺失包 |
| 数据库初始化 | `scripts\init_db.py` 退出码 0，输出"数据库已就绪" |
| 种子数据 | `scripts\seed_test_data.py` 退出码 0：2 课程 / 3 章节 / 4 作业 / 1 记录 / 2 资料 |
| 启动 | 全新 venv 的 `python app.py` 成功，测试模式，数据库为临时目录 `data\fresh_test.db`，上传目录 `data\uploads` |
| 页面验证 | `/`、`/homework`、`/courses`、`/materials`、`/materials/2`、`/materials/import` 全部 **200**；首页含"最近学习资料"，无 CP 标识 |
| 冒烟测试 | 全新 venv 执行 `pytest tests\test_app.py -q` → **16 passed** |
| 隔离性 | 全程未使用正式库 `instance\studydesk.db` 与正式上传目录 `instance\uploads` |

**结论**：README 步骤与 `requirements.txt` 可在全新环境完成安装、初始化、启动与访问，未发现依赖遗漏或步骤错误，未修改 README。

### 10.4 AC-F04-18 Obsidian URI 编码复核

使用独立临时数据库（不经正式库），通过真实表单提交并读取数据库与详情页 href：

| 场景 | 输入 | 数据库保存 | 详情页 href（HTML 实体 `&amp;` 解码后） | 结果 |
|---|---|---|---|---|
| Vault 名称含空格 | `vault=My%20Vault&file=AI%2FAgent.md` | `obsidian://open?vault=My%20Vault&file=AI%2FAgent.md` | 同左 | 空格为 `%20`，无 `+` |
| 笔记名称含空格 | `file=My%20Note.md` | `...&file=My%20Note.md` | 同左 | 空格为 `%20` |
| 中文 Vault + 中文笔记 | `%E5%AD%A6%E4%B9%A0%E5%BA%93`、`%E7%AE%97%E6%B3%95%2F%E4%BA%8C%E5%88%86%E5%9B%BE` | 与输入一致 | 与输入一致 | 中文与 `%2F` 正确，无重复编码 |
| 中文多级子目录 | `file=%E7%AE%97%E6%B3%95%2F%E5%9B%BE%E8%AE%BA%2F%E4%BA%8C%E5%88%86%E5%9B%BE.md` | 与输入一致 | 与输入一致 | 多级 `%2F` 正确 |
| 名称含真实加号 | `vault=C%2B%2B%E7%AC%94%E8%AE%B0&file=A%2BB.md` | 与输入一致 | 与输入一致 | 加号为 `%2B`，未被当作空格 |
| 旧 `+` 链接重新保存 | `vault=My+Vault&file=AI%2FAgent.md` | `vault=My%20Vault&file=AI%2FAgent.md` | `%20` | 旧链接被修复为 `%20` |

**结论**：页面 href 与数据库值中空格均为 `%20`，未出现 `+`；`%2F`、`%2B`、中文编码均符合 Obsidian URI 规范，无重复编码。**真实 Obsidian 应用内的跳转仍由本人人工验收**，本表不代替应用跳转结论。

### 10.5 最终安全与交付检查

| 检查项 | 实际结果 |
|---|---|
| `.gitignore` 覆盖 | 已排除 `instance/`、`*.db`、`*.db-journal/wal/shm`、`*.db.pre-*.bak`、`*.bak`、`uploads/`、`instance/uploads*/`、`.env`（保留 `.env.example`）、`config.secret.py`、`secrets.json`、`*.pem`、`*.key`、`venv/`、`.venv/`、`__pycache__/`、`*.part`、`personal/`、`private/`、`*.personal.md`、日志与缓存 |
| 测试与种子脚本范围 | 种子脚本四重校验（测试模式、显式 `STUDYDESK_DB`、非正式库、`_test.db` 后缀），测试上传目录指向 `instance/uploads` 时拒绝执行，清理仅针对数据库引用的副本与符合系统命名规则的遗留文件；pytest 全部使用 `tmp_path` 临时库与临时上传目录（由 `test_seed_*`、`test_upload_directory_is_isolated`、`test_migration_does_not_touch_production_database` 等用例锁定） |
| 文档与代码一致性 | requirements v1.4、acceptance v1.4、design v1.6、development_plan v1.6 与 README 的接口、限值、测试数一致；本轮修正 development_plan 中过时的"49 条""45 条 P0""277 项" |
| 占位页面 / 无效入口 / 过时提示 | `templates/` 全量扫描无 `CP数字`、"待开发"、"开发中"、"占位"；导航仅含 `/`、`/homework`、`/courses`、`/materials` 四个真实入口；无 `\|safe` |
| 自动化测试保留 | 292 项全部保留并通过（业务 + 安全：CSRF、XSS、SQL 注入样例、路径穿越、上传隔离、迁移完整性） |
| 正式数据库 | `instance\studydesk.db`：61,440 字节，最后修改 **2026-11-27 00:45:38**，SHA256 `EF66A629FFDBE14364B4CE3387C9AE7A4E6B22914E56A48A05EA4F4769CBE394`，本轮未读写 |
| 正式上传目录 | `instance\uploads` 文件数 **0**，本轮未写入 |
| 用户私人文件 | 未访问任何 Obsidian Vault 或用户原始文档；Obsidian 编码复核使用临时数据库与虚构名称 |

### 10.6 65 条验收证据矩阵

说明：`自动` = 自动化测试；`HTTP` = 真实服务 HTTP 验证；`浏览器` = 浏览器自动化 / 无头截图；`工程` = 代码或 Git 检查。所有条目**均仍需本人人工复核**，人工待办列给出对应动作；无任何条目被标记为"人工 PASS"。

| 编号 | 自动 | HTTP | 浏览器 | 工程 | 人工待办 | 证据 |
|---|---|---|---|---|---|---|
| AC-F01-01 | 通过 | 首页 200 | 首页截图 | — | 界面清点 3→2 | EV-01/03/09 |
| AC-F01-02 | 通过 | 首页 200 | 首页截图 | — | 核对条目与时长 | EV-01/03/09 |
| AC-F01-03 | 通过 | 首页 200 | 首页截图 | — | 核对逾期与排除 D | EV-01/03/09 |
| AC-F01-04 | 通过 | 首页 200 | 首页截图 | — | 切换章节看 66% | EV-01/03/09 |
| AC-F01-05 | 通过 | 首页 200 | 首页截图 | — | 造 6 条看 5 条上限 | EV-01/07/09 |
| AC-F01-06 | 通过 | 空库用例 | — | — | 空库启动查看 | EV-01/07 |
| AC-F01-07 | 通过 | 首页 200 | — | — | 增删改后刷新 | EV-01/07 |
| AC-F02-01 | 通过 | — | — | — | 新增后重启复查 | EV-01 |
| AC-F02-02 | 通过 | — | — | — | 四项必填校验 | EV-01 |
| AC-F02-03 | 通过 | — | — | — | 编辑回填与保存 | EV-01 |
| AC-F02-04 | 通过 | — | — | — | 删除取消 / 确认 | EV-01 |
| AC-F02-05 | 通过 | 首页 200 | — | — | 完成切换看统计 | EV-01/03 |
| AC-F02-06 | 通过 | — | — | — | 固定时间七种边界 | EV-01 |
| AC-F02-07 | 通过 | — | — | — | 升降序切换 | EV-01 |
| AC-F02-08 | 通过 | — | — | — | 非法时间提交 | EV-01 |
| AC-F02-09 | 通过 | — | — | — | 六种筛选清点 | EV-01 |
| AC-F02-10 | 通过 | — | — | — | 四类时长文案 | EV-01 |
| AC-F02-11 | 通过 | 启动日志 | — | — | 环境变量启动验证 | EV-01/02 |
| AC-F02-12 | 通过 | — | — | — | 课程筛选切换 | EV-01 |
| AC-F03-01 | 通过 | — | — | — | 重名与自身同名 | EV-01 |
| AC-F03-02 | 通过 | 首页 200 | — | — | 四步进度变化 | EV-01/03 |
| AC-F03-03 | 通过 | 首页 200 | 首页截图 | — | 新建空课程 | EV-01/04 |
| AC-F03-04 | 通过 | — | — | — | 六项记录校验 | EV-01 |
| AC-F03-05 | 通过 | — | — | — | 记录倒序与累计 | EV-01 |
| AC-F03-06 | 通过 | — | — | — | 同序号章节排序 | EV-01 |
| AC-F03-07 | 通过 | — | — | — | 编辑记录换课程 | EV-01 |
| AC-F03-08 | 通过 | — | — | — | 删除记录看累计 | EV-01 |
| AC-F03-09 | 通过 | — | — | — | 删记录后删课程 | EV-01 |
| AC-F03-10 | 通过 | — | — | — | 关联课程删除提示 | EV-01 |
| AC-F04-01 | 通过 | — | — | — | 新增资料与标签 | EV-01 |
| AC-F04-02 | 通过 | — | — | — | 七种 URL 提交 | EV-01 |
| AC-F04-03 | 通过 | — | — | — | 新标签打开外链 | EV-01 |
| AC-F04-04 | 通过 | 列表 200 | — | — | 四项关键词搜索 | EV-01/03 |
| AC-F04-05 | 通过 | — | — | — | 课程筛选 | EV-01 |
| AC-F04-06 | 通过 | — | — | — | 组合筛选 | EV-01 |
| AC-F04-07 | 通过 | 首页 200 | — | — | 编辑删除看首页 | EV-01/07 |
| AC-F04-08 | 通过 | — | — | — | 浏览器检查不弹窗 | EV-01 |
| AC-F04-09 | 通过 | 列表 200 | 列表截图 | — | 旧库启动对照 | EV-01/03/04 |
| AC-F04-10 | 通过 | — | — | — | 上传 1 个 PDF | EV-01 |
| AC-F04-11 | 通过 | — | — | — | 两批上传回滚 | EV-01 |
| AC-F04-12 | 通过 | — | — | — | 非法文件逐一上传 | EV-01 |
| AC-F04-13 | 通过 | — | — | — | 超 50 MiB / 11 个 / 413 | EV-01 |
| AC-F04-14 | 通过 | — | — | — | 同名文件两次上传 | EV-01 |
| AC-F04-15 | 通过 | — | — | — | PDF 预览下载头 | EV-01 |
| AC-F04-16 | 通过 | — | — | — | Office 仅下载 | EV-01 |
| AC-F04-17 | 通过 | — | — | — | 文本预览与搜索 | EV-01 |
| AC-F04-18 | 通过 | — | 编码实测 | — | **真实 Obsidian 跳转** | EV-01/11 |
| AC-F04-19 | 通过 | — | — | — | 九种非法链接 | EV-01 |
| AC-F04-20 | 通过 | 列表 200 | — | — | 类型 + 组合筛选 | EV-01/03 |
| AC-F04-21 | 通过 | 第 2 页 200 | 分页截图 | — | 21 条翻页与越界 | EV-01/03/09 |
| AC-F04-22 | 通过 | — | — | — | 删除后查本机文件 | EV-01 |
| AC-F04-23 | 通过 | — | — | — | 手工拼越界 URL | EV-01 |
| AC-F04-24 | 通过 | — | — | 迁移用例 | 旧库副本启动看 PRAGMA | EV-01 |
| AC-F05-01 | 通过 | — | — | — | 停止重启核对 | EV-01 |
| AC-F05-02 | 通过 | 首页 200 | — | — | 首页与列表对照 | EV-01/03 |
| AC-F05-03 | 通过 | — | — | — | 特殊字符录入 | EV-01 |
| AC-F05-04 | 通过 | 404 实测 | — | — | 异常 URL 访问 | EV-01/03 |
| AC-F05-05 | 通过 | 测试库启动 | — | — | 对比正式库前后 | EV-01/02/12 |
| AC-F05-06 | 通过 | — | — | SQL 审查 | 手工输入注入串 | EV-01/12 |
| AC-F05-07 | — | — | — | git 检查 | 本人重跑三条命令 | EV-05/12 |
| AC-F05-08 | — | — | — | 密钥扫描 | 本人复核 `.env.example` | EV-06/12 |
| AC-F05-09 | — | **实测 ≤35 ms** | — | — | **DevTools 测浏览器加载** | EV-08 |
| AC-F05-10 | — | — | **两尺寸 10 张截图** | — | 本人目视复核 | EV-09 |
| AC-F05-11 | — | 全新环境 200 | — | 全新 venv | 另一台机器复现 | EV-10 |
| AC-F05-12 | 通过 | 脚本实跑 | — | 脚本范围审查 | 手动六步执行 | EV-01/02/10 |
