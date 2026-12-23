# T-20261223-14：B SCAN 真实参考路径绕障执行与统一安全门

> 边界：仅 x86 仿真与受控测试；真机与 ARM **NOT_RUN**；仅本地提交，不 push；未触碰既有无关改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）。未缩短固定 horizon、未做场景特判、未增大碰撞/过期容差、未切换规划器；能力与 policy 数值不变。

## 1. 根因

- 原失败组合 `PCT + SCAN` 的 `upper_detour`：全局参考路径 16 点正确绕行（y=-2.1），但 `upper_detour` 实际 Gazebo 轨迹进入 `upper_detour_box`（X[-6,-5.5] Y[-3.4,-2.6] Z[1.1,2.0]）。
- 上游 `scan_replan_fsm.cpp getLocalTarget()` 在剩余参考路径 3.491926 m 短于 `planning_horizon=3.5 m` 时回退 `local_target_pt_=end_pt_`；`callReboundReplan()` 初始 `reboundReplan()` 走单段多项式分支直接连接到局部终点，忽略参考路径绕行形状。
- A 的新视图 `tm-4d2486bb29e16a51` 将静态障碍纳入栅格后，SCAN 桥接的栅格体扫掠因障碍格栅格化边界产生孤立假阻塞（例如起点附近 `upper_rail_south` 相邻格）；同时实际 B 样条原先没有经过统一精确静态障碍圆扫掠、支撑层、跟踪偏差与指令预测段门控。

## 2. 实现

### 2.1 SCAN 上游参考路径初始化（PROVENANCE 已登记）

- `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/include/plan_manage/scan_replan_fsm.h` / `src/scan_replan_fsm.cpp`
  - 记录 `local_projection_time_` 与 `local_target_time_`（`getLocalTarget()` 投影时刻与目标时刻）。
  - `callReboundReplan()` 在 `navi_mode_ == REFERENCE_PATH` 下按全局轨迹 `global_data_.getPosition(t)` 在 `[local_projection_time_, local_target_time_]` 采样参考点（最多 240 点、最小 8 点，约 0.05 s 间隔），首尾分别对齐 `start_pt_` / `local_target_pt_`，传给 `reboundReplan()`。
- `.../include/plan_manage/planner_manager.h` / `src/planner_manager.cpp`
  - `reboundReplan()` 增加可选 `reference_points` 入参；参考路径模式下按 `max(ctrl_pt_dist, 0.05)` 重采样为至少 7 个控制点初始化路径，复用既有 B 样条参数化、优化与时间重分配流程，`applyLinearZReference` 仅非参考路径分支执行；原有分支（首帧/多项式/上一轨迹）保持。
- 未修改 horizon 参数、未做场景条件分支、未放宽 vel/acc 或碰撞判据；上游修改按 `plan_manage/PROVENANCE.md` 登记（代码提交 `47f69e25`）。

### 2.2 统一静态障碍扫掠与桥接安全门

- `navigation/algorithms/common/traversability/navigation_traversability/map_v1.py`
  - 新增 `static_obstacle_exempt_cells(view, mapping)`：仅豁免由 `overhead_clearance_m` 唯一约束、静态净空与几何净空一致且低于能力阈值 `height+min_clearance`（0.436+0.35=0.786 m）的栅格；unknown/能力阻塞/非净空约束不豁免。
  - 新增 `verify_static_obstacle_path(view, mapping, points, resolution, *, radius=0.0, view_index=None)`：按采样支撑层 `z_reference` 判断障碍垂直关系（低于该层 `max_z <= z_ref` 完全忽略），水平使用**圆**半径包络对精确障碍盒的距离校验（不再用轴对齐方框导致转角误报），穿过/落到支撑层的障碍 fail-closed 报 `E_TRAV_VIEW_BLOCKED`。
  - `verify_route_path`/`sweep_point_open`/`verify_path_points` 增加 `exempt_cells` 透传，供栅格豁免后仍由精确静态障碍扫掠兜底。
- `.../navigation_traversability/live.py`
  - `verify_live_route_path` 及内部扫掠/单元选择透传 `exempt_cells`；静态阻塞格仍由 `static_blocked_locked` 锁定，live 观测不能重新开放；非豁免格保持 live 逐格 passable 校验，未知保持 unknown。
