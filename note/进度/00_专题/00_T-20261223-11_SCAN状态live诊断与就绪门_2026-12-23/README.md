# T-20261223-11：SCAN 桥状态补齐 live 就绪诊断与仿真就绪门修复

> 边界：仅 x86 受控测试与 `sim-viz` 仿真；真机与 ARM **NOT_RUN**；仅本地提交，不 push；未触碰既有他人改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）。本轮未放宽任何安全门槛、未增加固定延时、未切换/改写规划器算法。

## 1. 根因：`two_floor_upper_detour` 就绪门超时（两层）

- 失败基线 `run-20261223-211756-038bab`（`two_floor_upper_detour`，`pct + scan_planner`，`mapping=prebuilt_map`、`localization=carrier`，`visualize=true`，窗口 `T20261219-BT-upper_detour`）：
  - `app_runner` 在 `wait_live_ready()` 10.021 s 超时：`RuntimeError('live terrain observation not ready before dispatch: subreason=None error=None heartbeat_seq=None evaluation_ms=None waited=10.02s')`，`ok=false, app_rc=6, local_status_tail=null, live_ready_dispatch={ok:false, live:{}}`。
  - trace 中 `/nav/local/status` 共 1020 条（`ros_time` 3.241–13.446 s）：`E_TRAV_ROUTE_MISSING` 1019 条、`E_TRAV_LIVE_HOLD` 1 条，**全部没有 `live` 字段**（见 `evidence/runtime/failure_baseline/local_status_summary.json`；原 trace sha256 `20c9d35670f3c7eacc680d8bf9e16890b58aa05b03dfc33f5b95aa7a51430ca1` 仅在失败基线记录中引用，未复制 10 MB trace）。
- **第一层根因（状态契约缺失）**：T-09 的仿真下发前就绪门读取 `/nav/local/status` 的 `live.ready == true` 且 `heartbeat_seq >= 1`，该字段由 `local_native` 输出；`scan_local_bridge` 的状态载荷只有 `stop/reason/map_version(/velocity)`，从未附带 `live` 诊断，因此无论 scan 桥是否已取得 live 评价，门都不会放行。
- **第二层根因（等待期间异步评价被反复作废）**：`scan_local_bridge` 默认 `live_compute_async=true`。下发前没有 route/goal 时，`closed_loop_controller` 仍以约 100 Hz 发布 `/scan_local/cmd_vel`，`on_scan_cmd` 因 `E_TRAV_ROUTE_MISSING` 每次调用 `_block()`，后者清空 `live_compute_pending` 并递增 `live_job_epoch`；异步 worker 的 epoch 守卫在评价尚未完成时即判旧，导致 live 评价结果永远无法发布。即使仅补 `live` 字段，门等待期间仍会被这一路径卡住。新增的 `test_async_live_ready_without_route_not_cancelled_by_blocked_ticks` 用慢心跳 + 连续无 route 命令复现并覆盖。

## 2. 实现

- `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`
  - 新增模块级 `live_diagnostics(shared, view, require_live, now=None, wall_now=None)` 与 `_live_subreason()`，输出与 `local_native` 对齐的实时诊断字段：`configured/ready/error/subreason/evaluation_status/evaluation_reason/heartbeat_seq/source_stamp/evaluated_at/evaluation_wall_at/evaluation_ms/evaluate_calls/reused/seen_ready/fault_reason/stale/packet_lost/clock_regressed/last_error/last_error_detail/pending`；`ready` 仅在 `require_live`、view 存在、评价 `ready` 且 `live_runtime_error()` 复核无错误时为 true（fail-closed）。
  - state 增加 `live_evaluation_ms/live_evaluate_calls/live_reused/live_last_error/live_last_error_detail`；在快照/心跳协议评价、legacy 评价、拒绝与超时路径记录耗时（`evaluation_ms`）与错误；同步/异步两种 worker 与 legacy 路径均覆盖。
  - 新增 `_publish_status()` 统一发布 `/nav/local/status`，每个载荷附带 `live` 诊断（诊断异常时降级为 `{ready:false, error:'diagnostics_failed', ...}`，不阻塞状态）；替换全部原先只发 `stop/reason/map_version` 的发布点。
  - `_block(code, cancel_live=True)` 增加可选取消语义；`on_scan_cmd` 在 **route 或 goal 缺失** 时使用 `cancel_live=False`，仅保持零速/状态提示，不清空在途 live 评价、不递增 `live_job_epoch`，让就绪门等待期间的异步评价能够完成；其它真实阻塞/故障仍保留原有取消与 epoch 失效语义。
