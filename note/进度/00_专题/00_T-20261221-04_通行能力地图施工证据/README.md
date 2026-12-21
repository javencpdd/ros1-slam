# T-20261221-04 通行能力地图 T1—T7 施工证据

> 最新更新时间：2026-12-21 CST。边界：仅 x86 仿真策略与离线/受控测试；真机与 ARM **NOT_RUN**。本版按首轮独立 L1（FAIL，F1—F9）整改并重新归档；首轮报告副本在 `evidence/attempts/L1_独立复核报告_首轮FAIL.md`。

## 1. 完成内容与判据

- **T1**：`lite3_robot_v2.json` 保持唯一数值来源（12cm/15°/3cm 等只在 profile）；`lite3_x86_sim_policy.json` 只引用 profile 摘要/字段，限定 `x86_sim + simulation + scenario_allowlist`、模型绑定（含仅夹具 `x86_sim_fixture/fixture_carrier`）、条件与 `grants_motion=false`、`real_robot=prohibited`；固定 `traversability_map/v1` 契约，内容摘要与成品摘要分离；运行消费统一做完整结构、域、场景、模型绑定与能力语义校验（`validate_view`/`validate_view_time`），passable 必须带完整实测几何且不超限；`load_preflight_view` 强制 profile/policy/scenario，缺省拒绝。
- **T2**：`pcd_geometry.py` 保留逐格 z_min/z_max/z_mean、roughness、support width、overhead clearance；连续平面用局部最小二乘平面拟合判 `step_kind='slope'`（16° 连续平面输出 `slope_deg≈16` 并被 15° 上限阻断），非平面跳变仍按 `step_split_m` 判台阶；11cm 台阶保留 step 且 slope=0；边界矩阵 11/12/13cm、14/15/16°、2/3/4cm、缺测/未知/两层均测；构造顺序固定，同字节重建。
- **T3**：Console 精确视图/场景解析与 fail-closed 拒绝保持；完整 Route 身份/版本/地图/视图/能力/有效期在 Support/PCT/local_native/SCAN 消费；SCAN 消费完整 Route 与原子 goal_task（不再消费裸 Path 或直线回退），绑定 `goal_seq/execution_generation/revision`；取消/过期/实时失效撤销在途任务并锁存，旧目标/旧 Route 重放不解锁；新许可须新 Route 序号（含新观测与有效评价）解除。装配 runner `apply_traversability_view` 设置 `require_traversability_view=true`、`require_live_terrain=true`、gait `strict_gate_source=true`/`gate_source=contract`、BT goal_task 身份与 route 接线；缺少生产者/接线时 preflight fail-closed。
- **T4**：Support/PCT 可选 `traversability_map`；校验原图/视图身份，过滤格、有向边与端点；正反方向分别按评价视图的有向边授权（不再借原图 `bidirectional` 添加反向边），并输出前调用 `verify_route_path` 复核连续路径/跨面入口；补原图双向而视图反向禁止的负控。PCT `route.v1` backend 枚举补 `pct`；`route_contract`/schema 可选 `traversability` 身份绑定并校验摘要格式。
- **T5**：`local_native` 规划搜索、末端 checker、跨面/扫掠检查全部消费同一视图（按实际线段扫掠格、孔洞与有向入口，禁止以包围盒任意开放边替代），支持 `require_live_terrain`；运行时按实际速度复判制动公式 `stopping = v*latency + v²/(2*decel) <= brake_margin`，超限 `E_TRAV_BRAKE_BOUNDARY`；`route_execution` 对视图时间/实时新鲜度/实时逐边几何（由实时 z_mean 重算）复判，实时失效撤销路线并锁存停止；`scan_local_bridge` 移除直线回退，对完整 Route 与当前裁剪参考切片分别做静态/实时视图、有向边、扫掠、实际速度/制动与源时间检查；映射/首次实时观测未到齐前只输出零速且不误撤销任务，首次 ready 后 live 失效则锁存并撤销，新 Route 序号才解除；`gait_guard` 增加 `strict_gate_source` 禁止回退 declared；SCAN 桥将重云转发放入独立线程避免回调线程饿死。
- **T6/T7**：实时视图订阅与门控在 local_native/SCAN 两端默认按装配开启（`require_live_terrain=true`）；runner 在仿真夹具运行期间发布 `/nav/local/terrain_observation` 心跳（**仅静态几何夹具回放，不是传感器证明**，`validity.max_age_s=4.0`）；离线 builder CLI、独立视图 registry、two_floor open 场景视图已重建（6000 cells / 236 directed edges 全 passable，view_id `tm-ceab888e5f5f1869`，content_sha256 `ceab888e5f5f1869a22d7cb79f2c44e3337c28d39301752ffb5b1c76c870bafe`）。

