# 定位公共契约（v9.1 · R2-03 落册）

> 2026-12-01 CST｜R2-03 落册｜设计基线 `ROS1-SLAM-v9.1-20261130`
> 上游：[公共契约族总册](README.md)、[safety_runtime.md](safety_runtime.md)｜设计追溯：[02 算法组件库](../../note/计划书v9.1/02_算法组件库与公共接口架构.md)、[05 安全与运行监督架构](../../note/计划书v9.1/05_安全与运行监督架构.md)、[R0-03 TF/数据复验](../../note/进度/00_专题/00_v9.1_R0-03_TF与数据复验_2026-11-30.md) §十四
> 本册只定义**定位对外可核对的语义**：位姿、来源、坐标系、时间戳、时效、质量与失效。不定义定位算法内部（配准、IMU 预积分、回环）、不定义设备协议、不授运动权（授权仍在 Safety）。

## 1. 不变量

| 不变量 | 含义 | 违反表现 |
|---|---|---|
| LOC-INV-1 位姿与 TF 同源 | 定位位姿与生产 `body→base_link` TF 必须来自同一份外参与同一个派生函数 | 两套外参并存（R0-03 D1 的 5.1 cm 分离） |
| LOC-INV-2 不回落真值 | 定位失效就是失效，不得改用 GT 继续输出位姿 | `gt_fallback` 为 true，或图中出现 `gt_topic` |
| LOC-INV-3 无源不外推 | 无样本/样本过期时不得继续发"看起来新鲜"的位姿 | 位姿照发、`localization_ok` 仍 true |
| LOC-INV-4 时戳取自源 | 输出戳＝输入消息 `header.stamp`，不是本地 `now()` | 下游无法按戳配对 EST/GT |
| LOC-INV-5 双时钟判活 | 活跃判据同时看 ROS 时间与墙钟；任一停走即过期 | 仿真/回放停钟后仍报新鲜 |
| LOC-INV-6 跳变先拒后告 | 单步位移超门值即拒收该样本并宣告异常，不把跳变位姿发出去 | 跳变位姿进入规划 |
| LOC-INV-7 失效不自动恢复 | 状态回到 healthy 不等于运动许可恢复；恢复需显式 enable + 新许可 + 新任务 | 源恢复后旧任务自动续跑 |

## 2. 位姿面

| 话题 | 类型 | 语义 |
|---|---|---|
| `/v8/local/pose` | `geometry_msgs/PoseStamped` | 公共位姿：`frame_id` 恒为 `map`；位姿为 **base 参考**（非传感器系） |
| `/v8/local/pose_plan` | `geometry_msgs/PoseStamped` | 规划接触参考（T3＝base 在 world-z 上的偏移）；与位姿同戳、同姿态 |
| `/v8/local/localization_ok` | `std_msgs/Bool` | 运动依据布尔门：`state == healthy` 且该源允许导航，二者取合取 |

`map` 是导航公共坐标系；`camera_init`（LIO 世界）与 `body`（LIO 体/IMU 系）只作内部链路，不对外承诺。

### 2.1 T1/T2/T3 与唯一外参来源

| 变换 | 语义 | 数值来源 |
|---|---|---|
| T1 | `camera_init → map` | 图的 `lio_origin_*`（出生位姿，含初始姿态）。**必须与底座 `map_spawn_*` 相等**；两处仍是独立输入，验收命令绑定 `M2_MAP_SPAWN_X/Y/Z`，运行期单源归 R4-01 |
| T2 | `body → base_link` | **`navigation/robots/lite3_calibration/calibration/robot_extrinsics.json`（schema v2）单点派生**；Profile 由 Assembly 按运行域选择 |
| T3 | base → 规划接触点 | `plan_ref_z`（world-z 偏移） |

T2 由 `pose_contract.body_to_base_from_pair(base_from_sensor, body_from_sensor)` 唯一派生：

```
base_from_body = base_from_sensor ∘ inverse(body_from_sensor)
T2             = inverse(base_from_body)
```

- `base_from_sensor` 必须与机器人模型的 `base_link→rslidar` 一致，节点启动时用现场 TF 核对，
  不一致即 `E_EXTRINSIC_MODEL_DRIFT`，状态面转 `unhealthy`；
- `body_from_sensor` 是 Profile 的名义安装值，`body_to_base` 才是有效 T2；状态面两者分列，
  不得把名义值当成已生效变换。`body_from_sensor=identity` 只在 Profile 显式
  `allow_identity_body=true` 且运行域为 `simulation` 时允许，且不表示 T2 是单位变换；
