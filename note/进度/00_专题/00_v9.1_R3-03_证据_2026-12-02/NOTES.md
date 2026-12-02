# R3-03 建图、地图与感知地形 · 切片 1 证据（2026-12-02）

> 任务 `T-20261202-02`；工作包 R3-03；施工基线 `9ecc528d`（R2-06 收口后 HEAD）。
> 本文只记录**已实测**读数与已定位缺陷；未完成项见 §6，不得读成 R3-03 已收口。

## 1. S1 现有组件与资产普查

| 真实文件 | 现状职责 | 目标归属 | 本轮处置 |
|---|---|---|---|
| `ws/src/80_algorithm/v8_algorithm/representation/map_service.py` | `MapService` 全量发布/版本/订阅/delta；`MapStore` 文件存取 | 地图资产与视图服务 | 保留；本切片不改语义 |
| `.../representation/support_map.py` | `HeightColumn`/`EvidenceGrid`/支撑面构建/`select_support` | 公共地形表示 | 保留；R3-05 再扩通行评估 |
| `.../90_platform/v8_platform/framework/map_registry.py` | registry 加载/解析/文件+sha 校验 | 地图资产身份入口 | 增加 `frame` 校验 |
| `.../framework/tools/map_from_pcd.py` | 离线 PCD→support_map/task/app/registry | 独立建图后处理 | 坐标系显式化，禁止静默 identity |
| `data/maps/registry.json` | 7 条本机资产登记 | 资产身份表 | 修正一处版本滞后；一处 SHA 漂移保留 |
| `faster_lio` / `lite3_slam` | 第三方内部 SLAM | 保留算法内部实现 | 不统一内部地图结构 |

## 2. 地图资产审计（`asset_audit.json`，工具退出码 1）

工具：`ws/src/90_platform/v8_platform/framework/tools/map_asset_audit.py`（只读，不刷新 registry）。

| 条目 | 结果 | 处置 |
|---|---|---|
| `nist_sensor` v1/v2、`nist_stairs_120` v1、`nist_stairs_120_nav` v1、`mapped_m1` v1 | 文件/SHA/ID/版本/frame 全部一致 | 无 |
| `two_level_boxes` | **E_MAP_ID_VERSION**：文件内 `map_version=2`，registry 登记 `v1`（sha 与文件一致） | 修正 registry `version 1→2`（有据登记滞后，非刷新哈希） |
| `v8_m1_hdl` v1 | **E_MAP_SHA**：registry `a490d11adf93…`，磁盘实际 `e92ccbaec96d…`；且 `W_MAP_LOCAL_ONLY`（`.gitignore:13 data/maps/*`，未入库） | **不刷新**：保留原登记作为缺陷标记。资产来源命令缺失，重新生成/入库前不改哈希 |

`v8_m1_hdl` 的消费者（`graph_3d_m2_lio_est.yaml` 等默认 `map_json`、`scripts/verify/p4_nav_hdl.sh`、`scripts/ops/fill_start_support.py` 示例）仍按路径加载；本切片不改变其行为，只把"哈希不可复现"如实暴露。

## 3. S2 独立建图与坐标系声明

`map_from_pcd.py` 原先在文件头写"仿真从原点启动 ⇒ camera_init 与 map 重合"，属静默默认。本切片改为：

| 参数 | 语义 |
|---|---|
| `--pcd-frame camera_init`（默认） | PCD 在 LIO 相机系 |
| `--frame-transform x,y,z,yaw_deg` | 显式 `p_map = Rz(yaw)·p_cam + t`（yaw 用度） |
| `--pcd-frame map` | PCD 已在 map 系；再给变换 → `E_MAP_FRAME_CONFLICT` |
| `--allow-identity-frame` | 操作者显式接受等价；否则 identity 在生成/登记时 → `E_MAP_FRAME_UNDECLARED` |
| `--frame-declaration PATH` | 声明文件路径，sha256 写入 `source.frame` |

- 变换在过滤前执行（过滤范围按 map 系理解）。
- `source` 记录 `source_frame/target_frame/transform/transform_source`；`identity` 的来源区分为 `explicit_identity` 与 `default_identity`。
- `map_registry.load_map` 增加：文件 `frame` 必须为 `map`（`E_MAP_FRAME`）；条目 `frame` 与文件不一致 → `E_MAP_FRAME_ENTRY`。
- 现行入口 `docker/README.md` 的仿真命令已补 `--allow-identity-frame` 并注明仅限仿真原点；真机必须给变换。

