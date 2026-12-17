# 安全与运行监督契约（v9.1 · R2-02 裁定版）

> 2026-11-30 CST｜R2-02 落册｜设计基线 `ROS1-SLAM-v9.1-20261130`｜OPN-02 五子项结论见 [裁定记录](../../note/进度/00_专题/00_v9.1_OPN-02_裁定_2026-11-30.md)
> 上游：[公共契约族总册](README.md)｜设计追溯：[05 安全与运行监督架构](../../note/计划书v9.1/05_安全与运行监督架构.md)、[planning_contracts §5 MotionRequest](planning_contracts.md)
> 本册只定义**安全域公共语义**：候选运动、健康事实、运动许可、停止请求/状态、授权后命令。不定义算法局部保护、不定义设备协议、不授真机运行权。

## 1. 职责与不变量

| 不变量 | 含义 | 违反后果 |
|---|---|---|
| INV-1 唯一最终授权 | 只有 Safety 决定"是否允许运动"；BT/算法/Console 只发候选与停止请求 | 装配拒绝 `E_SAFETY_ARBITER` |
| INV-2 唯一运动出口 | 生产装配中 `/cmd_vel` 只有一个写者（Safety） | 装配期拒配；运行时审计判 INVALID |
| INV-3 默认不授权 | 启动即 `DISARMED`，无有效 permit 一律零速 | 无 permit 时任何候选都不得输出非零 |
| INV-4 四段分离 | 候选 → 许可 → 授权后命令 → 设备执行，各段独立取证 | 缺任一环证据即不判通过 |
| INV-5 代次隔离 | `execution_generation` 单调；换代次作废旧许可与旧候选 | 旧代次请求必须拒绝 |
| INV-6 时钟分离 | ROS 时间只作数据对应；安全超时只用本地 `time.monotonic` | 用 ROS 时间作安全超时即缺陷 |
| INV-7 停止分证 | 取消 ACK ≠ 撤权 ≠ 命令抑制 ≠ 实际停稳 | 以 ACK 或零速请求冒充停稳即缺陷 |

## 2. 状态机

```
DISARMED（缺省） → READY（就绪无执行） → ACTIVE（有效许可+有效执行）
       ↑                ↓                    ↓
       │            HOLD/STOPPING ←──── 撤销/超时/故障/取消
       │                ↓
       └────────  STOPPED（有停稳证据）      FAULT（不可确认/锁存）
E_STOP 可从任意状态触发，独立锁存；复位需显式权限动作，复位后只能回 DISARMED/READY，不得直接 ACTIVE。
```

| 状态 | 是否可输出非零 | 进入条件 | 退出条件 |
|---|---|---|---|
| `DISARMED` | 否 | 启动；estop 复位；FAULT 复位 | preflight 通过 + 显式 enable |
| `READY` | 否 | preflight 通过（robot/profile/能力/标定声明一致） | 收到有效 permit 与候选 |
| `ACTIVE` | 是（限 permit 范围） | permit 有效且代次匹配且健康齐备 | 撤权/超时/取消/守护触发 |
| `HOLD` | 否 | 任一必需许可失效、源数据过期、停止请求 | 重新取得有效 permit（新请求，不复用旧） |
| `STOPPED` | 否 | 收到独立停稳证据 | 显式重新授权 |
| `FAULT` | 否 | 许可不可判定、看门狗自身失活、违反不变量 | 人工复位 |
| `E_STOP` | 否 | 急停请求（任意状态） | 显式复位（锁存不自动清除） |

健康恢复**不**使状态回到 `ACTIVE`；旧 permit、旧代次一律作废。

## 3. MotionRequest（候选运动）

