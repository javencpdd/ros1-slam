# 任务与生命周期契约（v9.1）

> 2026-11-30 CST｜R1-01 落册｜OPN-01 已批准｜R2 必需
> 上游：[公共契约族总册](README.md)｜设计追溯：[01 §4/§6](../../note/计划书v9.1/01_多组件运行平台与BT编排架构.md)、[02 §3](../../note/计划书v9.1/02_算法组件库与公共接口架构.md)

## 1. 范围与边界

- 定义 `TaskRequest` 信封、四类任务参数（navigate/dwell/stop/capability_request）、任务生命周期（Ack/Feedback/Result/Cancel）。
- **普通 stop 是任务语义**；Safety 保护性停止、撤权、命令抑制、硬件急停是 [OPN-02 安全许可] 的独立契约，本册不定义其判据、不授运动权。
- 独立算法、非导航任务及复合组件**不强制经过全局规划或 BT**；它们可以直接使用本契约的 TaskRequest/结果，或只使用其需要的子契约。
- `capability_request` 必须关联注册能力与明确参数契约（`capability_id` + 参数 schema），只读、不运动；返回 `CapabilityProfile`/Ack。

## 2. 共同身份信封（字段矩阵）

| 字段 | 类型 | 生成者 | 作用域 | 必填 | 幂等/校验 |
|---|---|---|---|---|---|
| `request_id` | string | 请求方 | 全局请求 | 是 | 请求方生成；服务端对未决重复 request 返回同一 ACK，不重复执行 |
| `mission_id` | string | 控制台/BT | 任务链 | 任务类必填 | 跨 mission 的 goal_seq 拒绝；mission 结束作废未决任务 |
| `task_id` | string | 请求方/BT | mission 内 | 是 | 重复未决 task 拒绝或返回同一 ACK；终态后同 id 重放拒绝 |
| `goal_seq` | uint64 | 请求方/BT | mission 内单调 | 目标类必填 | 旧/倒退/重复 seq 拒绝；跨 mission 拒绝 |
| `execution_generation` | uint64 | Assembly/租约 | 执行代次 | 是 | 旧代次拒绝；换代次作废旧许可与未决执行 |
| `session_id` | string | 控制台 | 会话 | 控制台任务必填 | 会话失效后新任务拒绝 |
| `sender` | string | 发布节点 | 节点 | 是 | 仅追溯；不替代身份 |
| `robot_id` | string | Robots | 机器人 | 运动类必填 | 与 Assembly/能力不匹配拒绝 |
| `capability_version` | string | Robots | 能力 | 运动类必填 | 不匹配拒绝 |
| `map_id` | string | Maps | 地图 | 依赖地图任务必填 | 与请求/服务端不匹配拒绝 |
| `map_version` | int | Maps | 地图版本 | 依赖地图任务必填 | 不匹配拒绝；不静默切 latest |
| `created_at` | ROS time | 请求方 | 请求 | 是 | 只作观测；不替代源戳校验 |
| `deadline_s` | float | 请求方 | 任务预算 | 有预算任务必填 | 过期拒绝/停止；见 §5 |
| `parent_task_id` | string | 请求方 | 任务链 | 可选 | 仅追溯；不替代身份 |
| `reference_type` | enum | 请求方 | 参考 | 路径/流/轨迹任务必填 | `path|waypoint_stream|trajectory|none` |
| `reference_revision` | string/int | 请求方 | 参考 | 按型 | path_revision / stream_seq / trajectory_id；非路径任务不得伪造 |

`header.seq` 不作权威身份；`header.stamp` 只作观测时间。非地图/非路径任务不得填无意义 map/reference 字段（允许缺省，不允许伪造）。

## 3. 任务类型与参数

| task_type | 用途 | 必填 payload | 禁止/边界 |
|---|---|---|---|
| `navigate` | 点到点/支撑面导航 | `goal{frame,xyz,yaw,goal_reference,map_id,map_version}`；可选 start、约束、预算 | 不携带算法私有参数；不指定算法名（由 Assembly 选择） |
| `dwell` | 到点后驻留 | `location{frame,xyz,yaw}`、`duration_s` | 不产生新路径；驻留期间仍受 Safety 许可 |
| `stop` | 普通任务终止 | `scope(current|all)`、`reason` | 不等于 Safety 保护停/撤权/急停；不直接写执行器 |
| `capability_request` | 只读能力/就绪查询 | `capability_id`、`parameters`（参数 schema 引用） | 不运动、不授许可；必须关联注册能力与参数契约 |

未知 `task_type` → `E_TASK_TYPE`。类型专属参数放 `payload`，由类型 schema 校验；未知扩展默认拒绝（显式 allowlist 才接受）。

## 4. 生命周期消息（字段矩阵）

