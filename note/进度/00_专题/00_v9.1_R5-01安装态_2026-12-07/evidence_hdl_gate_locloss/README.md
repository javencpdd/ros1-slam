# 安装态 hdl_gate 与 locloss 链补齐（T-20261210-16，2026-12-11）

> 最新更新时间：2026-12-11。闸门按 T-44 已验证的 **attach 口径**接入安装态：
> 本链 HDL 输出直接是 `/hdl_odom`（无 `/hdl_odom_raw`），故闸门附着为 **`/hdl_odom → /hdl_odom_gated`**，
> 节点名 `hdl_gate`（nav_platform 组件 `run_gate_relay.py`）；**正式注入面 = 服务 `/hdl_gate/set_enabled`**
> （std_srvs/SetBool）；`rosnode kill /hdl_gate` 只作旧记录/反控。locloss 已从「缺 gate 的 INVALID」
> 变为**可判定**（本轮按原判据 **FAIL**：仅「新任务未解锁」未过）。判据/阈值未改，HDL 估计器未改。

## 0. 结论

| 项 | 读数/结论 |
| --- | --- |
| gate 接线 | `mode_sim_hdl.launch` 增 `hdl_gate` 组件：`in_topic=/hdl_odom`、`out_topic=/hdl_odom_gated`、`enabled=true`（纯转发，不改变现行 `/hdl_odom` 消费者）；实读参数与服务见 `run2/gate_wiring.txt`、`gated_graph.diff` |
| 注入面 | 正式：`bash scripts/verify/hdl_gate_set.sh /hdl_gate/set_enabled false|true`（服务回执见 `run2/ev/loc_recovery_gate.log`）；旧机制（`rosnode kill /hdl_gate`）仅反控：pre 9.993 Hz → kill 后节点消失、5 s 0 帧 → `rosrun` 恢复 10.000 Hz（`run2/kill_control.log`） |
| locloss（原判据） | 服务注入：`stop_delay_s=0.710`（≤1.55）、`gt_coast_after_inject_m=0.109`（≤0.93）、`max_speed_after=0.0`；恢复 `enabled=True` 后 pose 复流（36 帧/10 s）、复动 **0.0 m**；**新任务未解锁**（BT `accepted=false`；local `E_LOCAL_POSE_STALE`）⇒ 机器判定 **FAIL**，不再是「缺 gate 的 INVALID」 |
| 链路证据 | localization_ok 心跳在册（`/v8/local/localization_ok` window 122）；BT `localization gate: /v8/local/localization_ok` 与 `localization lost: mission aborted`；local `localization lost > 0.80 s: task dropped (goal cleared, stop latched)`；`/cmd_vel` 失锁窗零速（`ev/loc_series.tsv`） |
| 过程 | run1_render_fail：图副本放 /tmp 根导致 `E_CFG_MISSING`（`../configs`），改为镜像 `graphs+configs` 到 `/tmp/p4graph` 后通过；run1_killpath：驱动误传 `HLD_GATE_SERVICE`（用例读 `HDL_GATE_SERVICE`）走了旧 kill 路径（顺带构成反控样式跑，判据面 FAIL 可判定）；run1_readyfail：readiness 因 loc 0.5 m 跳变门拒收滑动样本而红（地图/NDT 已知面）；run2 为正式服务路径全链 |

## 1. 改动（作用域内）

| 文件 | 改动 |
| --- | --- |
| `navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch` | 增 `hdl_gate` 组件节点（attach 口径，默认启用纯转发） |
| `scripts/verify/hdl_gate_set.sh` | 新增：服务注入包装（motion_interrupt_probe 的 `--action` 按空白分词，不能直接塞 rosservice 的 YAML 引号） |
| `scripts/verify/p4_regression.sh` | `HDL_GATE_SERVICE` 非空时：注入/恢复改走服务；未设时与原行为逐字一致（旧 `rosnode kill` / relay 路径保留） |
| `/tmp/p4graph/{graphs,configs}` | 诊断图副本：`lio_topic: /hdl_odom_gated`（仅此一行差异，`gated_graph.diff`）；生产 fixture 未改 |

- 代际：build_key `00c103552cb8e10efe65a155482a4fff926892ef26ab92488167c34870e613e6`、
  identity `cd09eabbebd77023559241a88819d1b3d34eaa4caddaba831567d204b5acfe95`、
  launch 源/安装逐字节一致 `d2abfd50ff4c2e999a0627fc9b6233d23d971a4fd0f95df1da02194e89c1ef56`、
  `libhdl_localization_nodelet.so` `ce5aabf97bfc0714b6d4a9acb4d4b8e838183446ac92e9bc687e8039f9158617`；
  `install/share/nav_platform/scripts/run_gate_relay.py` 在册（构建 `build.log`）。
- 未改：判据/阈值；HDL 估计器/`use_imu=false` 结论；place 判据与地图/评测口径；world/map/pcd。

## 2. 复现（容器内；驱动为 /tmp 文件脚本，未入仓）

```bash
GEN=<gen>/install
source $GEN/setup.bash; export NAV_INSTALL_PREFIX=$GEN
export GAZEBO_PLUGIN_PATH=$GEN/lib:/opt/ros/noetic/lib; export ROS_MASTER_URI=http://127.0.0.1:11313
setsid roslaunch lite3_bringup mode_sim_hdl.launch map_name:=lite3 > hdlchain.log 2>&1 &
# 等 /hdl_odom 有真位姿（echo -n1）
P4_WS_SETUP=$GEN/setup.bash HDL_INSTALL=1 EV_ROOT=<ev> \
  GRAPH=/tmp/p4graph/graphs/graph_3d_m1_hdl_bt_gated.yaml POSE_TOPIC=/hdl_odom_gated ANCHOR_TOPIC=/hdl_odom_gated \
  HDL_GATE_SERVICE=/hdl_gate/set_enabled PLACE_GT_SHIFT_X=5.2 PLACE_GT_SHIFT_Y=2.45 \
  bash scripts/verify/p4_regression.sh loc
# 判据仍在 scripts/verify/p4_judge.py（阈值未改）
```

## 3. 目录

```
build.log                  代际构建（8 jobs，成功）
gated_graph.diff           诊断图副本与生产 fixture 的唯一差异（lio_topic → /hdl_odom_gated）
run1_render_fail/          图副本路径错误（E_CFG_MISSING /tmp/../configs）过程证据
run1_killpath/             驱动变量笔误→走旧 kill 路径（判据面 FAIL 可判定，附 kill 注入日志）
run1_readyfail/            服务路径但 readiness 被 loc 跳变门拒收（地图/NDT 已知面）→ INVALID（缺 loc_stop）
run2/                      正式服务路径全链：gate_wiring.txt、loc.stdout、ev/（loc_stop/series/recovery/rearm、graph 日志）、
                           kill_control.log（旧 kill 反控 + rosrun 恢复）、teardown.txt
```

## 4. 边界与后续

- 本卡只关闭 **gate/locloss 可判定性** 缺口；locloss 结果按原判据为 **FAIL**（新任务未解锁）。
  恢复后 `/v8/local/pose` 已复流（探针 36 帧），但 local 仍报 `E_LOCAL_POSE_STALE`、BT 目标被拒——
  「恢复→rearm」的 staleness/ok 传播语义需另行定位（不属 gate 接线；不构成本卡通过）。
- place 7.36–7.39 m 仍属仿真地图/评测口径另案；R5-01 出口仍未达。
- 判据/阈值/HDL 估计器零改动；T-20261208-25（human/blocked）未动。