## 4. 测试与回归（原始输出同目录）

| 套件 | 命令 | 结果 |
|---|---|---|
| R3-03 新用例 | `python3 -m unittest tests.test_map_frame_and_asset_audit` | **7 OK**，rc=0（`test_frame_audit.txt`） |
| framework 全量 | `V8_SIM_ROOT=... python3 -m unittest discover -s framework/tests` | **493 OK**，rc=0（`framework_full.txt` / `.rc`） |

493 = R2-06 基线 486 + 本切片 7；无既有红转绿或绿转红。

## 5. 证据自检

- `SHA256SUMS.txt`：本目录文件清单（不含自身与 `HASHES.tsv`；以文件实际条数为准）。
- 顶层 `HASHES.tsv`：登记代码、`registry.json`、本目录文件。
- 自检命令：`python3 scripts/verify/evidence_hash_check.py --root . --manifest <HASHES> <证据目录>`，要求 `bad 0`。

## 6. 未完成（**切片 1 时点记录**；最新状态见 §10-§12，勿以此段代替当前结论）

1. **S3 地图版本/视图/delta**：`MapService` 的 delta 非法/失效负控、同源快照/多视图、消费者一致性尚未跑。
2. **S4 感知地形**：点云/地面/动态障碍/未知区/同 XY 异层/斜坡逐帧 z 的真实运行与负控未做。
3. **S5 支撑关联**：R2-06 登记的 `E_LOCAL_SUPPORT`（4.83 m 处）、停后 LIO 漂移尚未在本包给出可追溯输入结论。
4. **S6 正式验证**：`terrain_tf_ab_probe.py` 未跑；独立建图质量/覆盖/错外参/断流负控未做。
5. `v8_m1_hdl` 的 SHA 漂移尚未处置（需重新生成或入库并留命令）。
6. 正式 L1 未做。

## 7. S3 地图服务切片（`test_map_service_s3.py` 9 例）

| 缺口 | 修复 |
|---|---|
| 快照保存调用方引用（外部可改已发布版本） | `publish/update` 深拷贝 `current`；测试外部改值后服务不变 |
| `check_version` 只比 version，放过"同版本号不同内容" | 增加内容摘要比对（排除 `map_version` 与 `source.sha256` 自指），漂移 → `E_MAPSERVICE_STALE` |
| 无派生视图与来源追溯 | `derive_view('2d'/'3d'/'layered')`，绑定 `source_digest` 与 `view_digest`；未知 kind → `E_MAPSERVICE_VIEW` |
| delta 不记录基础/目标版本 | `applied_deltas` 记 `{digest, base_version, target_version}`；快照兼容旧字符串格式；重放幂等、冲突拒绝 |

## 8. S4 公共地形切片（`test_terrain_s4.py` 7 例）

- 同 XY 多层：`HeightColumn` 保留 `0.0/0.6` 两层，`clearance(0)=0.6`。
- 未知不自由：`EvidenceGrid.state` 无证据即 `unknown`。
- 断桥不误连：几何邻近只产生 `advisory_only` 候选；无显式 edges 时建图以 `E_MAP_DISCONNECTED` 拒绝，不静默连通。
- 坡度几何：`edge_slope_deg`（atan2(高差, 足迹间距)）与 `edge_within_declared_slope`；缺 `max_slope_deg` → `E_REP_EDGE_SLOPE`。
- 动态障碍：`active_obstacles` 按 `stamp/ttl_s/source_digest` 过滤；过期剔除、错图身份 `E_REP_OBS_SOURCE`、未来戳 `E_REP_OBS_FUTURE`。

## 9. S5 支撑关联切片（`test_support_assoc_s5.py` 5 例）

`support_diagnosis` 只读诊断，不改 `select_support`、不放宽容差：

| 状态 | 含义 |
|---|---|
| `selected` | 唯一最高下方支撑面 |
| `ambiguous` | 同 XY 同 z 多候选（不再任取一个） |
| `out_of_window` | 显式容差内无近邻（不再回退到任意面） |
| `above_only` | 只有上方候选（不冒充支撑） |
| `none` | 无候选 |

## 10. S6 真实运行（`terrain_tf_ab_probe.txt`，PASS，rc=0）

