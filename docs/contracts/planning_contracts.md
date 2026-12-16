# 规划与执行契约（v9.1）

> 2026-11-30 CST｜R1-01 落册｜OPN-01 已批准｜R2 必需
> 上游：[公共契约族总册](README.md)｜设计追溯：[02 §3/§4](../../note/计划书v9.1/02_算法组件库与公共接口架构.md)、[03 §5](../../note/计划书v9.1/03_地图管理与同源异视图架构.md)
> 现有实物：`lite3_global_planning/route_contract.py`（GlobalRoute v1，未接 planner）；本册在其上补身份/版本/流/轨迹语义，不机械复制旧 wire。

## 1. 语义分型

| 契约 | 语义 | 消费者 | 备注 |
|---|---|---|---|
| `GlobalRoute` | **完整有限路线**：起点到终点的完整路径、按需 surface_id、转层、朝向、地图/能力、代价 | BT/PathGoal/Local | 完整 Route 的 revision 变化＝语义内容变化 |
| `WaypointStream` | **滚动参考航点**：seq/revision/有效窗/终点状态 | 局部执行/跟踪 | 样本更新不一定重置执行；重复幂等 |
| `LocalTrajectory` | **运动轨迹**：时间参数、frame、速度/姿态、有效窗/租约、来源 | Safety/执行器 | 只有真实输出轨迹的局部器发布 |
| `MotionRequest` | **候选运动**：身份/来源/frame/时效/速度或轨迹引用 | Safety | 不直接发最终命令；Safety 决定 |