- `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`
  - `on_map()` 在视图/地图校验后计算 `static_obstacle_exempt_cells` 并存储 `mapping/exempt`，清空相关路径/切片/轨迹/指令缓存；`view_path_error`/`live_path_error` 统一调用精确静态障碍路径校验。
  - 路由准入、活动切片、live 重评、B 样条检查与指令安全预览均携带 mapping/exempt；确保参考路线、实际 B 样条统一通过静态+live 判据。
  - `_bspline_error` 增加支撑面匹配检查（B 样条采样点必须落在 Route 所属支撑面层，否则 `E_LOCAL_ACTUAL_SUPPORT`）与跟踪偏差检查（按 B 样条 start/duration 插值期望 XY，与当前 pose 偏差超过 `tracking_deviation_max_m` 默认 0.35 m 时 `E_LOCAL_TRACKING_DEVIATION`）。
  - `on_scan_cmd` 增加实际控制指令预测段检查：使用当前 pose + `(vx,vy)*command_predict_s`（默认 0.5 s）构造预测段，执行同一静态+live 路径判据（含 mapping/exempt、圆障碍扫掠），不安全即 `_hold` 零速并给出明确状态码；结果按几何/live key 缓存，避免对同一心跳重复扫掠。
  - 上述不安全分支均 `_hold` 锁存零速并发布明确 `E_TRAV_*`/`E_LOCAL_*` 状态，不虚假放行；未新增固定延时、未放宽任何既有门槛。

### 2.3 回归测试

- `navigation/algorithms/common/traversability/tests/test_map_v1.py`（30 项）
  - 静态豁免格仅限静态障碍净空格；同 XY 下层独立层不被误封；精确圆扫掠通过/穿过障碍负控；栅格豁免不能绕过精确小障碍；畸形障碍 fail-closed；对角圆形包络（非方框）正控。
- `navigation/algorithms/common/traversability/tests/test_scan_bridge_contract.py`（41 项）
  - 原有 35 项保持通过；新增跟踪偏差零速、预测指令段越界/越障零速、支撑层不匹配（`E_LOCAL_ACTUAL_SUPPORT`）、短路径/转角参考路线绕障 B 样条通过、切弯直线 B 样条被静态障碍拒绝（`E_TRAV_VIEW_BLOCKED`）、C++ 参考路径初始化接线回归。
- `traversability/tests` 全量 **122 passed**；platform preflight **9 passed**；`scan_local_bridge.py` verify **5 passed**（证据见 `evidence/tests/`）。

## 3. 验证结果

### 3.1 离线统一判据（`evidence/static_obstacle_gate.json`）

| 项 | 结果 |
| --- | --- |
| 视图 | `tm-4d2486bb29e16a51`，content_sha256 `4d2486bb...`，resolution 0.2，sweep radius 0.363593 m |
| 静态栅格豁免 | 222 格（全部为静态障碍净空格；与 A 的 222 blocked 一致） |
| 实际 PCT 16 点绕障参考路线（upper_floor） | `view_path_error = None`（通过静态栅格+精确圆扫掠） |
| 直接穿 `upper_detour_box` 直线 | `E_TRAV_VIEW_BLOCKED`（负控） |
| 静态障碍分层 | 上层障碍不封下层；下层障碍不封上层（单测覆盖） |

### 3.2 自动化

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| `traversability/tests` 全量 | **122 tests OK**, rc=0 | `evidence/tests/traversability.txt` |
| `platform/test_traversability_preflight.py` | **9 tests OK**, rc=0 | `evidence/tests/platform_traversability_preflight.txt` |
| `scan_planner/plan_manage/verify/test_scan_local_bridge.py` | **5 tests OK**, rc=0 | `evidence/tests/scan_local_bridge_verify.txt` |

- 固定工作区构建 `python3 scripts/dev/dev.py build` rc=0；源码/安装副本 `map_v1.py`/`live.py`/`scan_local_bridge.py` sha256 全一致（`evidence/runtime/install_hash_check.txt`），C++ 修改文件源码与安装的 `scan_planner_node` 二进制哈希已记录。

### 3.3 x86 Gazebo 运行态（最终代码）