底座 `M2_MAP_SPAWN_X=5.2 M2_MAP_SPAWN_Y=2.45 M2_MAP_SPAWN_Z=0.45 bash docker/sim.sh base m2`；
`python3 scripts/verify/terrain_tf_ab_probe.py --no-terrain --expect-z 0.45`：

- `/rslidar_points`：frame=`rslidar`，5232 点，RANSAC 地面倾角 14.98°、传感器到地面垂距 0.448 m。
- TF 全部 `tf_at=stamp`；`map<-odom<-base_link<-rslidar` 链式与直查平移/旋转差均 0。
- `map<-rslidar` t=`(5.200, 2.450, 0.450)`，rpy=`(0, 15.00°, 0)`。
- map 系地面 RANSAC：倾角 0.020°，平面 z0=0.0039 m。
- **工具缺陷修复**：原探针判决 `PASS` 但 `RESULT` 因 `numpy.bool_` 无法 JSON 序列化而崩溃（rc=1）；改为 `default=_json_default` 后 rc=0，判决行可机读。

## 10.1 建图复现与来源审计（2026-12-02 续）

- 用登记命令在容器内重跑 `mapped_m1`（`--pcd mapped_m1.pcd --x-min -5 --x-max 8 --y-min -5 --y-max 5 --allow-identity-frame`），`BUILD_RC=0`。
- 与登记资产对比：几何近似但**不可逐字节复现**——旧 `source.uri` 指向 `mapped_m1_gt1.pcd`（GT 位姿配准版），且缺 `obstacles/z_align/frame` 参数；`z_reference` 差 7.4e-05。
- 新生成 sha `da2b5c723df5…` ≠ 登记 `23cdc070a7be…`；**不刷新 registry**。
- 审计新增 `W_MAP_SOURCE_NO_FRAME` / `W_MAP_SOURCE_PARTIAL`：7 条全部缺 frame（`W_MAP_SOURCE_NO_FRAME` 7/7）；其中 5 条另缺 obstacles/z_align（`W_MAP_SOURCE_PARTIAL` 5/7）；`v8_m1_hdl` 仍 `E_MAP_SHA`。
- `map.v1` 的 `source` 是 `additionalProperties=false`：坐标声明编码进 `source.uri`（`frame=camera_init>map;T=...;src=explicit_identity`），未改公共契约。

## 10.2 负控与退出码

| 用例 | rc | verdict |
|---|---|---|
| 正控（map 坐标/地面） | 0 | PASS |
| 传感器断流（不存在话题，20 s 超时） | 1 | 异常退出 |
| 错误源坐标系（`--source base_link`） | 1 | FAIL（map_rslidar_z / map_ground_level=false） |

修复：`terrain_tf_ab_probe` 原先 FAIL 仍返回 rc=0，已改为随 verdict 返回 0/1（R3-03 实测暴露）。

## 10.3 感知地形真实运行（`perception_live.txt`）

底座 m2 + `graph_3d_m2_lio_est_body.yaml`：

- `/rslidar_points` 约 10 Hz；`/v8/local/obstacles` 实测 7.8 Hz。
- 采样到 3 个动态障碍，字段含 `min/max`（z 区间）、`velocity`、`stamp`、`active_from/active_until`、`track_id/age/missed`。
- 时效字段存在，但**输出未携带地图内容摘要**（`source_digest`）——`support_map.active_obstacles` 要求的"障碍绑定地图身份"尚未接入生产节点，属未闭合项。

## 10.4 独立建图质量/覆盖（`coverage_*.json`）

工具：`scripts/verify/map_coverage_probe.py`（只读；`--min-coverage` 可作门）。

| 资产 | surface | cells | 足迹面积 | 覆盖率 |
|---|---|---|---|---|
| `mapped_m1` v1 | 1 | **0** | 79.05 m² | **0.0** |
| `v8_m1_hdl` v1 | 1 | 5852 | 144.30 m² | **0.4055** |

- `mapped_m1` 的 surface 没有 `cells` 字段（旧格式，bbox 冒充真实格集）；覆盖率 0 是数据事实，不是脚本误差。审计已加 `W_MAP_NO_CELLS`，7 条中 6 条命中。
- 结论：历史资产多数不具备"真实支撑格集"，不能用于覆盖率/空角验收；新生成资产（含 cells）才可作为质量样本。

## 10.5 `v8_m1_hdl` 复现尝试（不复用哈希）

