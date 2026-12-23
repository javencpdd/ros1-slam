# T-20261223-15：C 真实 SCAN 轨迹追踪闭环验收与四组合仿真

> 边界：仅 x86 仿真与受控测试；真机与 ARM **NOT_RUN**；仅本地提交，不 push；未触碰既有无关改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）。本轮未放宽碰撞/过期/跟踪/能力判据；仅把轨迹发布改为真实 B 样条并加强联合验收。C 代码提交 `899e41ba`。

## 1. 目标与根因

- B 卡后 SCAN 已能按参考路径绕障，但 `scan_local_bridge.py::publish_trajectory` 仍把 `route_points` 复制为 `/nav/local/trajectory`，trace 中的 `local_trajectory` 只证明参考路线、不证明实际执行的局部轨迹；验收也只检查 `collision_free`，未校验真实 B 样条元数据、参考路线分离、跟踪误差与安全门原因，也未拒收复制参考路线或缺少实际规划元数据的假轨迹。

## 2. 实现

### 2.1 `scan_local_bridge.py` 真实 B 样条发布

- `on_bspline` 保存有效 B 样条的原始元数据：`bspline_control_points`（`pos_pts`）、`bspline_knots`、`bspline_order`、既有 `bspline_start/bspline_duration/bspline_traj_id`，并在有效新 B 样条到达且当前 Route/goal 有效时触发 `publish_trajectory('tracking')`；无效/取消/换任务清空元数据。
- `publish_trajectory(reason)` 改为：
  - `trajectory` 使用实际执行的 B 样条采样点（120 点，按 `start_time + duration*i/(n-1)` 的时间单调递增），不再复制参考路线；
  - `reference_path` 独立保留 Route 的完整参考点（非视图模式保留 stored Path 点）；
  - 顶层记录 `trajectory_kind='actual_bspline'`、`traj_id`、`order`、`start_time`、`duration`、`control_points`、`knots`、`route_id`、`identity/route_identity`、`map_id`、`capability`、`traversability`；
  - 记录 `tracking_error_m`（当前 pose 与按 B 样条时段插值期望 XY 的欧氏偏差）、`tracking_error_limit_m`（桥接默认 `tracking_deviation_max_m`）与 `safety_gate_reason`（`ok`/`arrived`/当前 stop/route 错误码）；
  - 无真实 B 样条时不发布伪造 `trajectory`（旧参考路线复制行为已移除）。
- 不修改 SCAN 上游算法、能力阈值、碰撞/过期/安全门判据。

### 2.2 场景验收 `validation.py` 联合检查

- 新增 `_timed_trajectory`：要求局部轨迹点带时间且时间戳有限、单调不减且前进（拒收复制同一时刻参考点或缺少时间戳的轨迹）。
- 新增 `_validate_bspline_trajectory`（SCAN 实际 B 样条分支）：
  - 必须 `trajectory_kind='actual_bspline'`；校验控制点结构、`order`、`knots` 长度 `len(control)+order+1` 与单调性、`start_time`/`duration`、`traj_id`；
  - 校验关联 `route_identity/identity` 字段（`request_id/task_id/map_id/map_version/goal_seq/capability_version`）；
  - 校验独立 `reference_path` 存在、端点对齐任务 start/goal 且通过 `collision_free`；
  - 校验 `tracking_error_m` 非负有限且不超过 `tracking_error_limit_m`（默认 0.35 m）；`safety_gate_reason` 必须存在且不得是 `E_*` 拒绝码。
- 新增 `_validate_local_native_trajectory`：对非 SCAN 轨迹要求 `created_at`/`valid_until`/`map_id` 等真实 planner 元数据（兼容 local_native 结果 schema）；旧桥接的参考复制 payload 被拒收。
- 每个局部轨迹事件仍独立执行 `collision_free`（carrier 视觉 + 规划体扫掠），并与全局参考 `collision_free`、Gazebo 模型轨迹 `collision_free`、实际 ROSGazebo 位姿检查、命令积分/时间覆盖联立；到达终点本身不是充分条件。

### 2.3 回归与负控