- **PCT + SCAN，`upper_detour`**，`run-20261223-231226-6dfc69`（`evidence/runtime/upper_detour_final/`）：
  - `result.json ok=true, validation.ok=true`（`local_plans=2, global_paths=2`），`result.app.json ok=true` 六项 checks 全 true，`local_trajectory.reason=arrived`（终点 `[-6.9,-2.9,1.1]`，到达 `20.056 s`），`carrier_final=[-6.88798,-2.85769,1.1]`。
  - 就绪门 `live_ready_dispatch.ok=true, waited_s=0.552, heartbeat_seq=1`；trace 1055 个 `local_status` 中 `track` 804、`arrived` 39，无 `E_TRAV_VIEW_BLOCKED`/`E_TRAV_LIVE_BLOCKED`/`E_LOCAL_TRACKING_DEVIATION`/`E_LOCAL_ACTUAL_SUPPORT` 持续状态（`trace_analysis.json`）。
  - 实际 Gazebo 模型中心 927 帧在 `upper_detour_box` 内 **0 帧**，实际 pose 951 帧在箱体内 **0 帧**；轨迹绕行箱体上方（y≈-2.0）从起点到终点（起始 `(-4.5,-3,1.4)` → 终点 `(-6.888,-2.858,1.1)`），非到达充分条件而是同时满足外层校验与扫掠。
  - 控制器实际收到 B 样条 `traj_id=1..4`（duration 18.831/7.800/4.200/3.600 s，见 `rosout.log`），无桥接安全门 `gate:` 警告。
- **PCT + SCAN，`upstairs` 回归**，`run-20261223-231306-4702d2`（`evidence/runtime/upstairs_regression/`）：
  - `result.json ok=true, validation.ok=true`，`result.app.json ok=true` 全 checks，到达 `44.08 s`，`carrier_final=[-5.85770,1.10004,1.1]`；`trace_analysis.json` 无持续阻塞；无桥接 gate 警告。

## 4. 残余与边界

- 本卡 B 仅完成 SCAN 参考路径初始化绕障与统一安全门；`scan_local_bridge.publish_trajectory` 仍发布参考路线点，真实被执行 B 样条控制点/knots/traj_id/跟踪误差入 trace 与验收判据、`local_trajectory` 与实际轨迹一致性检查由后续卡 `T-20261223-15`（C）完成；本卡运行证据以 trace 的 Gazebo 实际位姿/模型轨迹、B 样条门控与结果校验为证。
- 预测段/跟踪偏差新增参数 `command_predict_s=0.5`、`tracking_deviation_max_m=0.35` 为桥接默认值（可在 launch 覆盖）；本轮未扩大 launch 参数面。
- 真机与 ARM **NOT_RUN**；不 push；既有无关改动未触碰。

## 5. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，复核对象提交 `47f69e25`；复核单元 `independent-l1-subagent-T-20261223-14-r1`，会话 `review-T-20261223-14-r1`）：**PASS**（无阻断项）。独立核对作用域/ACL/无 note 可执行件、C++ 参考路径初始化与未改 horizon/容差/政策/规划器、PROVENANCE 登记、Python 静态豁免边界/圆扫掠分层/live 静态锁定/桥接各路径入口与支撑层/跟踪偏差/预测段门控、不安全零速与明确状态码；独立重跑 traversability 122、platform preflight 9、scan verify 5 全通过；独立复算实际 view/map/16 点路线豁免 222/直接穿箱 `E_TRAV_VIEW_BLOCKED` 与 `static_obstacle_gate.json` 一致，源码/安装副本哈希一致，原始 upper_detour/upstairs trace 核对 box 内 0 帧、validation.ok、关键状态与无 gate 警告，docs 基线与证据一致。
- 非阻断观察（详见报告）：README 证据数字/测试项数笔误已在本轮文档订正；`mapping is None` 时豁免缺少精确静态兜底（当前 `view_map_ok` 与 `on_map` 同锁使不可达）；`verify_static_obstacle_path` 离散圆扫掠为毫米级近似且无候选层独立调用跳过（桥接前置路径校验兜底）；缓存键使用对象 `id()` 与 `on_map` 异常分支未清缓存（当前不可达）；跟踪偏差为折线插值近似、C++ 行为靠运行 trace 与源码接线测试覆盖；`publish_trajectory` 真实轨迹与 actual trace 留 C 卡。
- 残余保持：C 卡 `T-20261223-15` 修正 `publish_trajectory` 为真实 B 样条与 actual trace/验收检查；真机与 ARM NOT_RUN；不 push。
