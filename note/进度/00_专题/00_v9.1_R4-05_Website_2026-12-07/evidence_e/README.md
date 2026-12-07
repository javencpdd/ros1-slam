# R4-05E 静态可访问性门禁（2026-12-07）

- 任务卡 `T-20261207-57`；`build.py` 新增 `check_accessibility`，构建期强制 `web/index.html` 与报告页：lang、单 h1、img alt、nav aria-label、链接可读名（文本/aria/内部图片 alt）。
- 负控：缺 lang/alt/nav label/空文本链接 → `SystemExit` 拒绝构建（`A11yTests`）。
- 证据：`test_build.py` 12/12 OK；真实构建 `source_dirty=false`、verify 通过（`evidence_e/`）。
- 边界：静态结构校验，非完整 WCAG/对比度/键盘实测；WEB-T08 仍为部分。
