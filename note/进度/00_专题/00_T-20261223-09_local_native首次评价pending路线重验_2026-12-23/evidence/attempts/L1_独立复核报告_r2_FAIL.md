# T-20261223-09 L1 独立复核报告（round2）

## 复核元信息

- 被审提交：`8ba1012bd253d644aa0b76155bb69a6cba9de3f2`（`8ba1012b`），父提交 `232c517eefde7836dcfce86a49b5e55b7a0b4d9b`（`232c517e`，round1 FAIL）。
- 任务卡：`.ai/tasks/T-20261223-09.md`；避坑预检：`.ai/pitfall/T-20261223-09.json`。
- round1 报告：`note/进度/00_专题/00_T-20261223-09_local_native首次评价pending路线重验_2026-12-23/L1_独立复核报告.md`。
- 复核方式：独立只读复核（不修改源码/测试/证据/任务卡/Bridge/他人改动；唯一新增文件为本报告）；只读重跑测试、门禁、哈希与运行证据核对，另在 `/tmp` 覆叠父提交源码验证新增测试捕获能力（未接触仓内文件）。
- 边界：仅 x86 仿真与受控单测复核；真机/ARM NOT_RUN；不 push。

## 提交卫生与范围

- `git show --stat 8ba1012b` / `git diff --name-status 232c517e 8ba1012b` 共 26 个文件：3 个源码（`local_native/ros_node.py`、`local_native/route_execution.py`、`framework/nodes/app_runner_execute.py`）、2 个测试（`local_native/tests/test_live_pending_route.py`、`framework/tests/test_app_health.py`）、专题 README/round1 报告及 evidence。全部落在 `.ai/tasks/T-20261223-09.md` 作用域白名单内。
- `git show --check HEAD` rc=0；`git diff --check 232c517e 8ba1012b` rc=0，无空白错误。
- `git status --short`：`M navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`?? docs/architecture/` 仍在工作区且未被提交带入，与复核前一致。
- `git rev-list --count origin/main..HEAD`=10（未 push）。
- 专题目录仅 `.md/.json/.log/.txt`（复核前 26 个文件，无 `.py/.sh/.launch` 可执行件）；抽样 README/round1 报告 ACL 含 `user:ros1-slam:rwx`。

## 逐条判据

| 判据 | 结论 | 核查说明 |
| --- | --- | --- |
| 首帧 HOLD 子因核实 | PASS | 沿用 round1 结论；`evidence/runtime/diagnose_first_hold/first_hold_window.json` 与 `route_execution`/`ros_node` 路径一致，本轮未改动相关实现。 |
| 仅首次可恢复 live pending 暂存 | PASS | `_live_gate()` 保持 `seen_ready` 优先、仅 `no_evaluation`/`awaiting_heartbeat`/`E_TRAV_LIVE_SNAPSHOT_MISSING` 且无 fault/stale/packet_lost/clock_regressed 时可暂存；`awaiting_snapshot` 已从 `PENDING_LIVE_REASONS` 移除。 |
| 静态校验顺序前置 / ready 后完整重验 | PASS | `accept_route()` 校验顺序与 `retry_pending_route()` 的 `internal_retry=True` 完整重验未回退；`_reject` 记录 detail。 |
| pending 零速/不设 stop_latched | PASS | `_store_pending()` 已显式写 `goal=None, result=None`（`route_execution.py:308`），不写 `stop_latched`；pending 控制输出零速。 |
| pending 有界（默认 5s、min(now+5, valid_until)） | PASS | `_pending_max_s()`（`route_execution.py:288`）读取 `shared['live_pending_max_s']`，非法/非正/非有限回落 5.0；`_store_pending()` 取 `min(now+max_s, valid_until)`。 |
| `~live_pending_max_s` 参数接入 shared | **PASS（代码）/ 回归覆盖不足** | `ros_node.py:557-569` 读取校验并写入 `shared['live_pending_max_s']`（`ros_node.py:569`），代码接线已修复。但新增 `test_pending_max_s_override_is_used`（`test_live_pending_route.py:244`）直接设 `shared['live_pending_max_s']=2.0` 调 `accept_route`；在父提交源码覆叠下该测试**仍 PASS**（父提交 `_pending_max_s` 已读 shared），并未捕获“ros_node 未写 shared”的原缺陷，也未新增节点初始化/共享字段断言。 |
| 阻断 1：真实 `ros_node.accept_reference` 路径 pending 身份保留 | **部分通过 / 残留阻断** | `accept_reference()` 已移除入口无条件 `clear_pending`，path 分支直接交 `accept_route()`（`ros_node.py:258-259`）；直接送入旧 `goal_seq` 时 `pending_before` 生效并返回 `E_LOCAL_STALE_TASK_VERSION`，新增 `test_ros_accept_reference_keeps_pending_identity_for_stale_replacement`（:252）可捕获原缺陷（父提交覆叠 FAIL）。但非 path/异常拒绝仍提前无撤销清 pending：`ros_node.reject()`（`ros_node.py:244`）、非 path 分支（`ros_node.py:260`）调用 `clear_pending(shared)`（不撤销）；`accept_route()` 在身份校验前 `pending_before` 捕获后即 `clear_pending(shared)`（`route_execution.py:479-481`，不撤销），随后 `_reject()` 的 `clear_pending(shared, revoke=True)` 因 pending 已为 None 而空转（`revoke_pending` 返回 0）。结果：陈旧帧/过期新帧可清掉较新 pending 但不抬高撤销线，旧 route 重发在 ready 后可被接受并执行（见“阻断残留 1”）。 |
| 阻断 2：cancel/定位失效/地图/超时撤销 pending `goal_seq` | PASS | `cancel_pending()`、`drop_task_on_pose_invalid()`、`on_localization(false)`、`on_map`（有 pending 时）、`on_reference` JSON 错误、`_reject`（含 pending 重试失败/超时）均走 `clear_pending(revoke=True)` 或 `revoke_pending()` 抬高 `revoked_mission`；`test_cancel_clears_pending_and_never_revives`、`test_localization_loss_clears_pending_and_revokes_old_route`、`test_map_mismatch_while_pending_rejects_and_never_revives` 断言重发旧 route 得 `E_LOCAL_TASK_REVOKED`。父提交覆叠下 cancel/map/localization 用例均 FAIL，捕获原缺陷（localization 在父提交另因 `rospy` 未定义失败，同样不通过）。 |
| 阻断 3 测试捕获原缺陷 | **FAIL（测试充分性）** | 同“`~live_pending_max_s` 参数接入”行：代码已修，但新增回归在父提交 PASS，无法防止接线回归。 |
| 非阻断 1：README `171 ms` | PASS | README 已改为 `evaluation_ms=0.209`，与 `upper_detour_after_fix/result.app.json` 的 `error`/`local_status_tail`、`run.log` 一致。 |
| 非阻断 2：测试计数 | PASS | `test_live_pending_route.py` 实测 16 个 `def test_`，核心里程碑日志 91 项包含新增 3 项（16-13=3），提交说明“新增 3 项回归”与实物一致；平台仍为 7 项（新增 inf 断言并入既有方法）。 |
| 非阻断 4：`inf` 超时回退 | PASS | `app_runner_execute.py:107` 为 `not math.isfinite(limit) or limit <= 0.0` 回落 10 s；新增断言在父提交会因 `inf` 不回落而无限循环/失败。 |
| 非阻断 5：on_reference JSON 错误清 pending | PASS | `ros_node.py:800` 已 `clear_pending(shared, revoke=True)` 并写 `reference_error_detail='reference_json_invalid'`。 |
| 非阻断 6：`_store_pending` 显式 `goal=None` | PASS | `route_execution.py:308` 已显式 `goal=None, result=None`。 |
| 仿真下发前有界就绪门 | PASS | `wait_live_ready()` 状态驱动、有界、`NAV_LIVE_READY_WAIT_S` 支持有限正数；不改固定延时逻辑。 |
| fail-fast 仅终态 `reference_error` 且 pending 不触发 | PASS | `local_failfast` 逻辑未回退，平台测试覆盖。 |
| 未放宽安全门槛/未靠延时/未切规划器 | PASS | 源码改动仅身份/撤销/参数/就绪门；未改规划器、阈值、launch 与配置。 |
| 自动化测试重跑 | PASS | 见“只读重跑结果”：106 OK、91 OK、261 tests 10F+5E 既有基线、7 OK、坑位预检 ok，与 README/evidence 一致。 |
| 文档门禁基线 | PASS | `compile_notes --check` rc=5（仅既有 `note/索引/计划书代际对照.md` 过期）；`lint_notes` rc=5：断链 51 / 孤儿 74 / 戳失真 33 / 空件 0 / 同名 4 组，与本提交 evidence 一致。 |
| 源/安装哈希 | PASS | 按 `install_hash_check.txt` 5 条路径重算 sha256：`route_execution.py` e2d690f4…、`ros_node.py` 8fb6da9c…、`ros_node_control.py` 485ba86d…、`app_runner_execute.py` 42f697d2…、`app_runner.py` 4cf06b6f…，源与 `/data/ros1-slam/ws/install` 安装副本 5/5 一致。 |
| 运行证据：upstairs | PASS | `run-20261223-203424-87873e`：`result.json` `ok=true, app_rc=0, validation_error=null`；`live_ready_dispatch.waited_s=0.607, heartbeat_seq=1, evaluation_ms=179.887`；`local_trajectory.reason=arrived, last=[-5.9,1.1,1.1,27.043]`；`carrier_final=[-5.7327,1.1,1.1]`；`local_status_tail` 末尾 `E_LOCAL_ROUTE_COMPLETE`、`reference_error=null/reference_pending=false/live.ready=true`。README 谓“`local_status_transitions.json` 显示 … `track/arrived`”略有出入：该 json 仅到 `t=5.853` 的 `track`/`E_LOCAL_NO_TRAJECTORY` 采样，无 `arrived`（`arrived` 在 `result.app.json`/`run.log`），属证据出处措辞小瑕疵。 |
| 运行证据：upper_detour | PASS | `run-20261223-203510-bae603`：`live_ready_dispatch.ok=true, waited_s=0.452, heartbeat_seq=1, evaluation_ms=150.796`；`local_status_tail` 显示 `reference.route_id=op-1, state=running, waypoint_index=0, surface_id=upper_floor, reference_error=null, reference_pending=false, live.ready=true, subreason=ok, heartbeat_seq=4, evaluation_ms=0.209`；`result.json` `ok=false, app_rc=6`，错误串匹配 README（`live subreason=ok heartbeat_seq=4 evaluation_ms=0.209`）；`run_state.json` 20:35:10→20:35:30（20 s）fail-fast，不再 180 s 卡死；`no_route_cause.json` 的 `circumscribed_radius_m=0.363593`、`view_radius_plus_clearance_m=0.563593`、`start_to_rail_min_x_m=0.4` 与 `_point_obstacle_free()` 规则一致；未放宽阈值/未切规划器，README 如实披露未到达。 |
| 真机/ARM NOT_RUN、不 push、保留他人改动 | PASS | README 明确 NOT_RUN；工作区他人改动未进提交；未 push。 |

## 阻断关闭判断

1. **阻断 1：未完全关闭（残留）**。入口预清 pending 已移除、直接陈旧替换校验已恢复且经真实 `ros_node.accept_reference()` 验证；但任何非 `internal_retry` 的新参考在 `accept_route()` 一进来就先 `clear_pending(shared)`（不撤销），身份/时效等校验失败后 `_reject(revoke=True)` 已无 pending 可撤销，`ros_node.reject()`/非 path 分支也同样无撤销清 pending。可复现路径（只读探针，当前 HEAD）：
   - hold `awaiting_heartbeat`，经 `ros_node.accept_reference()` 送入 `goal_seq=2` → pending seq=2；
   - 送入旧 `goal_seq=1` → `False / E_LOCAL_STALE_TASK_VERSION / pending=None / revoked_mission=-1`（较新 pending 被清且未撤销）；
   - 置 live ready 后**重发同一旧 `goal_seq=1`** → `True / active_route.goal_seq=1 / goal=(0.05, 0.05, 0.0)`。
   - 同理：pending seq1 后送入过期新 seq2 → `E_LOCAL_REFERENCE_EXPIRED / pending=None / revoked_mission=-1`；ready 后重发旧 seq1 → `True / goal=(0.05, 0.05, 0.0)`，与 README“新无效（过期）route 清 pending 不复活旧 route”在重发语义下不符。
   - 影响与 round1 阻断 1/2 同类：全局 route 发布端为 `latch=True`，陈旧/过期帧一次到达即可清掉较新 pending，随后旧 route 重发可执行；现有测试只验证单次拒绝或 `retry_pending_route` 不复活，未覆盖重发。
   - 建议：身份/时效等拒绝路径在清 pending 时先 `revoke_pending` 或把被拒/已有 `goal_seq` 写入撤销下界；对陈旧/冲突替换不应清掉较新 pending（或在清前抬高撤销线）；`ros_node.reject()` 与非 path 分支同步 `revoke=True`；补经 `ros_node.accept_reference()` 的重发负控。

2. **阻断 2：已关闭**。cancel/定位失效/地图/拒收超时/JSON 错误均把 pending `goal_seq` 写入 `revoked_mission`（或 `mission_id` 已覆盖），重发旧 route 进 `E_LOCAL_TASK_REVOKED`；对应单测父提交覆叠均失败、当前通过。

3. **阻断 3：代码已关闭，回归测试未闭环**。`live_pending_max_s` 已写入 `shared` 并被 `_pending_max_s()` 使用；但新增 `test_pending_max_s_override_is_used` 在父提交源码覆叠下 PASS，不能捕获原接线缺陷，属测试充分性缺口（不改变代码已修复的事实）。

## 非阻断项与残留记录

- README `171 ms` 已订正为 `0.209`，与证据逐字段一致；测试计数、提交说明回归项数已对齐。
- `awaiting_snapshot` 已移除；`PENDING_LIVE_REASONS` 仅保留有产出的两项。
- `wait_live_ready()` 对 `inf/nan/<=0` 回退 10 s，平台测试覆盖。
- `_store_pending()` 显式 `goal=None, result=None`；on_reference JSON 错误清 pending 并写 detail。
- README 第 2 节仍写“`accept_reference` 任何新参考先清 pending 并写 detail”，与修复后 path 分支不再预清 pending 的实物略有出入（现由 `accept_route()` 清）；建议后续随文档订正，不影响本次功能判断。
- README upstairs 对 `local_status_transitions.json` 的 `arrived` 出处表述与文件实际采样不符（`arrived` 在 `result.app.json`/`run.log`）。
- `upper_detour` 仍因既有安全几何阈值 `E_LOCAL_NO_ROUTE` fail-fast 未到达，fail-fast 约 20 s 且返回码 6，README 已如实披露，未放宽门槛或切规划器；属另案几何/起点评估。
- `local_native` 全目录既有 10F+5E 夹具基线失败保留，与本卡无关。
- 运行态由就绪门避开首帧 pending 竞争，live pending 主要仍由单测覆盖。
- 真机与 ARM NOT_RUN。

## 只读重跑结果

| 项 | 命令/范围 | 结果 |
| --- | --- | --- |
| traversability 全量 | `cd navigation/algorithms/common/traversability && python3 -m unittest discover -s tests -p 'test_*.py'` | Ran 106 tests in 21.772s，OK，rc=0，与证据一致 |
| local_native 核心 | `cd .../local_native && python3 -m unittest -v tests.test_live_pending_route tests.test_reference_consumer tests.test_ros_node_policy tests.test_localization_loss_task_drop tests.test_local_native` | Ran 91 tests in 3.055s，OK，rc=0，与证据一致 |
| local_native 全目录 | 同目录 `python3 -m unittest discover -s tests -p 'test_*.py'` | Ran 261 tests in 8.727s，FAILED（failures=10, errors=5），与既有基线/evidence 一致 |
| platform | `framework/tests` 加 `PYTHONPATH`（nav_platform/src、maps/nav_maps、traversability、geometry、interfaces、robots/capability）运行 `python3 -m unittest -v test_app_health test_live_fixture_publisher` | Ran 7 tests in 0.003s，OK，rc=0，与证据一致 |
| 坑位预检 | `python3 scripts/agent/pitfall_preflight.py validate --task T-20261223-09 --require-reviewed` | `[ok] 坑位预检通过`，rc=0 |
| 文档门禁 | `python3 -B scripts/ops/compile_notes.py --check` / `scripts/ops/lint_notes.py`（本报告写入前） | docs rc=5，过期 1（既有 `note/索引/计划书代际对照.md`）；lint rc=5：断链 51 / 孤儿 74 / 戳失真 33 / 空件 0 / 同名 4 组，与本提交 evidence 一致 |
| 源/安装哈希 | 按 `evidence/runtime/install_hash_check.txt` 5 条路径重算 | 5/5 源与安装副本一致（哈希见判据表） |
| 新增测试捕获能力（`/tmp` 覆叠父提交 `232c517e` 源码） | 逐项运行新增回归 | `test_pending_max_s_override_is_used` **PASS**（未捕获阻断 3）；`test_ros_accept_reference_keeps_pending_identity_for_stale_replacement` FAIL；`test_cancel_clears_pending_and_never_revives` FAIL；`test_localization_loss_clears_pending_and_revokes_old_route` FAIL；`test_map_mismatch_while_pending_rejects_and_never_revives` FAIL |
| 残留探针（当前 HEAD，只读） | seq2 pending → 旧 seq1 → ready → 重发 seq1；pending seq1 → 过期 seq2 → ready → 重发 seq1 | 均显示 `pending=None / revoked_mission=-1` 且重发旧 route 返回 True 并写 goal，确认“阻断残留 1” |

## 最终判定

**FAIL**。

修复提交已正确关闭 round1 阻断 2（取消/定位失效/地图/超时撤销线）与阻断 3 的代码接线，并订正了 round1 非阻断项；测试、门禁、哈希与 upstairs/upper_detour 运行证据均与 README 一致，范围与边界合规。

仍存在阻断残留：真实 `ros_node.accept_reference()` 路径中，陈旧替换/过期望新帧/畸形或非 path 帧仍会**无撤销地清掉较新 pending**，导致 ready 后重发旧 route 可被接受并执行（与 round1“旧 route 重发可复活”同类，README“不复活旧 route”在重发语义下不成立）；且阻断 3 新增回归在父提交源码下仍通过，无法捕获原接线缺陷。需修复后再次独立 L1 复核（补经真实入口的陈旧/过期替换后重发负控，以及 `live_pending_max_s` 节点级接线覆盖）。
