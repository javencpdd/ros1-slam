# 类型、版本与兼容契约（v9.1）

> 2026-11-30 CST｜R1-01 落册｜OPN-01 已批准｜R1-02 必需
> 上游：[公共契约族总册](README.md)｜设计追溯：[01 §6](../../note/计划书v9.1/01_多组件运行平台与BT编排架构.md)、[02 §3](../../note/计划书v9.1/02_算法组件库与公共接口架构.md)、[03 §3/§7](../../note/计划书v9.1/03_地图管理与同源异视图架构.md)
> 原则：纯 Schema 与 ROS 传输适配分离；轻量注册复用现有机制，不新增常驻注册中心/数据库；旧 wire 单向适配、只读、不双写。

## 1. 类型标识

| 字段 | 语义 | 示例 |
|---|---|---|
| `type_id` | 稳定逻辑类型名 + 主版本 | `v9.task_request/1`、`v9.global_route/1` |
| `schema_version` | 整数 schema 版本 | `1` |
| `schema_sha256` | 规范化 schema（UTF-8/LF、键序稳定）内容哈希 | 64 hex |
| `ros_type` | ROS1 消息/服务/动作类型（若经 ROS） | `v8_interfaces/TaskRequest` |
| `ros_md5` | ROS1 MD5（若经 ROS） | 由 .msg 现算 |
| `payload_schema` | 纯 schema 路径/内嵌引用 | `schemas/task_request.v1.json` |

- 纯 schema 消费者只认 `type_id/schema_version/schema_sha256`；ROS 消费者额外校验 `ros_type/ros_md5`。
- 未知 `type_id`、schema 版本不匹配、schema hash 不匹配、ROS MD5 不匹配 → 明确拒绝（错误码见 §6）。
- 兼容映射只做**旧→新**单向；新→旧不承诺。

## 2. TypeRegistry（轻量）

建议以仓库内 JSON 清单实现（如 `interfaces/type_registry.json`），由现有 `contracts/validate.py`/构建入口校验；**不新增常驻服务、数据库或平台源码依赖**。

| 字段 | 必填 | 语义 |
|---|---|---|
| `type_id` | 是 | 逻辑类型 |
| `schema_version` | 是 | 主版本 |
| `schema_path` | 是 | 纯 schema 路径 |
| `schema_sha256` | 是 | 现算/登记 |
| `ros_type`/`ros_md5` | 视情况 | ROS1 wire |
| `producers[]`/`consumers[]` | 是 | 组件/包名 |
| `compat` | 可选 | 旧类型/旧 topic 映射与范围 |
| `status` | 是 | `active|legacy|deprecated|retired` |

注册表是**清单**，不是运行时权威；运行时仍以消息内 `type_id/schema_version` 与身份字段校验。

## 3. 生产者/消费者（类型与适配）

| 类型/适配 | 生产者 | 消费者 |
|---|---|---|
| TaskRequest/Ack/Result、Cancel | Console/算法/BT | BT/Platform/Console |
| GlobalRoute/WaypointStream/LocalTrajectory | 全局/局部规划 | BT/局部/Safety |
| TerrainObservation/TraversabilityAssessment | 感知/地形/评估 | 规划/Safety/CAP 离线 |
| SupportMap/MapDelta/ViewRef | Maps | 规划/平台/显示 |
| 旧 wire 适配器 | 平台侧（单向） | 新消费者 |
| TypeRegistry | Interfaces/构建入口 | 所有消费者/校验 |

## 4. 旧 wire 映射（单向适配）

| 旧入口（现状） | 新契约 | 适配方向 | 范围/退出 |
|---|---|---|---|
| `/v8/bt/goal`（geometry_msgs/PoseStamped，无身份） | TaskRequest(navigate) | 旧→新，只读；缺身份标注有损 | R2 期间兼容；R5-01 后按 R5-02 退役审查 |
| `/v8/bt/goal_task`、`/v8/bt/goal_meta`（latched） | TaskRequest 扩展 | 旧→新，只读 | 保留原始时间戳；不与 goal 双权威 |
| `/v8/bt/goal_policy`、`/v8/bt/goal_mission`（std_msgs/String） | TaskRequest 扩展 | 旧→新，只读 | 解析失败明确拒绝 |
| `/v8/bt/cancel`（std_msgs/String） | CancelRequest | 旧→新，只读 | 同上；外来 seq 不误停 |
| `/v8/local/cancel`、`/v8/local/cancel_ack` | CancelRequest/CancelAck | 旧→新，只读 | 保留 provenance；不双写 |
| `task.v1.json` | TaskRequest | 旧→新 | 缺身份字段 → `E_COMPAT_IDENTITY` |
| `route_contract.py` v1 | GlobalRoute | 补 route_id/revision/identity | 旧字段保留；新字段 R2 必需 |
| `/v8/3d/global/path`（nav_msgs/Path） | GlobalRoute | 旧→新 | 无 surface/revision 时标注有损 |
| `/v8_support_map`（SupportMap） | 保持 | 原样 | 地图基础契约，不改语义 |
| `/Odometry`、`/v8/local/pose` | 保持/映射 Pose 契约 | 只读 | 不作为任务权威；GT 隔离不变 |