| 消息 | 必填 | 语义 |
|---|---|---|
| `TaskRequest` | identity + task_type + payload | 请求受理；不代表许可 |
| `TaskAck` | identity + accepted(bool) + reason_code + server_generation + ack_at | 受理/拒绝；拒绝原因可判 |
| `TaskFeedback` | identity + state + progress + reference_revision/seq（按型） | 进度/阶段；不替代 Result |
| `TaskResult` | identity + terminal_state + reason_code + final_pose + evidence_ref | 终态：succeeded/failed/cancelled/rejected/timeout |
| `CancelRequest` | identity + cancel_seq + scope + reason + origin | 取消请求；合法取消优先 |
| `CancelAck` | identity + cancel_seq + outcome + final_state | 结果：cancelled/completed/not_found/too_late/foreign_seq |
| `CapabilityProfile` | capability_id + capability_version + parameters schema + status | 只读能力/就绪；不授运动权 |

`TaskAck` 与 `CancelAck` 分开；`CancelAck` 不吸收普通 ACK。撤权/命令抑制/实际停稳由 Safety 契约另行记录（OPN-02）。

## 5. 状态机与优先规则

```
IDLE -> ACCEPTED -> RUNNING -> SUCCEEDED | FAILED | CANCELLED | TIMEOUT | REJECTED
         |            |
         +-> CANCELLED+-> CANCELLED（合法取消优先）
```

- **取消优先于去重**：合法且身份/权限/范围匹配的取消必须处理，即使请求与已去重样本相同；取消幂等不得吞掉有效取消。
- 拒绝外来任务、旧 `execution_generation`、跨 mission `goal_seq`、终态后重放。
- 迟到 `TaskResult` 拒绝；旧代次结果拒绝；换代次将未决任务置 CANCELLED/INVALID 并记录理由。
- 重复 `TaskRequest`（同 request_id）返回同一 ACK，不重复执行；重复 `goal_seq` 在不同 task_id 下拒绝。
- `TaskResult` 只有终态一次；重复终态拒绝并记录。

## 6. 时间与超时

- 任务预算 `deadline_s` 用 **ROS 源时间**；进程看门狗/停钟保护用 **单调墙钟**；两者分开记录。
- 源时间停钟/跳时/回退 → 定位/任务失效，拒绝或停止，不静默 timeout。
- 迟到 result、过期 feedback 拒绝；`timeout` 是可判终态，不与 failed/cancelled 混用。
- 普通 stop 由任务协议处理；Safety 保护停/撤权/急停按 OPN-02，优先级高于普通任务。

## 7. 生产者/消费者

| 契约 | 生产者 | 消费者 |
|---|---|---|
| TaskRequest | Console、独立算法/复合组件 | BT/Platform（或直接消费者） |
| TaskAck/Feedback/Result | BT/Platform/执行器 | Console/请求方 |
| CancelRequest | Console/请求方 | BT/执行器 |
| CancelAck | BT/执行器 | Console/请求方 |
| CapabilityRequest/Profile | Console/Assembly | Platform/Robots（只读） |

BT 不感知算法名称、私有协议、路径点数；Assembly 按角色/能力选择算法。

## 8. 正控/负控（R1-02 至少）

正控：
- 合法 navigate 被受理并回 ACK；feedback/result 终态一次；cancel 得 CancelAck。
- capability_request 返回注册能力与参数 schema；不产生运动。
- 普通 stop 终止当前任务；Safety 保护停另件记录，两者不混。

负控：
- 缺 request_id/task_id/goal_seq/generation → 拒绝。
- 旧 generation/跨 mission seq/终态重放/迟到 result → 拒绝。
- map/robot/capability 不匹配 → 拒绝。
- 合法取消在重复/幂等场景仍被处理；外来 seq 不得停未请求 leg。
- 未知 task_type/扩展、无参数契约的 capability_request → 拒绝。
- 停钟/跳时/超时 → 可判失效，不静默 timeout。

## 9. 旧 wire 与兼容

- 旧 `/v8/bt/goal`、`/v8/bt/cancel`、`task.v1` 仅经 [单向适配器](type_and_compatibility.md) 映射到本契约；旧 wire 只读，不新增生产者、不双写。
- 缺身份旧消息 → `E_COMPAT_IDENTITY`；映射失败不猜身份。
- 退出条件：R5-01 全链回归后，旧入口按 R5-02 退役审查；未迁移消费者保留兼容适配。

## 8. 实现对照（R2-04，2026-12-01）

本节只记录"哪些已经落进 BT 代码、如何落地、哪些还没做"，不改上文的契约判据。

### 8.1 已实现：`lite3_bt` 任务入口准入

实现位置：`ws/src/90_platform/lite3_bt/include/lite3_bt/task_identity.hpp`（纯判据）、
`src/bt_console.cpp` 的 `missionCallback` / `goalCallback`。