用 `mapped_m1.pcd + fill-start 5.2,2.45` 重生成：`BUILD_RC=0`，1 个 surface，sha `02c2c491…`。
与磁盘 `e92ccbae…` 对比：`z_reference` 0.0 vs 7.3e-05，`cells`/`footprint` 不同。
⇒ 现有记录不足以恢复该资产的精确生成命令；**保留 `E_MAP_SHA` 缺陷，不刷新 registry、不标通过**。

## 10.6 动态障碍的地图身份绑定

`dynamic_obstacles_node.py` 新增 `~map_topic`（默认 `/v8_support_map`）订阅，每个障碍输出 `map: {map_id, map_version, source_sha256}`；未收到地图时为 `null`（不伪称）。
`support_map.active_obstacles` 新增 `map_identity` 校验（`map_id/map_version/source_sha256` 任一不符 → `E_REP_OBS_SOURCE`），与旧 `source_digest` 并存。
测试 `test_terrain_s4.py::test_map_identity_must_match` 覆盖匹配/换版拒绝；真实运行中该字段需随下一次感知采样复核（本轮生产节点已改，未重跑采样）。

## 10.7 感知地图身份实测与 `v8_m1_hdl` 参数恢复

- 真实运行采样：障碍输出已带 `map: {map_id: v8_m1_hdl, map_version: 1, source_sha256: b9bad7cd…}`（`perception_map_identity.txt`）。
- `b9bad7cd…` = `data/maps/mapped_m1.pcd` 的 sha256；该文件 `source.uri` 完整记录 `voxel=0.030&horizontal=0.80&obstacles=surfaces&z_align=1`，`points=72762`。
- 按该参数重生成（`--z-align --allow-identity-frame`）：`BUILD_RC=0`，`points=72762`、`z_reference=0.0`、`footprint` 一致；**`cells` 逐格不同**。
- 结论：`v8_m1_hdl` 的**来源与参数可恢复**，但当前代码生成的 `cells` 与历史不一致（生成器版本差异）；仍不刷新 registry、不标通过。registry 登记 `a490d11a…`、磁盘 `e92ccbae…`、文件内 source `b9bad7cd…` 三者是不同层次的身份，不互相冒充。

## 10.8 外参偏移负控与同 XY 契约夹具查询

**外参偏移**（`--inject-tf-offset`，只在本探针内叠加，不写 TF）：

| 用例 | rc | verdict | 读数 |
|---|---|---|---|
| 正控（0 偏移） | 0 | PASS | map←rslidar z=0.4500；地面 z0=2.1e-06 |
| 注入 z=+0.10 | 1 | FAIL | `map_rslidar_z=false`、`map_ground_level=false`；地面 z0=0.1000 |

⇒ 0.1 m 外参偏移会被现有判据判出，退出码随 verdict。

**同 XY 异层**（`same_xy_query.json`，**契约夹具** `two_level_boxes` v2 + `MapService`，非采集资产；生成器 `scripts/verify/same_xy_query_probe.py`）：

- `clearance_profile(3.0,2.0)` = `[[0.0, 0.6], [0.6, null]]`（ground 净空 0.6 m，mezz 开顶）。
- `point_z=0.05` → `selected layer@0`；`point_z=0.62` → `selected layer@0.6`。
- `query(3,2,0.0)` 返回 `ground`，`layers` 含两层（同 XY 不丢层）。
- 说明：`query(x,y,z)` 的 `surface_at` 是精确层高匹配，近似 z 应用 `clearance_profile` + `support_diagnosis`（文档语义，非缺陷）。

## 10.10 `v8_m1_hdl` 处置：v2 候选登记（v1 缺陷保留）

| 身份 | v1（保留） | v2（新登记） |
|---|---|---|
| 文件 | `data/maps/generated/v8_m1_hdl_v1.json`（未入库） | `data/maps/generated/v8_m1_hdl_v2.json`（已入库） |
| registry | `a490d11a…`（E_MAP_SHA） | `f0cfe4a9…`（OK） |
| 文件内 source | `b9bad7cd…`（mapped_m1.pcd） | 同 PCD + `frame=...;src=explicit_identity` |
| cells / 覆盖率 | 5852 / 0.4055 | 5543 / 0.3841 |