- `navigation/algorithms/common/traversability/tests/test_scan_bridge_contract.py` 新增 4 项回归（共 35 项）：
  - `test_status_live_diagnostics_not_ready_before_observation`：无评价时 `live.ready=false`、`error=E_TRAV_LIVE_MISSING`、`subreason=no_evaluation`、`heartbeat_seq/evaluation_ms=null`；
  - `test_status_live_diagnostics_ready_after_snapshot_heartbeat`：快照+心跳协议后 `live.ready=true`、`subreason=ok`、`heartbeat_seq=1`、`evaluation_ms` 非空、`evaluate_calls=1`、`reused=false`、`pending=false`；
  - `test_status_live_diagnostics_expired_and_fault_hold`：ros 时钟超期→`ready=false / error=E_TRAV_LIVE_HOLD / subreason=observation_expired`；`clock_regressed` 故障心跳→`subreason=clock_rollback`、`clock_regressed=true`、`heartbeat_seq=2`；
  - `test_async_live_ready_without_route_not_cancelled_by_blocked_ticks`：`live_compute_async=true` 下慢心跳阻塞 worker，连续 5 次无 route/goal 命令期间 `live.pending=true/ready=false` 且 worker 未被取消；释放后 `ready=true, heartbeat_seq=1, subreason=ok, pending=false`。

## 3. 自动化验证（容器内 `scripts/dev/dev.py test`）

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability 全量 `tests/`（含新增 4 项 scan 桥回归） | **110 tests OK**, rc=0（23.277 s） | `evidence/tests/traversability.txt`（宿主对照 `evidence/tests/traversability_host.txt` 同 110 OK） |
| `test_scan_bridge_contract.py` 单套件 | **35 tests OK**（本次迭代直跑） | 见 traversability 全量 |
| platform `test_app_health.py` + `test_live_fixture_publisher.py` | **6 + 1 tests OK**, rc=0 | `evidence/tests/platform.txt` |

- 固定工作区重建：`python3 scripts/dev/dev.py build` rc=0；源码与安装副本 sha256 一致：`95ffd997cce9022412b7a3007c03df59bc77b2c1e7eff1e08b1ddbe3f17e33bf`（`evidence/runtime/install_hash_check.txt`）。
- 文档门禁基线见 §5；本轮未修改既有文档基线。

## 4. 运行态验证（x86 仿真，Console 下发）

### 4.1 `two_floor_upper_detour`（`pct + scan_planner`，复跑原失败角色）

- 运行 `run-20261223-214648-e27bad`（参数与失败基线相同：`--case upper_detour --algorithm pct --local scan_planner --traversability-view open.x86_sim.v1.json ...`，唯一差异为 `visualize=false` 与新输出目录；dispatch/run 文件见 `evidence/runtime/upper_detour_after_fix/`）：
  - **原就绪门失败已消除**：`live_ready_dispatch.ok=true, waited_s=1.138, heartbeat_seq=2, evaluation_ms=277.266, subreason=ok, seen_ready=true, pending=false`（`wall_s=1.138`）；trace 第一条 live ready 在 ros `4.118 s`，此前 `E_TRAV_ROUTE_MISSING` 状态已携带 `live` 诊断；状态载荷含 `live`（926 条 status 中 ready/未就绪/故障分类见 `local_status_transitions.json`）。
  - **`app_runner` 本身成功**：`result.app.json ok=true, error=null`，checks 全 true（`assembly_ready/map_configured/global_path/local_arrived/carrier_at_local_goal/markers_published`）；`local_trajectory={reason:arrived, last:[-6.9,-2.9,1.1,12.251]}`，`carrier_final=[-6.864871641791165,-2.9023055252153305,1.1]`。
  - **外层场景校验仍未通过（独立既有问题，未掩盖）**：`result.json ok=false, app_rc=0, validation_error='planning envelope intersects upper_detour_box'`；Console run_state `returncode=6`。`collision_analysis.json` 显示：全局路径与桥发布的局部轨迹各 16 点、均通过 `collision_free` 且 `max|y+3|=0.9`（绕过箱体）；但实际观测位姿 557 点 `max|y+3|=0.0978` 直线穿过箱体，实际 `/cmd_vel` 最大 `|vx|=0.3999, |vy|=0.0249`。
  - 离线定位（未改代码）：`global_status.length=3.491926 m`，SCAN 参考路径模式 `scan_replan_fsm.cpp getLocalTarget()` 以 `planning_horizon=3.5 m` 取局部目标；剩余路径长度小于 horizon 时回退 `local_target_pt_=end_pt_`，首次 `reboundReplan` 以单段多项式从起点直达终点，导致直线；这是 SCAN 参考路径跟踪既有的短路径/局部目标行为，与本次 live 就绪门修复无关。本轮未调 horizon、未放宽校验、未切换规划器；如需该用例在 `pct+scan_planner` 下通过，应另案评估 SCAN 参考路径分段/局部目标跟踪（属于上游算法行为变更）。
