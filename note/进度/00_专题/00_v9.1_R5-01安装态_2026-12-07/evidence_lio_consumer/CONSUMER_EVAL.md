# LIO 消费侧路径评估（C16 vs Velodyne，只读）

- 任务：`T-20261208-27`；输入侧 `T-20261208-26` 已把 `/rslidar_points.time` 从全 0 改为
  真实逐点秒值（0.00584–0.094495 s）。
- 本卡不改 vendored/launch/yaml/阈值；只列差异与单变量方案。
- 代码行号以现 HEAD 为准（`consumer_grep.txt` 为 grep 原件）。

## 1. C16Handler（当前 `lidar_type: 4`）

- `pointcloud_preprocess.cc:194-226`：读 `leishen_ros::Point`，只取 x/y/z/intensity；
  `:219` 明确 `added_pt.curvature = 0.0f; // C16 msg has no per-point time; ... keep zero`。
- 自遮挡：`:208` 走 `C16SelfMaskHit`（机体长方体，C13=乙），保留近场障碍；
  兜底球 `blind=0.2` 是第④道。
- ⇒ 输入 `time` 再真实，C16 分支当前**不会**用它；deskew 仍关闭。

## 2. VelodyneHandler（`lidar_type: 2`，未启用）

- `:116-190`：读 `velodyne_ros::Point`（x/y/z/intensity/time/ring），
  `:134` 以末点 `time>0` 判 `given_offset_time_`，`:158`
  `curvature = time * time_scale_`（curvature 单位 ms）。
- 点过滤：`:187` 只有 `blind_` 球（0.2），**不走** C16 的机体长方体自遮挡。
- 与当前 adapter 的契约：adapter 输出 `DTYPE_OUT` 正是
  `x@0/y@4/z@8/intensity@16/time@20/ring@24, step=32`（`sim_adapter.py:55-58`），
  字段布局与 Velodyne `Point` 同形；`time` 已为秒，若走 Velodyne 需 `time_scale=1000`
  才能得到 ms。
- 但 `faster_lio_outdoor.yaml:33-39` 明确写“绝不可修正为 2：VELO32 解析 Velodyne
  字段布局，Mid-360 不匹配”。该注释针对**真机 Mid-360 原始输出**；本仿真链路已经过
  `sim_adapter` 重排为 Velodyne 布局，所以字段层面**可兼容**，但失去 C16 机体盒
  自遮挡，P4 近场障碍可见性有回归风险。是否允许改这一守护注释，须另裁。

## 3. 单变量方案

| 方案 | 改动面 | 优点 | 风险/代价 |
| --- | --- | --- | --- |
| **A. C16Handler 消费 time** | vendored `pointcloud_preprocess.cc`：把 C16 的输入点类型改为带 `time` 的结构（或加 time 字段），`:219` 改为 `curvature = time*1000` | 保留 C16 机体盒；真正修 deskew；改动集中一处 | 修改 vendored faster_lio，违反“第三方原样”红线，需显式例外/登记 note/04 |
| **B. 仿真 launch 切 Velodyne** | sim launch 覆盖 `lidar_type=2`、`time_scale=1000`（不改 vendored/yaml） | 不碰 vendored；adapter 布局已同形 | 只留 blind 球、失去 C16 盒；与 yaml “绝不可”注释冲突；P4 可见性风险 |
| **C. 继续 C16 + 0 time** | 无（现状） | 零风险 | 转向帧内运动不补偿，B0 结论不变 |

## 4. 建议

- 若允许对 vendored faster_lio 做一次显式例外：选 **A**，一变量、保留 C16 自遮挡，
  与输入侧 `time` 直接对接；改后同代际 Stage A 复跑，看 A④/`lio_loop`/转向起点是否改善。
- 若不接受 vendored 改动：只能做 **B** 的**诊断性**对照（明确标注 loss of C16 box），
  不得据此直接替换生产路径；需先裁 yaml 注释与 P4 风险。
- **C** 不作为候选，因为输入侧已落地而消费侧仍丢弃。

## 5. 证据

- `consumer_grep.txt`：C16/Velodyne/yaml/adapter 行号原件。
- 输入侧读数：`../evidence_lio_time_input/READING.md`（294/294 帧 time 非零）。
- 本卡零改动；未跑仿真、未改 vendored/launch/yaml/阈值。