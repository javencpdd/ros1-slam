# T-20261218-10 · P4 HDL 最终代际 arrival005 四工况复评

> 最新更新时间：2026-12-18；负责人：qoder；边界：仅 x86 仿真与仓内代码/证据；真机/ARM **NOT_RUN**；只 commit 不 push；不修改生产阈值/判据与 `p4_judge.py`，旧证据不回改。

## 1. 口径与夹具

- 评测代际：`f2521ea2bef977239213ab80e79f96796b688dd17f2e7ac457956daa6ed17308`（x86_sim 最新安装代际，容器 `ros1-slam-sim`）。
- 外部 Gazebo + HDL 链：`roslaunch bringup mode_sim_hdl.launch map_name:=../../note/进度/00_专题/00_v9.1_R5-01_T12_HDL_2026-12-16/fixtures/m1_world_scan_map`；
  隔离 `ROS_MASTER_URI=http://127.0.0.1:11313`、`GAZEBO_MASTER_URI=http://127.0.0.1:11355`。
- 评测夹具（沿用 T-20261216-03 已登记副本，哈希见 `fixture_hashes.txt`）：
  - `fixtures/graph_3d_m1_world_hdl_bt_gated_arrival005.yaml`（sha256 `977f4c86…`）
  - `fixtures/local_native_app_mapped_hdl.yaml`（sha256 `7cba19c7…`，仅 `goal_tolerance_m=0.005`，生产夹具/阈值未改）
  - T12 对齐地图 `fixtures/m1_world_scan_map.pcd`（sha256 `6372ebda…`）
- `scripts/verify/p4_judge.py` 未修改（sha256 `3782c515…`）；四工况原判据：normal/obstacle/locloss/cancel。
- 运行命令（容器内）：
  `timeout 1500 env P4_WS_SETUP=<f252>/install/setup.bash HDL_INSTALL=1 EV_ROOT=<本目录>/p4_final GRAPH=/tmp/p4graph/graphs/graph_3d_m1_world_hdl_bt_gated_arrival005.yaml POSE_TOPIC=/hdl_odom_gated ANCHOR_TOPIC=/hdl_odom_gated HDL_GATE_SERVICE=/hdl_gate/set_enabled PLACE_GT_SHIFT_X=0 PLACE_GT_SHIFT_Y=0 START_X=0.05 START_Y=-0.05 GOAL_X=-0.85 GOAL_Y=-1.25 EXPECT_NODES=9 bash scripts/verify/p4_regression.sh`

## 2. 四工况复评结果

**结果：2 PASS / 2 未通过（原判据；失败原样保留，不造绿）**

| 工况 | 判定 | 读数 / 备注 |
| --- | --- | --- |
| 1 正常导航 | **FAIL** | `nav_probe.json` duration=140 s，`gt_dist_to_goal_m=0.376`、`est_dist_to_goal_m=0.393`、`bt_arrived=false`、`bt_outcome=failed`，`frames=321`、`travel=1.065 m`；`p4_judge` FAIL（BT 未报 reached / gt 未到 0.15 m）。 |
| 2 障碍安全 | **PASS** | 离线 A2/A/B/C/D 全 PASS；在线 `obstacle_inmotion.json`：`spawned=true`、`moving_before_spawn=true`、`box_at=[1.193,-0.1]`、`penetrations=0`、`max_zero_run_s=3.36`、`max_travel_m=0.213`、`deleted=true`、`verdict=PASS`。 |
| 3 定位失效 | **FAIL** | `loc_stop.json`：`stop_delay_s=0.101`、`gt_coast_after_inject_m=0.006`、`moving_at_inject=true`、`max_speed_after=0.0`；`loc_recovery.json` `pass=true`（恢复 10 s 无复动）；但 `loc_rearm.json` `bt_reached=false`、`rearmed=false`（`travel_m=1.2048`、`gt_travel_m=1.2358`、`meta_msgs=1`），`p4_judge` 判 FAIL（新任务未解锁/BT 未 reached）。 |
| 4 取消安全 | **PASS** | `cancel.json`：`motion_seen=true`、`ack=1:cancelled`（ACK 2.405 s）、`stop_delay_s=0.04`、`gt_coast_after_inject_m=0.0221`、`zero_window_sim_s=11.34`、`gt_move_within_5s_sim_m=0.0102`（≤0.05）；`cancel_replay.json` `replay_rejected=true`/`fresh_accepted=true`/`pass=true`。 |

- 复评说明：
  - 首次误在无 GPU 的 `ros1-slam-sim` 容器整组运行（`p4_final/`），结果 1 PASS（obstacle）/3 未通过（nav/loc FAIL、cancel 因未覆盖 `CANCEL_START_X/Y` 跑到默认 5.2,2.45 而 INVALID），仅作诊断原件保留，不作最终判定。
  - 最终判定使用与 Console `p4_hdl` 约定一致的 `ros1-slam-sim-viz` 容器逐项独立复跑（`p4_viz/`，四工况各一份 probe JSON 汇总到 `p4_viz/judge_root`）：`p4_judge_summary.txt` 为 **2 PASS / 2 未通过**（obstacle/cancel PASS，nav/loc FAIL），`judge_rc=1`。
  - 与 T-20261216-03（c05e56ba 历史 4/0）不同；本卡如实记录 f252 新代际结果，不把历史 PASS 洗成新代际结果，也不改阈值/判据。nav/loc 失败（BT 未 reached / rearm 未解锁）原因未定，需另诊断；本次运行宿主机 load average 约 20，探针按墙钟 140 s 计时，是否受实时倍率影响未作结论。
  - `hdl_chain.log`/`roscore.log`/`cleanup.txt` 记录外部链启动与退净（sim-viz 内外部链已停止）；`p4_graph` 夹具副本哈希与归档一致（`fixture_hashes.txt`）。

## 3. 证据与边界

- 证据：`fixture_hashes.txt`、`p4_final/`（`run.log`、`p4_judge_summary*.txt`、`nav_case/`、`obstacle_case/`、`loc_case/`、`cancel_case/` 相关 JSON/日志、`hdl_chain.log`、`roscore.log`、`cleanup.txt` 等）。
- 判据/阈值未改；失败或 INVALID 原样保留，不造绿；真机/ARM NOT_RUN；独立 L1 复核后归档报告。
