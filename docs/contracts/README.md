# v9.1 公共接口契约

> 2026-11-30 CST｜R1-01 正式落册｜设计基线 `ROS1-SLAM-v9.1-20261130`｜OPN-01 已由主理人批准（含六项补充要求）
> 本目录是 Platform / Algorithms / Robots / Safety / Verification 之间的**公共契约**；算法内部状态、私有协议与专属宿主不在此列。
> 可安装的 Schema、类型注册表和校验器见 [navigation/interfaces](../../navigation/interfaces/README.md)。
> 设计追溯：[01 平台/BT](../../note/计划书v9.1/01_多组件运行平台与BT编排架构.md) · [02 算法/公共接口](../../note/计划书v9.1/02_算法组件库与公共接口架构.md) · [03 地图/视图](../../note/计划书v9.1/03_地图管理与同源异视图架构.md) · [OPN-01 裁决](../../note/进度/00_专题/00_v9.1_R1-01_公共契约裁定_2026-11-30.md)

## 1. 原则

1. **共同身份信封 + 语义分型**：任务、参考、轨迹、地形、通行评价共用身份字段；不是多套任务框架。
2. **单一任务权威**：同一任务只有一个权威身份与终态；旧 wire 只读兼容，不建第二权威、不双写。
3. **目标架构优先**：公共契约独立安装（纯 schema 无 ROS import）；平台/算法不得互相 import 源码路径。
4. **未知保持未知**：未知代价/风险/通行性保持 null/unknown，不默认 free；评价不授运动权。
5. **最小必要**：只落 R2 必需与实际消费者需要的字段；不为假想功能过度设计。
6. **版本可判**：`type_id` + `schema_version` + 纯 schema 内容哈希 + ROS `type/MD5` 映射；未知/不兼容/版本不匹配明确拒绝。
7. **安全分离**：普通 stop 是任务语义；Safety 保护性停止、撤权、急停是安全域独立契约，见 [safety_runtime.md](safety_runtime.md)（OPN-02 已于 R2-02 裁定）。

## 2. 契约族

| 文档 | 契约 | 状态 |
|---|---|---|
| [task_lifecycle.md](task_lifecycle.md) | TaskRequest/Ack/Feedback/Result、CancelRequest/Ack、共同身份信封、状态机（StopCommand/Ack 属 Safety，见 OPN-02） | R2 必需 |
| [planning_contracts.md](planning_contracts.md) | GlobalRoute、WaypointStream、LocalTrajectory、MotionRequest | R2 必需（GlobalRoute/Stream/Trajectory）；MotionRequest 由 R2-02 接线 |
| [terrain_traversability.md](terrain_traversability.md) | TerrainObservation、TraversabilityAssessment | R3 必需；OPN-03/OPN-02 边界 |
| [safety_runtime.md](safety_runtime.md) | MotionRequest、Health、MotionPermit、StopRequest/StopStatus、AuthorizedMotion；状态机与分证 | R2-02 落册（OPN-02 已裁定）；真机停止/步态确认 NOT_RUN |
| [localization_pose.md](localization_pose.md) | 定位位姿面、`v9.localization_status/1`、T1/T2/T3 与外参单一来源、失效语义、与 Safety 健康通道接线 | R2-03 落册；真机标定与支撑关联容差按 R3 责任包 |
| [type_and_compatibility.md](type_and_compatibility.md) | TypeRegistry、type_id/schema hash、ROS MD5 映射、旧 wire 单向适配与退出条件 | R1-02 必需 |

地图基础契约沿用：`SupportMap`、`SupportSurface`、`SurfaceEdge`、`MapDelta`、`MapOp`（nav_msgs_ext）；`map_id/map_version` 保持原义，视图身份见 [type_and_compatibility.md](type_and_compatibility.md) 与 03 号设计。

## 3. 共同身份（摘要）

