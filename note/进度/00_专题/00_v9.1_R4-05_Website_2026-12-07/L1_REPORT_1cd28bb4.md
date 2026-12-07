# R4-05E L1 独立复核 · 1cd28bb45d2e5e8fa31e271f812d7e49a7f810d7

**FAIL（窄口径：回归接线与证据；门禁本体已独立验证通过）** 任务 T-20261207-57，证据 `50801517dd6ebbc00156c9b94dd01c40a0dd528c`。

- 差异面 OK：仅 `web/build.py`、`web/tests/test_build.py`、`web/README.md` 与 `note/` 证据；站点内容零改动。`check_accessibility` 覆盖 lang／单 h1／img alt／nav aria-label／链接可读名（文本、aria-label 或内部 img alt），构建期强制 `web/index.html` 与生成的报告页。
- 负控已独立复算：缺 lang、h1×2、img 无 alt、nav 无 label、空链接，逐项与合并均 `SystemExit`；正控 ok。index.html 7 个无文本链接均为图片灯箱，内部 img alt 有实义，豁免合理。
- 干净构建：count=106、source_dirty=false、source_commit=50801517、`--verify` 输出 `{"count":106,"ok":true}`。112→106：白名单 sha256 未变（`e07c4d2c…`），区间 fd5cc2cd..1cd28bb4 的全部增删仅发生在 ws/src（R4-07C `96dd6be2` 迁走 safety／lite3_bringup），web=14、docs=10 计数不变。
- 缺陷：`python3 web/tests/test_build.py` 实跑 12 项全为旧 `BuildTests`；`A11yTests` 定义在 `if __name__` 块（L167）之后（L170），`unittest.main()` 的 `SystemExit` 使其永不执行。以模块方式收集（`python3 -m unittest -v test_build`）为 14/14 OK。证据 `evidence_e/test_build_a11y.out`（Ran 12，无 A11y 行）不能证明新测试被执行，README 中「12/12 覆盖负控」的说法不成立。
- 边界陈述属实：静态结构审计；WEB-T08 仍「部分」（对比度／键盘可达性／旧锚点未做）。
- 出口条件：将 `__main__` 块移至文件末尾，脚本入口应 14/14，刷新 `evidence_e` 测试证据后复验。

被审 SHA：`1cd28bb45d2e5e8fa31e271f812d7e49a7f810d7`（全）

2026-12-07 · L1 独立 session（只读）