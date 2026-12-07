# T-20261208-29 · Velodyne 消费侧诊断（run1）

- 目的：同代际、同场景，只把 faster_lio 的消费路径从 C16 切到 Velodyne（`lidar_type=2`、
  `time_scale=1000`），看 deskew 是否救回 LIO。
- 方式：`scripts/verify/lio_velodyne_diag.sh` 生成 `/tmp` 的 launch/smoke 副本；生产
  `m2_mapping.launch`、`m2_smoke.sh`、yaml、vendored 一字未改。diff 见 `temp_diff.txt`
  （temp smoke 也把 Stage C 的 mapping 行改了，本跑只用 Stage A）。
- 代际：`6e2319fc…`（identity `45f517a7…`）；与 T-26 C16 对照同代际。
- 读数（Stage A 安装态，temp 副本）：

| 路径 | A④ | lio_loop | gt_loop | time 帧 |
| --- | ---: | ---: | ---: | --- |
| C16（T-26，生产路径） | 0.1220 FAIL | 114.714 m | 0.482 m | 294/294 非零 |
| Velodyne（本跑） | **0.1213 FAIL** | **54.064 m** | 0.490 m | 295/295 非零 |

- 本跑 `/rslidar_points.time`：295 帧全部非零，min 0.005840 s、max 0.094475 s，说明输入侧契约
  在 Velodyne 路径下也被消费（不再被 C16 的 curvature=0 抹掉）。
- 判读：Velodyne 路径让 `lio_loop` 从 114.7 m 降到 54.1 m，但仍是**几十米级发散**，
  A④ 仍 0.1213 FAIL；本轮 `gt_loop` 0.490 m 正常。**单靠切 Velodyne 不能作为解**。
  同时该路径失去 C16 机体盒、只留 `blind=0.2` 球，P4 近场障碍可见性有回归风险；
  yaml `:33` 也明写“绝不可修正为 2”。因此本跑只作诊断，不替换生产路径。
- 退净：四口零新增、本跑派生零残留；样张 `lite3.pcd` 起前=退后（`raw_logs/`）；世界件未留前后 sha，不作声明。
- 证据：`run1/cloud_time.jsonl`、`run1_console.out`、`run1.rc`、`temp_diff.txt`、
  `install_identity.txt`、`run1/raw_logs/`。

## 结论

- Velodyne 诊断不通过：deskew 消费发生了，但仍发散；不建议把 `lidar_type=2` 当生产修复。
- 若继续消费侧，选 **A**：给 C16Handler 一次显式 vendored 例外，直接消费 `time` 并保留
  机体盒；或转向 LIO 内部可观测（需另裁）。本卡零生产改动，不写 PASS。