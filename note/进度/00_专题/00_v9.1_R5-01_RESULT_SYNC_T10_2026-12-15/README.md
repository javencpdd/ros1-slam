# T-20261215-10 · R5-01 结果面同步 T-07/T-08/T-09

> 本卡 docs-only：把 T-07 统一测试场/NIST 收敛、T-08 单一路径与运行阻塞、T-09 super_lio 全默认与 stageA/B
> 读数以**新增节**并入 R5-01 结果矩阵（§37–§39）与出口评估（§2b.15）；旧 §1–§36 / §2b.1–§2b.14 原文不回改。

## 0. 结论

- `R5-01_RESULT_MATRIX.md` 新增 §37（T-07）、§38（T-08）、§39（T-09），分别绑定提交、代际、关键读数、
  L1 报告路径与边界；明确区分 T-07 源视图无新代际、T-08 代际 `fc001114…` 且运行级 NOT_RUN、T-09 当前代际
  `c5587021…` 且 stageA/B PASS（源视图 Console 读数不冒称安装态全矩阵）。
- `R5-01_EXIT_ASSESSMENT.md` 新增 §2b.15，说明单一路径 C 完成但 two_floor 运行级仍阻塞；super_lio 默认切换
  的 stageA/B PASS 与真机/ARM NOT_RUN 边界；整体出口仍「未达」，待 T-11–T-15 重评。
- 本卡未改源码/判据/容差/真机授权；未改旧结果面节；未宣称 R5-01 出口通过。
- `note/04_配置改动diff.md` 追加 T-10 段；证据为本目录（README.md）与上述矩阵/出口新增节。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| R5-01_RESULT_MATRIX.md 新增节分别绑定 T-07/T-08/T-09 的提交、代际、关键读数、L1 路径与边界；不得把旧代际读数洗成当前最终代际 | 矩阵 §37–§39（T-07：1d5bb031/28d6e1e6/023611d6、无新代际/source-view；T-08：1b7eaf52/f727adab/fbb024d8、fc001114…、运行级 NOT_RUN；T-09：2471d945/a98064dd/7064c0c5、c5587021…、stageA 10/0/stageB 8/0、真机/ARM NOT_RUN）；各节列 L1 r2 报告路径（`00_v9.1_TEST_YARD_2026-12-15/L1_独立复核报告_T07_r2.md`、`00_v9.1_SIM_PATH_CANONICAL_2026-12-15/L1_独立复核报告_T08_r2.md`、`00_v9.1_SUPERLIO_DEFAULT_2026-12-15/L1_独立复核报告_T09_r2.md`） |
| R5-01_EXIT_ASSESSMENT.md 新增同步节说明单一路径 C 完成但 two_floor 仍阻塞、super_lio stageA/B PASS 与真机 NOT_RUN 边界；整体出口按后续卡重评 | 出口评估 §2b.15（新增节；旧 §2b.1–§2b.14 未改）；明确整体出口仍「未达」、待 T-11–T-15 |
| note/04 追加本批登记；证据落 note/进度/00_专题；L1 只读复核；只 commit 不 push，报未提交/未推送数 | `note/04_配置改动diff.md` T-10 段；本目录 README.md；L1 独立报告归档本目录；只本地 commit 不 push（提交/未推送数收口报告） |

## 2. 改动文件

- `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md`：仅尾部追加 §37–§39。
- `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md`：仅尾部追加 §2b.15。
- `note/04_配置改动diff.md`：尾部追加 T-10 段。
- 本目录 `README.md`（证据）；L1 报告另行归档。

## 3. 来源依据

- T-07：`00_v9.1_TEST_YARD_2026-12-15/README.md`（test_yard sha 385b57…、8 模型/716 links、16 栈、world_registry 8/9/4/11 bindings、20 旧资源 404、world_load_assert PASS、无新代际/source-view）与 `L1_独立复核报告_T07_r2.md`。
- T-08：`00_v9.1_SIM_PATH_CANONICAL_2026-12-15/README.md`（单一路径计数、fc001114…、verify_install rc0、two_floor 五例预检拒窗 rc=2/preflight rc=5、运行级 NOT_RUN）与 `L1_独立复核报告_T08_r2.md`。
- T-09：`00_v9.1_SUPERLIO_DEFAULT_2026-12-15/README.md`（7 处默认 super_lio、13 栈、c5587021…、stageA 10/0/stageB 8/0、mapping_save PCD 61,488 点/983,996 B、真机/ARM NOT_RUN）与 `L1_独立复核报告_T09_r2.md`。
- 旧节原文未回改（仅追加；diff 核对见 L1 与收口记录）。

## 4. 文档门读数

- `dev.py docs --check`：`04 段数 561 ≠ 期望 537` rc=9（本卡追加后；scope 外 `compile_notes.py` 预期未改）。
- `dev.py lint` 快照（`docs_lint.txt`）：范围 731 份 md、断链 41、孤儿 575、戳失真 24、空件 0（rc=5）；
  后续独立 L1 报告归档将使 md/孤儿各 +1。