- `navigation/algorithms/common/traversability/tests/test_scan_bridge_contract.py`（42 项；新增 `test_publish_trajectory_uses_actual_bspline_and_keeps_reference`）：验证实际 B 样条 120 点、参考路径分离且不等于轨迹、控制点/knots/order/start/duration/traj_id/identity/route_id/tracking_error/safety_gate_reason，以及 arrived 事件仍为实际 B 样条并标记 `arrived`；无 B 样条时无伪造轨迹发布。
- `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/test_scene.py`（19 项）：合成正控改带真实 B 样条元数据；新增负控/正控覆盖：安全但不同于参考路径的局部轨迹通过；旧参考复制形式（缺实际元数据）拒收；缺 knots 拒收；跟踪误差 0.9>0.35 拒收；安全门拒绝码拒收；穿 `upper_detour_box` 的切弯局部轨迹拒收；local_native 元数据 schema 正控通过。

## 3. 自动化验证

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability 全量 `tests/` | **123 tests OK**, rc=0 | `evidence/tests/traversability.txt` |
| `two_floor_nav/test_scene.py` | **19 tests OK**, rc=0 | `evidence/tests/two_floor_scene.txt` |
| `two_floor_nav/test_traversability_view.py` | **3 tests OK**, rc=0 | `evidence/tests/two_floor_view.txt` |
| platform `test_traversability_preflight.py` | **9 tests OK**, rc=0 | `evidence/tests/platform_traversability_preflight.txt` |
| `scan_planner/plan_manage/verify/test_scan_local_bridge.py` | **5 tests OK**, rc=0 | `evidence/tests/scan_local_bridge_verify.txt` |

