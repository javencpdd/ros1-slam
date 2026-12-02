# localE_atomic_092548 · R2-06 E 项独立局部任务（正控）

> 采集时间：2026-12-02 09:25 CST（容器内 `date` 口径）。
> 任务：`T-20261202-01`；工作包 R2-06；本目录只记录**已实测**读数。

## 1. 环境与基线

| 项 | 值 |
|---|---|
| 宿主工作区 | `/home/jack/ysc-code/ros1-slam` |
| 容器 | `ros1-slam-sim`（`ros1-slam:noetic-sim`） |
| 容器内代码 | `/opt/ros1-slam/ws/src`（与宿主 `ws/src` 同一挂载） |
| 底座 | `M2_MAP_SPAWN_X=5.2 M2_MAP_SPAWN_Y=2.45 M2_MAP_SPAWN_Z=0.45 bash docker/sim.sh base m2` |
| 装配 | `graph_3d_m2_lio_est_body.yaml`（`safety_external: true`）+ `safety_shell.launch` |
| 渲染 digest | `4626a29a6906bee4e652dee6ee27a7e10f9937720c282d12803e0d0a206c25bc` |
| 被审代码基线 | 见同批 Git 提交（本目录 `git_commit.txt` 由提交后补写；不以工作区未提交状态冒充） |

## 2. 复现命令

```bash
# 容器内
source /opt/ros/noetic/setup.bash
source /opt/ros1-slam/ws/devel/setup.bash
export ROS_MASTER_URI=http://127.0.0.1:11313

cd /opt/ros1-slam/ws/src/90_platform/v8_platform/framework
python3 cli.py plan fixtures/manifests fixtures/graphs/graph_3d_m2_lio_est_body.yaml \
  --out-plan /tmp/r2_06_run/plan.json --out-launch /tmp/r2_06_run/graph.launch
roslaunch /opt/ros1-slam/ws/src/90_platform/v8_platform/launch/safety_shell.launch &
roslaunch /tmp/r2_06_run/graph.launch &

python3 /opt/ros1-slam/scripts/verify/r2_06_chain_probe.py \
  --seconds 38 --sample-hz 20 --goal 4.45,2.35,0 --goal-seq 203 \
  --local-task --wait-ready --renew-permit --label r2_06_E_atomic \
  --out /tmp/r2_06_run/E_atomic_092548.json
```

## 3. 关键读数（`run.json`）

| 项 | 读数 |
|---|---|
| 就绪握手 | `ready.ok=true`，`waited_s=0.555`，`checks=1`（map_version=1、pose_clock.ok=true、clock 单调） |
| 任务受理 | `task_accepted_at_s=1.188`，`mission=203`，受理位姿 `(5.2161, 2.4464, 0.0006)` |
| 执行身份 | `execution_generation=0`（取自 Safety 权威状态 `READY|gen=0`，非探针常量） |
| Safety 授权 | `permit_granted_at_s=0.213`，`READY→ACTIVE` |
| 位移 | `moved_m=0.58994`（`(5.20509,2.44162)` → `(4.61739,2.39028)`） |
| 峰值 | local/mux/candidate `0.5996`，`/cmd_vel` `0.4997`；非零帧 local 409 / mux 666 / candidate 89 / cmd 89 |
| 任务终态 | `task_complete_at_s=25.58`，完成位姿 `(4.6795, 2.4006)`，距目标 **0.235 m**（< 0.25），`local_reason=E_LOCAL_TASK_COMPLETE`，`latched=true` |
| 撤权 | `permit_stopped_at_s=25.58`（任务完成后停止续期）；`post_complete_stop` stop_seq=`1796203575104` |
| 实际停止 | `stop_status`: `stage=stopped`、`stop_seq=1796203575104`、`evidence.kind=measured_velocity_window`、`evidence.at=241840.04378324`、`reason=measured_velocity<=0.050` |
| 终帧 | `final_cmd x=0,y=0,wz=0`；`final_safety=HOLD|gen=1|hold:E_SAFETY_NO_PERMIT` |
| 完成→终帧滑行 | 约 0.062 m（与 C 项既有停止滑行同量级） |

## 4. 独立性证明（`topology.txt`）

- `/cmd_vel` Publishers 只有 `/safety_core`（Safety 唯一最终运动权威）。
- `/v8/bt/goal` Publishers: **None**；`/v8/bt/status` 为 `goal_seq=0`、`current_seq=0`、`outcome=""`、`path_points=0`。
- `/v8/3d/global/path` 无消息（`no new messages`）；全局规划未参与。
- 任务由探针直接发 `/v8/local/goal_task`（`reference_type=none`），local 为唯一消费者。
- 图内 12 个 `/v8/*` 节点齐全，但 BT/global/path_goal 未被喂目标，属"存在但不参与"。

## 5. 本轮修复（对应代码提交）

1. `task_arrived` 只认公共契约 `reference_type=='none'`，去掉 `support_assoc_tol_m>1e-6` 与 `path_revision==0` 的耦合。
2. 成功终态：清 `result`、置 `stop_latched/stop_reason=E_LOCAL_TASK_COMPLETE`、抬 `revoked_mission`，worker 不再重规划，旧任务重放被拒；新任务经 `accept_goal_meta` 解锁。
3. `contract.mission` 字段名修正为 `mission_id`（此前验收探针读不到受理身份）。
4. 定位通道：图仍声明 `loc.pose_plan → local.pose`（规划接触参考），41c4ed05 的"回退连续 pose"注释与实际接线不符，已按实际接线更正；连续 `loc.pose` 仍供 BT/perception/start_relay。
5. 探针：就绪握手独立超时并明确 `exit 2`；采样窗口与就绪等待分离；`execution_generation` 取 Safety 权威值（取不到 `exit 4`，不以 0 冒充）；任务完成后停续期并注入一次 `stop_request` 取得 stopped 证据；`RosSafetyGate` 订阅顺序修复（`AttributeError` 导致状态面全丢）。

## 6. 未覆盖 / 不作宣称

- 本目录只证明一次独立局部任务正控；A/C/D/B 的复跑读数见各自目录。
- `safety.log` 为空文件（本次 `roslaunch` 无 stdout 输出），不作为启动成功证据；启动成功以 `/safety_core` 在 `rosnode list` 及 `stop_status` 为准。
- 真机、全局多层走廊、R3-02 复杂地形定标不在本目录范围。