- 证据：`evidence/runtime/upper_detour_after_fix/`（`dispatch.json`、`run_state.json`、`result.json`、`result.app.json`、`run.log`、`local_status_transitions.json`、`collision_analysis.json`、`rosout.log`、`scan_local_bridge.log`）。

### 4.2 `two_floor_upstairs` 回归（`pct + scan_planner`）

- 运行 `run-20261223-215245-a22abb`（同算法/角色/视图，窗口 `T20261219-BT-upstairs`；`evidence/runtime/upstairs_after_fix/`）：
  - `result.json ok=true, app_rc=0, validation_error=null`；`result.app.json ok=true`，六项 checks 全 true；
  - 就绪门：`live_ready_dispatch.ok=true, waited_s=0.719, heartbeat_seq=1, evaluation_ms=212.334, subreason=ok, pending=false`；
  - 到达：`local_trajectory={reason:arrived, last:[-5.9,1.1,1.1,39.301]}`，`carrier_final=[-5.822275870777441,1.09994828268295,1.1]`；trace 中 `local_status` 2010 条，最终 `reason=arrived, live.ready=true, heartbeat_seq=35, evaluation_ms=0.231`（`local_status_transitions.json`）；
  - 运行后容器无残留 `two_floor_nav/app_runner/gzserver`，端口 11657/11658 空闲。

## 5. 残余与边界

- `two_floor_upper_detour`（`pct + scan_planner`）：**本次报告的 `live terrain observation not ready before dispatch` 已修复**（门在 1.138 s 通过、scan 成功到达终点、app_runner `ok=true`）；但外层场景校验仍因既有 SCAN 短路径局部目标直线规划而失败 `planning envelope intersects upper_detour_box`，Console run_state 返回 6。该残余属于 `scan_replan_fsm.cpp` 参考路径局部目标/horizon 行为，超出本轮状态/就绪门修复面，未改安全阈值、未用延时、未切规划器；建议另案评估（如参考路径分段跟踪或调整局部目标选择）后再宣告该用例通过。
- 真机与 ARM **NOT_RUN**；不 push；仅本地提交。既有无关改动 `navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `docs/architecture/` 未触碰、未入库。
- 文档门禁基线（新 note 与 L1 报告暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有）/ 孤儿 81（既有 79 + 本专题 README 与 L1 报告 2 份未建入口）/ 戳失真 33（既有）/ 空件 0 / 同名 5 组（既有；`L1_独立复核报告.md` 组 17）；未修改既有基线。

## 6. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，复核对象提交 `04191260`；复核单元 `independent-l1-subagent-T-20261223-11-r1`，会话 `review-T-20261223-11-r1`）：**PASS**（无阻断项）。独立核对提交作用域/ACL/无 note 可执行件、`live_diagnostics` fail-closed 与状态发布唯一性、`_block(cancel_live=False)` 仅限 route/goal 缺失、真实故障/取消/换路仍取消 pending 并以 epoch 失效、同步/异步/legacy 评价耗时与错误留痕；独立重跑 traversability 110 tests OK、platform 6+1 tests OK、`py_compile` rc=0，源码/commit/blob/容器安装副本哈希一致 `95ffd997...e33bf`；独立解析盘上 trace 复算 upper_detour/upstairs/失败基线与 README 数字逐项一致；确认 README 如实披露 `upper_detour` 外层校验残余、未放宽安全门槛/未加固定延时/未切规划器、真机与 ARM NOT_RUN、不 push。
- 非阻断观察（详见报告）：每 100Hz 状态重复函数内模块导入查找；`missing_route_or_goal` 对早期地图不匹配场景也选择不取消 pending（`on_map` 失败另有 latch/epoch 失效缓解）；评价非 ready 时 subreason 优先评价 reason；legacy/诊断降级分支无新增专项断言；专题目录默认 ACL 为 r-x（新增文件已逐个显式 `user:ros1-slam:rwx` 且 664/775）。
- 残余保持：`two_floor_upper_detour`（`pct + scan_planner`）外层校验失败 `planning envelope intersects upper_detour_box` 属既有 SCAN 短路径局部目标直线规划，需另案评估；本卡修复的就绪门超时已有通过证据。