| 字段 | 类型 | 必填 | 语义/校验 |
|---|---|---|---|
| `identity` | object | 是 | `request_id/mission_id/task_id/goal_seq/execution_generation/session_id/sender`；mission 归属由 R2-04 任务层校验，R2-02 只按 (source, generation) 管 `seq` |
| `robot_id` / `capability_version` | string | 是 | 与 Assembly/能力不匹配 → `E_SAFETY_IDENTITY` |
| `source_id` | string | 是 | 运动源标识；必须已在 Safety 源表注册 |
| `seq` | uint64 | 是 | 源内单调；倒退/重复 → `E_SAFETY_SEQ_REPLAY` |
| `frame` | string | 是 | 命令坐标系；与载体期望不符 → `E_SAFETY_FRAME` |
| `kind` | enum | 是 | `twist` \| `trajectory_ref` |
| `twist` | object | 按 kind | `x,y,z,wz`；任一非有限或 bool → `E_SAFETY_NONFINITE` |
| `trajectory_ref` | object | 按 kind | `trajectory_id` + `revision`；过期/旧 revision 拒绝 |
| `source_stamp` | float | 是 | 发布方本地单调时间；只作对应，不作安全超时 |
| `validity.ttl_s` | float | 是 | 候选有效窗；超窗即弃 |
| `stop_capability` | enum | 是 | `service_stop` \| `process_group_signal` \| `none`；须与 `manifest.v3 ownership.stop` 一致 |

候选**不产生运动**；无有效 permit 时一律不进入仲裁输出。

## 4. Health（健康事实）

| 字段 | 必填 | 语义/校验 |
|---|---|---|
| `source_id` | 是 | 唯一来源标识（Supervisor/定位/超声/步态等） |
| `state` | 是 | `healthy` \| `degraded` \| `unhealthy` \| `unknown`；未知按不可用处理 |
| `observed_wall` | 是 | 发布方单调时间 |
| `ttl_s` | 是 | 事实有效期；超期转 `unknown` |
| `reasons[]` | 否 | 可判原因码 |
| `detail` | 否 | 只作诊断，不参与判定 |

Supervisor 只发布 Health，**不发布许可、不发布速度**。无首包、重启、断流均按 `unknown`，且不自动撤销已有 FAULT。

**定位来源（R2-03 接线）**：定位适配层以 `source_id=localization` 发布 Health，其 `state` 与
`reasons` 由 [localization_pose.md](localization_pose.md) §3/§4 的状态面直接派生，`ttl_s` 默认 0.3 s。
装配声明 `require_health: [localization]` 后，定位异常经 `health → revoke` 独立撤权，不经 BT 取消；
定位恢复只回到 HOLD，运动须重新 `enable` + 新许可 + 新代次。

## 5. MotionPermit（运动许可）

| 字段 | 必填 | 语义/校验 |
|---|---|---|
| `permit_id` | 是 | 唯一；撤销后不得复用 |
| `robot_id` / `capability_version` | 是 | 与候选身份必须一致 |
| `execution_generation` | 是 | 许可绑定代次；候选代次不符拒绝 |
| `scope.sources[]` | 是 | 允许的源白名单；未列来源即使新鲜也不可选 |
| `scope.capabilities[]` | 是 | 允许的运动能力（如 `planar_twist`）；超出即拒 |
| `issued_wall` / `expires_wall` | 是 | 本地单调时间；`expires_wall` 为硬截止 |
| `limits_digest` | 是 | 生效限值摘要；变更即新许可 |
| `max_linear_mps` / `max_angular_rps` | 是 | 不得宽于冻结门值（0.5 / 1.0） |

续租：必须由同一执行代次发起**新请求**且 `seq` **严格递增**（请求体必须带 `seq`，重放同一 `seq` 按 `E_SAFETY_SEQ_REPLAY` 拒绝，不得靠重复发送旧请求续期）。申请范围只能是 Safety 配置白名单的子集，请求方不得自选授权面。`permit_ttl_s` 必须有限且 `0 < ttl ≤ 1.0 s`，Inf/NaN/超过 1.0 s 一律拒绝（`E_SAFETY_PERMIT_WINDOW`）。许可到期即 `HOLD`，不自动延长。

## 6. StopRequest / StopStatus（停止）

