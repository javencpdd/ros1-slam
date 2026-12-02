# localE_atomic_094331 · R2-06 E 项独立局部任务（正控，L1 整改后复采）

> 采集时间：2026-12-02 09:43 CST（容器内 `date` 口径）。
> 任务：`T-20261202-01`；工作包 R2-06。本目录只记录**已实测**读数。
> 与 `localE_atomic_092548/` 的关系：同一固定场景（起点 5.2 → goal 4.45,2.35）
> 在 L1 首轮 FAIL 整改后复采；本目录提供 `summary.json` 派生件与两段位移口径。

## 1. 环境与基线

| 项 | 值 |
|---|---|
| 容器 | `ros1-slam-sim`（`ros1-slam:noetic-sim`） |
| 底座 | `M2_MAP_SPAWN_X=5.2 M2_MAP_SPAWN_Y=2.45 M2_MAP_SPAWN_Z=0.45 bash docker/sim.sh base m2` |
| 装配 | `graph_3d_m2_lio_est_body.yaml`（`safety_external: true`）+ `safety_shell.launch` |
| 渲染 digest | `4626a29a6906bee4e652dee6ee27a7e10f9937720c282d12803e0d0a206c25bc` |
| 被审代码提交 | 见 `git_commit.txt`（代码实质提交；本目录随收尾提交入库） |

## 2. 复现命令

```bash
source /opt/ros/noetic/setup.bash; source /opt/ros1-slam/ws/devel/setup.bash
export ROS_MASTER_URI=http://127.0.0.1:11313
cd /opt/ros1-slam/ws/src/90_platform/v8_platform/framework
python3 cli.py plan fixtures/manifests fixtures/graphs/graph_3d_m2_lio_est_body.yaml \
  --out-plan /tmp/r2_06_run/plan.json --out-launch /tmp/r2_06_run/graph.launch
roslaunch /opt/ros1-slam/ws/src/90_platform/v8_platform/launch/safety_shell.launch &
roslaunch /tmp/r2_06_run/graph.launch &
python3 /opt/ros1-slam/scripts/verify/r2_06_chain_probe.py \
  --seconds 38 --sample-hz 20 --goal 4.45,2.35,0 --goal-seq 209 \
  --local-task --wait-ready --renew-permit --label r2_06_E_atomic \
  --out /tmp/r2_06_run/E_atomic_094331.json
```

## 3. 关键读数（`summary.json`，与 `run.json` 同源）

| 项 | 读数 |
|---|---|
| 就绪 | `ready.ok=true`，`ready.waited_s=0.595`；输入/时钟健康 |
| 任务受理 | `task_accepted_at_s=1.201`，`mission=209`，受理位姿 `(5.1031, 2.3424, 0.00058)` |
| 执行身份 | `execution_generation=0`（取自 Safety `READY|gen=0`，非探针常量） |
| Safety 授权 | `permit_granted_at_s=0.215`，`READY→ACTIVE` |
| **任务期位移** | **`moved_during_task_m=0.42106`**（受理位姿→完成位姿） |
| **停后漂移** | **`drift_after_complete_m=0.06644`**（完成位姿→窗口终点，LIO 漂移单列） |
| 窗口首尾差 | `moved_m=0.49764`（含停后漂移，仅作对照，不作为任务位移） |
| 任务终态 | `task_complete_at_s=8.887`，完成位姿 `(4.6820, 2.3375)`，`err_to_goal_m=0.23238`（< 0.25）；`E_LOCAL_TASK_COMPLETE`、`local_latched=true`；`underlying_reason=null`（无失败被覆盖） |
| 撤权 | `permit_stopped_at_s=8.887`；`post_complete_stop_seq=1796204621387` |
| 实际停止 | `stop_status`: `stage=stopped`、`stop_seq=1796204621387`、`evidence.kind=measured_velocity_window`、`evidence.at=242886.303781427`、`reason=measured_velocity<=0.050` |
| 终帧 | `final_cmd=0`；`final_safety=HOLD|gen=2|reject:E_SAFETY_NOT_ACTIVE` |

## 4. 独立性证明（`topology.txt`）

- `/cmd_vel` Publishers 仅 `/safety_core`。
- `/v8/bt/goal` Publishers: None；BT `goal_seq=0`、`outcome=""`、`path_points=0`。
- `/v8/3d/global/path` 无消息；全局规划未参与。
- 任务由探针直发 `/v8/local/goal_task`，`reference_type='none'`，local 唯一消费。

## 5. 与 L1 首轮整改的对应关系

1. `summary.json`：短小派生件，`source_run_sha256` 对**落盘文件字节**计算（`source_run_sha256_scope=file_bytes`），探针写盘后回读自检；供独立复核工具读取（整改 L1-2/L1R-1）。
2. `moved_during_task_m` / `drift_after_complete_m`：位移口径拆开，避免停后 LIO 漂移污染任务位移（整改 L1-2/G）。
3. `underlying_reason`：到达判据覆盖支撑类失败时留痕（整改 L1-3）；本轮为 `null`，即无覆盖。
4. 日志文件 `.log` 已随目录入库；复核若因工具过滤看不到 `.log`，以 `SHA256SUMS.txt` 与 `summary.json` 为准。

## 6. 未覆盖 / 不作宣称

- 本目录只证明一次独立局部任务正控；同一场景的失败样本见 `../localE_support_094141/`。
- `safety.log` 为空文件，不作为启动成功证据；以 `rosnode list` 的 `/safety_core` 与 `stop_status` 为准。
- 真机、全局多层走廊、R3-02 复杂地形定标不在本目录范围。