Route 与 WaypointStream 是 GlobalReference 的两个语义分型；Trajectory 属运动轨迹；四者共用 [共同身份信封](task_lifecycle.md#2-共同身份信封字段矩阵)。**不是四套任务框架。**

## 2. GlobalRoute（字段矩阵）

| 字段 | 必填 | 语义/校验 |
|---|---|---|
| `identity` | 是 | request/mission/task/goal_seq/generation/session/robot/map（见总册） |
| `route_id` | 是 | 路线唯一 id；同一任务可有多 revision |
| `revision` | 是 | 语义版本；内容变化必须增；消费者拒绝旧 revision 的执行 |
| `backend` | 是 | `support|far|pct`（可扩展；未知拒绝） |
| `map{map_id,map_version}` | 是 | 与 identity 一致；不匹配拒绝 |
| `capability{robot_id,capability_version}` | 是 | 与 identity 一致 |
| `path[]` | 是 | ≥2 点；每点 `xyz`；support/pct 必须 `surface_id`；可选 `yaw`/`z` |
| `transitions[]` | 是 | from/to index、kind（flat/slope/step/terrain）、from/to surface；顺序/重叠/过渡规则沿用 route_contract |
| `cost_decomposition` | 是 | distance/time/risk_expected_m/risk_known；未知风险保持 null（risk_known=false） |
| `validity` | 可选 | 有效窗/预算；过期拒绝 |
| `evidence_ref` | 可选 | 证据指针（不作为身份） |

沿用 `route_contract.validate_route` 的正反控：缺 surface_id、flat 换面、slope/step 同面、过渡倒退、未知风险非 null 均拒绝。

## 3. WaypointStream（字段矩阵）

| 字段 | 必填 | 语义/校验 |
|---|---|---|
| `identity` | 是 | 同上；`reference_type=waypoint_stream` |
| `stream_id` | 是 | 流唯一 id |
| `seq` | 是 | 流内单调；重复幂等；gap/倒退/乱序拒绝 |
| `revision` | 是 | 参考语义版本；base revision 变化需显式；不自动产生新任务 |
| `validity` | 是 | 有效窗（起止/租约/最大龄） |
| `waypoints[]` | 是 | 每点 `xyz`、可选 `yaw`/`surface_id`；顺序/间距由生产者声明 |
| `end_state` | 是 | `running|completed|aborted|unknown`；终止原因 |
| `base_revision` | 是 | 消费者校验连续性；不匹配拒绝 |
| `source` | 是 | 生产者/算法标识（仅追溯） |

- 样本更新**不必然重置执行**；重复样本幂等；滚动参考不是新任务、不自动产生运动许可。
- 流结束/失效需显式 `end_state`；消费者不得把“无新样本”当成功。

## 4. LocalTrajectory（字段矩阵）

| 字段 | 必填 | 语义/校验 |
|---|---|---|
| `identity` | 是 | `reference_type=trajectory`；task/goal_seq/generation |
| `trajectory_id` | 是 | 轨迹唯一 id |
| `route_id`/`route_revision` 或 `stream_seq` | 是 | 绑定参考；不匹配拒绝 |
| `frame` | 是 | 轨迹坐标 frame |
| `samples[]` | 是 | 时间参数 `t`、`xyz`、`yaw` 或 `twist`；时间单调 |
| `validity` | 是 | 起止/租约/最大龄；过期拒绝 |
| `source` | 是 | 局部器/跟踪器标识 |
| `command_frame` | 是 | 执行命令 frame（可为 base_link） |

- 只公开速度的局部器**不得虚构** LocalTrajectory；可用 MotionRequest。
- 采样 Path 是有损观测，不回灌为真实参考路线。
- 轨迹失效/租约到期 → Safety 拒绝/停止；不由轨迹发布者自行授予许可。

## 5. MotionRequest（候选运动）

| 字段 | 必填 | 语义 |
|---|---|---|
| `identity` | 是 | task/goal_seq/generation/source |
| `frame` | 是 | 命令 frame |
| `kind` | 是 | `twist|trajectory_ref` |
| `twist` 或 `trajectory_ref` | 按 kind | 候选速度/轨迹引用 |
| `validity` | 是 | 租约/时效 |
| `stop_capability` | 是 | `service_stop|process_group_signal|none`；必须与 Assembly/`manifest.v3` 的 `ownership.stop` 一致 |

MotionRequest 只是候选；**不直接发最终命令**。最终许可/停止由 Safety 契约（OPN-02）决定。

## 6. 版本、身份与更新规则

- **路线语义版本**（`GlobalRoute.revision`）、**航点更新序号**（`WaypointStream.seq`）、**任务身份**（identity）、**执行代次**（execution_generation）分别管理，不互相替代。
- 滚动更新或路线修订**不自动产生新任务及运动许可**；需要新任务时由请求方发新 TaskRequest。
- 旧 revision/旧 generation 的执行拒绝；重复样本幂等；gap/乱序/基础 revision 不匹配拒绝。
- BT 不感知算法名称、私有协议、路径点数；Assembly 按角色/能力选择算法。

## 7. 生产者/消费者

| 契约 | 生产者 | 消费者 |
|---|---|---|
| GlobalRoute | support/FAR/PCT 全局规划 | BT/PathGoal/Local |
| WaypointStream | FAR 滚动参考 | 局部执行/跟踪 |
| LocalTrajectory | 真实输出轨迹的局部规划/跟踪 | Safety/执行器 |
| MotionRequest | 局部规划/跟踪 | Safety |

FAR 内部可见图、SCAN 内部栅格、局部控制器内部轨迹均不强制暴露；只暴露真实公共输出。

## 8. 正控/负控（R1-02/R2 至少）

正控：合法 support/far/pct GlobalRoute 通过；滚动流连续更新；合法轨迹绑定参考；MotionRequest 被 Safety 受理/拒绝可判。

负控：
- 缺 surface_id、flat 换面、slope/step 同面、过渡倒退、未知风险非 null → 拒绝。
- WaypointStream gap/乱序/重复非幂等/base revision 不匹配 → 拒绝。
- LocalTrajectory 无时间参数/租约过期/frame 错/route revision 不匹配/速度-only 虚构 → 拒绝。
- MotionRequest 直发最终命令、双写者、租约失效仍动 → 拒绝。
- 滚动更新被当成新任务/自动许可 → 拒绝。

## 9. 兼容

- 现有 `route_contract.py` v1 的字段/校验保留为 GlobalRoute 的基线；新增 `route_id/revision/identity/validity` 为 R2 必需。
- 旧 `/v8/3d/global/path` 等 wire 经 [单向适配器](type_and_compatibility.md) 映射；旧 wire 只读，不双写。
- FAR/SCAN 私有输出不强行改造；需要公共消费者时由适配器提供 GlobalRoute/WaypointStream，并标注来源与语义限制。

## 10. R3-01 独立参考接口验证

- Support 通过 `planner/ros_node.py` 的 `plan_reference` 计算完整 Route，绑定调用方的任务与地图身份，保留真实坐标和声明的转层类型。同位置同支撑面的结果为 `ALREADY_AT_GOAL`。CAP-05 使用原完整 Route 校验入口。
- FAR 通过既有任务接收和结果闸门保留请求关联。独立调用者可用 `AdapterState.waypoint_reference` 读取已通过闸门的航点，参考序列与任务身份分别管理。使用生产者时间确定有效窗，取消、到达和失效分别输出终态。消费者 `StreamCursor` 校验参考身份、时窗、序列、基础版本及重复帧。
- 当前证据覆盖 Noetic 环境的独立 Python 接口及消费者验证。公共 ROS wire 登记、生产接线及真实 FAR 多层消费属于 R3-01 后续验收项。