| 字段 | 生成者 | 作用域 | 必填 | 校验职责 |
|---|---|---|---|---|
| `request_id` | 请求方 | 全局唯一请求 | 是 | 请求方生成；未决重复返回同一 ACK，不重复执行 |
| `mission_id` | 控制台/BT | 任务链/会话 | 任务类必填 | BT 维护；跨 mission 的 seq 拒绝 |
| `task_id` | 请求方/BT | mission 内唯一 | 是 | BT/执行器校验；重复未决拒绝 |
| `goal_seq` | 请求方/BT | mission 内单调 | 目标类必填 | 旧 seq/倒退/跨 mission 拒绝 |
| `execution_generation` | Assembly/租约 | 执行代次 | 是 | 旧代次拒绝；换代次作废旧许可 |
| `session_id` | 控制台 | 会话 | 控制台任务必填 | 控制台/平台校验 |
| `robot_id`/`capability_version` | Robots | 机器人/能力 | 运动类必填 | 不匹配拒绝 |
| `map_id`/`map_version` | Maps | 地图 | 依赖地图的任务必填 | 不匹配拒绝；不静默切 latest |
| `deadline_s` | 请求方 | 任务预算 | 有预算任务必填 | 服务端/看门狗校验；过期拒绝/停止 |
| `parent_task_id` | 请求方 | 任务链 | 可选 | 仅追溯，不替代身份 |
| `reference_type`/`reference_revision` | 请求方 | 参考 | 路径/流/轨迹任务必填 | 按型校验；非路径任务不得伪造 |

`header.seq` 不作权威身份；`header.stamp` 只作观测时间。完整字段矩阵见各分册。

## 4. 生产者/消费者总览

| 生产者 | 契约 | 消费者 |
|---|---|---|
| Console | TaskRequest/CancelRequest | BT/Platform |
| BT/Platform | TaskAck/Feedback/Result、PlanRequest、ExecuteRequest | Console、Planner、Local |
| 全局规划（support/FAR） | GlobalRoute/WaypointStream | BT/PathGoal/Local |
| 局部规划/跟踪 | LocalTrajectory/MotionRequest | Safety/执行器 |
| 感知/地形 | TerrainObservation | 规划/评估/地图 |
| 公共通行评估/离线 | TraversabilityAssessment | 规划/Safety/CAP 离线 |
| Maps | SupportMap/MapDelta/ViewRef | 规划/平台/显示 |
| Safety | SafetyDecision/StopCommand | 执行器/平台 |

## 5. 版本、兼容与退出

- **R1-02 落点**：纯 schema 包位于 `navigation/interfaces/`（pip 独立安装，不 import ROS）；旧 `v8_platform/contracts/validate.py` 为薄转发；map service 为首个真实消费者。


- `type_id` 形如 `v9.task_request/1`；`schema_version` 整数；纯 schema 内容哈希用于非 ROS 消费者；ROS1 wire 仍用 `ros_type`/`MD5`。
- 未知 `type_id`、schema 版本不匹配、ROS MD5 不匹配、缺身份 → 明确拒绝（错误码见各分册）。
- 旧 wire 只经**单向适配器**进入新契约；旧 topic 不再新增生产者；不建立第二任务权威、不双写；适用范围与退出条件见 [type_and_compatibility.md](type_and_compatibility.md)。
- 兼容映射与拒绝负控是 R1-02 的验收内容；未通过不得进入 R2 接线。

## 6. 验收与正反控（总）

每个分册均列“正控/负控”；R1-02 至少覆盖：
- 合法 TaskRequest 被受理并回 ACK；缺 request/task/goal_seq/generation、旧代次、map/robot 不匹配被拒。
- GlobalRoute 合法渲染；缺 surface_id、过渡乱序、revision 不匹配被拒。
- WaypointStream gap/乱序/base revision 不匹配被拒；重复样本幂等。
- TerrainObservation unknown 不当 free；Assessment 机器人/地图版本不匹配被拒；评价不产生运动许可。
- 旧 wire 缺身份 → `E_COMPAT_IDENTITY`；适配器不双写；未知 type/MD5 拒绝。
- 取消优先、外来 seq 不误停、迟到 result 拒绝、停钟/跳时/超时处理。

## 7. 边界（本次不授权）

- 真机运行、原安全门值调整、OPN-02 安全许可细节均按各自裁决；OPN-03 通行评估部署形态已按 2026-12-18 有限在线切片裁定（见 `../../note/进度/00_专题/00_v9.1_OPN-03_裁定_2026-12-18.md`），不因 OPN-01 批准自动放宽。
- 本目录只定义公共语义/身份/状态/兼容；不实现算法、不建平台源码依赖、不建常驻注册中心。
