# T-20261209-04 · 仿真 Stage A 转向原始 bag 采集（供跨 LIO 对照，诊断）

- 卡：`.ai/tasks/T-20261209-04.md`｜负责人 `qoder`｜代次 1｜基线 `7740ebfb`
- 依据：`.ai/PLAN_SIM_BAG_FOR_CROSS_LIO_2026-12-09.md`（主理人转建卡；Gazebo 作业窗批准用于本卡）
- 目的：在 4.85 m 转向场景录一份**原始 rosbag**（非 jsonl 抽取），供仓外 Super-LIO 回放，判定仿真转向发散是否为 FAST-LIO 实现特异；本卡只产出有效 bag，不给跨算法结论
- 代际：`b4dec08eb242294adb628bdf39bbedb88a5acc60d7cc1e664af3a7d9fabc3373`（identity `d8280a87…`、lib `a4cb2e11…`；沿用 T-58 诊断代际，未重建、未改代际）
- 跑次：`run1/`（一次 Stage A，含 jsonl 抽取与原始 bag）

## 0. 结果

- **bag 有效**：`turn_raw.bag` 71.2 MB、42,325 条、仿真时长 **30.744 s**（15.77–46.51），九话题齐全；sha256 `ac5d3403…`。
- **本轮复现发散**：`SMOKE_LIO lio_loop=112.216 m`、A③ 漂移 **0.730 FAIL**、A④ 飞点 **0.1463 FAIL**、`SUMMARY pass=9 fail=2`。与 T-52～T-58 同族 FAIL（其 lio_loop 约 13.8–225 m；本跑 112.2 m 在量级内），证明 bag 录到的是发散轮。
- **转向窗覆盖完整**：25–40 s 内 `/rslidar_points` 147 帧（max gap 0.203 s）、`/livox/imu` 3,001 条（0.005 s）、GT 751 条（0.02 s）、`/Odometry` 与 `/cloud_registered` 各 147 帧（0.2058 s）、`/tf` 898 条（0.02 s）；`/tf_static` 3 条（latched，仅验存在），`/cmd_vel` 1,142 条（Twist 无头，仅验存在）。
- **同轮 jsonl**：`capture/` 保留 `imu/cloud_time/gt/odom/cmd.jsonl` + `meta.json`（71.1 s 墙钟，phase 走完 out→turn→back→post）；`run_meta.json` 绑定同一 run_id/代际/起止时间与 bag sha。

## 1. 采集方法

- `scripts/verify/lio_turn_bag_hook.sh` 经 `M2_SMOKE_HOOK` 挂入 Stage A：节点就绪后同时启动既有 `lio_turn_capture.py`（jsonl）与 `rosbag record`（原始消息流），钩子立即返回。
- `scripts/verify/lio_turn_bag_run.sh`：设代际/输出/探针环境，调既有 T-57 诊断链跑 Stage A（`PLANE_THR=0.10`、update probe/state dump/cloud probe 同 T-58），结束后向 capture/rosbag/cloud probe 发 SIGINT、等待落盘并强杀残留，写 `meta.json`。
- 话题：`/clock /rslidar_points /livox/imu /sim/odom_gt /Odometry /tf /tf_static /cloud_registered /cmd_vel`（前七个为规划必需，后两个为相位/回放辅助）。
- **未改** launch/world/判据/阈值/生产配置/安装代际；Gazebo 独占窗内起停。

## 2. bag 核验（`rosbag_info.txt`、`bag_check*.json`）

| 话题 | 总数 | 25–40 s 内 | 25–40 s max gap | 判定 |
|---|---:|---:|---:|---|
| `/rslidar_points` | 303 | 147 | 0.203 s | OK |
| `/livox/imu` | 6,149 | 3,001 | 0.005 s | OK |
| `/sim/odom_gt` | 1,537 | 751 | 0.020 s | OK |
| `/Odometry` | 302 | 147 | 0.2058 s | OK |
| `/tf` | 1,839 | 898 | 0.020 s | OK |
| `/tf_static` | 3 | — | — | 存在（latched） |
| `/cloud_registered` | 302 | 147 | 0.2058 s | OK |
| `/clock` | 30,748 | 15,001 | 0.001 s | 回放时钟 |
| `/cmd_vel` | 1,142 | — | — | 存在（Twist 无头） |

- 全窗另有 [20,45] 口径（`bag_check.json`）同样 PASS；`rosbag info`：duration **30.744 s**、start 15.77、end 46.51、compression none、83 chunks、6 类型。
- **时间基准**：bag 与消息头均为**仿真时间**（`/clock` 回放前进）；回放须 `--clock` 且 `use_sim_time=true`，否则时间轴错位。`rosbag info` 的 duration 是仿真时长（墙钟约 71 s，RTF≈0.43）。

## 3. 同轮 jsonl 与结果

- `capture/meta.json`：duration 71.1 s、phase_end=post；phase_log：out→turn→back→post；计数 imu 6,187、cloud 305、gt 1,546、odom 304、cmd 1,151（与 bag 同源；起停时刻略有先后，故与 bag 计数差 2–38 条：cloud/odom 2、gt/cmd 9、imu 38）。
- `run_meta.json`：run_id=run1、generation=b4dec08e…、started/ended UTC、Stage A 读数、bag sha/size/duration、jsonl 摘要。
- Stage A：`lio_loop=112.216`、`gt_loop=0.730`、`lio_gt_delta=111.486`、samples=250；A③ 0.730 FAIL、A④ 0.1463 FAIL；A① 9.9 Hz、A② 200 Hz、A0 RTF 0.437 PASS；样张 sha 未变。
- update probe/state dump/cloud probe 同轮留存（`update_probe.jsonl`、`faster_lio_state.jsonl`、`cloud/`），可作 bag 与既有诊断链的交叉核对。

## 4. 退净

- `run1/exitclean.txt`：本跑派生进程零命中（rosbag/capture/gzserver/roscore/m2_smoke），11311/11312/11313/11345 零监听，`rosnode list` 失败（master 已退）。
- smoke 自身退净三判（端口/身份/进程）PASS；`roslogs/` 归档 gazebo/mapping/stageA/exitbase/exitclean 与 sha 清单。

## 5. 文件

- `run1/turn_raw.bag`（71.2 MB）＋`turn_raw.bag.sha256`＋`rosbag_info.txt`
- `run1/bag_check.json`（20–45 s）、`bag_check_turn.json`（25–40 s）
- `run1/capture/`（jsonl+meta）、`run1/update_probe.jsonl`、`faster_lio_state.jsonl`、`cloud/`、`roslogs/`、`console.out`、`meta.json`、`run_meta.json`、`params.txt`、`exitclean.txt`
- 工装：`scripts/verify/lio_turn_bag_hook.sh`、`lio_turn_bag_run.sh`、`lio_turn_bag_check.py`（沿用 `lio_turn_capture.py`、`lio_t57_plane_diag.sh`）

## 6. 边界与后续

- 本卡只产出 bag；**跨算法回放对照在仓外**（Super-LIO `/tmp/super_lio_test`），判据只用回环误差+逐帧连续性，不用 A④（话题语义不同）。
- 真机 bag/PCD/借件仍在仓外，不入库；不改判据/阈值/生产件；只 commit 不 push。
- 回放提示：`rosbag play turn_raw.bag --clock`，并确保 `use_sim_time=true`；若外部 LIO 期望 wall 时间，须先转换时间基准并标注。