- 生成器：当前 HEAD `2f5d640e`；参数 `voxel=0.030&horizontal=0.80&obstacles=surfaces&z_align=1`；`points=72762`。
- 两次独立生成 sha 完全一致（`f0cfe4a9…`），可重复。
- 契约 `map` 校验通过；`map_registry.get_map('v8_m1_hdl', 2)` 加载成功（sha 匹配、frame=map）。
- v1 仍保留 `E_MAP_SHA`、不刷新、不标通过；v2 是**新版本**，不抵消 v1 缺陷。
- 消费者迁移：本轮只验证“生产加载路径可读 v2”；EST/P4/FAR 默认仍用 v1 app，切换需随 R3-01 全局规划接入统一验证，不在本包静默替换 R2 证据基线。

## 10.11 真实采集多层地图（`nist_mapped` v1）

- 数据：`data/maps/mapped_nist.pcd`（NIST 场景传感器采集，322436 点）→ `map_from_pcd`（当前生成器）。
- 产物：**6 个支撑面**，z = -1e-06 / 0.1163 / 0.2167 / 0.3194 / 0.4191 / 0.5133（地面 + 5 级台阶），XY 全部重叠。
- 覆盖率：`cell_area` 30.5 m² / 足迹 335+ m²；6 层均有真实 cells。
- `multi_layer_nist.json`：`clearance_profile(0,-1)` 六层齐全（净空 0.116/0.100/0.103/0.0997/0.0942/None）。
- 关联：`point_z=0.12 → selected m1`、`point_z=0.52 → selected m5`；`point_z=0.2 → above_only m2`、`point_z=0.6 → out_of_window`（容差 0.05，不猜）。
- 契约校验通过；registry 登记 `nist_mapped` v1（sha `6fbaf6b3…`），文件已入库。
- 声明：这是**仿真传感器采集**（Gazebo LiDAR 录制 PCD），不是真机；未使用 GT 构造地图。

## 10.12 运行中途断流（`stream_break.txt` / `stream_break_fixed.txt`）

**第一次实测（修复前）**：正常运行 7.0 Hz 后 `pkill -f gzserver`（误伤自身 shell，用 `pkill -x gzserver` 重试）：

- `/rslidar_points` 与 `/v8/local/obstacles` 均 `no new messages`；
- **但 `/v8/3d/perception/status` 仍为旧 `state=ok`**（latch），未转 blind。

**根因**：`_gate` 的 `silent = now - last_cloud_wall` 两侧分别是 `rospy.get_time()`（仿真时钟）与 `last_cloud_wall`；断流后 `/clock` 冻结，silent 不再增长，blind 永不触发。`on_cloud` 记录的 `last_cloud_wall` 也来自 `rospy.get_time()`。

**修复**：`last_cloud_wall` 与 `_gate` 的静默判定统一改用 `time.monotonic()`（壁钟），不随 `/clock` 冻结。

**复验状态**：修复后重启图的复验中，`/v8/3d/local/local` 报 `no_pose`（loc 节点未在 12 节点中），且 bt 有 `zmq Address already in use`；本轮未取得修复后的 blind 状态读数，**不作为已闭合**。已知第一轮“数据真的断了”（两话题均无消息）成立；状态面 blind 仍未验证。

## 10.13 local 消费障碍地图身份（代码级）

`ros_node.py` 的 `on_obstacles` 增加 `_obstacle_map_state`：

- 障碍带 `map` 时，`map_id/map_version/source_sha256` 必须与 local 当前地图一致，否则 `E_LOCAL_OBSTACLES_MAP`；
- 障碍不带 `map` 时不冒充已绑定（`obstacles_map_verified=False`，reason 记录）；
- local 无地图时不校验（reason=`no_local_map`）。
- status 新增 `obstacles_map_verified` / `obstacles_map_reason`。
- 回归：local_planner 242 项保持 7 FAIL / 3 ERROR 基线（未新增红）。

## 10.14 NIST 采集地图的逐层几何与未知区（`nist_layer_profile.json`）

- 相邻面 5 对：`xy_gap=0`、`z_drop≈0.100–0.116`、`slope_deg=90.0` ⇒ 几何是**垂直台阶**，不是斜坡；不把台阶高差冒充斜坡坡度。
- 地面足迹 705.6 m²、真实 cells 46505（465.05 m²），覆盖率 **0.6591**；即 bbox 内约 **34% 未被观测**，属未知区域，不能当自由空间。
- 结论：`two_level_boxes`（夹具）与 `nist_mapped`（仿真传感器采集）已分开登记；真实斜坡场景仍未取得，斜坡坡度只由几何函数覆盖，未做真实斜坡运行。

