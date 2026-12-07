# L1 复核报告 · R4-07F 复算修正版（3222cb8d）

- 被测提交：`3222cb8d6dcf56224c914f85a10f9fb41daa9700`（复算修正版：多路径拆分、去尾注、逐行命中数+首条命中；A-01/C-10 取证）
- 复核对象：`R4-07_DEBT_O_MATRIX.md`、`evidence_e/A01_recompute.txt`、`evidence_e/C10_recompute.txt`
- 判定：**PASS**（delta 复核；首轮 FAIL 两处失真均已修正）

## 1. 抽样 6 行候选 glob 逐字执行（cwd=仓库根，glob recursive）

| 编号 | 候选路径（去尾注，逐字） | 实执行命中 | 表内命中/状态 | 一致 |
| --- | --- | --- | --- | --- |
| A-01 | `note/进度/v8/M5/26-11-22/evidence/bt_cancel_gap/probe_*/ros_home/rospack_cache_*` | 0（ros_home 目录仍 14 个） | 0 / 无匹配 | 是 |
| B-02 | `ws/README.md` → 1；`note/架构/项目架构与目录.md` → 1 | 合计 2，首条 `ws/README.md` | 2 / 仍存在 | 是 |
| B-11 | `note/进度/00_总览.md` → 1；`note/进度/v8/README.md` → 1 | 合计 2，首条 `note/进度/00_总览.md` | 2 / 仍存在 | 是 |
| C-09 | `archive/lite3_task` → 1；`archive/2026-11-22_lite3_costmap_lay*` → 1（`…_layers`） | 合计 2 | 2 / 仍存在 | 是 |
| C-10 | `ws/src/70_bringup/lite3_bringup/launch/mode_sim_teb.launch` | 0（新址 `navigation/robots/lite3_bringup/launch/` 亦 0） | 0 / 无匹配 | 是 |
| C-06 | `ws/src/80_algorithm/v8_algorithm/calibration/flat2d/*.l`（及 `*.launch`） | 0 | 0 / 无匹配 | 是 |

首轮两处错误确认已修正：A-01 未再用 `probe_*/ros_ho*` 泛化（ros_home 目录不算命中）；C-10 不再声称旧址存在。

## 2. 表结构

- 表格数据行 29 条；编号序列与 `note/进度/00_专题/00_仓库瘦身审计_2026-11-23_候选清单.tsv` 第一列逐项一致（程序比对：identical=True）。

## 3. 取证文件核对

- `evidence_e/A01_recompute.txt`：`ls …/probe_*/ros_home/rospack_cache_* | wc -l` = 0，与实执行一致；附注「ros_home dirs (12)」与实际 14 不符（注释级笔误，不影响该行命中数 0）。
- `evidence_e/C10_recompute.txt`：旧址/新址 `test -e` 均 rc=1，与实执行一致。

## 4. 出口口径

- 文档明确「本表不关闭债 O」，签字仍归原卡 owner，R4-07 维持部分出口——未见冒认 done。

## 结论

PASS。仅留 1 条非阻断备注：A-01 取证注释中的 ros_home 目录数（12）应为 14。

- 复核提交 SHA：`3222cb8d6dcf56224c914f85a10f9fb41daa9700`
- 复核时间：2026-12-07 CST