- 恒等外参（未标定）无显式放行一律拒绝 `E_EXTRINSIC_IDENTITY`；
- 旧的 `~sensor_to_base_xyz/rpy` 参数已废止，出现即拒起 `E_EXTRINSIC_LEGACY_PARAM`。

### 2.1.1 Profile 身份与选择（schema v2）

标定数据归 Robots（`lite3_calibration` 包），加载/结构校验/T2 派生归 Localization
（`navigation_localization.extrinsics`），Profile 选择归 Assembly
（`nav_platform.assembly.calibration`）。一条 Profile 由以下面唯一命中：

```
execution_mode + robot_model + sensor_set + estimator mode + extrinsic_est_en
（生产域另加 robot_id；显式 calibration_id 解析时仍重核适用面）
```

- 生产 Profile：`execution_mode=real_robot`、`extrinsic_est_en=true`、
  `t2_status=nominal_pending_field_freeze`——数值为名义工厂标定，**未经现场运动验证
  不得宣称已固化**；
- 仿真 Profile：`execution_mode=simulation`、`extrinsic_est_en=false`、
  `body_from_sensor=identity`、`t2_status=exact`；
- 缺失 Profile、多 Profile 同时命中、跨运行域混用、估计模式不符均拒绝
  （`E_EXTRINSIC_NO_PROFILE` / `E_EXTRINSIC_AMBIGUOUS` / `E_EXTRINSIC_PROFILE_MISMATCH`）；
- 定位节点必须收到 Assembly 注入的 `~calibration_id`、`~calibration_digest`、运行域选择参数
  与 `~calibration_t2_status`，逐项核对后才启用 T2；摘要不符拒起 `E_EXTRINSIC_DIGEST`；
- 不再加载 v1 文件，也不保留双版本回退。

### 2.2 各定位器的原生坐标系差异

差异只在适配层处理，算法组件保留原生能力：

| 源 | 原生语义 | 适配声明 |
|---|---|---|
| Faster-LIO（`/Odometry`） | `body`＝IMU 系位姿 | `t2_source: extrinsics`（必须过 T2） |
| HDL（`/hdl_odom`） | `odom_child_frame_id=base_link`，已是 base 位姿 | `t2_source: identity_base`（不得再过 T2） |
| NDT（`/ndt_pose`） | 监视源 | `navigation_allowed: false` ⇒ 状态面 `degraded` + `E_LOC_NOT_NAV_SOURCE` |
| `sim_gt` | 夹具专用 | 需显式 `allow_gt_source`，否则拒起 `E_LOC_GT_SOURCE` |

## 3. 状态面 `v9.localization_status/1`

`std_msgs/String` 承载 JSON，schema 见
[localization_status.v1.json](../../navigation/interfaces/navigation_interfaces/schema/localization_status.v1.json)。

| 字段 | 含义 |
|---|---|
| `source_id` | 实际生效的定位源标识 |
| `state` | `healthy / degraded / unhealthy / unknown`（Safety 可消费口径） |
| `quality` | `converged / relocalizing / lost / unknown`（算法自报口径，不替代 state；由算法经 `~quality_topic` 上报，适配层只做映射）。**默认 `unknown`**：源没声明收敛就不当健康源，生产图必须显式写 `quality: converged` 并给依据 |
| `frame` | 公共位姿坐标系 |
| `src_stamp` / `observed_wall` | 源戳（ROS）与观测时刻（本地单调钟） |
| `age_s` / `fresh` | 源戳年龄与活跃判定（双时钟） |
| `gt_fallback` | 恒为 `false` |
| `reasons` | 失效原因码（见 §4） |
| `extrinsics` | `calibration_id`、数值核 `digest`、`applies_to`（含 `execution_mode`）、`estimator.mode/extrinsic_est_en`、`t2_status`、名义 `body_from_sensor` 与派生 `effective_t2_body_to_base`（含 `is_identity`） |
| `rejected` | `bad/future/back/jump` 计数；`duplicate` 单列 |

`ok` 是与 `state` 同源派生的兼容字段，不是第二个判据。

## 4. 失效语义

