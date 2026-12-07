# R4-07I-3 SCAN 七包迁移与自身取证 · 证据（2026-12-07）

- 任务卡：`T-20261207-64`；基线：`9dea77cc`；迁移提交 `b76fea67`。
- 依据：`note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/裁决记录.md` §5.2（I-3 不变）。

## 1. 迁移与同字节

- 七包自 `ws/src/30_3rd/` 同字节迁入 `navigation/vendored/30_3rd/`（原布局）：
  `bspline_opt`、`path_searching`、`plan_env`、`traj_utils`、`plan_manage`（ROS 名 `scan_planner`）、
  `elevation_mapping`、`message_logger`。
- 逐件比对（`blob_compare.txt`）：pre=138、post=146，**same=138、changed=0、missing=0**；
  extra 仅 8 份登记文档（7×PROVENANCE + 目录 README）。
- 基线：`scan_src_baseline_49.sha256` 从新根 `LC_ALL=C sha256sum -c` **49/49**；
  未入基线包 `elevation_mapping/message_logger` 与登记件一致（FD-H N6 PASS）。
- FD-H：`PASS=8 FAIL=0 ABSENT=1`（活体面按设计未跑）。

## 2. 构建与安装

- 新代际 `66e664da8a3507b4a02c6eddb848540d46289de35b8d7456fb0350c4e03a27e0`
  （identity_sha256 `34227c42…`），`BUILD_RC=0`（`build.log`）。
- 安装树：`symlinks=0`；七包 share 均在位；`install/lib/scan_planner/scan_planner_node` 可执行（`install_audit.txt`）。
- 既有缺口（登记，不改上游）：`plan_manage` 上游无 `install()` 规则 → `share/scan_planner` 仅 `cmake/msg/package.xml`，
  **launch/config 不入安装树**；SCAN 活体链因此使用代际 `devel`（源码视图，与历史一致），安装态无源码启动不成立。
  另：`navigation_safety` 的 devel 包装器不携带同目录 `velocity_limit` 模块，活体运行需
  `PYTHONPATH=navigation/platform/navigation_safety/scripts`（既有打包缺口，非迁移引入）。

## 3. SCAN 实际加载证明（活体，代际 devel）

`v_scan_bt.sh` 全链 7/7 节点在位（`cases/diag/probe.json` 与 harness.log）：
- `/scan_planner/goal` 发布=`bt_console`，订阅含 **`/scan_planner_node`**、`scan_arrival_monitor`、`scan_bt_bridge`；
- `/planning/bspline` 发布=`/scan_planner_node`，订阅 `closed_loop_controller`、`scan_bt_bridge`；
- 预热门 40 s 后发目标：占用图 `occ_width=148`，`bspline_msgs=4`，BT `path_ready`、`path_points=120`。

## 4. 四工况实跑读数（SCAN 自身证据，不代签）

| 工况 | 结果 | 关键读数 |
| --- | --- | --- |
| normal（手工链） | **FAIL** | path ready 120 点；outcome=failed（176 s）；末里程计距 6406.7 m（发散） |
| normal（官方 `SCAN_BT_PROFILE=flat`） | **FAIL** | path ready 120 点；outcome=failed（107 s）；末距 831.1 m（发散） |
| obstacle（P4 BT 注入） | **INVALID** | path ready 120；已注入 obs_5；`occ_pts_near=0<20`（扰动未入图） |
| cancel（运动中 BT 取消） | **FAIL** | `cancel_ack=null`、`bt_outcome=cancel_unacked`；归零后 5 s GT 位移 **0.5645 m**（未停稳） |
| locloss（运动中 kill faster_lio） | **PASS** | kill→命令归零 **0.578 s**；归零后 GT 位移 **0.0 m** |

- 结论：**迁移等价成立**（字节/门禁/解析/节点与规划面均一致）；**SCAN 四工况未全过**（normal FAIL、obstacle INVALID、cancel FAIL、locloss PASS），且失败模式与迁移面无关：
  1) SCAN 执行在现 m2 仿真链上出现里程计发散（手工链与官方 flat profile 同现象）；
  2) SCAN 桥无取消消费者：BT 取消 `cancel_unacked`，随后载体仍位移 0.56 m（取消停稳不成立）；
  3) P4 注入箱未被占用图吸收（`occ_pts_near=0`）。
  以上按“既有行为缺口”登记，保持为 R5/SCAN 长存义务，不以迁移完成替代验收。
- cancel 读数说明：探针在 cancel 时刻采样到 `/cmd_vel` 为 0（SCAN 脉冲式输出），`cancel_to_zero=0.0 s` 不作为
  达标证据；主判据取归零后 5 s 的 GT 位移。

## 5. 引用同步

- `test_extrinsics_repo.py`（lio_relay 允许项）、registry `manifest_local_planner_scan_planner.json`/`provenance_core.json`、
  `third_party_coverage.py` 与 test、FD-H `v_fd_h_name_contract.sh`、`v_tf_edge_conflict.sh`、`v_scan_o1.sh`、
  `v_scan_relay_equiv.sh`、scan README、仿真侧 `retake_driver.sh`/`v_w3_terrain_design_contract.sh`、`ws/README.md`。
- 新增项目侧探针（本卡）：`scan_cancel_probe.py`、`scan_locloss_probe.py`、`scan_diag_probe.py`；
  `bt_scan_probe.py` 增 `SCAN_GOAL_WARMUP` 预热门；`v_scan_bt.sh` 环境入口改为目标代际 devel（可 `SCAN_WS_SETUP` 覆盖）。

## 6. 文件

```text
blob_compare.txt / pre_blobs.tsv / post_blobs.tsv
plan_lite3.json / plan_x86.json
build.log / install_audit.txt
cases/{normal3,flat,obstacle,cancel,locloss,diag}/（harness.log、probe.json、scan.log、fsm_transitions.log 等）
```