# 地形观测与通行评价契约（v9.1）

> 2026-11-30 CST｜R1-01 落册｜OPN-01 已批准｜R3 必需
> 上游：[公共契约族总册](README.md)｜设计追溯：[03 §3/§5/§6](../../note/计划书v9.1/03_地图管理与同源异视图架构.md)、[02 §3/§4](../../note/计划书v9.1/02_算法组件库与公共接口架构.md)
> 边界：**不授运动权**；OPN-02 安全许可；OPN-03 于 2026-12-18 裁定开放有限在线切片（仿真/测试任务按需适配、能力证据来自机器人且可手动填写、超时/旧数据/丢包退化为 hold；不接真机，真机另行授权）。

## 1. 分离原则

- **TerrainObservation**：环境几何/地形的**观测**（坡度、台阶、粗糙度、净空、支撑、覆盖、未知、来源、时效）。
- **TraversabilityAssessment**：在明确地图/视图、机器人 profile、能力数据版本及适用条件下的**通行评价**（可行/不可行/未知、约束、代价、理由）。
- 二者不合并为一张“可通行地图”；同一几何事实对不同机器人可有不同评价；未验证能力不默认可通行。
- 地图、感知、机器人能力、公共通行评估、Safety 职责按 [03 §6](../../note/计划书v9.1/03_地图管理与同源异视图架构.md) 与目标架构划分。

## 2. TerrainObservation（字段矩阵）

| 字段 | 必填 | 语义/校验 |
|---|---|---|
| `observation_id` | 是 | 观测唯一 id |
| `source` | 是 | 来源：`lidar|elevation|fused|declared|...`；附 source_ref |
| `map_id`/`map_version` | 视情况 | 若基于静态地图视图；与视图身份一致 |
| `view_id`/`view_version` | 视情况 | 静态派生视图身份；与 [地图视图身份](type_and_compatibility.md) 一致 |
| `frame` | 是 | 坐标 frame |
| `stamp` | 是 | ROS 源时间；时效校验 |
| `coverage` | 是 | 覆盖范围/分辨率/盲区；未知区显式 |
| `cells[]` 或 `points_ref` | 是 | 几何数据（高程/坡度/台阶/粗糙度/净空/支撑等字段按需）；可引用点云/栅格 |
| `confidence` | 可选 | 每格/每区域置信；未知不填高置信 |
| `unknown_policy` | 是 | 未知区语义：保持 unknown，不默认 free |
| `validity` | 是 | 有效期/最大龄；过期失效 |

- 只描述几何观测，**不带“可通行”标签**；不把缺点区域填成已观测 free；不把几何邻近当连通证据。
- 地图来源/视图身份遵守 03：source_ref + source_file_sha256、view_ref + view_content_digest + artifact_sha256，三者不混用。

## 3. TraversabilityAssessment（字段矩阵）

| 字段 | 必填 | 语义/校验 |
|---|---|---|
| `assessment_id` | 是 | 评价唯一 id |
| `map_id`/`map_version` 或 `view_ref` | 是 | 评价所依据的地图/视图；版本不匹配拒绝 |
| `robot_id`/`capability_version` | 是 | 机器人/能力数据版本；不匹配拒绝 |
| `conditions` | 是 | 适用条件：步态/模式/速度/负载/上下坡/摩擦假设等 |
| `cells[]`/`patches[]` | 是 | 每格/每片：`class`（free/unknown/infeasible/risky）、`cost`、`clearance_min_m`、`constraints`、`reason` |
| `unknown_policy` | 是 | 未知保持 unknown；不得默认可行 |
| `validity` | 是 | 有效期/最大龄；过期失效 |
| `assessment_version` | 是 | 评价算法/参数版本 |
| `provenance` | 是 | 来源（观测/地图/能力/算法）、生成链、证据 |
| `evidence_ref` | 可选 | 证据指针；不作身份 |

- **不授运动权**：评价为 feasible 不等于 Safety 许可；最终许可/停止由 OPN-02。
- 不把“机器人可通过”写成对所有机器人成立的地图标签；未验证能力不默认可通行；横向有效格宽不等同三维净空。
- 2026-12-18 OPN-03 有限在线切片：评估结果恒 `grants_motion=false`；能力证据来自机器人实测或 Console 手工补录（须标来源/证据域，仿真统计不自动转为真机 `tested`）；风险权重仅在证据与适用域内作为代价；观测/评估超时、旧数据、丢包或版本不符时消费者退化为 hold，不复用旧评估。
- CAP-05 完整 Route 门禁不变；FAR 滚动 `WaypointStream` 不伪装为完整 Route；PCT 按洁净室 Route 语义；公共通行评估不是路线契约的替身。

## 4. 地图/视图身份（OPN-03 提前审）

- 四类身份分离（03 §3）：源资产、静态派生视图、实时观测、算法内部状态。
- `map_id/map_version` 保持原义；Support 一个 `map_id` 对应连通域，**不得把不连通分量硬合并**；`view_id/view_version` 另立。
- 同一物理环境可有多个采集批次/坐标基准；`site_id` 只分组，不证明对齐；共同 frame 字符串不证明变换一致；换基准需显式对齐验证。
- TraversabilityAssessment 是**视图/评价**，不是新地图；与 Support/occupancy/terrain 同源异视图。
- MapDelta：base_version/delta_id/source sha/ops；消费端确认兼容或显式失效/重规划/停止；不静默切 latest。

## 5. 生产者/消费者

| 契约 | 生产者 | 消费者 |
|---|---|---|
| TerrainObservation | 感知/地形提取/建图 | 全局/局部规划、通行评估、地图视图、显示 |
| TraversabilityAssessment | 公共通行评估（在线按需/离线派生） | 规划、Safety（作为输入，不授权）、CAP 离线 |

算法可保留自身内部地形/通行表示；公共消费者需要时由适配器提供本契约，并标注来源与适用条件。

## 6. 正控/负控（R3 至少）

正控：
- 合法 TerrainObservation 带来源/覆盖/时效；unknown 区保持 unknown。
- 合法 Assessment 带 map/robot/capability/conditions/validity；feasible 不产生运动许可。
- 视图身份与地图/资产身份一致；MapDelta 基线顺序正确。

负控：
- unknown 当 free、缺点区填 free、几何邻近当连通 → 拒绝。
- 机器人/能力/地图版本不匹配 → 拒绝。
- 无适用条件/无 provenance/过期评价 → 拒绝。
- 评价直接授予运动/绕过 Safety → 拒绝。
- 不连通 Support 硬合并、source/view/artifact sha 混用、静默切 latest → 拒绝。

## 7. 兼容与边界

- 现有 `SupportMap`/`SupportSurface` 保留；terrain cloud/内部栅格不强制改造。
- 旧 FAR terrain cloud、SCAN 内部 grid 经适配器提供公共视图时，必须标注来源/覆盖/时效/语义限制。
- OPN-03（2026-12-18）已裁定：评估核心为纯库 + 按需适配/服务；测试任务/算法可按场景选择搭配建图、定位、全局/局部规划等角色并把评估作为可选输入，不强制所有规划器接入；不接真机/ARM；在线实现与验收另留证。
- OPN-02 决定 Safety 许可与停止；本册不定义门值、不授运动权；在线超时/旧数据/丢包退化为 hold，不得以旧评估自动恢复运动。
