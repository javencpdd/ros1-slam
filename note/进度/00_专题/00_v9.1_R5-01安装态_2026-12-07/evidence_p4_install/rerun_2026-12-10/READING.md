# P4 HDL 三工况 · 干净代际复跑（2026-12-10）

> 最新更新时间：2026-12-10。任务 `T-20261208-12`（P4 HDL 安装态三工况）。只跑证据、保原判据；
> locloss 按缺 gate 单独登记，不混算。**三工况均未进入判据（INVALID）**，不写 PASS。
>
> **⚠ 作废声明（L1 round1 B1/B2，2026-12-10）**：本跑虽 export 了 GAZEBO_PLUGIN_PATH，但
> `m2_gazebo.launch` 用 `$(optenv NAV_INSTALL_PREFIX)/lib` **覆写**该变量，而容器基础环境把
> `NAV_INSTALL_PREFIX` 指到旧代际 `c2e0fac6` ⇒ gazebo/livox 插件仍来自旧代际；驱动日志与退净断言
> 也未归档。**本目录证据仅作过程留痕，不作代际身份绑定**；合格证据见 `../rerun2_2026-12-10/`
> （已 `export NAV_INSTALL_PREFIX=8139fc47…`、驱动日志与 teardown 已归档）。

## 0. 代际与链路

- 代际：`8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b`
  （identity `39cb9f21…`，见 `identity.sha256`；含 launch 外参修复与节点侧外参校验）。
- HDL 链：`roslaunch lite3_bringup mode_sim_hdl.launch map_name:=lite3`（安装树；含 m2_gazebo）。
- 环境要点：容器基础环境 `GAZEBO_PLUGIN_PATH` 指向**旧代际 c2e0fac6**，首次启动实测 livox 插件/csv
  从旧代际解析 ⇒ 该跑作废；本证据的跑次已显式 `export GAZEBO_PLUGIN_PATH=<8139fc47>/lib:…` 钉死。
- 旧证据保留：`../P4_INSTALL_ATTEMPT.md`、`../nav1/`、`../nav2/`、`../align_probe/` 未改动。

## 1. 三工况结果（原判据，未改阈值）

| 工况 | place `est_gt_offset`（限 0.15 m） | 结果 |
| --- | --- | --- |
| nav | **21.842 m** | 定位未收敛 ⇒ 拒绝验收；`p4_nav_hdl rc=9` ⇒ **INVALID** |
| obstacle | **9.999 m**（探针未配对到 /hdl_odom–GT，哨兵值） | 同上 ⇒ **INVALID** |
| cancel | **9.999 m**（同上） | 同上 ⇒ **INVALID** |

结论行（各 `*.stdout`）：「定位未收敛：拒绝在该状态下跑验收」→「ABORT：p4_nav_hdl rc=9」→
汇总 0 PASS / 其余未通过。**三工况未进入判据**；HDL 估计器在该链上仍发散（与 12-08 的
11.8/31.9 m 同族，未因 LIO 外参修复而改变——HDL 不消费 faster_lio 的外参）。

## 2. 本次定位到的三层缺陷

1. **渲染入口漂移（本卡已修，卡 scope 内）**：R4-07I 迁移后 `p4_nav_hdl.sh` 仍调用
   `$FW/cli.py`（已不存在）⇒ `GATE_FAIL: 渲染失败`。已改为
   `navigation/platform/nav_platform/src/nav_platform/assembly/cli.py`（参数同形）。
   本跑实测 `render.json = {"ok": true, "digest": "243c640ac1e8…"}`，graph.launch 正常生成。
2. **安装态装配就绪失败（out of scope，登记）**：`tooling/far_overlay/env.sh` 会重新 source
   R4-06 遗留的 `ws/devel` 与 `ws/.profiles/x86_sim/src` 并前置——混合了旧视图；装配时
   `lite3_global_planning/run_topic_node.py`、`lite3_local_planning/v8_path_goal.py`、
   `lite3_local_planning/run_local_ros_node.py`、`local_motion/run_cmd3d_mux.py` 四个节点
   `cannot launch`（包在 8139fc47 安装树中可 `rospack find`、脚本可执行，问题在 env 混合）。
   结果 `readiness VERDICT FAIL nodes=9 topics=5`（`/v8/local/pose` 无流、`local`/`mux3d` 不在册）。
   修复面在 `tooling/far_overlay/env.sh`（或让 p4 链以 install 为唯一源），**不在本卡 scope**。
3. **HDL 估计器发散（阻塞未变）**：place 21.842 m；obstacle/cancel 探针 9.999（未配对到读数）。
   与 `../align_probe/align.out`（t+10 −49 m、t+20 −382 m）同族。退出条件不变：
   **HDL 稳定且 gate 可注入后跑三工况**。

## 3. 附带读数

- `ev/obstacle.json`：场景级障碍探针（A_complex/A2_lshape 等）落盘，但**不是本工况判定**——
  判定必须在 place/装配就绪之后，故本跑不引用它作 PASS。
- locloss：本链缺 `hdl_gate`（T-44 已登记 INVALID），按卡继续**单独登记、不混算**。
- 退净：驱动尾部四口零监听、无 gzserver/hdl/rosmaster 残留（`-- teardown --` 段）。

## 4. 文件

`nav|obstacle|cancel.stdout`（主 stdout）、`ev/`（render.json/plan.json/graph.launch/readiness.json、
`*_setup.log`、`*_graph/` 日志与 scene、`obstacle.json`、`run.log`）、`hdlchain.log`、`driver.log`、
`identity.sha256`。判据件 `p4_regression.sh` 未改；`p4_nav_hdl.sh` 仅渲染入口修复（见 §2.1）。

## 5. 边界

- 未改判据/阈值/世界件/GPU 配置；未改 LIO/HDL 算法参数；locloss 不混算。
- 本卡交付＝安装态 harness 推进（渲染修复）＋三层缺陷定位＋三例 INVALID 原件；
  **不写 P4 HDL PASS**；出口与阻塞按主理人后续裁定。