## 10.15 断流 blind 复验与恢复（`stream_break.txt`，修复后）

修复两处时钟域缺陷后（均实跑暴露）：

1. `_gate` 的静默判定：仿真时钟 → 壁钟（`time.monotonic()`），`on_cloud` 同步。
2. `spin` 的节拍：`rospy.Rate.sleep()`（仿真时钟，断流后永不返回）→ 壁钟 `time.sleep`。

复验读数：

| 阶段 | 读数 |
|---|---|
| 正常 | `/v8/local/obstacles` 8.57 Hz；status `ok` |
| `pkill -x gzserver` 后 | `/rslidar_points`、`/v8/local/obstacles` 均 `no new messages`；status **`blind`**、`silent_s=19.85`、`heartbeat_valid=false` |
| 重启底座+图 | obstacles 恢复（窗口 31 条）；status `ok`、`heartbeat_valid=true` |

探针脚本：`scripts/verify/stream_break_probe.sh`（可复现）。

## 10.16 真实斜坡场景（`ramp_terrain.txt`）

场景：`subprojects/simulation/ws/src/lite3_gazebo_sim/worlds/ramp_scan10.world`（10° 平滑下坡，坡面 pitch `-0.174533`）；spawn `(-2.6, 0, 0.9)`，`m2_gazebo.launch` + `m2_mapping.launch`。

真实读数（`terrain_tf_ab_probe --no-terrain --expect-z 0.45`，rc=1）：

| 项 | 读数 |
|---|---|
| 点云 | `frame=rslidar`、stamp 23.184、8816 点（探针未记录速率，约 10 Hz） |
| `odom←base_link` | rpy=`(0, **-9.99°**, 0)` ⇒ 机器人确实停在 10° 坡上 |
| `base_link←rslidar` | rpy=`(0, 15.00°, 0)`（安装俯仰） |
| `map←rslidar` | t=`(-2.726, 0, 0.806)`，rpy=`(0, **5.01°**, 0)` |
| map 系地面 RANSAC | 内点 1232（14.0%）、倾角 **4.14°**、平面 z0=0.516 |
| 逐帧 z | 1%=0.547、50%=0.971、99%=1.486；`z<0.1` 占 **0.0%** |
| TF | 全部 `tf_at=stamp`，链式与直查差 0 |

- 探针 `verdict=FAIL` 是**平地口径**（`expect-z 0.45`、`|z0|≤0.05`）在斜坡上的必然结果，不是斜坡数据错误；真实读数已逐项落盘。
- `map` 系坡面倾角 4.14° ≠ world 的 10°：地图/地形坐标系受建图起点姿态影响，**地形几何不能直接等同机器人可通行**（归 R3-05）。
- 该证据补齐 AR06「斜坡与逐帧 z」的真实运行项；NIST 台阶仍是独立的 step 证据，两者不互相冒充。

## 10.17 `v8_m1_hdl` v2 可重复性原始日志（`v2_run1/2.stdout.txt`）

- `v2_run1.stdout.txt`：`"ok": true`、`sha256=f0cfe4a9…`、`points=72762`
- `v2_run2.stdout.txt`：`"ok": true`、`sha256=f0cfe4a9…`、`points=72762`
- 两次独立运行输出一致，sha 断言有原始日志支撑（此前只有 NOTES 文字）。

## 10.18 真实消费者：map_node 读取多层地图（`consumer_multilayer.txt`）

- 启动：`roscore -p 11313` + `map_node.py _map_json:=nist_mapped_v1.json _query_points:=[[0,-1,0.12],[0,-1,0.52],[3,2,0.05]]`
- 调用真实 Trigger 服务 `/v8_support_map/query`：`success: True`
- 返回 `map_id=nist_mapped`、`map_version=1`、`digest=808e5df5…`（与 `multi_layer_nist.json` 一致）
- 前两点各返回 6 层（z=-1e-06/0.1163/0.2167/0.3194/0.4191/0.5133，净空 0.116/0.100/0.103/0.0997/0.0942/None）；第三点 (3,2,0.05) 只回 m0 一层（该处覆盖率约 0.66，非全层命中）
- `state=unknown`（无 evidence）：未观测不冒充自由；`surface_id=null`（query 的 z 非精确层高，不猜）
- 斜坡地图消费者：本轮采集 `data/maps/ramp_scan10_sensor.pcd`（8801 点）并尝试 `map_from_pcd`，但当前平面提取只得到 0.4 m 小面（坡面被 normal_filter 排除），**未登记为资产**；斜坡的现有真实消费仍是 `terrain_tf_ab_probe`（pitch -9.99°、逐帧 z）。


