# R5-01 SCAN 安装态验证（2026-12-07）

> 最新更新时间：2026-12-08

- 任务：`T-20261208-01`；源提交 `83f2518e`（资源随壳包安装）。
- 安装代际：`10644a5655…`（identity `e7662526…`，由 83f2518e 正式重建）。
- 启动方式：`SCAN_WS_SETUP=<gen>/install/setup.bash`，stack 各包由 install 的
  `share/` 解析；probe 与场景夹具读仓库。

## 1. 安装资源修复

- 根因：`70_scan.launch` 默认 `$(find scan_planner)/launch/advanced_param.xml`，
  而 `scan_planner` 安装面只有 msg/cmake；正式 install 启动 SCAN 时参数件缺失。
- 修复：上游件逐字节复制为 `lite3_scan/launch/scan_advanced_param_base.xml`
  （`cmp` 0 差异），`70_scan` default 改指壳包；上游原件未改。
- 安装验证：新代际 install 内两种文件均在位；`v_scan_launch_expand.sh` 安装态
  **8/8 PASS**（L3 解析到 install 的 `lite3_scan/launch/lio_relay_sim.launch`，
  L8 参数件在 install 壳包面）。

## 2. 正常工况（`evidence_scan/normal/`）

- 链路从 install 启动：Gazebo 插件日志明确
  `load csv file name:<install>/share/livox_laser_simulation/scan_mode/mid360-real-centr.csv`，
  `data size:800000`；BT/SCAN 节点 7/7。
- 本工况未传 spawn 参数，`m2_gazebo` 采用默认 `(0,0)`；BT 目标
  `(-0.474, 3.598, 0)` 与 SCAN 首段 `start=(-0.0918,-0.00295)` /
  `goal=(-0.463,3.49)` 同帧，目标/坐标系一致。
- 结果：`probe.json` **FAIL**，`outcome=failed`、`path_points=120`、
  `reached_s=176.4`、`dist_end_m=3872.659`、`arrived=false`。
- 判定：**既有 SCAN 执行/里程计发散缺口**——规划器后续重规划段
  `start=(1.43,-2.64)`、`(2.63,-5.2)`、`(3.36,-8.09)` 持续漂移，与 I-3 登记的
  正常工况 odom 发散同类；非本次安装资源缺陷。安装接线本身成立（资源在 install、
  节点 7/7、插件从 install 加载、规划器有 120 点输出）。
- 处置：分项登记为 SCAN 局部执行缺口，修复涉及里程计/规划链（另裁）。
- **2026-12-10 复跑以 §5 为准读**：正常工况在最终干净代际 `8139fc47…`（identity `39cb9f21…`、
  提交 `c52b5ca0`）按原判据 **PASS**（`dist_end_m=0.072`、`arrived=true`、`reached_s=31.29`）；
  本节 `probe.json` **FAIL**/`dist_end_m=3872.659` 为 2026-12-07 历史读数（代际 `10644a56…`），原文保留不改。

## 3. 取消 / 定位失效 / 障碍

- **取消 FAIL**（`evidence_scan/cancel/probe.json`）：`cancel_to_zero_s=0.001` 但
  `still_disp_m=0.4983`；`cancel_ack=null`，`bt_outcome=cancel_unacked`。
  即 SCAN/BT 链**无取消 ACK 消费者**，取消后仍发生 0.4983 m 位移；与 I-3 既有缺口一致。
- **定位失效 PASS**（`evidence_scan/locloss/probe.json`）：断流后
  `kill_to_zero_s=3.572`，`still_disp_m=0.0`，恢复不复动。
- **障碍 NOT_RUN**：需先证注入进入栅格（I-3 曾 INVALID 0<20 点）；本轮未取得
  有效注入回读，按“先证输入再判决”不作 PASS/FAIL。
- 缺口登记：SCAN 局部执行/坐标、plan_manage 无 install 规则（launch 不入安装树）、
  `scan_bt_bridge` 无 cancel 分支、FAR 跨层待裁、Safety 最终授权、OPN-03 在线 CAP。

## 4. 诚实边界

- SCAN 正常未达成，不把“链路起来/资源可解析”当工况 PASS。
- 仿真结果不构成真机许可。

## 5. 2026-12-10 复跑：最终干净代际 SCAN 正常 PASS（以本节为准读）

- 任务 `T-20261210-08`；代际 `8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b`
  （identity `39cb9f21…`）；提交 `c52b5ca0`（证据）＋`c8ae7a62`（L1 归档与订正）。
- 入口同 §2：现行 `v_scan_bt.sh` 安装态路径 `SCAN_WS_SETUP=<gen>/install/setup.bash`，默认 spawn/world；
  本轮显式 `NAV_INSTALL_PREFIX=<gen>/install`（`m2_gazebo.launch` 用 `$(optenv NAV_INSTALL_PREFIX)/lib`
  覆写插件路径，容器基础值指旧代际）——实测 csv 来自新代际、`c2e0fac6` 零命中、`[extrinsic] T(3)/R(9)` 回执在。
- 读数：`probe.json` `verdict=PASS`、`outcome=reached`、`path_points=120`、`ready_s=0.16`、
  `reached_s=31.29`、`dist_end_m=0.072`、`arrived=true`、`planner_mode=signal`；
  replan 起点 5 段沿走廊推进（`(0,0)→(-0.086,0.683)→(-0.277,1.37)→(-0.465,2.01)→(-0.505,2.66)`），
  无 §2 记录的 `(1.43,-2.64)` 式漂移；SCAN 到达监视器 `dist=0.089 m held ≤0.20 m/1.12 s`；
  节点 7/7；退净零残留、11313 监听 0。
- 与 §2 旧 FAIL 的差别：旧（`10644a56…`）`dist_end_m=3872.659`/`arrived=false`/`reached_s=176.4`；
  差别来自外参修复后的最终代际（只陈述读数变化，不作因果外推）。
- 证据：`evidence_scan/normal_clean_2026-12-10/`；旧 `evidence_scan/normal/` 原件保留。
- 边界：不改判据/阈值/场景/world/生产件；本节不构成正式出口（出口仍「未达」）。