| 消息 | 字段 | 语义 |
|---|---|---|
| `StopRequest` | `stop_seq`、`scope(task\|all)`、`reason`、`origin(bt\|operator\|safety\|watchdog)`、`execution_generation` | 请求停止；`origin` 只作追溯，不作授权 |
| `StopStatus` | `stop_seq`、`stage`、`evidence{kind,at}`、`reason` | 分阶段回执，逐段独立记录 |

阶段定义（**不得互相替代**）：

| stage | 证明什么 | 不证明什么 |
|---|---|---|
| `accepted` | 执行方收到并受理停止请求 | 不证明已撤权、不证明已停 |
| `revoked` | 该执行代次许可已撤销，后续候选不再被接受 | 不证明已无速度输出 |
| `suppressed` | 输出通道已抑制（连续零速且无候选可入选） | 不证明设备实际停稳 |
| `stopped` | 有**独立**停稳证据（设备自报状态/实测速度窗口），且证据时刻**晚于**停止请求时刻、不来自未来 | 不由 ACK、不由请求值、不由零速命令推出；早于请求的历史证据一律拒绝 |

阶段必须以 `v9.stop_status/1` 结构化发出（`/v8/safety/stop_status`）；诊断用 `String` 不是契约出口。

`stopped` 的真机判据（阈值/制动距离/时延）与硬件急停在 R2-02 一律 `NOT_RUN`，责任包 R3-04/R4-06。

## 7. AuthorizedMotion（授权后命令）

| 字段 | 必填 | 语义 |
|---|---|---|
| `execution_generation` / `permit_id` | 是 | 回指许可；不一致即无效 |
| `seq` | 是 | Safety 输出序列，单调 |
| `frame` | 是 | 输出坐标系（载体期望的单一 frame） |
| `twist{x,y,z,wz}` | 是 | 已限幅、已过 finite 校验的实际命令 |
| `issued_wall` / `expires_wall` | 是 | 输出时效；接收端不得用旧命令续命 |
| `limits_applied` | 是 | 实际施加的限值与 cap 来源 |
| `source_id` | 是 | 最终入选来源（可追溯） |

AuthorizedMotion 只由 Safety 发布；接收端（载体适配）必须做本地失效保护，不得靠"持续收到同一旧值"维持运动。

## 8. 时间与阈值（沿用现值，不调整）

| 项 | 值 | 用途 |
|---|---|---|
| watchdog 拍 | 0.05 s | 独立线程，`time.monotonic` |
| 源数据超时 | 0.5 s | 候选过期 |
| permit TTL | 1.0 s | 许可硬截止 |
| health TTL | 3.0 s | 无首包/断流判非健康 |
| 自身输出活性 | 0.2 s | Safety 输出链停摆检测 |
| 线/角限值 | 0.5 m/s / 1.0 rad/s | 冻结门值 |
| 动态 cap 盲值 | 0.1 m/s | cap 已配置但未收到首包、或已过期，且 `cap_required=true` 时 |

cap 通道三种状态须分别处理（与旧 `safe_cmd_vel_mux.py` 对齐）：

| 状态 | 判定 | 生效限值 |
|---|---|---|
| 未配置 | 装配里没有 cap 通道（`cap_configured=false`） | 静态门值 |
| 已配置但无首包 | `cap is None` 且 `cap_configured=true` | 退盲值（`required=true`） |
| 已过期 | `now - cap_at > 0.5 s` | 退盲值（`required=true`） |

看门狗语义（P3 复核补充）：

| 情形 | 判定 | 理由 |
|---|---|---|
| 从未收到首拍 | 违规（`no_first_beat`） | 缺数据不得当作"暂时没有" |
| 时钟回跳（`now < last`） | 违规（`clock_regression`） | 回跳不能证明新鲜，差值不当 0 |
| 回调抛异常 | **不记为已送达**，下一拍重试 | 撤权动作至少执行一次 |
| `stop()` join 超时 | 返回 false 且保留线程引用 | 不得让 `start()` 起第二根线程 |

**盲值可能宽于过期前的最后一次 cap**（例如 cap 曾收到 0.05）：退盲不是"只收紧"，这是沿用现值的已知代价，非本批新引入；需要更严时由 Guard 侧继续压低 cap，而不是改盲值常数。

