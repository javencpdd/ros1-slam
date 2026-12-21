# T-20261221-04 通行能力地图 T1—T7 施工证据

> 最新更新时间：2026-12-21 CST。边界：仅 x86 仿真策略与离线/受控测试；真机与 ARM **NOT_RUN**。

## 1. 完成内容与判据
- **T1**：`lite3_robot_v2.json` 保持唯一数值来源（12cm/15°/3cm 等只在 profile）；策略文件 `navigation/platform/nav_platform/configs/robot/lite3_x86_sim_policy.json` 只引用摘要/字段、限定 `x86_sim + simulation + 场景`、条件、`grants_motion=false`、`real_robot=prohibited`；固定 `traversability_map/v1`、内容摘要/成品摘要分离；修复 `robots_capability.usable` tested+prohibited 与 `query_capabilities` latency 误取 max_decel 并加负控；`assessment.py` 兼容 robot.v2/brake 并增加 `content_sha256`。
- **T2**：`pcd_geometry.py` 保留逐格 z_min/z_max/z_mean、roughness、support width、overhead clearance，按 `step_split_m` 分型（11cm 台阶保留 step 且 slope=0，不误判 28.81° 连续坡）；边界矩阵 11/12/13cm、14/15/16°、2/3/4cm、缺测/默认值/两层/未知均测；构造顺序固定，重复构建同摘要。
- **T3**：`app_runner_prepare.apply_traversability_view` 绑定视图、地图摘要、仿真域、机器人身份、路由接线；缺件/错图/错机器人/scan 未接通/无 route 接线均 `E_TRAV_*` / `E_TRAV_PREFLIGHT` 拒绝；Support/PCT/local_native 节点读取同一 `traversability_view_json` 参数与预检；场景实际视图登记 `.../two_floor_nav/maps/traversability/views.json` 精确解析并核摘要/执行域；Console `scenario_adapters` 显式声明各场景是否支持视图，`/api/scenarios/dispatch` 接受可选精确 `traversability_view`（两轮模式均传视图/策略参数到 runner；缺视图/错ID/blocked/未接线场景 fail-closed 拒绝），已跑离线 Console plan 生成带视图 route（`evidence/console_view_plan.json`）。
- **T4**：Support/PCT 可选 `traversability_map`；校验原图/视图身份，过滤格/有向边/端点并报告 `E_TRAV_VIEW_BLOCKED`/`E_TRAV_MAP_MISMATCH`；PCT `route.v1` backend 枚举补 `pct`；`route_contract`/schema 可选 `traversability` 身份绑定并校验摘要格式。
- **T5**：`local_native` 规划搜索/端点/路线执行消费同一视图并支持 `require_live_terrain`；运行时按实际最高速度复判制动公式 `stopping = v*latency + v²/(2*decel) <= brake_margin`（超限 `E_TRAV_BRAKE_BOUNDARY` 拒绝；local_native 规划与 scan_local 桥均接入）；`route_execution` 缺视图/摘要/机器人/实时证据时拒绝，实时 `hold` 时撤销活动路线并锁存停止；`gait_guard` 增加 `strict_gate_source` 禁止回退 declared；`scan_local_bridge` 移除直线回退，缺/错帧全局路径锁存 `E_TRAV_ROUTE_MISSING`/`E_TRAV_ROUTE_FRAME` 并输出零速；launch 实际传递 map 参数。
- **T7 离线**：`scripts/sim/two_floor_nav.py --case upstairs --algorithm {support|pct} --local scan_planner --traversability-view ...` 离线计划绑定视图成功（`evidence/two_floor_offline_plan_support_scan_view.json`、`..._pct_...json`，route 带 view_id/content_sha256/profile/policy 摘要）；`app_runner`/`two_floor_nav` 新增 `--traversability-view/profile/policy/scenario` 参数并把精确摘要写入 plan。
- **T6/T7**：真机图未写入仿真策略；`scan_local` 桥现读取同一视图并做路径/位姿/目标/实时门控，runner 预检为其从 profile 边界派生双圆柱（半径≥0.25、偏置≥0.16）与 body_height≥0.44；新增离线 builder CLI、独立视图 registry 精确解析（view_id+map+version+scenario）、two_floor open 场景视图与几何观测重建（6000 cells / 236 directed edges 全 passable，字节可复现）。