- `python3 scripts/dev/dev.py build` rc=0；固定工作区源码/安装副本 `scan_local_bridge.py`（两处）与 `validation.py`（`/data/ros1-slam/ws/install/share/gazebo_sim/...`）sha256 全一致（`evidence/install_hash_check.txt`）；旧 `subprojects/simulation/ws/install/share/lite3_gazebo_sim/.../validation.py` 是另一份未参与本轮固定工作区运行的既有副本，未据此运行/取证。
- 文档门禁基线（新 note 与 L1 报告暂存后重跑，`evidence/tests/docs_check.txt`、`docs_lint.txt`）：`docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有）/ 孤儿 89（既有基线 + 本专题 README 与 L1 报告 2 份未建入口）/ 戳失真 33（既有）/ 空件 0 / 同名 5 组（既有）；未修改既有基线。

## 4. x86 Gazebo 四组合与 upstairs 回归

全部为 Console 下发固定任务 `two_floor`，视图 `open.x86_sim.v1.json`，`visualize=false`，x86 仿真域；保留每种真实结果（包括失败组合未掩盖）。证据 `evidence/runtime/<组合>/`（`result.json`、`result.app.json`、`state.json`、`run.log`、`rosout.log`、`scan_local_bridge.log`、`trace_analysis.json`，PCT+SCAN r1 另有 `local_trajectory_sample.json`）。

| 用例/组合（global + local） | run_id | 结果 | 校验/读数 |
| --- | --- | --- | --- |
| upper_detour PCT+SCAN（r1） | `run-20261223-233119-5365f2` | **PASS**（done, rc=0） | `result.ok=true, validation.ok=true`；`local_plans=5, global_paths=2`；app 六 checks 全 true；model/pose 在 `upper_detour_box` 内 **0/0**；5 条实际 B 样条轨迹均与参考不同；max tracking error `0.2728 m`；gate `ok/arrived` |
| upper_detour PCT+SCAN（r2 重复） | `run-20261223-233709-45a5b3` | **PASS**（done, rc=0） | `result.ok=true, validation.ok=true`；`local_plans=5`；box 0/0；5 条实际轨迹均不同；max tracking `0.3108 m` |
| upper_detour Support+SCAN | `run-20261223-233251-0b28df` | **PASS**（done, rc=0） | `result.ok=true, validation.ok=true`；`local_plans=5, global_paths=1`；box 0/0；5 条实际轨迹均不同；max tracking `0.2841 m` |
| upper_detour Support+local_native | `run-20261223-233208-bd650a` | **FAIL**（rc=6，既有安全几何/视图门） | `result.ok=false`，`validation_error='unexpected app subprocess return code: 6'`；app 拒绝 `E_TRAV_VIEW_BLOCKED: start or goal cell/sweep is blocked/unknown in traversability view | start=(-4.5,-3.0,1.1) goal=(-4.9,-2.5,1.1)`，未产生 local trajectory（0 条）；未放宽门槛 |
| upper_detour PCT+local_native | `run-20261223-233228-72a2e4` | **FAIL**（rc=6，同上） | 同上 `E_TRAV_VIEW_BLOCKED` 起点/首局部目标扫掠拒绝；未产生 local trajectory（0 条）；未放宽门槛 |
| upstairs Support+local_native | `run-20261223-233337-2d4faf` | **PASS**（done, rc=0） | `result.ok=true, validation.ok=true`；`local_plans=27`；local_native 元数据校验通过 |
| upstairs PCT+local_native | `run-20261223-233417-e7b2e7` | **PASS**（done, rc=0） | `result.ok=true, validation.ok=true`；`local_plans=27` |
| upstairs Support+SCAN | `run-20261223-233500-8e3f95` | **PASS**（done, rc=0） | `result.ok=true, validation.ok=true`；`local_plans=12`；12 条实际 B 样条均与参考不同；max tracking `0.1530 m` |
| upstairs PCT+SCAN | `run-20261223-233600-ff9710` | **PASS**（done, rc=0） | `result.ok=true, validation.ok=true`；`local_plans=12`；12 条实际 B 样条均与参考不同；max tracking `0.1345 m` |

- PCT+SCAN 原失败场景（`upper_detour`）在 C 新轨迹发布/验收下 r1、r2 均通过全部外层校验；`local_trajectory_sample.json` 显示 `trajectory_kind=actual_bspline, traj_id=1, order=3, control_points=23, knots=27, samples=120, reference_path=16`，实际轨迹与参考独立。
- `upper_detour` local_native 两组合仍为既有安全几何/视图门拒收（T-09 已记录起点距 `upper_rail_south` 仅 0.4 m，低于 view `circumscribed_radius=0.363593` + 既有 clearance；A 视图静态障碍栅格化后由 local_native 的粗栅格体扫掠先触发 `E_TRAV_VIEW_BLOCKED`）；本轮 C 不修改 local_native 安全阈值、不放宽视图/扫掠以造绿，保留真实失败结果与日志，需另案按能力包络/起点几何评估。

## 5. 残余与边界

- `upper_detour` + local_native（Support/PCT 两组合）仍失败于既有安全几何/视图门（`E_TRAV_VIEW_BLOCKED`），未放宽任何门槛；与 T-09 残余同源，需独立评估任务起点几何/能力包络。
- `local_native` 轨迹走 `created_at/valid_until/map_id` 真实 planner 元数据兼容分支，未包含 SCAN 的 B 样条/参考路径元数据字段；四组合 upstairs 已验证其验收通过。SCAN 轨迹严格走 `actual_bspline` 分支。
- `tracking_error_m` 为当前 pose 与 B 样条采样折线在 `start_time/duration` 插值的 XY 偏差（默认上限 0.35 m，见 B 卡）；不是连续控制跟踪误差积分。
- 旧 `subprojects/simulation/ws/install/share/lite3_gazebo_sim/.../validation.py` 未更新（非固定工作区运行时路径）；固定工作区安装副本与源码哈希一致。
- 真机与 ARM **NOT_RUN**；不 push；既有无关工作树改动未触碰。

## 6. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，复核对象提交 `899e41ba`；复核单元 `independent-l1-subagent-T-20261223-15-r1`，会话 `review-T-20261223-15-r1`）：**PASS**（无阻断项）。独立核对作用域/ACL/无 note 可执行件、复制参考逻辑移除、无真实 B 样条不发伪造轨迹、`publish_trajectory` 字段与时间单调、`on_bspline` 清空/无效、`validation.py` 实际 B 样条元数据/参考独立扫掠/跟踪上限/安全门拒收/local_native 兼容与旧检查保留；独立重跑 123/19/3/9/5 全通过；独立解析 9 组原始 trace 复算 box 内 0/0、43 条 SCAN actual_bspline 经 De Boor 重采样与 trace 偏差 ≤2.7e-15、两条 local_native `E_TRAV_VIEW_BLOCKED` 真实失败未掩盖、安装副本哈希/docs 基线一致。
- 非阻断观察（详见报告）：README Support+SCAN 的 `global_paths` 笔误已在本轮文档订正；`pose is None` 时 `tracking_error_m=null` 会被严格验收拒收（fail-closed）；非视图分支缺 route identity（遗留路径，本轮四组合未用）；README 已补 docs 基线；验收未重算 B 样条（本轮靠独立复核 De Boor 复算确认）；`on_route` 同身份新 revision 未清旧 B 样条（时序边界）；local_native 兼容分支校验较宽；跟踪误差为折线近似且 r2 余量约 0.039 m；旧 `lite3_gazebo_sim` 副本未参与运行且已披露。
- 残余保持：`upper_detour` + local_native 两组合既有安全几何/视图门失败；真机与 ARM NOT_RUN；不 push。
