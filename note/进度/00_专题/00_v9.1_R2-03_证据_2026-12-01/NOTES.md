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
| `loc_contract_suites.log` | `test_extrinsics`+`test_localization_status`+`test_pose_contract`+`test_localization_contract` | 79 OK |
| `graph_suites.log` | `test_graph_3d_assembly`+`test_graph_wiring`+`test_node_entrypoints`+`test_asset_paths` | 30 OK |
| `safety_suites.log` | `navigation/safety/tests` 全量（含 `test_localization_revoke` 12 项） | 196 OK |
| `interfaces_suites.log` | `navigation/interfaces/tests` | 30 OK |
| `verification_suites.log` | `navigation/verification/tests`（含编目 60 套件一致性） | 33 OK |
| `tf_negctl_suites.log` | `test_tf_chain_audit`+`test_tf_extrinsic_gate` | 24 OK |

`verification run safety` = **PASS**（14 套件）。`verification run localization` 在宿主侧判 INVALID，
原因是该计划含 `environment=container` 的 `localization.node_contract`（编目既定语义，非本轮引入），
该套件已在容器内随上面的 79 项跑绿。

## 四、需登记的现状（不在本包范围，未改）

| 项 | 读数 | 归属 |
|---|---|---|
| 地图登记 sha 与实载不符 | 实算 `e92ccbae…`，`data/maps/registry.json` 仍记 `a490d11a…` | R3-03（地图身份）/R4-06（构建身份） |
| `docker/sim.sh` 提示语 | `[base] GT 隔离模式：…+ body->base_link` 仍写旧归属（边已由 loc 发） | R4-06 |
| `test_verification` 套件计数 | HEAD 编目 57、断言 49（R2-02 加 8 套件未同步）⇒ HEAD 即红；本轮随新增 3 套件修到 60 | 已修，记于此备查 |
| 第三方 `height_map_mini.launch` | `base_link→body` 反向静态边（0.243/0.1767/−90°），与本链同跑会成环 | 不在授权面；静态扫描按例外登记，运行期由 `tf_chain_audit` 判 |
| HDL 重定位（OPN09-07） | 未跑 | R4-01 / G8 |
| 传感链级断流恢复（OPN09-10） | 只覆盖定位失效/恢复语义 | R4-01 |