## 2. 静态未知与实时状态转换验收
- 静态缺测/未覆盖 -> `unknown` 且 `passable=false`，`validate_view` 拒绝任何 unknown 被标为可通行。
- 实时：静态 `blocked/unknown` 永久锁死（`static_unknown_locked`/`static_blocked_locked`），即使实时观测可通行也不开放；静态 passable 缺实时 -> `live_missing`；过期/时钟倒退/丢包/TF 不符 -> `hold`；新鲜完整证据恢复静态 passable 候选；实时超限（如 0.13m 台阶）-> `blocked`；`live_route_check` 与 `route_execution` 在 `hold` 时撤销路线并 `stop_latched=true`。

## 3. 自动化测试（证据在 `evidence/tests/`）
| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability（含 map_v1/PCD/live/planner 集成/builder/同z层/缓存） | 43 passed, rc=0 | `evidence/tests/traversability.txt` |
| capability | 8 passed, rc=0 | `evidence/tests/capability.txt` |
| support/PCT/preflight/scan role/registry/kinematics | 38 passed, rc=0 | `evidence/tests/planners_preflight.txt` |
| maps registry/views + trajectory validation | 9 passed, rc=0 | `evidence/tests/maps_traj.txt` |
| view registry（仓库 two_floor 精确解析/防篡改） | 2 passed, rc=0 | `evidence/tests/view_registry.txt` |
| Console scenario/view 绑定与既有场景/任务回归 | 40 passed, rc=0 | `evidence/tests/console_view.txt` |
| two_floor view 重建（open 场景） | 2 passed, rc=0 | `evidence/tests/two_floor_view.txt` |
| manifest v3 / framework | 16 passed, rc=0 | `evidence/tests/manifest_framework.txt` |
| local_native 核心（reference/worker/planner/policy） | 72 passed, rc=0 | `evidence/tests/local_native_core.txt` |
| gait_guard/gait | 25 passed, rc=0 | `evidence/tests/gait.txt` |
| scan_local_bridge | 5 passed, rc=0 | `evidence/tests/scan_bridge.txt` |
| interfaces | 65 passed, 1 failed（既有 `v9.map/3` registry 摘要不符，route 摘要已同步） | `evidence/tests/interfaces.txt` |

## 4. 消费点盘点与残余
- 能力消费点：Support/PCT/local_native/SCAN/gait_guard/framework runner 已按 T1/T3/T4/T5/T6 处理；SCAN 视图在桥层门控（未改第三方 C++ 内核），路径/位姿/目标与实时观测均按同一规则复核；Console 后端/API 已支持精确视图选择与声明，Web 表单控件尚未新增。
- **安装代际与运行修复链**：隔离临时容器（复制已有源码挂载，仅 `/data/ros1-slam/workspaces` 可写 bind）依次构建 `624a5971…`、`c928e176…`、`d3913a67…`、`3b0b415c…`、`3ba02869…`，最终为 `75d222cb22d002385aca7bbf7fee0196c465b526f3a87f48d3867c33b78de373`（`evidence/build_x86_sim_final_08d9.log`，rc=0，`install.ready` 校验通过，固定 layout `--workspaces-root /opt/ros1-slam/workspaces --abi linux-amd64-noetic --environment-sha256 09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`）。`evidence/runtime/final_gen_75d2/install_hash_check.txt` 核对 17 个安装副本（含 `map_v1.py`、`scan_local_bridge.py`、`route_contract.py`、`topic_node.py`、`ros_node.py`、`pct_node.py`、`pct_planner.py`、`pct_stack.launch`、`kinematics.py`、`route_execution.py`、`ros_node_inputs.py`、`planner_core.py`、`scan_local_graph.launch`、`app_runner_prepare.py`）与工作树 sha256 全 MATCH（rc=0）。最终代际上 `two_floor_upstairs` 四组合×2 轮 8/8 PASS（`evidence/runtime/final_gen_75d2/matrix/`，独立端口 11661–11668，见下表）。修复链与失败尝试摘要归档在 `evidence/attempts/README.md`（route 发布锁存 `de65b6a2`、scan_local 同样绑定 BT 身份与 goal_task `ec2803d7`、PCT 目标/身份变更不受限频丢弃 `555aae79`、local 跨面视图边门控 `a5add99e/08d9371c`）；早期 `624a…` + overlay 的 8 跑证据仍保留在 `evidence/runtime/r1,r2`。
- **新策略运行实测（two_floor_upstairs，最终代际 75d2，view 绑定，4 兼容组合 × 2 轮 = 8 跑）**：
  | 轮次 | 全局 | 局部 | ok | 证据 |
  | --- | --- | --- | --- | --- |
  | r1 | support | local_native | True | `evidence/runtime/final_gen_75d2/matrix/r1/support_local_native/result.json` |
  | r1 | support | scan_planner | True | `evidence/runtime/final_gen_75d2/matrix/r1/support_scan_planner/result.json` |
  | r1 | pct | local_native | True | `evidence/runtime/final_gen_75d2/matrix/r1/pct_local_native/result.json` |
  | r1 | pct | scan_planner | True | `evidence/runtime/final_gen_75d2/matrix/r1/pct_scan_planner/result.json` |
  | r2 | support | local_native | True | `evidence/runtime/final_gen_75d2/matrix/r2/support_local_native/result.json` |
  | r2 | support | scan_planner | True | `evidence/runtime/final_gen_75d2/matrix/r2/support_scan_planner/result.json` |
  | r2 | pct | local_native | True | `evidence/runtime/final_gen_75d2/matrix/r2/pct_local_native/result.json` |
  | r2 | pct | scan_planner | True | `evidence/runtime/final_gen_75d2/matrix/r2/pct_scan_planner/result.json` |
  8 次均 `app_rc=0`、`preflight_rc=0`、`validation_error=null`、`assembly_ready/map_configured/global_path/local_arrived/carrier_at_local_goal/markers_published=true`，载体重心终态 z≈1.1、到达时刻 37.75–39.25s；support 57 点、pct 56 点 route 均携带 view/能力/策略摘要。
