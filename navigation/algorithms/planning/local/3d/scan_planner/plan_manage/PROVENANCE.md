# plan_manage（scan_planner）· 来源与补丁

- 上游：SCAN/ego-planner 系 `plan_manage`，ROS 包名 `scan_planner`；package 版本 0.0.0，许可字段随原件（TODO）。
- 本仓导入：`39ebbd85`（五包原样拷入）。
- 本仓补丁：
  - T-20261229-03 将 SCAN 设为局部规划唯一候选，随包安装 P4 航点门控。桥接增加仿真场景障碍输入、终点支撑段保留和真机步态联锁。未调整 SCAN 求解器。
  - `9a45b524a35b53938528beccfc9933853c3bb2bf`：`launch/lio_relay.launch` 移除恒等 `body→base_link` 静态边；与车辆动态 `odom→base_link` 形成双父，删除后与 `lio_relay_sim.launch` 的单父边界一致。
- 迁移：R4-07I-3 自 `ws/src/30_3rd/plan_manage` 同字节迁入；本文件为唯一新增件。
- 内迁：2026-12-17 T-20261217-05 自仓外 `third_party/navigation/vendored/30_3rd/plan_manage` 同字节迁入 `navigation/algorithms/planning/local/3d/scan_planner/plan_manage`；49 件基线保持全等，本文件新增记录不改基线。

- 政策更新：2026-12-23 主理人取消上游源码冻结；此后上游源码可直接修改，改动按 `note/09_跨工具协作契约.md` 第 2 节第 4 条在对应 `PROVENANCE.md` 登记「提交 SHA + 文件 + 原因」；49 件基线只作历史快照，不再判必须全等。
- 项目整合（2026-12-23，提交 b15ef458）：原 `scan` 壳包的 `launch/`、`scripts/`、`verify/`、`README.md` 并入 `scan_planner/plan_manage`，删除独立 `scan` ROS 包；launch 与验证统一改用 `$(find scan_planner)` / `pkg="scan_planner"`，安装规则并入本包 CMakeLists。
- 运行修复（2026-12-23，提交 39cf0a0a）：`scripts/scan_local_bridge.py` 按实时观测几何摘要复用 live evaluation/route live 检查并纳入动态/B样条缓存键，避免 1Hz 心跳重算（实测单次回调 0.5–1.1s）阻塞 ROS 回调导致 cloud 源戳滞后>1s 锁死 `E_TRAV_INPUT_STALE`；输入时效/视图/能力门控不变。
- 参考路径绕障与统一安全门（2026-12-23，提交 47f69e25）：`include/plan_manage/scan_replan_fsm.h`、`include/plan_manage/planner_manager.h`、`src/scan_replan_fsm.cpp`、`src/planner_manager.cpp`。原因：`getLocalTarget()` 在参考路径 3.492m 短于 `planning_horizon=3.5m` 或跨弯时回退 `end_pt_`，`reboundReplan()` 首分支按单段多项式直达终点，导致 `upper_detour` 实际 Gazebo 轨迹穿过 `upper_detour_box`。修复为参考路径模式按全局轨迹在 `local_projection_time_..local_target_time_` 采样初始化点并送入既有 B 样条优化与时间重分配，不以缩短 horizon、场景特判、放宽容差或切换规划器规避；不改变上游依赖与参数语义。另 `scripts/scan_local_bridge.py` 配套统一静态障碍连续圆扫掠、栅格孤立豁免、支撑层、预测指令段与跟踪偏差门控。
- 真实轨迹发布（2026-12-23，提交 899e41ba）：`scripts/scan_local_bridge.py` 将 `publish_trajectory` 由复制参考路线改为发布实际执行的 B 样条采样轨迹（附控制点/knots/start_time/duration/traj_id/route identity/跟踪误差/安全门原因），参考路线独立保留 `reference_path`；不修改上游算法源码，不改变既有碰撞/过期/能力判据。

- 2026-12-28 · 提交 8e985476 调整 `CMakeLists.txt`，Lite3 原生目标排除仿真或测试可执行文件，保留导航算法。
- 文档同步（2026-12-28，提交 9c460b6d）：项目整合的 `README.md` 更新现行规划指针至 v10，算法、参数与许可保持原状。

- 2026-12-28 · T-20261228-04 · 提交 `7640a44e` 在 `components/` 登记离线回放接口，`CMakeLists.txt` 随包安装，保留上游求解与控制行为。

## T-20261229-03 · SCAN 唯一局部规划入口

- `14fd0e65` 在 `CMakeLists.txt`、`components/`、`scripts/scan_path_gate.py` 与 `scripts/scan_local_bridge.py` 安装 P4 航点门，接入场景障碍、终点支撑和步态联锁。`63dcc434` 补齐组件端口及上述两脚本的原子任务与失效检查。
- `3bc24337` 更新 `scripts/scan_local_bridge.py`，增加 HDL 配准点云近场制动，避免仅依赖框检测时停得过晚。
- `212ce265` 修改 `CMakeLists.txt`，增加 `msg/BoundSpline.msg` 与 `msg/BoundCommand.msg`。在 `include/plan_manage/scan_replan_fsm.h`、`src/scan_replan_fsm.cpp` 和 `src/closed_loop_controller.cpp` 逐级传递参考路径时间、轨迹编号和起始时间。`scripts/scan_local_bridge.py` 核对曲线与命令，和 `scripts/scan_path_gate.py` 一起撤销换图前的任务，防止旧控制输出用于新任务。保留原 B 样条观察话题。
- `ac7bb7d0` 调整 `scripts/scan_local_bridge.py` 和 `scripts/scan_path_gate.py`。P4 最后一级用原目标时间戳绑定指令，换航点时拒绝延迟到达的旧目标速度。安装态 ROS 反例见 `tests/replay/components/scan_goal_probe.py`。
