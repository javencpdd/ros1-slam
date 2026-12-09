# P4 HDL 三工况 · 干净代际复跑（rerun2，2026-12-10）

> 最新更新时间：2026-12-10。任务 `T-20261208-12`。**代际身份干净**的合格证据；替代
> `../rerun_2026-12-10/`（经 L1 B1/B2 作废：`NAV_INSTALL_PREFIX` 未导出致插件仍来自旧代际）。
> 三工况仍**未进入判据（INVALID）**，不写 PASS；locloss 缺 gate 单独登记、不混算。

## 0. 代际与环境（本跑的干净性证据）

- 代际：`8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b`
  （identity `39cb9f21…`，`identity.sha256`）。
- 关键修复（相对首跑）：`export NAV_INSTALL_PREFIX=<8139fc47>/install`——`m2_gazebo.launch` 用
  `$(optenv NAV_INSTALL_PREFIX)/lib` 覆写 `GAZEBO_PLUGIN_PATH`，容器基础环境原把它指到旧代际
  `c2e0fac6`。本跑 `hdlchain.log`：livox csv 路径 = `…/8139fc47…/install/share/livox_laser_simulation/…`，
  `c2e0fac6` 命中 **0**。
- 链：`roslaunch lite3_bringup mode_sim_hdl.launch map_name:=lite3`（安装树，含 m2_gazebo）。

## 1. 三工况结果（原判据，未改阈值）

| 工况 | place `est_gt_offset`（限 0.15 m） | 结果 |
| --- | --- | --- |
| nav | **32.404 m** | 定位未收敛 ⇒ 拒绝验收；`p4_nav_hdl rc=9` ⇒ **INVALID** |
| obstacle | **9.999 m**（探针未配对到 /hdl_odom–GT，哨兵值） | 同上 ⇒ **INVALID** |
| cancel | **9.999 m**（同上） | 同上 ⇒ **INVALID** |

- 三次 `render.json` 均 `{"ok": true, "digest": "243c640ac1e8…"}`（渲染入口修复生效，见 §2.1）。
- 三次 `readiness VERDICT FAIL nodes=9 topics=5`，均同四行
  `cannot launch node of type [lite3_global_planning/run_topic_node.py] / [lite3_local_planning/v8_path_goal.py] /
  [lite3_local_planning/run_local_ros_node.py] / [local_motion/run_cmd3d_mux.py]`（见 §2.2）。
- 判定行（各 stdout）：「定位未收敛：拒绝在该状态下跑验收」→「ABORT：p4_nav_hdl rc=9」；0 PASS。
- 与首跑（21.842 m）比较：HDL 发散读数随跑次变化（21.8→32.4），**非 LIO 外参问题**（HDL 不消费
  faster_lio 外参），与 `../align_probe/align.out` 同族。

## 2. 三层缺陷（与首跑一致，本跑身份干净后仍成立）

1. **渲染入口漂移**：已修（`p4_nav_hdl.sh` 改 `src/nav_platform/assembly/cli.py`；render ok:true）。
2. **安装态装配就绪失败（out of scope，登记）**：`tooling/far_overlay/env.sh` 重新 source R4-06 遗留
   `ws/devel` 与 `ws/.profiles/x86_sim/src` 并前置（旧视图混入），装配时四个节点 `cannot launch`
   → `/v8/local/pose` 无流、`local`/`mux3d` 不在册 → readiness FAIL。修复面在 `tooling/`，不在本卡 scope。
3. **HDL 估计器发散（阻塞未变）**：place 32.404 m / 探针 9.999。退出条件不变：
   **HDL 稳定且 gate 可注入后跑三工况**。

## 3. 退净与边界

- 驱动尾部 `teardown.txt`：`four ports: none`、`no ros/gazebo procs`（已归档）；
  `driver.log`（全程 stdout）与三例 stdout 已归档。
- locloss：本链缺 `hdl_gate`（T-44 已登记 INVALID），**单独登记、不混算**。
- `p4_regression.sh` 未改；`p4_nav_hdl.sh` 仅渲染入口一处；未改判据/阈值/世界件/算法参数。
- 首跑 `../rerun_2026-12-10/` 保留为过程留痕（其 READING 已加作废声明）。

## 4. 文件

`nav|obstacle|cancel.stdout`、`ev/`（render/plan/graph.launch/readiness、`*_setup.log`、`*_graph/`、`obstacle.json`）、
`hdlchain.log`、`driver.log`、`teardown.txt`、`identity.sha256`、`L1_独立复核报告.md`（二轮）。