- **`scan_nav` 旧路径回归（代际 c928，`scan_bt_bridge`/`scan_planner`，非视图策略；在最终 d391 的运行时制动改动之前，改动不触及旧路径组件）**：`flat` PASS（`goal=(-0.474,3.598)`、`reached_s=30.01`、`dist_end_m=0.029`）；`ramp` 首次尝试 FAIL（`evidence/scan_nav_c928/ramp_attempt1`：机器人在坡上起步前已滑偏/倾斜，scan 初始位姿 `z=-1.05/yaw=-0.667`，动态可行性告警后超时、`dist_end=16901m`），重试 PASS（`goal=(1.5,0)`、`reached_s=16.32`、`dist_end_m=0.022`，初始位姿 `z=-0.355`）；失败尝试如实归档、不冒充通过，旧基线仍以 T-20261221-01 记录为参考（详见 `evidence/scan_nav_c928/summary.txt`）。
- **模型/能力绑定说明（T7）**：`two_floor_upstairs` 场景实际载体是 `generic_sim` 运动学模型（`apps/upstairs_bt.yaml` `robot_id=generic_sim`），不是真机 Lite3；`lite3_x86_sim_policy.json` 通过 `model_bindings` 把该仿真场景显式绑定到 Lite3 operator-declared 上限（12cm/15°/3cm），视图 `capability.model_binding` 记录 `vehicle_model=generic_sim` 与“仅仿真假设、非实测证据”；`resolve_capability` 对错模型/错目标/真机域拒绝，`grants_motion=false`、`real_robot=prohibited`。
- **旧场景基线引用**：`T-20261221-01` 的 `far_scan` 失败记录（`verdict=FAIL`、未通过 `bt_reached`）与安装差异记录保留在原专题证据目录，本卡不重写、不冒充通过；本卡仅覆盖 `two_floor_upstairs` view 矩阵与 `scan_nav` 旧路径回归。
- **NOT_RUN/拒绝面**：`scan_nav flat/ramp` **新视图策略**实跑未接线——`scan_nav` 的全局算法为 `scan_internal`（非 Support/PCT），`scenario_adapters` 尚未提供其视图适配器，runner 预检对要求视图的组合 fail-closed 拒绝（不是静默跳过），记 NOT_RUN；真机/ARM 始终 NOT_RUN。
- 离线计划证据：`evidence/two_floor_offline_plan_support_scan_view.json`（support+scan_planner+view 57 点 route，含 `traversability` 身份）、`evidence/two_floor_offline_plan_pct_scan_view.json`（pct+scan_planner+view）。
- P8：已出补丁稿 `note/计划书v9.1/27_T-20261221-04_通行能力地图与仿真策略补丁稿.md`（未落册）并在 `note/00_README.md` 登记。