## 10.19 六轮 L1 整改

| 项 | 处置 |
|---|---|
| B1 同一地图两个摘要 | `content_digest` 空证据归一（`{}` 与 `None` 同身份）；新增 `test_empty_evidence_has_same_digest_as_none`；重跑 probe 与真实 Trigger，摘要均为 `808e5df5…` |
| B2 斜坡地图消费者 | 采集 `ramp_scan10_sensor.pcd`（8801 点）→ 当前平面提取只得到 0.4 m 小面（坡面被 `normal_filter` 排除），**不登记**；限制如实记录，斜坡现有真实消费为 terrain 探针 |
| B3 v1/v2 消费者 | 8 个 graph 默认切 v2；`map_combos` 与 `test_support_assoc*` 保留 v1 复现 R2 基线；裁定见 `00_v9.1_R3-03_资产裁定_2026-12-02.md` |
| S1 记录矛盾 | §12-1 已改为“已部分覆盖”，不再写“只有契约夹具” |
| N1 清单缺生产代码 | `HASHES.tsv` 增补 `map_node.py`、`map_service.py`、`cloud_to_pcd.py` 等 |
| N2 10.08 Hz 无依据 | 该数字来自 `/rslidar_points` 实测，但未落入 `ramp_terrain.txt`；§10.16 已标明“探针未记录速率”，不据此判 PASS |
| N3/N4 | 键名改为 `digest`；补第三点只回 m0 的限定 |

回归：framework **493 OK**（v2 切换后）、representation **99 OK**（含空证据用例）。


## 10.20 斜坡地图真实消费（`ramp_consumer_run.txt` + `ramp_map/`）

- 真实图：`graph_3d_gazebo_app_mapped.yaml` 渲染后把 `map_json` 指向 `ramp_scan10_v1.json`；起图后 6 个 `/v8` 节点。
- `/v8_support_map` 实际发布：`map_id=ramp_scan10`、`map_version=1`、`frame=map`、origin `[1.4,-1.5,0]`、`extent 4×30`。
- `/v8/local/status`：`latched=false`、`pose_clock.ok=true`、`reason=E_LOCAL_OBSTACLES_STALE`（障碍 TTL 未满足，非支撑关联 PASS）。
- 这是“斜坡地图被真实消费者加载并读状态”的运行；结果**如实 FAIL/未就绪**，不冒充通过。
- 归档：`ramp_map/{ramp_scan10_v1.json,build.stdout.txt,ramp_scan10_v1_app.yaml,graph.launch,graph.log}`。
- `app_runner_prepare --execute --no-gazebo` 在诊断场景 rc=0 但无 stdout/无 out 文件，未建立可观测运行；该失败也保留在 `ramp_app_run.txt`（空）与 `.rc`。


## 10.21 八轮 L1 判读

- **B2 闭合（加载层）**：真实 6 节点加载 `ramp_scan10 v1`，`ramp_consumer_run.txt` 与归档 `ramp_map/` 逐字段一致；local 解析 `map_version=1` 后如实停在 `E_LOCAL_OBSTACLES_STALE`。**只证“地图被消费者加载”，不证“斜坡通行/逐帧 z 消费”。**
- **BK1 未闭**：斜坡逐帧 z 尚未进入支撑关联/规划（`E_LOCAL_OBSTACLES_STALE` 在 freshness 阶段返回，`result_at=0`）。
- **BK2 未闭**：真实多层同 XY 仍单次 Trigger、`state=unknown`（无 support 命中）。
- 记录修正：§10.19 “不登记”已被 §10.20 取代（ramp 现为 DIAGNOSTIC ONLY 登记）；`latched=false` 是停止/故障锁存语义，不读成“地图未锁存”。
- ramp 图 footprint 仅 0.4×3.0 m、carrier `start_y=-3.06` 在图外；规划前须修（N5）。


