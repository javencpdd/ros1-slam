# v9.1 R2-03 证据索引（2026-12-01）

> 施工：WorkBuddy（Bridge `T-20261201-01`，plan_id=R2-03）
> 基线：`ed745ef4`（R2-02 收口 + 第三次定向复审）
> 环境：容器 `ros1-slam-sim-viz`（Python 3.8.10 / ROS Noetic）；宿主 Python 3.13.5 只跑纯 Python 套件
> 运行域：ROS master 11313、Gazebo 11345；撤权探针每次单独起 master（11395–11399），事后已释放
> 说明：`live/` 下除 `nav_graph_first_attempt_INVALID/` 外，全部读数均由**提交前的最终代码**实跑得到

## 一、目录

| 文件 | 内容 |
|---|---|
| `live/nav_graph_final/` | 最终装配（`SKIP_PROBE=1 NO_GOAL=1`，未发运动目标）：render / readiness / run.log |
| `live/nav_graph_first_attempt_INVALID/` | 首次误用 HDL 探针话题（`/hdl_odom`）的尝试，`speed_frames=0` 无运动，已作废留档 |
| `live/tf_audit_relay_on.json` | TF 链审计（GT 评测中继起，8 边，最终代码） |
| `live/tf_audit_r2_03.json` | 首轮 TF 链审计（整改前代码、中继未起，7 边）；边集合与最终一致，仅少 `/gt_eval_relay` |
| `live/loc_tf_runtime.json` | 位姿一致性 + T3 接触偏移（PASS） |
| `live/contact_residual_60s.json` / `.csv` | 60 s 静止接触高度残差（第一次） |
| `live/contact_residual_60s_run2.json` / `.csv` | 同上（第二次，用于看重复性） |
| `live/gt_isolation_5states.log` | GT 隔离五态（记录顺序 2→3→4→5→1，每条都带生产链与 loc_ok） |
| `live/subs_perception_bt.txt` | 定位/感知/BT 订阅面 |
| `live/continuity.log` | 五条话题速率 |
| `live/loc_revoke.json` | 定位断流 → 独立撤权（revoke 模式）PASS |
| `live/loc_revoke_ttl.json` | 定位节点猝死 → 健康过期撤权（ttl 模式）PASS |
| `live/loc_case_jump.json` | 跳变端到端：注入 1.0 m ⇒ `E_LOC_JUMP`、跳变样本不出位姿、健康面 unhealthy、连续样本后恢复 |
| `live/loc_case_quality_unknown.json` | 未声明质量 ⇒ `degraded` + `E_LOC_QUALITY_UNKNOWN`、`localization_ok=False` |
| `live/loc_case_quality_relocalizing.json` | 质量 relay→converged 三态：degraded / unhealthy / healthy |
| `live/loc_case_gate_no_resume.json` | 门控断流发一次取消并锁存；恢复后不再取消、不发目标（旧任务不自动重启） |
| `live/bt_no_resume.json` | **任务级**：真实 BT 跑到 `leg_active=true` → 断定位输入 → 门控取消 `1:mission:loc_health` → 腿卸掉 → 恢复后无新目标/无新局部目标/无速度/序号不变 |
| `live/safety_scenarios/` | R2-02 六场景回归复跑（hold/health/track/stop/oversize/permit_schema） |
| `offline_tests/*.log` | 六个套件日志（容器内实跑） |

## 二、关键读数

### T2 单一来源

- 外参文件 `ws/src/90_platform/v8_platform/configs/lite3/robot_extrinsics.json`，
  `calibration_id=lite3-m2-mid360-factory-20261128`，数值核 `sha256=39cc836605493d359e416b4afad2964d72f81a4d7f3fc21f02169a6a40b40537`。
- 派生 T2：`xyz=[0.076998475, -0.02329, -0.284294781]`、`rpy=[0, -0.261799388, 0]`。
- 现场日志：`[loc] static TF body->base_link xyz=[0.076998, -0.02329, -0.284295] … (calib=…)`，
  紧随 `[loc] 模型外参核对通过（base_link↔rslidar）`。