| 契约字段 | 线上键名 | 实现 |
|---|---|---|
| `request_id` | `req` | 幂等键；重投返回 `DUPLICATE` 并保留首次结论 |
| `mission_id` | `mission` | 任务在跑时与在册不一致即拒（`E_TASK_MISSION_MISMATCH`） |
| `session_id` | `session` | 同上，与 mission 一起构成 scope |
| `robot_id` | `robot` | 与节点 `~robot_id` 不符即拒（`E_TASK_ROBOT_MISMATCH`） |
| `execution_generation` | `gen` | 参与隔离判据；同时写进停止请求 |
| `reference_type` | `kind` | `pose` / `path_ref` / `support_ref`；跨类型字段禁带 |
| `reference_revision` | `rev` | 同 scope 内只增（`E_TASK_REVISION_STALE`） |
| `goal_seq` | `seq` | 同 scope 内只增；重放/乱序分别报码 |
| 有效窗 | `ttl` | 绝对时刻，过期即拒（`E_TASK_WINDOW_EXPIRED`） |
| 多目标 | `index`/`total` | 成对出现；越界或缺项即拒 |

操作者单位姿口（`/v8/bt/goal`）合成最小身份后走同一通道，不是旁路。

### 8.2 已实现：停止与取消

- BT 不再发布任何 `geometry_msgs/Twist`；`stop_topic` 参数改名 `stop_request_topic`
  （默认 `/v8/safety/stop`），发 `v9.stop_request/1`（`origin=bt`）。
- 取消路径**先发停止请求再发取消帧**（撤权先于执行器取消）。
- 外来取消按执行器状态帧的 **`cancel_seq`** 字段识别，不再依赖后端专属 reason 字符串。
  **不再兼容裸 `seq`**：其他状态帧也常带 `seq`，读成外来取消会把正在跑的腿停掉（实测踩到）；
  适配器改发 `cancel_seq` 之前，这条诊断通道视为未接 —— 漏一条诊断比误停一条腿安全。

### 8.3 尚未实现（如实登记，不冒充）

| 项 | 现状 | 归属 |
|---|---|---|
| `task_id` | 未引入：BT 只用 `request_id` 做幂等，任务链未编号 | R2-05（多目标/任务链） |
| `capability_version` / `map_id` / `map_version` 绑定 | 未在 BT 入口校验 | R2-05/R2-06 |
| `deadline_s` 语义 | 用 `ttl`（绝对时刻）代替，语义偏"有效性"而非"预算" | R2-05 统一 |
| `TaskAck`/`TaskFeedback`/`TaskResult` 三类消息 | 仍是 `/v8/bt/status` 单一 JSON 状态面 | R2-06（公共状态面收口） |

### 8.4 BT 入口的拒绝码（实现值，与代码一致）

| 拒绝码 | 判据 |
|---|---|
| `E_TASK_FIELD_MISSING` | 必填键缺失（含 `gen`）；`index` 无 `total`；引用类缺 `ref` 或缺 `points` |
| `E_TASK_FIELD_UNKNOWN` | 出现未定义的键（拼错键名不许静默） |
| `E_TASK_REFERENCE_TYPE` | `kind` 不在三种参考类型内 |
| `E_TASK_REFERENCE_SHAPE` | 位姿任务夹带路径字段 / 引用任务夹带位姿 / 身份串非法 / 序号越界 |
| `E_TASK_REFERENCE_UNSUPPORTED` | 引用类任务在解引用器接上之前一律拒（fail-closed，不许按 `(0,0,0)` 下发） |
| `E_TASK_WINDOW_EXPIRED` | `ttl` 已过 |
| `E_TASK_MISSION_MISMATCH` | 任务在跑时 mission/session/代次与在册不一致 |
| `E_TASK_ROBOT_MISMATCH` | `robot` 与本节点 `~robot_id` 不符 |
| `E_TASK_REVISION_STALE` | `rev` 小于同 scope 已接受的最大值 |
| `E_TASK_SEQUENCE_REPLAY` | `seq` 等于已接受最大值但 `req` 不同 |
| `E_TASK_SEQUENCE_BEHIND` | `seq` 小于已接受最大值 |

结论会被记住：同一 `req` 重投返回 `DUPLICATE` 并带首次的码，不因重投翻案；台账只保留最近 512 条。

## 7. 局部执行入口的参考类型（R2-06）

`/v8/local/goal_task` 的 JSON 在四元组身份（`mission_id/path_revision/waypoint_index/execution_generation`）
之外接受 `reference_type`，与 §2 同枚举：

| 值 | 语义 | 局部执行行为 |
|---|---|---|
| `path` / `waypoint_stream` / `trajectory` | 有路径/流/轨迹参考 | 按段推进；段容差 `goal_tolerance_m` 管单段终止 |
| `none` | 无参考的原子任务 | 进入 `task_arrival_tolerance_m`（本包 0.25 m）即成功终态：`E_LOCAL_TASK_COMPLETE`、锁停、抬高 `revoked_mission` |
| 缺省 | 保守按 `path` 处理 | 不启用任务级到达终态 |
| 其他 | 非法 | `E_LOCAL_TASK_MALFORMED`，不改已有目标 |

任务到达判据与段规划容差互相独立；不得用 `path_revision==0` 或支撑关联容差推断任务类型。
成功终态后同一 `mission` 的重放被 `revoked_mission` 拒绝，必须由更大的 `mission_id` 新建任务解锁。