| 条件 | `state` | `quality` | `reasons` |
|---|---|---|---|
| 还没有任何样本 | `unknown` | `unknown` | `E_LOC_NO_SAMPLE` |
| 源戳非正/非有限/超前/回退 | `unhealthy` | `lost` | `E_LOC_STAMP_INVALID` |
| 源戳停走超过 `max_age_s`（ROS 或墙钟任一） | `unhealthy` | `lost` | `E_LOC_STALE` |
| 单步位移 > `jump_m`（该样本被拒收） | `unhealthy` | `lost` | `E_LOC_JUMP` |
| 算法自报丢失（位姿仍新鲜） | `unhealthy` | `lost` | `E_LOC_LOST` |
| 算法未声明收敛（quality=unknown 或未上报） | `degraded` | `unknown` | `E_LOC_QUALITY_UNKNOWN` |
| 算法上报重定位中 | `degraded` | `relocalizing` | `E_LOC_RELOCALIZING` |
| 该源不作导航依据（NDT） | `degraded` | 原质量 | `E_LOC_NOT_NAV_SOURCE` |
| 现场 TF 与模型/外参文件不符 | `unhealthy` | `lost` | `E_EXTRINSIC_MODEL_DRIFT` |

跳变与过期的优先级：跳变样本被拒收后位姿必然随之变旧，但成因报**跳变**（`E_LOC_JUMP`），不报过期 —— 否则根因被掩盖（R2-03 首轮 L1 实跑即此现象，已修）。

| 以上皆无 | `healthy` | `converged` | （空） |

## 5. 与 Safety 的接线

定位适配层按 §3 的状态面派生 `v9.health/1`（`source_id=localization`，`ttl_s` 默认 0.3 s），
发布到 Safety 健康通道 `/v8/safety/health`。Safety 的标准入口 `safety_core_sim.launch`
默认 `require_health=[localization]`（不接定位的小链须显式传 `[]`）后：

- 定位异常 ⇒ `HealthRegistry.require` 不成立 ⇒ `AuthorizationCore.revoke` ⇒ 立即 HOLD 并输出零速。
  这条路径**不经过 BT**，不依赖取消 ACK；BT 侧 `loc_motion_gate` 的取消只是任务级善后。
- 定位恢复 ⇒ 只回到 `HOLD`。
- **取消文本的 scope 只能取 `current` 或 `all`**（BT `parse_cancel` 白名单）：门控原发 `mission`
  被 BT 判 malformed 丢弃，取消看起来"发出去了"却从未生效。该耦合由 `common/test_real_gate.py`
  直接读 `bt_policy.hpp` 的对表用例守着，改动任一侧都会红。恢复运动需要显式 `enable`（HOLD→READY）、新 `permit_request`、
  新执行代次；旧代次的候选与迟到样本被拒（`E_SAFETY_GEN_MISMATCH` / `E_LOC_STAMP_INVALID`）。
- 定位节点自身死亡 ⇒ 健康事实在 `ttl_s` 后过期 ⇒ 同样撤权（`E_SAFETY_HEALTH_UNKNOWN`）。

## 6. 验收与正反控

| 项 | 判据 |
|---|---|
| 位姿一致性 | `||pose − TF(map→base_link)|| ≤ 0.05 m`（原门值，不放宽） |
| 接触高度残差 | 60 s 静止 `abs_max` 落在原 0.01 scoped 容差内 |
| GT 隔离五组 | raw 无中继 / 中继开 / 只关 TF / 只关话题 / 全关，生产链均可用且无 GT 消费 |
| 无 GT fallback | 生产图无 `gt_topic`；`gt_fallback` 恒 false；`sim_gt` 需显式开关；定位节点订阅面无 `/sim/odom_gt` |
| 独立撤权 | 按交付 launch 启动时，定位失效后 `/cmd_vel` 归零，且 `/v8/bt/cancel` 上无消息；定位节点猝死由 `ttl_s` 过期撤权 |
| 不自动恢复 | 源恢复后无新许可仍是零速；HOLD 下 `grant` 被拒 |
| 迟到/旧代次 | 回退戳 `E_LOC_STAMP_INVALID`；旧代次候选 `E_SAFETY_GEN_MISMATCH` |

## 7. 边界

- 本册不定义定位算法内部质量评分、不承诺收敛精度、不定义真机标定流程（G8 现场项）。
- 真机运行、CAP 在线、支撑关联容差（`support_assoc_tol_m`）仍按 R3 相关责任包裁定；
  本册只保留原 0.01 scoped 特批范围，不扩大。