## 10.22 BK1/BK2 闭合（`ramp_local_task.json` + `consumer_multilayer_exact.txt`）

**BK2 多层 supported 命中**（真实 Trigger，精确层高）：

| 查询 z | surface_id | supported |
|---|---|---|
| 0.116308（=m1 层高） | m1 | **true** |
| 0.513317（=m5 层高） | m5 | **true** |
| 0.2（非层高） | null | false（不猜） |

digest 仍为 `808e5df5…`（与 B1 归一一致），6 层净空齐全。

**BK1 斜坡支撑关联**（完整 body 图，`map_json=ramp_scan10_v1.json`，12 节点）：

- 任务 301 被受理（goal `1.6,0`，`task_accepted_at_s=1.343`）；
- `local_reason=E_LOCAL_SUPPORT`：支撑关联**真实执行并拒绝**（起点 `5.12,2.45` 不在 ramp 图 footprint：`x∈[1.4,1.8]` 且 `y∈[-1.5,1.5]`），非 `NOT_READY`、非 `OBSTACLES_STALE`；
- `moved_during_task_m=null`；`final_cmd` 为状态对象，其 `x/y/wz` 三轴均为 0（不是标量字段）；`ready` 亦为对象（`ready.ok=true`）；
- 结论：斜坡地图进入了真实支撑关联路径；拒绝原因可定位（起点在图外），不是消费者缺失。
- **证据边界**：`ramp_local_task.json` 只带 `map_version`，不带 `map_id`/节点清单；"12 节点 body 图 + ramp 图"由归档 `ramp_map/graph.launch`（6 节点 app 图，map_json 指向 registry `aae260e1…`）与本次运行配置推断，不冒充文件内自证。

## 11. 回归

| 套件 | 结果 |
|---|---|
| representation（含 S3/S4/S5 新例） | **99 OK**，rc=0（`representation_tests.txt`） |
| framework 全量 | **493 OK**，rc=0（`framework_full.txt`） |
| terrain_tf_ab_probe | **PASS**，rc=0（`terrain_tf_ab_probe.txt`） |

## 12. R3-03 闭合状态（更新至八轮 L1 后）

已做：独立建图复现与覆盖率、错外参（注入）/断流/错误源负控、感知点云→障碍真实运行（7.8 Hz、带地图身份）、同 XY 契约夹具查询、S3/S4/S5 纯层正反控。

未闭合：
1. 真实采集多层地图上的同 XY 运行：已由 §10.18 用 `nist_mapped` + 真实 Trigger 部分覆盖（单次、`state=unknown`、digest 已归一）；契约夹具仍是独立证据，不互相冒充。
2. `v8_m1_hdl` 仍 `E_MAP_SHA`（来源与参数可恢复，cells 与当前生成器不一致，不刷新）。
3. 正式 L1：1-2 轮记录整改，3 轮条件 PASS，4 轮 FAIL（B1 斜坡、B2 v2 日志），5 轮 `8199ea52` PASS（有条件），6 轮 `00249758` FAIL（B1 双摘要、B2 斜坡消费者、B3 v1 裁定），7 轮 `3100df67` FAIL（B2 主阻断，B1/B3 已闭合）。
4. S4 的未知区/斜坡逐帧 z：斜坡已有真实运行读数（`ramp_terrain.txt`：pitch -9.99°、RANSAC 4.14°、z 0.55/0.97/1.49），但尚未接 terrain/support_map 的真实消费者。
5. 五轮 L1 D1：斜坡/未知区真实消费者未做；D3：v8_m1_hdl v1 消费者仍走 v1，需书面保留或切换裁定。

## 10.9 记录更正（二轮 L1 R1–R4）

- representation 重跑原始输出为 **99 OK**（`representation_tests.txt`），本节此前误写 97，已更正。
- `same_xy_query.json` 的载体是**契约夹具**（`asset_kind=contract_fixture`），不是采集资产；§10.8 标题已改。
- 审计警告计数更正：7 条全部缺 frame；5 条另缺生成参数。
- `negative_stream_loss.txt/.rc` 是“ROS master 未启动”的环境失败（rc=124），**不是**传感器断流证据；断流证据是 `negative_stream.txt`（20 s 超时，rc=1）。该文件保留为环境失败样本，不计入任何 PASS。
- 建图复现的原始 stdout 见 `build_mapped_m1.stdout.txt`、`build_v8_zalign.stdout.txt`。
