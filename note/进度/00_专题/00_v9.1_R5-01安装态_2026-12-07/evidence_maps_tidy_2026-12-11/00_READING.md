# data/maps 目录收敛（T-20261211-06，2026-12-11）

> 最新更新时间：2026-12-11。目标：`data/maps` 根级收敛为清晰结构——死件归 `legacy/` 与
> `generated/legacy/`，活件留 NIST 系与活夹具；`real_lite3_20261103/` 原位；空 `combos/` 删除；
> README 结构段更新。未改 PCD/判据/阈值/launch；只 commit 不 push。

## 1. 最终布局（摘要，全文见 `final_tree.txt`）

> README 补记：用户 2026-12-11 指出「README 未承担目录文件索引」；`data/maps/README.md` 已由
> 轮次日志式改写为索引式（§0 现状与铁律、§1–§6 逐目录逐文件状态/消费者、§7 registry 对照、
> §8 登记与证据指针），历史读数只留指针。本卡工作件 `b324b5a6` 后的索引改写见随附提交。

```
data/maps/
├── README.md  .gitkeep  registry.json  registry.template.json
├── nist_stairs_120_s020x170_support.json
├── generated/            # 活描述符（NIST 系 + 活夹具）
│   ├── nist_sensor_v1/v2.json
│   ├── nist_stairs_120_nav_v1{,_app,_task}
│   ├── v8_m1_hdl_v1{,_app,_task}  v8_m1_hdl_v2  nist_mapped_v1  m2_far_est_v1_task
│   └── legacy/           # 死描述符/目录（只进不出）
├── real_lite3_20261103/  # 平台 configs/lite3/*.app.yaml 引用，原位零操作
├── worlds/
└── legacy/               # 根级死件（2D 残留/台账/旧 nist 变体）
```

## 2. 与卡面清单的偏差（重要，L1 请重点核）

初版验收把 `generated/` 中 6 件列为死件；按引用面扫描发现它们是**活夹具**，移走会使
verification catalog 套件转红，故回迁原位：

| 件 | 活消费者 |
| --- | --- |
| `nist_mapped_v1.json` | `far/tests/test_native_references.py:29`（硬加载，无 skip） |
| `v8_m1_hdl_v1{,_app,_task}` | `local_native/tests/test_support_assoc*.py`、`fixtures/map_combos/m1_{synth,slam}.json`、`scripts/verify/p4_nav_hdl.sh:22` |
| `v8_m1_hdl_v2.json` | `fixtures/graphs/graph_3d_m*.yaml` map_json 默认（9 处）；`fixtures/apps/m2_far_est_r401c.yaml` 声明 `map:{id:v8_m1_hdl,version:2}`——registry 条目已随 T-05 裁剪，app 解析 fail-closed，文件保留供图谱默认与后续重登记 |
| `m2_far_est_v1_task.json` | `fixtures/apps/m2_far_est_r401c.yaml:8` task 声明（app 先 get_map 后读 task，现 registry 下 app 整体 fail-closed）；脚本 `scripts/verify/m2_loop_runner.sh:62` 实消费 |

证据：缺 `nist_mapped_v1.json` 时 `global.far` FAIL（`suite_global_far_without_nist_mapped.json`，
reason `rc=1 expected 0`）；回迁后 `global.far` PASS、`local.native` PASS（`suite_*.json`）。
`local.native` 缺 `v8_m1_hdl_v1.json` 时 8 例 SkipTest，回迁后 18 例通过。

真正移入 `generated/legacy/` 的：`mapped_m1_v1` 三件（tracked，改名）、`ramp_scan10_v1.json`
（tracked，改名）、未追踪死件 `evt_preview_stairs_v1` 三件、`m2_far_est_v1_app.yaml`、
`v8_flat_full/r3/r4` 各三件、目录 `r3_01_ramp/`、`r3_03_{nist,ramp,repro,v2}/`。
本偏差是对卡面「已死」判断的实物修正，作用域仍在 `data/maps/` 内。

## 3. 移动清单（日志原件）

- 根级 8 件 → `legacy/`：`moves_root.txt`（`mv -v` 全部“已重命名”，rc=0）。
- `generated/` → `generated/legacy/`：`moves_generated.txt`；其中 6 件随后回迁，见 `moves_restored.txt`。

## 4. 活件零改动

- tracked 11 件当前 sha 与 git HEAD **SAME**；4 件 relocated 为 **RENAME-SAME**（逐字节同 blob）：
  `kept_sha_vs_head.txt`。
- `real_lite3_20261103/`、`worlds/` 与本轮活件均未被任何 mv 触碰；2026-12-11 15:40 后 mtime
  命中 0（同文件末节）；sha 快照见 `kept_sha.txt`。

## 5. 判据与扫描

- `reference_scan.txt`：活/死件逐一引用面（文件:行）。
- `pcd_scan.txt`：全仓 PCD 仍仅 `note/…/R3-01/ramp_band/ramp_scan10_multi.pcd` 一份证据副本。
- 套件：`suite_global_far.json`（PASS）、`suite_local_native.json`（PASS）、
  `suite_global_far_without_nist_mapped.json`（FAIL 对照，仅用于偏差举证）。
- **L1 独立复核**：PASS（审 `b324b5a6`＋`42211cf4`；报告 `L1_独立复核报告.md`）。N1–N5 已随
  归档提交勘误（README 补 `nist_mapped_v1` 行、§7 模板差异与 `two_level_boxes=2`、
  `r3_support_routes.py:51/86` 归属、本文件 v8_m1_hdl_v2 表述、未追踪标注与 `test.world` 索引）；
  N6 为证据计数口径说明（施工提交 12 件＋L1 报告＝13 件）。

## 6. 边界

- 未改 PCD/判据/阈值/launch/registry 内容（registry 5 条目均指向在位活件）。
- 未处理文档面旧路径（`note/10_真机上机Runbook.md`、console 静态 `ui/assets/data/maps.json`
  的 2D 陈旧条目）——属 fail-closed/文档面，另案。
- 空 `combos/` 已删除（ignored 面，无入仓影响）。R5-01 出口仍「未达」。

## 7. 目录

```
00_READING.md              本文件
moves_root.txt             根级 8 件 mv 日志
moves_generated.txt        generated 移动清单说明
moves_restored.txt         回迁 6 件说明
final_tree.txt             最终树
reference_scan.txt         活/死引用面扫描
pcd_scan.txt               全仓 PCD 扫描
kept_sha.txt               保留件/real/worlds sha 快照
kept_sha_vs_head.txt       活件 vs HEAD、改名校验、未触碰窗口
suite_global_far.json      global.far PASS
suite_local_native.json    local.native PASS
suite_global_far_without_nist_mapped.json  FAIL 对照
L1_独立复核报告.md         独立 L1 PASS（b324b5a6＋42211cf4；N1–N6）
```