## 2. 静态未知与实时状态转换验收

- 静态缺测/未覆盖 -> `unknown` 且 `passable=false`；`validate_view` 拒绝任何 unknown 被标为可通行；静态 `blocked/unknown` 永久锁死（含实时观测可通行也不开放），静态 passable 缺实时 -> `live_missing`。
- 实时观测过期/时钟倒退/丢包/TF 不符/缺格 -> `hold`（当前时间判定，非仅评价时判定）；新鲜完整证据且实时几何在能力内才可通行；实时跨面边按实时 z_mean 重算，超限 blocked。
- 运行时消费：静态视图自身 `valid_until`/`max_age_s` 在消费时复判；实时 hold/过期在 local_native 与 SCAN 均撤销在途结果并锁存停止；SCAN 首次 ready 后失效会锁存并提升撤销序号，旧任务/旧 Route 无法凭重放或单独新观测恢复，必须新 Route 序号/新许可；首次 map/live 尚未到齐或输入时钟毫秒级抖动（允许未来 0.5s 偏移）只输出零速不误锁存。

## 3. 自动化测试（证据在 `evidence/tests/`，2026-12-21 重跑）

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability（map_v1/PCD/live/planner 集成/SCAN 桥 mock ROS 契约/首轮负控回归） | 58 passed, rc=0 | `evidence/tests/traversability.txt` |
| capability | 8 passed, rc=0 | `evidence/tests/capability.txt` |
| traversability preflight + scan_local role | 10 passed, rc=0 | `evidence/tests/traversability_preflight.txt` |
| kinematics（含 16° 坡面负控/台阶例外） | 4 passed, rc=0 | `evidence/tests/kinematics.txt` |
| 仓库视图 registry | 2 passed, rc=0 | `evidence/tests/view_registry.txt` |
| Console 场景/视图绑定与既有场景/任务回归 | 40 passed, rc=0 | `evidence/tests/console_view.txt` |
| local_native 核心（除既有 `test_contact_egress.py`/`test_execution.py` 夹具专项） | 206 passed, rc=0 | `evidence/tests/local_native_core.txt` |
| two_floor view 重建（open 场景） | 2 passed, rc=0 | `evidence/tests/two_floor_view.txt` |

> 首轮 L1 的 F1—F8 负控回归均已纳入：反向视图边（Support/PCT）、未知列/扫掠与远边（local/view_edge_ok）、SCAN 身份/撤销/重放/实时 hold/速度门、时钟抖动与首次 live 等待、静态/实时有效期、实时边几何、16° 连续坡、域/场景/模型/几何/缺 profile-policy 拒绝。SCAN 桥新增 5 项 mock ROS 回调契约测试（含完整 Route 与裁剪切片分离校验、取消撤销、实时过期锁存、新许可恢复、首 live/首 map 瞬态不误锁）。`evidence/tests/interfaces.txt` 的 `v9.map/3` 摘要红项为既有问题，`v9.route/1` 摘要已同步，不冒充全绿。

## 4. 消费点盘点、最终代际与运行矩阵

- **消费点**：Support/PCT/local_native/SCAN/gait_guard/framework runner 已按 T1/T3/T4/T5/T6 处理；SCAN 第三方 C++ 内核未改，桥层门控完整 Route 与裁剪参考切片；Console 后端/API 已支持精确视图选择与声明，Web 表单控件尚未新增。
- **最终安装代际 `8791125318b6e1c1b5feeb38c951c332ebd873f3bddda4bade5d50b423aca2d5`**：固定 layout（`--workspaces-root /opt/ros1-slam/workspaces --abi linux-amd64-noetic --environment-sha256 09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`），构建日志 `evidence/build_x86_sim_final5.log` rc=0；`install.ready.json` 记录 identity/setup/python_inventory 摘要；`evidence/runtime/final_gen_8791/install_hash_check.txt` 对 29 个源码/合约/策略/视图/装配副本逐文件校验 **ALL_MATCH=True**（含 `map_v1.py`、`live.py`、`scan_local_bridge.py` 双副本、`topic_node.py`、`route_execution.py`、`pcd_geometry.py`、策略/profile、two_floor view/views.json 等）。
- **修复链与失败尝试**：早期 75d2 代际证据保留在 `evidence/runtime/final_gen_75d2/`（首轮 L1 视为到达实验证据，但实现 FAIL）。首轮 L1 后的中间失败均如实归档于 `evidence/attempts/`：`perf_lag_1b6672`（每次 tick 重算 `validate_view` 全摘要阻塞；改为静态缓存+`validate_view_time` 快检）、`final5_trace_gap_r1_pct_local_native`（应用到达但 trace `gazebo_model` 最大采样间隔 0.289s>0.25s 校验失败，重跑通过）、以及启动期 map/live/时钟竞态链（`01d330`/`5b158` 等构建日志保留在 `evidence/build_x86_sim_final*.log`；修正为原子锁+RW 回调门控、背景云线程、0.5s ROS 时钟抖动容差与瞬态零速不锁存）。
- **最终代际运行实测（two_floor_upstairs，view 绑定，四兼容组合 × 两轮 = 8 跑，独立端口 11721–11728）**：