- 旧雷达口径 `[0.08799,0,-0.328415]` 与派生值相距 **0.0511 m**（`test_extrinsics` 反控项固定）。
- 装配渲染出的参数：`extrinsics_file=$(find v8_platform)/configs/lite3/robot_extrinsics.json`（仓库相对，换挂载点不失效）。

### 位姿一致性（`loc_tf_runtime.json`）

| 量 | 读数 |
|---|---|
| `loc_minus_tf_m` | **0.0**（门 0.05，原容差未放宽） |
| `loc_minus_gt_m` | 0.002612 |
| `contact_offset_error_m` | 0.0（`contact_offset_median=0.110`） |
| 六项检查 | `localization_fresh / pose_and_plan_present / plan_orientation_matches_base / t3_contact_offset / loc_matches_tf / gt_available` 全 true |
| verdict | **PASS** |

> 本节读数由最终代码实跑（`source_id` 配对判据的最后一次改动只影响 HDL 类图，
> 不触碰 M2 的位姿数学，故下方残差两次读数与之等价）。

### 60 s 接触高度残差（同一代码两次运行）

| 运行 | 样本 | `abs_max` | mean | std |
|---|---|---|---|---|
| `contact_residual_60s.json` | 552 | **9.869 mm** | −2.500 mm | 2.578 mm |
| `contact_residual_60s_run2.json` | 583 | **9.367 mm** | −2.500 mm | 2.644 mm |

两次都在原 0.01 scoped 容差内，但**余量只有 1.01–1.07 倍**；同一 T2、同一地图下前一轮（整改前代码）读数为 4.136 mm
（mean −1.240 mm），说明该量由 LIO 的 z 漂移主导、逐次重开仿真差异明显。判读：**判据成立但属边际**，
`support_assoc_tol_m` 的定标必须按 R3-02/R3-05 重估，本轮不放宽任何门值。
探针自身只输出 `MEASURED`（不判门），"在容差内"是本记录按 9.869 < 10 mm 做出的转写判断。

### TF 链（`tf_audit_relay_on.json`）

```
CHAIN rslidar <- base_link <- body <- camera_init <- map
EDGES 8  /tf_static = robot_state_publisher, map_to_lio_world, /v8/3d/loc/loc
VERDICT PASS（problems=[]）
```

`body→base_link` 由 `/v8/3d/loc/loc` 唯一发布；同轮中继未起时（`gt_isolation_5states.log` state1）生产链同样 `present`，
边数少的那一条差就是 `/gt_eval_relay` 的评测边。

### GT 隔离五态（`gt_isolation_5states.log`）

| 状态 | `/sim/odom_gt` | `gt_odom→gt_base` | `gt_raw_odom→gt_raw_base` | 生产 `map→rslidar` | `localization_ok` |
|---|---|---|---|---|---|
| 2 中继开 | rate | present | present | present | True |
| 3 只关 TF | rate | absent | present | present | True |
| 4 只关话题 | no_rate | present | present | present | True |
| 5 全关 | no_rate | absent | present | present | True |
| 1 raw 无中继 | no_rate | absent | present | present | True |

订阅面（`subs_perception_bt.txt`）：
- `/v8/3d/loc/loc`：`/Odometry_gated /clock /tf /tf_static` —— 生产定位节点**不订阅** `/sim/odom_gt`；
- `/v8/3d/perception/perception`：`/clock /rslidar_points /tf /tf_static /v8/local/pose`（无 GT）；
- `/v8/bt/bt`：路径/状态/任务/取消/`/v8/local/pose`（无 GT）。

### 定位异常独立撤权（按交付 launch 启动）

`roslaunch navigation_safety safety_core_sim.launch enable:=true`（`require_health` 默认 `[localization]`，探针不覆盖）。

revoke 模式（`loc_revoke.json`）：

| 项 | 读数 |
|---|---|
| A 健康+许可+候选 | 出现非零 `/cmd_vel`（`track:navigation`） |
| B 源断流后 | 尾窗 12 样本全零；loc 状态 `unhealthy`/`E_LOC_STALE`；**`/v8/bt/cancel` 消息数 = 0** |
| C 源恢复 + 重新申请许可 | 0 非零样本；`HOLD|gen=1`；`hold:E_SAFETY_NO_PERMIT` |

