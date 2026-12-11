# 地图资产清理与目录标准（T-20261211-04，2026-12-11）

> 最新更新时间：2026-12-11。按 26 张 PCD 底账与消费引用扫描，清理 **5 张旧仿真运行图**；
> 真机/第三方/证据副本零改动（保留 21 张删除前后 sha 全同）；`data/maps/README.md` 增补目录标准、
> 分类规则与删除台账指引。

## 0. 结论

| 项 | 结果 |
| --- | --- |
| 删除台账 | `legacy_deleted_manifest.csv`（删前生成；本目录 + `data/maps/` 各一份；5 行含 sha/POINTS/字节/mtime/分类/理由/替代/扫描结论） |
| 清理对象（全部仿真） | `data/maps/mapped_nist_gt1.pcd`、`ramp_multi_x10.pcd`、`ramp_multi_x40.pcd`、`ramp_multi_x50.pcd`、`sim_accumulated.pcd` |
| 零消费者证据 | `reference_scan.txt`：仅 note 证据/R0-02 sha 清单/生成工具默认路径/历史记忆注记；无 registry/launch/combos/生成 json 消费 |
| 保留件对照 | 21/21 删除前后 sha 全同（`kept_sha_before.txt`/`kept_sha_after.txt`/`kept_sha_check.log`） |
| 真机/第三方/证据副本 | `lite3.pcd`、`lite3_1007*`、`real_lite3_20261103/lite3.pcd`；imports 2、ndt_omp 2、hdl 地图链接；`note/…/ramp_band/ramp_scan10_multi.pcd` —— **零改动** |
| 目录标准 | `data/maps/README.md`：受管资产判据（须被 registry/launch/combos/生成 json/工具消费并登记 sha）、运行产物不入受管面、分类规则（真机/仿真/第三方样例/来源待查）、命名/子目录建议、删除台账指引 |

## 1. 判定依据（为何只删这 5 张）

- `mapped_nist_gt1`：与 `mapped_nist.pcd` 同字节（`8537cd2f…`），无消费；docker/README 明示
  「不能直接引用未生成的 `mapped_nist_gt1.pcd`」。
- `ramp_multi_x10/x40/x50`：R3-01 **v1** 采集中间件；融合资产改用 v2 集（x36/x48/scan10_multi →
  `data/maps/generated/r3_01_ramp/ramp_scan10_v2_fused.json`）；R3-01 NOTES 已登记 sha/参数可复算。
- `sim_accumulated`：`scripts/sim/cloud_accumulator.py` 的运行期产物（`ACC_OUT` 默认路径），无消费者，
  按需可再生成。
- 保留的受管仿真图（有消费）：`sim_venue`（mode_sim_hdl/m2_hdl 默认 map_name + sim 配置）、
  `m1_world_synth_v1`（combos m1_synth）、`mapped_m1`/`mapped_m1_gt1`（registry + generated json）、
  `mapped_nist`（nist_mapped/evt_preview）、`ramp_multi_x36/x48`、`ramp_scan10_multi`（fused json）、
  `ramp_scan10_sensor`（r3_03 ramp json）。
- 证据副本 `note/…/ramp_band/ramp_scan10_multi.pcd` 属证据面，按卡不动。

## 2. 目录

```
legacy_deleted_manifest.csv  删除台账（删前生成，5 行）
reference_scan.txt           五个候选的消费引用扫描（含规则说明）
delete_log.txt               删除动作与逐件 sha、删后 gone 判定
kept_sha_before.txt          删除前 21 张保留件 sha256
kept_sha_after.txt           删除后 21 张 sha256（与 before 全同）
kept_sha_check.log           kept 21 / same 21 / diff 0
```

## 3. 边界

- 只删仿真运行图；真机/第三方/证据副本零改动；未改任何 PCD 内容（保留件 sha 对照）。
- 未改判据/阈值/launch/估计器/gate；R5-01 出口仍「未达」。