## 9. 拒绝码

下表以 `safety_core` 实际实现为准（2026-11-30 复核整改：原表只列 13 条且与实现双向不一致）。

| 码 | 触发 | 实现位置 |
|---|---|---|
| `E_SAFETY_NO_PERMIT` | 无有效许可以及显式 enable；READY 之外的状态申请许可 | authorization |
| `E_SAFETY_PERMIT_EXPIRED` | `expires_wall` 已过 | authorization |
| `E_SAFETY_PERMIT_WINDOW` | 许可窗口非法（`expires <= issued` 或 TTL ≤ 0） | contracts / authorization |
| `E_SAFETY_MOTION_WINDOW` | 授权命令窗口非法 | contracts |
| `E_SAFETY_GEN_MISMATCH` | 候选/许可/停止请求代次不一致或是旧代次 | authorization / arbiter / stop |
| `E_SAFETY_SEQ_REPLAY` | `seq`/`stop_seq` 倒退或重复 | arbiter / stop |
| `E_SAFETY_DUAL_SOURCE` | 两个独占源同时活跃，或两个活跃源同优先级 | arbiter |
| `E_SAFETY_SOURCE_STALE` | 候选超有效期（取"声明窗"与"源表"较小值），或从未收到首包 | arbiter |
| `E_SAFETY_SOURCE_UNKNOWN` | 源未注册或不在 permit 白名单（**不回落**到低优先级源） | arbiter |
| `E_SAFETY_CAPABILITY` | 来源存在但不提供请求的能力 | arbiter |
| `E_SAFETY_IDENTITY` | `robot_id`/`capability_version` 与装配不符 | arbiter |
| `E_SAFETY_FRAME` | frame 与载体期望不符 | arbiter |
| `E_SAFETY_NONFINITE` | NaN/Inf/bool/长度不符 | contracts / limits |
| `E_SAFETY_HEALTH_UNKNOWN` | 必需健康来源缺失、超期、非 healthy 或带原因 | watchdog |
| `E_SAFETY_WATCHDOG` | 本地看门狗超时（含时钟回跳、缺首拍） | watchdog（R2-02 以违规对象承载，码值由调用方映射） |
| `E_SAFETY_ESTOP_LATCHED` | 急停锁存未复位；`preflight/disable/enable` 不得解闩 | authorization |
| `E_SAFETY_STOP_PENDING` | 停止流程未到所需阶段（如未 suppressed 就报 stopped） | stop |
| `E_SAFETY_STOP_EVIDENCE` | `stopped` 缺独立证据，或援引 `not_applicable` | contracts / stop |
| `E_SAFETY_RESET` | 非锁存态调用 `reset_estop` | authorization |
| `E_SAFETY_LIMIT_WIDEN` | 请求限值宽于冻结门值（不静默截断） | limits / authorization |
| `E_SAFETY_PAYLOAD` | `kind` 与载荷不匹配、仲裁收到非 twist 候选 | contracts / arbiter |
| `E_SAFETY_TYPE` | 未知 `type_id` | contracts |
| `E_SAFETY_JSON` | 载荷不是合法 JSON 对象 | contracts |
| `E_SAFETY_FIELD` | 字段缺失/类型错/超范围/空值 | contracts |

**装配期**（不在本包内，属 Assembly）：`E_SAFETY_ARBITER`（多 `/cmd_vel` 写者或 owner 角色不符）、`E_SAFETY_ADVICE`。

拒绝即同步置 `HOLD` 并撤销当次 permit，不等上游 ACK。

## 10. WIRE 映射与注册