ttl 模式（`loc_revoke_ttl.json`）：杀掉 loc 节点后 26 个尾样本全零 ⇒ 健康事实过期即撤权。

> 探针调试记录：同一 master 连跑两轮会因固定节点名残留而出现假 FAIL；现已加"master 已含 `/safety_core` 或
> `/v8/3d/loc/loc` 即 INVALID"的守卫，并要求每轮独立 master（`loc_revoke*.json` 各用 11396/11395）。

### R2-02 六场景回归（`live/safety_scenarios/`）

`hold / health / track / stop / oversize / permit_schema` 全部 PASS（rc=0）。
`health` 场景状态面为 `READY|hold:E_SAFETY_HEALTH_UNKNOWN`（修正"缺首包即永久锁死"后的预期形态），仍零非零输出。

### 连续性（`continuity.log`）

`/rslidar_points` 9.975 Hz、`/Odometry` 9.464 Hz、`/Odometry_gated` 9.934 Hz、`/v8/local/pose` 9.975 Hz、
`/v8/local/pose_plan` 10.309 Hz。

## 三、离线套件（容器内，rc 全 0）

| 日志 | 内容 | 结果 |
|---|---|---|
| `loc_contract_suites.log` | 同上 ＋ `test_graph_3d_assembly`/`test_graph_wiring`/`test_node_entrypoints` | **103 OK** |
| `graph_suites.log` | `test_graph_3d_assembly`+`test_graph_wiring`+`test_node_entrypoints`+`test_asset_paths` | 30 OK |
| `safety_suites.log` | `navigation/safety/tests` 全量（含 `test_localization_revoke` 12 项） | 196 OK |
| `interfaces_suites.log` | `navigation/interfaces/tests` | 30 OK |
| `verification_suites.log` | `navigation/verification/tests`（含编目 60 套件一致性） | 33 OK |
| `tf_negctl_suites.log` | `test_tf_chain_audit`+`test_tf_extrinsic_gate` | 24 OK |

`verification run safety` = **PASS**（14 套件）。`verification run localization` 在宿主侧判 INVALID，
原因是该计划含 `environment=container` 的 `localization.node_contract`（编目既定语义，非本轮引入），
该套件已在容器内随上面的 79 项跑绿。

## 四、正式 L1 首轮（FAIL）与整改

首轮正式 L1（复核者 `workbuddy-l1-r203`、会话 `l1-sess-r203`，被审 `6878caa7`）判 **FAIL**，
报告 `00_v9.1_R2-03_正式L1复核_2026-12-01.md`。四条 P1 与整改：

| P1 | 问题 | 整改 |
|---|---|---|
| ① | 重定位/跳变/质量缺端到端实跑 | 新增 `scripts/verify/loc_contract_scenarios.py` 四场景（jump / quality_unknown / quality_relocalizing / gate_no_resume），全部 PASS，读数见 `live/loc_case_*.json` |
| ② | `E_EXTRINSIC_MODEL_DRIFT` 不在原因码白名单 ⇒ 状态面/健康面静默停更而位姿照发 | 原因码入契约 `REASONS` 与 schema enum（`test_localization_status` 有对表用例） |
| ③ | `quality=unknown` 被映射成 healthy/converged | `classify` 把非 converged 一律降级为 `degraded`+`E_LOC_QUALITY_UNKNOWN`；节点默认值由 `converged` 改 `unknown`，三张 M2 图与 HDL/夹具图**显式声明** `quality: converged` 并注依据 |
| ④ | F「旧任务不自动续跑」无 BT 侧证据 | `gate_no_resume` 场景：`loc_motion_gate` 异常时发一条 `seq:mission:loc_health` 并锁存，恢复后**不再取消、不发任何目标**（`goals_after_recovery=[]`）；BT 队列语义仍归 R2-04 |

另修 P2：`body_from_sensor` 与 `ws/src/10_slam/lite3_slam/config/faster_lio_outdoor.yaml` 的 `extrinsic_T`
双份存在且无对表 —— 新增 `test_extrinsics.FasterLioConfigTest`（yaml 与 URDF `lidar_z/lidar_pitch_deg` 两处对表）。