- 适配器只做**单向映射**：旧 wire → 新契约；旧 wire 不再新增生产者；新消费者不得反向写旧 wire。
- 同一任务不得同时由旧/新两个权威执行（禁止双写者）；适配器必须带 `compat_source` 与原始时间戳。
- 缺身份/无法无歧义映射 → `E_COMPAT_IDENTITY`/`E_COMPAT_AMBIGUOUS`，不猜。

## 5. 地图/视图身份（与 OPN-03 对齐）

| 身份 | 字段 | 说明 |
|---|---|---|
| 源资产 | `source_ref` + `source_file_sha256` | 原始/声明资产；文件字节哈希 |
| 静态派生视图 | `view_ref` + `view_content_digest` + `artifact_sha256` | 逻辑内容哈希与产物哈希分开 |
| 实时观测 | `observation_id` + `stamp` + `coverage` + `validity` | 时间/覆盖/失效 |
| 算法内部状态 | 可观测端口（可选） | 不强制持久化/不强制公共契约 |

- `map_id/map_version` 保持原义；Support 一个 map_id 一个连通域，不硬合并；`view_id/view_version` 另立。
- **不得用一个 SHA 字段混指**文件字节/逻辑内容/原始采集证据；URI 用相对资产根或稳定逻辑 ID。
- MapDelta：`base_version/delta_id/source sha/ops`；消费端确认兼容或显式失效/重规划/停止；不静默切 latest。

## 6. 错误码（最小集）

| 错误码 | 触发 |
|---|---|
| `E_TYPE_UNKNOWN` | 未知 type_id |
| `E_TYPE_VERSION` | schema_version 不支持 |
| `E_TYPE_HASH` | schema_sha256 不匹配 |
| `E_ROS_MD5` | ROS MD5 不匹配 |
| `E_COMPAT_IDENTITY` | 旧 wire 缺身份/无法映射 |
| `E_COMPAT_AMBIGUOUS` | 旧 wire 多义映射 |
| `E_DUAL_WRITER` | 同一边/任务出现第二权威写者 |
| `E_MAP_IDENTITY` | map/view/asset 身份混用或不匹配 |

## 7. 正控/负控（R1-02 至少）

正控：
- 合法 TaskRequest/GlobalRoute 通过 type_id/schema hash/ROS MD5 校验。
- 旧 wire 经适配器映射成功，带 `compat_source` 与原始时间戳。
- 注册表列出 producer/consumer/status；active 类型可被消费者解析。
- 地图/视图三类 SHA 分离，MapDelta 基线顺序正确。

负控：
- 未知 type_id、版本不支持、schema hash/MD5 不匹配 → 拒绝。
- 旧 wire 缺身份/多义 → `E_COMPAT_IDENTITY`/`E_COMPAT_AMBIGUOUS`。
- 双写者 → `E_DUAL_WRITER`；适配器反向写旧 wire → 拒绝。
- 一个 SHA 混指三类身份、Support 不连通硬合并、静默切 latest → 拒绝。

## 8. 实施与退出

- **R1-02**：已落 `navigation/interfaces/` 纯 schema 包与轻量 `type_registry.json`（不新增常驻服务/DB）；选 map service 为真实消费者贯通独立 install；旧 `contracts/validate.py` 薄转发。R2 必需的新 wire 类型随 R2 增量。
- **R2～R4**：按消费者迁移；旧适配器保留只读；每次新构建/配置/样本按 OPN09-09 在本阶段核验实载身份。
- **R5**：R5-01 全链回归后，旧入口按 R5-02 退役审查；未迁移消费者保留适配并登记理由。
- 本册不新增常驻注册服务/数据库；若未来确有运行时注册需求，另立 OPN 裁决。