| type_id | schema | ROS1 wire | 说明 |
|---|---|---|---|
| `v9.motion_request/1` | `motion_request.v1.json` | `std_msgs/String`（JSON 载荷，含 `type_id`） | 候选；R2-02 最小实现 |
| `v9.health/1` | `health.v1.json` | `std_msgs/String` | 健康事实 |
| `v9.motion_permit/1` | `motion_permit.v1.json` | `std_msgs/String` | 许可（同进程亦可直接调用） |
| `v9.permit_request/1` | `permit_request.v1.json` | `std_msgs/String` | 许可请求（严格 schema，必带 `seq`） |
| `v9.stop_request/1` | `stop_request.v1.json` | `std_msgs/String` | 停止请求 |
| `v9.stop_status/1` | `stop_status.v1.json` | `std_msgs/String` | 停止分阶段回执 |
| `v9.authorized_motion/1` | `authorized_motion.v1.json` | `std_msgs/String`（单一通道，含 `type_id` 与全部字段） | 授权后命令 |

**不新建 catkin 消息包**：R2-02 用 `std_msgs/String` 承载带 `type_id` 的 JSON，避免新增 md5 兼容面与平行契约包；ROS `md5` 由 `rosmsg` 现读取值填入注册表，不手抄。**七类共用同一 md5（`992ce8a1…`），ROS 层不具备类型鉴别能力，因此入站必须先经 `navigation_interfaces.validate(kind, payload)` 再 `contracts.parse()`；跳过校验直接 parse 视为缺陷。** 候选、健康、许可请求、停止请求都走这条入口；错 `type_id`、未知字段、缺 `seq`、越界 `ttl_s`、超 16 条 `reasons` 必须被拒。

**`/cmd_vel` 与 AuthorizedMotion 的关系**：Safety 每拍先发 `AuthorizedMotion`（`/v8/safety/authorized_motion`，含 permit/代次/时效/限值），再在同一拍把等价数值投影为 `geometry_msgs/Twist` 写到 `/cmd_vel`，供尚未改造的旧消费者使用。投影不是第二个授权面：只看到 `/cmd_vel` 不能证明授权有效，验收与审计必须以 AuthorizedMotion 的 `permit_id`/`expires_wall` 为准；两者数值不一致即缺陷。

已知代价（接受）：无 `header`，无 `frame_id` 与 ROS `stamp`，时间只靠载荷内 `source_stamp`；单条载荷由 `max_payload_bytes` 限制，超长先于 schema 校验拒绝。

## 11. 正反控（R2-02 验收口径）

正控：合法候选 + 有效 permit + 健康齐备 → 输出限幅后的非零命令；取消后 `suppressed` 且零速；停稳证据到位才 `stopped`。

负控（每条含注入有效性与反控）：
- 启动即 `DISARMED`，未 enable 时任何候选零输出；
- 缺首包、源超期、permit 过期、旧代次、seq 倒退/重放、双独占源、坏 frame、NaN/Inf/bool；
- ROS 时钟暂停/回跳/未来戳不影响看门狗判定；
- 健康失联 3 s → `HOLD`；健康恢复后旧 permit 不得复活；
- ESTOP 不得经 `fault()`/tick 异常降级为 FAULT，`reset_fault()` 不能清掉 ESTOP 锁存；
- 候选必须属于当前执行代次，`Arbiter.submit()` 必须显式带 `expected_generation` 并无条件比较，未来代次候选不得在换代后被"复活"；
- `grant()` 必须显式带新 `seq`，省略或重放不得续租；
- `StopController.request()` 必须显式带有限单调 `now` 并保存为请求时刻，省略不得把请求伪记为 0；
- 停止四段分证互不冒充：仅 `accepted` 不得记 `stopped`，`stopped` 证据必须晚于请求且不晚于当前单调时刻。

## 12. 边界（本册不授权）

- 不启动真机、不调整冻结门值与判据；CAP 在线按 2026-12-18 OPN-03 有限切片，不在本 Safety 契约内授予运动许可。
- 不改 `ros2qnx.cpp`：`cmd_vel_corrected`、`simple_cmd`、`complex_cmd`、`kick_ball` 的隔离在装配与审计层完成，设备侧 freshness watchdog 仍为 known risk（R3-04）。
- 不定义步态厂商码、不定义硬件急停回路；步态"实际确认"真机部分 `NOT_RUN`。
