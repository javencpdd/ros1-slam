# 2026-12-20 · 精简 note/进度/00_专题 并清理相关索引

> 最新更新时间：2026-12-20 CST。任务 `T-20261220-10`。基线 HEAD `9aa19a6086c84741ef9b524279ce74667196b108`。

## 范围与改动

- 清理 `note/进度/00_专题`：
  - 清理前：工作区约 1.7G、16,522 个普通文件；git 跟踪 13,040 条（含 1 条软链）。
  - 清理后：目录约 88M；git 跟踪 / 工作区普通文件 208 个（依据两轮 L1 复核恢复活跃引用并含 2 份 L1 报告），软链 0、ignored 残件 0。
  - 相对父提交净减少 12,832 个已跟踪文件（13,040→208）；首轮清理提交 `734c1b96` 删 12,920、改 3、增 1；一轮整改提交 `283d118b` 为 86 A（85 条与基线 blob 一致的恢复件 + 1 条归档首轮复核报告）+ 1 D（悬空软链）+ 2 M（回执/本说明）；二轮整改补回 `00_治理收尾验证_2026-11-23.md` 并归档二轮报告（2 A + 1 M）。
- 保留策略：按活跃引用闭包保留，来源包括 `README.md`/`docker`/`docs`/`navigation`/`scripts`/`subprojects`/`tooling`/`web`/`data`、`note/计划书v9.1`、`note/架构`、`note/00_README.md`、`note/进度/README.md`、`note/进度/归档/README.md` 的可达链接，以及活跃代码/测试/脚本直接依赖：
  - P4 fixtures（`00_v9.1_R5-01_HDL_RECOVER_2026-12-16/fixtures`、`00_v9.1_R5-01_T12_HDL_2026-12-16/fixtures`）、`00_v9.1_THIRD_PARTY_EXTERNAL_2026-12-14/baseline_sha256.tsv`、`v8_map_loc_2026-11-24/evidence/collision_205409/frame.npy`；
  - console R5 面板依赖的 `R5-01_EXIT_ASSESSMENT.md`/`R5-01_RESULT_MATRIX.md`、web 报告集依赖的 5 份 L1/出口文档、设计基线链接的裁定/审查/验收文档；
  - 首轮 L1 发现的活跃引用：`00_v9.1_CONSOLE_TASKS_2026-12-19/windows`（console 硬编码窗口）、`00_v9.1_R3-06F_2D导航退役_2026-12-05`、`00_v9.1_R3-06H_任务工具迁移_2026-12-06`、`00_v9.1_NIST-EVAL-CHAIN-EXEC_2026-12-14`、`v8_map_loc_2026-11-24/evidence/a2_tf_contract_20261128`、`vcc_red39_勘误_2026-11-25`、`00_单战线接力交付_2026-11-30.md`、`00_v9.1_R5-01安装态_2026-12-07/LIO_DIVERGENCE_ROOTCAUSE_TIMELINE_2026-12-10.md`、`交接演练_报错核对_2026-11-30.txt`、`00_v9.1_复核机制调整_裁定_2026-11-30.md`，以及 `lio_offline_bag_deskew_replay.sh` 默认 bag（74MB `evidence_turn_bag/run1/turn_raw.bag`）。
- 索引清理：
  - 删除 `note/进度/00_专题/README.md`（旧专题索引）；
  - `note/进度/README.md` 删除指向已删索引的链接，改为说明 `00_专题/` 仅保留活跃引用最小集合，旧过程/证据已清理（可从 git 历史取回）；
  - `scripts/verify/_window_receipt.tsv` 删除 17 条指向已删 `00_专题` 历史窗口目录的行，保留 v7/v8 及 console 活动窗口 `T20261219-BT-*` 4 条（最终 148 行：143 条数据行 + 5 行注释）；
  - 保留文档中 1 处指向已删证据目录的断链改为历史文字（`00_v9.1_R1-05_统一验证入口_2026-11-30.md`）；清理 58 个忽略/悬空运行时软链与空目录。
- 被删 tracked 文件可从父提交 `9aa19a60` 或 git 历史取回；未跟踪/忽略的旧运行残件（软链等）已删除，不可由 git 恢复。

## 验证读数

- `python3 -B scripts/dev/dev.py docs --check` → `[check] 一致`（43 页、缺失/过期 0、多余 0、断链 0），rc=0。
- `python3 -B scripts/dev/dev.py lint` → rc=0、断链 0；孤儿/戳失真为既有提示（数量随保留文档变化，不再写死）。
- 工作区 `git diff --check` rc=0；提交范围因恢复的历史 build log/diff 保留原始行尾空格，`git diff --check <range>` 会提示这些既有空白（未改原始日志）。
- `python3 -B scripts/ops/verify_design_baseline.py` → `通过：15 页全文与链接 / 32 原包及 AND 前置 / AR 11、X 14、OPN 9 / Git 基线摘要`，rc=0。
- 活跃种子文档指向 `00_专题` 的 Markdown 链接 0 坏链；首轮 L1 列出的活跃行内路径与 6 处 Markdown 链接目标均已恢复存在；`_window_receipt.tsv` 剩余 148 行数据第 2 列目录 0 缺失。
- `web.build.load_reports` 通过（5 份保留 L1/出口记录可读并绑定提交）；`r5_tasks.summary` 读到 EXIT/MATRIX（52 节）。
- `subprojects/console/console/test_console_tasks_api.py` 9 tests OK；`two_floor_nav/test_scene.py` 17 tests OK。

## 独立 L1 复核与低项处置

- 首轮独立 L1（`L1_独立复核报告.md`，被审提交 `734c1b9693aa00d575456cde7f10865dba4eeebe`）：结论 FAIL，blocker 1 / medium 2 / low 4。
- B-1（误删 console 活动窗口回执及目录）：已恢复 4 条 `T20261219-BT-*` 回执行与 `00_v9.1_CONSOLE_TASKS_2026-12-19/windows/`，`test_console_tasks_api.py` 9/9 OK。
- M-1/M-2（活跃文档行内路径与 6 处 Markdown 链接新断）：已从父提交恢复其指向的目录/文件（R3-06F、R3-06H、NIST-EVAL、a2_tf_contract、vcc_red39、单战线接力、LIO timeline、交接演练、复核机制裁定）。
- L-1（脚本默认 bag 缺失）：已恢复 `lio_offline_bag_deskew_replay.sh` 默认 `turn_raw.bag`（74MB）；其余写盘路径均已确认 `mkdir -p`/保留输入。
- L-3（忽略残件与悬空软链）：已删除 58 个软链/空目录，ignored 0、symlink 0；L-2/L-4 计数与孤儿口径已按实物订正。
- 二轮独立 L1（`L1_独立复核报告_round2.md`，被审提交 `283d118ba6da722636c7b8623df654cf20591ed1`）：结论 FAIL（无 blocker/ 1 medium / 3 low），指漏恢复 `00_治理收尾验证_2026-11-23.md`（`note/开发维护入口.md` 链接目标）及说明口径；已补回该文件并订正本说明（恢复件计数、回执行数、lint 孤儿口径、提交范围空白说明）。

## 边界

- 只 commit 不 push；未进真机、未跑 ARM（真机/ARM NOT_RUN）；未启动 Gazebo/容器运行（仅用运行中 `ros1-slam-sim` 容器 root 删除属主为 root 的旧证据文件）。
- 未改现行设计正文/契约/代码逻辑；仅删旧专题材料并同步索引/回执/死链文字；`/home/ysc` 只读未写。
- `note/` 保留材料均为文档/夹具/数据；本卡新增本说明文档与 L1 报告，无代码/脚本副本。