| 轮次 | 全局 | 局部 | 结果 | 轨迹到达时刻(s) | 证据 |
| --- | --- | --- | --- | --- | --- |
| r1 | support | local_native | PASS（rc=0） | 28.39 | `evidence/runtime/final_gen_8791/matrix/r1/support_local_native/result.json` |
| r1 | support | scan_planner | PASS（rc=0） | 39.18 | `.../r1/support_scan_planner/result.json` |
| r1 | pct | local_native | PASS（rc=0，重跑） | 31.90 | `.../r1/pct_local_native/result.json` |
| r1 | pct | scan_planner | PASS（rc=0） | 39.86 | `.../r1/pct_scan_planner/result.json` |
| r2 | support | local_native | PASS（rc=0） | 29.59 | `.../r2/support_local_native/result.json` |
| r2 | support | scan_planner | PASS（rc=0） | 39.74 | `.../r2/support_scan_planner/result.json` |
| r2 | pct | local_native | PASS（rc=0） | 30.35 | `.../r2/pct_local_native/result.json` |
| r2 | pct | scan_planner | PASS（rc=0） | 40.29 | `.../r2/pct_scan_planner/result.json` |

  8 次均 `app_rc=0`、`preflight_rc=0`、`validation_error=null`、`assembly_ready/map_configured/global_path/local_arrived/carrier_at_local_goal/markers_published=true`；support 57 点、pct 56/57 点 Route 均携带 view/能力/策略摘要；SCAN 轨迹均含 `identity` 与 `traversability`（view_id/content_sha/capability_version）；汇总见 `evidence/runtime/final_gen_8791/matrix/matrix_summary.txt`，各 run 的 `result.trace.json.runtime/ros_logs` 原样归档（`latest` 符号链接指向容器临时路径，可循实际 UUID 子目录读取），进程/参数摘要见 `evidence/runtime/final_gen_8791/process_archive_summary.txt`。SCAN 的 roslaunch 参数明确记录 `require_live_terrain:=true`；local_native 装配参数由 `/nav_param_exec` 设置 `[/nav/3d/local/local/require_live_terrain]`（master.log 可查）且 preflight 测试断言 true。
- **口径边界（F9 修正）**：以上 8 跑为**到达实验 PASS**，仅证明路线发布→View/实时门控→局部到达链路在限定夹具下可完成；**不**扩展为完整走廊跟随/实时失效/停止链的现场验收，`global_corridor_following=NOT_ESTABLISHED`。终态 `z≈1.1` 是导航 pose 高度（上层地面/台阶顶）；Gazebo 实体 `gazebo_model.xyz.z≈1.4` 与 `carrier_center_z=0.3`（1.1+0.3）一致，不能写成“载体重心≈1.1”。
- **实时夹具性质**：runner 发布的 `/nav/local/terrain_observation` 是由 static view passable geometry 生成的心跳（`source=simulation_fixture_static_geometry_heartbeat`），用于验证门控接线与过期/锁存逻辑，**不是传感器实测证据**，也不是真机/ARM 能力证明。
- **模型/能力绑定**：`two_floor_upstairs` 载体是 `generic_sim` 运动学模型（非真机 Lite3）；策略 `model_bindings` 显式绑定到 Lite3 operator-declared 上限（12cm/15°/3cm），视图记录 `vehicle_model=generic_sim` 与仿真假设说明；错模型/错域/真机域拒绝，`grants_motion=false`、`real_robot=prohibited`。
- **`scan_nav` 旧路径回归与残余**：旧路径 `flat` PASS、`ramp` 首试 FAIL（坡上起步滑偏超时，已归档）重试 PASS（`evidence/scan_nav_c928/`）；**新视图策略 NOT_RUN**——`scan_internal` 无视图适配器，preflight fail-closed 拒绝，不静默跳过；真机/ARM 始终 NOT_RUN。
- **其他残余**：Console Web 表单控件尚未新增；`interfaces` 既有 `v9.map/3` 摘要不符保留；`T-20261221-01` 的 `far_scan` FAIL 与安装差异旧记录保持原样不重写；P8 补丁稿见 `note/计划书v9.1/27_T-20261221-04_通行能力地图与仿真策略补丁稿.md`（未落册，笔权在主理人），并在 `note/00_README.md` 登记。
