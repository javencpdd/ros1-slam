# T-20261224-02 upper_detour 安全与起点回归

## 范围与判定

在声明的 x86 Gazebo 运动学仿真中，Support/PCT × local_native/SCAN 的 `upper_detour` 四组合均完成任务并通过场景外层校验。`upstairs` 的四组合回归也通过。所有运行均绑定 `open.x86_sim.v1.json`、`lite3_robot_v2.json`、`lite3_x86_sim_policy.json` 与 `two_floor_nav` 场景。具体结果、app 结果和 trace 的 SHA-256 见 `runtime_hashes.tsv`。

验证统一的静态障碍包络为 `0.463593 m`。场景校验对全局路径、实际局部轨迹、ROS pose、Gazebo 模型位置及命令积分执行完整验证。四足物理步态未测试。

## 运行矩阵

| 场景 | 全局规划 | 局部规划 | 结果 | 全局路径数 | 局部计划数 |
| --- | --- | --- | --- | ---: | ---: |
| upper_detour | Support | local_native | PASS | 1 | 11 |
| upper_detour | PCT | local_native | PASS | 2 | 11 |
| upper_detour | Support | SCAN | PASS | 1 | 4 |
| upper_detour | PCT | SCAN | PASS | 1 | 4 |
| upstairs | Support | local_native | PASS | 1 | 27 |
| upstairs | PCT | local_native | PASS | 2 | 27 |
| upstairs | Support | SCAN | PASS | 1 | 14 |
| upstairs | PCT | SCAN | PASS | 2 | 12 |

八组 app 的 `assembly_ready`、`map_configured`、`global_path`、`local_arrived`、`carrier_at_local_goal`、`markers_published` 均为 true。每组 `validation.ok=true`，输出保存在 `data/console/scenario_runs/detour241_r6_*.json`。

## 定向测试

通过 `python3 scripts/dev/dev.py test` 在 x86 sim-viz 环境运行：

- `test_map_v1.py`：30 项
- `test_planner_integration.py`：25 项
- `test_scan_bridge_contract.py`：43 项，6000 格缓存快照为 `evaluate_calls=0`、`route_live_calls=0`、`view_path_calls=0`
- `two_floor_nav/test_scene.py`：20 项，包含旧起点静态净空拒绝、粗格负控、能力视图扫掠及穿越 `upper_detour_box` 的轨迹拒绝
- `two_floor_nav/test_traversability_view.py`：3 项

五个测试文件均通过。原起点负控仍以 `E_TRAV_VIEW_BLOCKED` 拒绝，未降低通行能力、安全距离或动态/未知约束门槛。

## 已知边界

仿真 validator 当前明确返回 `global_corridor_following=NOT_ESTABLISHED: current adapter forwards final goal only`。本轮对每条实际轨迹执行几何/能力视图碰撞校验并通过，但没有证明局部执行严格沿全局路径走廊。这个边界与四足物理步态 `NOT_TESTED` 一并保留，不能据本轮结果宣称全局走廊跟随已验证。

本轮有两次试运行命令未带 traversability view/profile/policy/scenario，结果只用于诊断且不计入上述矩阵。有效矩阵已按完整参数重跑。
