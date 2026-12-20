# 2026-12-20 · 精简 note/进度/00_专题 并清理相关索引

> 最新更新时间：2026-12-20 CST。任务 `T-20261220-10`。基线 HEAD `9aa19a6086c84741ef9b524279ce74667196b108`。

## 范围与改动

- 清理 `note/进度/00_专题`：工作区文件数 `16,522 → 119`（删除 16,403 个旧过程/证明/原始证据文件），目录占用 `1.7G → 14M`。
- 保留策略：按活跃引用闭包保留 119 个文件，来源包括 `README.md`/`docker`/`docs`/`navigation`/`scripts`/`subprojects`/`tooling`/`web`/`data`、`note/计划书v9.1`、`note/架构`、`note/00_README.md`、`note/进度/README.md`、`note/进度/归档/README.md` 的可达链接，以及 `00_v9.1_R5-01_HDL_RECOVER_2026-12-16/fixtures`、`00_v9.1_R5-01_T12_HDL_2026-12-16/fixtures`、`00_v9.1_R4-01A_仿真侧陈旧路径同步_2026-12-06`、`v8_map_loc_2026-11-24/evidence/collision_205409/frame.npy` 等活跃脚本/设计引用物。
- 索引清理：
  - 删除 `note/进度/00_专题/README.md`（旧专题索引）；
  - `note/进度/README.md` 删除指向已删索引的链接，改为说明 `00_专题/` 仅保留活跃引用最小集合，旧过程/证据已清理（可从 git 历史取回）；
  - `scripts/verify/_window_receipt.tsv` 删除 21 条指向已删 `00_专题` 窗口目录的失效回执行（行/条目由 165→144，保留其余 v7/v8 回执）；
  - 保留文档中 1 处指向已删证据目录的断链改为历史文字（`00_v9.1_R1-05_统一验证入口_2026-11-30.md`）。
- 删除范围包括旧 L1 复核报告、任务过程/证据目录、原始日志/轨迹、旧专题索引与已清空的子目录；工作区中未跟踪/忽略的旧运行残件随目录删除。所有被删 tracked 文件可从 git 历史或基线 `9aa19a60` 取回。

## 验证读数

- `python3 -B scripts/dev/dev.py docs --check` → `[check] 一致`（43 页、缺失/过期 0、多余 0、断链 0），rc=0。
- `python3 -B scripts/dev/dev.py lint` → rc=0（断链 0；孤儿 24、戳失真为既有提示）。
- `git diff --check` rc=0。
- `python3 -B scripts/ops/verify_design_baseline.py` → `通过：15 页全文与链接 / 32 原包及 AND 前置 / AR 11、X 14、OPN 9 / Git 基线摘要`，rc=0。
- 活跃种子文件指向 `00_专题` 的 Markdown 链接复扫 0 坏链；`_window_receipt.tsv` 剩余回执目录存在性 0 缺失。
- `web.build.load_reports` 通过（5 份保留 L1/出口记录均可读且绑定提交）；`r5_tasks.summary` 读到 `R5-01_EXIT_ASSESSMENT.md`/`R5-01_RESULT_MATRIX.md`（52 节）。
- `two_floor_nav/test_scene.py` 17 tests OK。

## 边界

- 只 commit 不 push；未进真机、未跑 ARM（真机/ARM NOT_RUN）；未启动 Gazebo/容器运行（仅用运行中 `ros1-slam-sim` 容器 root 删除属主为 root 的旧证据文件）。
- 未改现行设计正文/契约/代码逻辑；仅删旧专题材料并同步索引/回执/1 处死链文字；`/home/ysc` 只读未写。
- `note/` 保留材料均为文档/夹具/数据；本卡只新增本说明文档，无代码/脚本副本。