## 四之二、正式 L1 二轮（FAIL·窄口）与整改

二轮 L1（`workbuddy-l1-r203b` / `l1-sess-r203b`，被审 `2306ba0b`）判 **FAIL（窄口）**：
A/B/C/D/E/G/H PASS，F 部分。四条 P2：

| 项 | 问题 | 整改 |
|---|---|---|
| P2-1 | `loc_tf_contract_probe.launch` 单独起 loc 时没声明质量 ⇒ 默认 unknown ⇒ 全帧 `degraded/ok=false`，把文档化复验路径打成假 FAIL | 探针 launch 显式 `<param name="quality" value="converged"/>` |
| P2-2 | T1 双源：图里 `lio_origin=5.2/2.45`，`sim.sh` 默认 `map_spawn=0/0`，用默认值起会差 ≈5.75 m | 图内写明"`lio_origin_*` 必须与底座 `map_spawn_*` 一致"，并在本节记录现行验收用 `M2_MAP_SPAWN_X/Y/Z=5.2/2.45/0.45` |
| P2-3 | 门控读数 `cancels_after_recovery` 是累计值，读起来与结论相反 | 拆成 `startup_cancels` / `cancels_after_cut` / `cancels_total`，并写明"启动期无样本先发一次取消属设计行为" |
| P2-4 | HDL 图的质量声明写成"依据"，实际算法侧质量通道未接线 | 注释改为"操作者假设"，并注明未声明即降级（fail-closed） |

F 的任务级证据本轮补齐：新增 `scripts/verify/loc_bt_no_resume_probe.py`，在真实装配（BT 在位）上
发一条可达目标 → 跑到 `leg_active=true` → 用闸门 `set_enabled false` 断定位 → 门控发取消
`1:mission:loc_health` → 腿卸掉 → 恢复后 12 s 观察窗内 **无新目标、无新局部目标、无速度、BT 序号不变**。
读数见 `live/bt_no_resume.json`（`verdict=PASS`）。

**任务级实测的两点环境事实（不冒充通过）**：本装配的 `/cmd_vel` 在任务运行期间仍为 0
（速度出口的 mux/safety 组合归 R2-01/R2-06），因此"任务在跑"用 BT 的 `leg_active` 判；
原任务 `0.05,3.45` 在本图 `E_PLAN_NO_ROUTE`（R3-01 范畴），故用可达目标 `0.05,0.45`。

## 五、需登记的现状（不在本包范围，未改）

顺带修一处判据顺序：跳变样本被拒收后位姿必然变旧，原实现先报 `E_LOC_STALE`，把根因藏了；
现跳变优先（`test_jump_reason_wins_over_stale`）。

整改后复跑：框架 **103**、safety 196、interfaces 30、verification 33、tf 负控 24，rc 全 0；
M2 生产链实跑 `state=healthy / quality=converged / model_check=ok / digest=39cc8366…`，
`loc−TF=0.0`、`loc−GT=5.6 mm`、TF 审计 8 边 PASS、撤权 revoke/ttl 双 PASS。

## 五、需登记的现状（不在本包范围，未改）

| 项 | 读数 | 归属 |
|---|---|---|
| 地图登记 sha 与实载不符 | 实算 `e92ccbae…`，`data/maps/registry.json` 仍记 `a490d11a…` | R3-03（地图身份）/R4-06（构建身份） |
| `docker/sim.sh` 提示语 | `[base] GT 隔离模式：…+ body->base_link` 仍写旧归属（边已由 loc 发） | R4-06 |
| `test_verification` 套件计数 | HEAD 编目 57、断言 49（R2-02 加 8 套件未同步）⇒ HEAD 即红；本轮随新增 3 套件修到 60 | 已修，记于此备查 |
| 第三方 `height_map_mini.launch` | `base_link→body` 反向静态边（0.243/0.1767/−90°），与本链同跑会成环 | 不在授权面；静态扫描按例外登记，运行期由 `tf_chain_audit` 判 |
| HDL 重定位（OPN09-07） | 未跑 | R4-01 / G8 |
| 传感链级断流恢复（OPN09-10） | 只覆盖定位失效/恢复语义 | R4-01 |
