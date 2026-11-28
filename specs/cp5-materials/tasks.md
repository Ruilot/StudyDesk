# CP5 任务清单

1. models.py：新增 `_MATERIAL_SELECT`、`escape_like()`、`list_materials(keyword, course_id)`、`get_material()`、`create_material()`、`update_material()`、`delete_material()`。
2. services/validation.py：新增 `validate_material(form, conn)`（标题、课程、URL 协议+主机、笔记、标签）。
3. routes/materials.py：列表（q/course 参数、统计、空态区分）、new GET/POST、detail、edit GET/POST、delete POST；404 处理。
4. templates/materials/list.html：page-head + 添加按钮 + 统计 + 搜索筛选 + 表格 + 双空态。
5. templates/materials/form.html：新增/编辑共用，回填 + 中文错误 + 取消。
6. templates/materials/detail.html：全字段展示、标签拆分、安全外链、编辑/删除入口。
7. static/css/app.css：`.tag-list`、`.tag`、`.material-note` 等最小样式。
8. tests/test_material_routes.py：AC-F04-01～08、CSRF、SQL 注入、LIKE 特殊字符、无效课程参数、持久化、资料存在时拒绝删课程。
9. tests/test_app.py：占位页断言替换为真实页面断言。
10. 运行全量 pytest，修复真实失败。
11. 更新 README、design.md、development_plan.md 的 CP5 状态。
12. 输出交付报告（文件、功能、命令、验收步骤、测试结果、问题记录、编号映射、遗留、Git 建议）。
