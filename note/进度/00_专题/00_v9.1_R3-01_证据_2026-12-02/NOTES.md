# R3-01 全局规划 · 切片 1 证据（2026-12-02）

> 任务 `T-20261202-03`；基线 `64d6aeda`（R3-03 收口后）。本切片只记录已实测读数；R3-01 未收口。

## 1. S1 普查：FAR 平面化落点

| 位置 | 现状 |
|---|---|
| `far_node.py:296` | `self.path_z`（状态） |
| `far_node.py:653-656` | `_frame` 把 start/goal 的 z 同时改成 `path_z` |
| `far_node.py:722-723` | 路径点全部改成 `path_z` |
| `far_node.py:809-810` | `~path_z` 参数默认 None |
| `graph_3d_m2_lio_est_far.yaml:76` | 唯一装配点：`path_z: 0.0`（R2 临时适配） |

## 2. 本切片改造

1. 装配改为 `path_z_mode: none`（退出临时平面化）。
2. `far_node` 增加显式模式：
   - `~path_z_mode: none`（默认）→ 即使配了 `path_z` 也不平面化；
   - `~path_z_mode: fixed` → 保持旧行为（平面化到 `path_z`）；
   - 其他值 → `E_FAR_PATH_Z_MODE` 拒绝启动。
3. `status` 的 ok 帧新增 `path_z_mode`，运行可直接看出是否仍在平面化。

## 3. 测试

| 套件 | 结果 |
|---|---|
| `planner/tests/test_far_node.py` | **22 OK**（新增 2 例：path_z 未设时任务帧保留真实 z；fixed 才平面化） |
| framework 全量 | **493 OK**，rc=0（`framework_full.txt`） |

## 4. 未完成（R3-01 不收口）

1. 多层/斜坡 A* 真实路线（同 XY 异层、斜坡）未跑。
2. Route 与 WaypointStream 生命周期/取消/序列未见 nova 原生实现，仍走 FAR 适配。
3. 2D GlobalPlanner/Navfn/Costmap 独立宿主未落地。
4. 正式 L1 未送审。

## 5. 实采坡道融合与正式 A*（2026-12-03，L2-01 后）

**采集**（`ramp_capture_manifest.json`，4 个位姿，各 10 帧，共 516197 点）：

| spawn | map<-rslidar | PCD |
|---|---|---|
| (-5.0,0,0.6) | t=(-5.000,0,0.450), rpy=(0,15.00,0) | `ramp_multi_x50.pcd` |
| (-4.0,0,0.7) | t=(-4.099,0,0.564), rpy=(0,4.99,0) | `ramp_multi_x40.pcd` |
| (-2.6,0,0.9) | t=(-2.704,0,0.810), rpy=(0,5.01,0) | `ramp_scan10_multi.pcd` |
| (-1.0,0,1.0) | t=(-1.102,0,1.093), rpy=(0,5.01,0) | `ramp_multi_x10.pcd` |

- 各 `map<-rslidar` 平移与 spawn 一致 ⇒ LIO 的 map 原点=world 原点，可直接融合；不是"各自独立 map 拼贴"。
- 单帧 PCD 不入库（4.8 MB 的多帧合并件随证据入库 `ramp_band/ramp_scan10_multi.pcd`），其余只登记 sha256 与采集参数。

**融合分带**（`build_layered_support.py --mode band`）：

- 每 XY 格取最低点（避免墙/天花板当支撑），沿 x 0.35 m 分带，带内 z 取中位数。
- 只连**实际相邻**（footprint gap ≤0.15 m）的带；2.1 m 空洞的 b01 不再与 b08 硬连。
- 只保留最大连通块：`b05..b19`，x∈[-4.3,1.0]，z 0.107→0.729。

**A\* 正控**（`ramp_band_route.json`）：

- `b05(-4.05,-0.35,0.107) → b19(0.85,-1.75,0.729)`，52 点、14 次转层、高差 **0.621 m**。
- 每点 z 等于所属带 `z_reference`，且落在该带真实 cells 内；路径不经过坡下 ground。

**负控**（`ramp_band_negatives.json`）：

| 用例 | 结果 |
|---|---|
| start_z=0.50（跨层） | `E_PLAN_GOAL_INVALID` |
| goal_z=0.60（错目标层） | `E_PLAN_GOAL_INVALID` |
| 起点在 cells 外 | `E_PLAN_GOAL_INVALID` |
| start_z=0.15（0.10 m 容差内） | 合法吸附 `b05`（既有容差，非放宽） |

**边界**：坡底 x<-4.3、坡顶 x>1.0 仍未覆盖；本图登记为 `ramp_scan10 v2`（label 注明），不冒充全坡。

## 6. B2：FAR 目标层定位与能力边界（2026-12-03）

**源码结论**

- 适配器不丢 z：`_frame` 用 `_xyz(waypoint)` 真实 z；`path_z_mode=none` 下不做平面化。
- FAR 原生按点云连通性给航点（`/way_point` 的 z 由算法地形决定），**没有"指定目标层"接口**。
- 因此 `goal z=0.513317 → 实收 0.1163` 不是适配器压平，而是 FAR 能力边界；`E_FAR_CANCEL_UNACKED/E_FAR_TERRAIN` 属算法侧失效，不能以消息连通判 PASS。

**适配器改动（不伪造能力）**

| 项 | 说明 |
|---|---|
| `~goal_layer_tol_m`（默认 0.10） | 目标层判据阈值 |
| `status.goal_layer_matched` | `True/False/None`（无目标时不冒充） |
| `status.goal_z` / `status.waypoint_z` | 如实记录两端高度 |
| 测试 | `test_02d_goal_layer_mismatch_is_reported_not_hidden`；planner 23 OK |

**能力边界**：FAR 不支持"指定目标层"的跨层场景时应由 Assembly 拒绝该组合；本轮只加判据与状态，不改 Assembly 选择逻辑（留待 C 项/装配校验）。

## 7. Support 坡道补证与能力登记（2026-12-03）

**TF 来源与时效**：4 个采集位姿的 `map<-rslidar` 均由 `terrain_tf_ab_probe` 实跑读取（`tf_at=stamp`，链式与直查差 0），逐条记入 `ramp_capture_manifest.json`；不是事后手工填写。

**`gap ≤0.15 m` 依据**：= 1.5×resolution(0.1 m)，只作"两带是否实际相邻"的**拓扑**判据；不参与净空、碰撞、支撑关联或到达判据。坡面 10° 在 0.35 m 带内高差 0.062 m < 层厚 0.08 m，0.15 m 不允许跨带虚假连通。

**14 次转层语义**：路线跨 14 个相邻带（b05→b19），每次 step 高差 ≈0.06 m，是连续坡的离散表达，**不是跳层**；`b05` 与 `b19` 的 z 分别为 0.107/0.729，与实采点云层中位数一致。

**最大连通块筛选**：被剔除的 `b01`（x≈-5.3）与主链 `b05` 的 footprint gap 2.1 m，是远处平台而非坡面；未删除与坡面相邻的任何有效带。

**真实 Support 服务消费**（`support_service_ramp.txt` / `_negative.txt`）：

| 用例 | 结果 |
|---|---|
| `/make_plan` start b05 → goal b19（hint b19） | 返回 **54 poses** Route；`map_id=ramp_scan10`、`map_version=2` |
| 目标 z=0.50（错层） | 空 plan + `E_PLAN_GOAL_INVALID`（"goal height has no measured support within 0.10 m"） |

**能力登记**：`manifest.v3.json` 增可选 `capability.goal_layer_selection`；`global_far=false`、`global3d=true`；composer 增 `--require-goal-layer`，缺能力即 `E_COMP_GOAL_LAYER`（正反控 2 例，composer 19 OK）。

**构建债**：容器 `devel` 的 `navigation_interfaces` 是 pip 安装副本，本轮用源码覆盖同步；正式镜像重建时须 `pip install`（已记入技术债）。

## 8. `goal_layer_tol_m=0.10` 的边界（专项审查）

| 项 | 结论 |
|---|---|
| 物理意义 | 请求目标高度与 FAR 实际航点高度的差，用来判"航点是否落在目标层附近" |
| 数值依据 | 与规划器 `E_PLAN_GOAL_INVALID` 的支撑吸附窗（"within 0.10 m"）一致，不是新造阈值 |
| 使用位置 | **仅** `status.goal_layer_matched` 的报告字段；不参与路径生成、不参与 `path_z`、不参与支撑关联、不参与碰撞/净空、不参与到达判据（0.25 m） |
| 是否放行依据 | **不是**。Mission 是否成功仍由原 `arrived`/`E_LOCAL_TASK_COMPLETE`/Safety 状态决定 |
| 权限边界 | 不得被用作验收放行阈值；若未来要把它升级为验收判据，须走 L2 专项裁决 |
| 关联容差 | 与 `support_assoc_tol_m=1e-6`、`min_clearance_m` 无关，未做任何放宽 |

**结论**：该参数是"如实报告"通道，不改变任何冻结判据；`require_goal_layer` 的能力拒绝由 Assembly 承担。

## 9. BT 公共 PlanRequest 接线（2026-12-03，L2-02）

**代码改动**（`lite3_bt/src/bt_console.cpp`）：

| 项 | 内容 |
|---|---|
| 状态字段 | `session_id`、`map_id`、`map_version`、`capability_version`、`reference_type`（默认空串，未给不伪造） |
| 参数 | `~session_id`、`~map_id`、`~map_version`、`~capability_version`、`~reference_type` |
| 原子消息 | `goal_task` JSON 增 `task_id`/`request_id`/`session_id`/`robot_id`/`map_id`/`map_version`/`capability_version`/`reference_type` |
| 编译 | `catkin_make --pkg lite3_bt` BUILD_RC=0，`Built target bt_console` |

**真实发布证据**（`goal_task_wire.txt`，图注入见 `bt_graph_injected.launch`）：

```json
{"mission_id":1,"task_id":1,"request_id":1,"path_revision":0,"waypoint_index":0,
 "execution_generation":3,"session_id":"r3-01-bt-session","robot_id":"lite3",
 "map_id":"v8_m1_hdl","map_version":2,"capability_version":"lite3-v1",
 "reference_type":"path","x":5.2,"y":3.6,"z":0.0,"frame":"map"}
```

**消费者**（`planner/topic_node.py`）：新增 `goal_identity` 留存与 `identity_refusal`——字段非空时校验 `map_id`/`map_version`/`reference_type`（非 `path` 拒绝 `E_PLAN_REFERENCE_UNSUPPORTED`），旧消息（无字段）行为不变；planner 146 OK。

**本轮发现的阻塞（未修，待查）**：在 `v8_m1_hdl v2` 为默认图时，Support 对 m2 spawn 邻近 goal 报 `E_PLAN_GOAL_INVALID: start height has no measured support within 0.10 m`（`/v8/3d/global/status`），BT 因此 `outcome=failed`。已验证 v2 的 cells 覆盖 `(5.2,2.45)`（`contains_xy=True`），故不是地图覆盖问题，需查 Support 从 `/v8_support_map` 收到的 z/cells 是否与文件一致——列为下一轮首项，不冒充通过。

## 10. v2 默认图下 Support 拒绝的根因与修复（2026-12-03）

**根因不是地图**：
- `/v8_support_map` 上 v2 内容正确（`map_id=v8_m1_hdl`、`v2`、`m0 z=0.0`、cells 5543、footprint `[-0.5,-5.2,12.5,5.9]`），`map_topic_v2.txt`。
- 最小复现（直接发 start `5.2,2.45,0.0`）**成功**：`ok:true, points:7, map_version:2`。
- 完整图里 `global/start` 的 z=**0.1125**（`global_start.txt`）——那是 `/v8/local/pose` 的**机体**高度，而支撑面是地面 `z=0`；`|0.1125-0| > 0.10` 直接撞 Support 的关联窗。

**修复（不改判据）**：`start_relay` 增 `~start_z_offset_m`（默认 0，只做显式基准平移，不放宽 0.10 m/1e-6/0.25 m），状态记录 `z_offset_m`；`graph_3d_m2_lio_est_body.yaml` 的 start_relay 设 `-0.11`（Lite3 站立高度，m2 实测 0.1125）。

**验证**：
- 修复后 `global/start` z=**0.002833**（`global_start_after.txt`），Support `ok:true, points:7`。
- 端到端 `bt_end_to_end.json`：`bt_outcome=reached`、local `hold`。

**口径澄清**：`reached` 时的 `end_pose=(4.945,2.002)` 与 goal `(4.9,2.0)` 误差 **0.045 m**，在 0.25 m 判据内；0.54 m 是"发目标那一刻 pose→goal"的距离，不是到达误差。`moved_during_task_m`/`err_to_goal_m` 为 `null` 属探针未填，转 R3-02 补字段。

**回归**：framework 493 OK（`framework_start_relay.txt`）。

## 11. 2D 全局宿主可复现性（`planar_host_rerun.txt`）

**问题**：`navigation_global_planar` 源码在库（`ws/src/navigation/planning/global/planar`），但容器构建空间（catkin 扫 `ws/src`，且与 `40_navigation` 重名会冲突）从未产出二进制；Codex 原证据的二进制身份因此不可复现。

**处理**：
1. 移出重名副本（`40_navigation/navigation_global_planar`），保留唯一入库路径。
2. 独立构建：`cmake <pkg> -DCMAKE_PREFIX_PATH=/opt/ros/noetic -DCATKIN_DEVEL_PREFIX=/tmp/planar_devel && make -j4` → **CMAKE_RC=0 / MAKE_RC=0 / 0 error**，产物 `/tmp/planar_devel/lib/navigation_global_planar/planar_planner_node`。
3. 复跑 `r3_planar_probe.py`：`exit_code=0`，GlobalPlanner 与 Navfn 均出路径；负控 7 项全部命中（`nonplanar`、`wrong_frame`、`occupied_goal`、`unknown_goal`、`unsupported_tolerance`、`static_map_replaced_closed`、`underinflated_navfn_footprint_blocked`）。
4. 记录：容器整体 catkin 未纳入该包（重名/扫描路径），属**构建债**，正式镜像应把包放进被扫描的单一位置并纳入白名单。

**2.4 仍未做**：Costmap 动态层真实观测时效（地图/观测时间一致、过期清除、断流不清空、错 frame/未来戳拒绝）——留待下一轮。

## 12. 2.4 Costmap 动态观测时效（**已作废，最终口径见 §18**）

探针增 ObstacleLayer（`observation_sources=scan`，`expected_update_rate=0`、`observation_persistence=0`：缺数据不判 not current，标记保留到合法 clearing），两插件各 4 项：

| 用例 | GlobalPlanner | Navfn |
|---|---|---|
| 动态障碍被消费（路径绕开 (2.3,0.7)） | True | True |
| 断流后标记保留（不解释为空闲） | True | True |
| 错 frame 观测被忽略（路径与基线一致） | True | True |
| 未来戳观测被忽略（路径与基线一致） | True | True |

`exit_code=0`（两插件）。**边界**：这是"2D 宿主的 Costmap 动态层语义"验证，不等于感知侧 TTL 与真机观测；后者由 R3-03 的 `active_obstacles` 与 R3-02 承接。

## 13. 九轮 L1 FAIL 与整改状态（2026-12-03）

| 阻断 | 事实 | 状态 |
|---|---|---|
| B2 服务原件空壳 | `support_service_ramp.txt` 原只有 header；已重取 `/support_route_status`（`ok:true`、`map_id=ramp_scan10`、`map_version=2`、`length=6.997`、`expansions=1157`、segments b05…） | **已补**（`support_service_ramp.txt`） |
| B1 动态时效无鉴别力 | 注入点 (2.3,0.7) 与探针 `occupied_goal` 负控点重合，路径判据恒真；且无动态层基线路径完全一致 | **未整改**，下轮：注入点改到活动路径（如 (1.6,2.6)），断言"相对基线改变/绕开"，并把时效单列 |

其余非阻断：composer 19 OK 无运行日志（需补跑入库）、§5 "PCD 不入库"与实存 4.78 MB 矛盾、§10 `reached` 表述应改为"到达误差 0.045 m，0.54 m 是发目标时距离"。

## 14. B1 整改结论：2.4 动态层**未通过**（如实）

改注入点到基线路径中点（GP marker=(2.316,2.690)、Navfn=(2.100,2.530)）后：

| 项 | GlobalPlanner | Navfn |
|---|---|---|
| 路径相对基线改变 | **False** | **False** |
| 断流后仍保留标记 | **False** | **False** |
| 错 frame 忽略 | True | True |
| 未来戳忽略 | True | True |

即：LaserScan marking 未进入 Costmap（或未影响路径），2.4 的"动态障碍被消费"**不成立**；此前 `ac696a65` 的 True 是恒真判据造成的假绿。已修正判据并暴露真实缺陷，未用参数或判据掩盖。

**下轮**：查 obstacle layer 的 observation 配置/坐标系（LaserScan frame=r3_map、传感器原点、tf 恒等），必要时改发 PointCloud2；通过后才可声称 2.4。

## 15. 2.4 动态层：三次试错后的根因分析与替代方案（停止试错）

**已排除（每次都有 costmap 栅格直读，非路径推断）**：

| 尝试 | 结果 | 结论 |
|---|---|---|
| 默认 obstacle_range=2.5（标记点 3.55 m） | 配 8.0 m 后 `marker_cost=0` | 不是 range 截断 |
| scan frame = `r3_map`（与 global_frame 同） | `marker_cost=0` | 不是 frame 不匹配 |
| scan frame = `r3_map_probe`（base） | `marker_cost=0` | 不是 sensor origin 问题 |

marker 格代价恒为 0（free），且路径与基线逐点一致 → **ObstacleLayer 的 marking 未进入代价栅格**。

**剩余可疑点（未再试，避免无证据重复）**：
1. Costmap2DROS 的 `updateMap()` 与探针的 `map_pub`（latch）时序：static 层每帧 reset 可能覆盖 obstacle 标记；
2. LaserScan 单 ray 的 `angle_increment/len(ranges)` 一致性检查在 Noetic 中的边界行为；
3. 宿主 `/tmp/planar_devel` 构建的 costmap_2d 版本与 apt 插件的 ABI 组合（obstacle 层虽加载但未 update）。

**替代方案（下一轮择一执行，不再盲试）**：
- A（推荐、成本最低）：改用 **PointCloud2** 作 observation source（`voxel_layer` 或 obstacle 的 `data_type: PointCloud2`），并在 gtest 里直接断言 `obstacle_layer` 的 cells 被标记；
- B：在 `planar_planner_node.cpp` 增加 `~publish_costmap` 或导出层内 cost 的调试服务，绕开话题时序；
- C：把 2.4 的动态时效整体移交 R3-02（局部规划器的 Costmap 消费者），R3-01 只保留已绿的"静态+膨胀+地图替换恢复"三组。

**当前结论**：R3-01 的 2.4 **未通过**，未用参数/判据掩盖。

## 16. 2.4 动态层定位结论（**已作废，最终口径见 §18**）

**根因链**：
1. 原注入点 (2.3,0.7) 是探针自己的 `occupied_goal` 负控点（静态已占）→ 判据恒真；
2. 路径中点 (2.32,2.69) 处于通道最窄段，标记后仍可沿原路通过（绕行空间 < 容差）→ 判据无鉴别力；
3. 动态块置于既有静态用例之前，残留标记污染 `static_map_replaced_closed` → 探针整体超时。

**修正**：观测源改 PointCloud2（单点 z=0.1）；marker 取基线路径前段 `points[10]`（可绕行）；动态块移到既有断言之后；删掉不存在的 clear 服务调用。

**实测（两插件）**：

| 用例 | GlobalPlanner | Navfn |
|---|---|---|
| 动态障碍改变路径 | **True** | **True** |
| 断流后保留标记 | **True** | **True** |
| 错 frame 观测忽略 | **True** | **True** |
| 未来戳观测忽略 | **False** | **True** |

**结论**：2.4 的四项里三项已真实通过；**GlobalPlanner 未拒绝未来时间戳观测**——这是真缺陷（Navfn 拒绝），不是判据问题。`marker_cost` 读数恒 0，属发布栅格索引口径问题，已降级为辅助读数，判据统一用路径变化。

## 17. 2.4 定案（**已作废：当时结论"未来戳未拒绝"已被 §18 的宿主守卫推翻**）

| 用例 | GlobalPlanner | Navfn | 判据 |
|---|---|---|---|
| 动态障碍改变路径 | True | True | 路径相对基线改变 |
| 断流后保留标记 | True | True | 断流后路径仍不含标记点 |
| 错 frame 观测忽略 | True | True | 与标记后路径一致 |
| 未来戳观测拒绝 | **False** | **False** | `(1.2,1.2)` 在基线路径上，注入后路径**绕开它** ⇒ 被当成有效观测 |

**性质判定**：`costmap_2d::ObstacleLayer` 本身不校验观测 stamp 是否为未来（只用 stamp 查 tf，`transform_tolerance` 允许向前插值）。这是 costmap 既有行为，不是本次改动引入；R3-01 的 2D 宿主直连该层，因此"未来戳拒绝"在宿主侧不成立。

**处置**：不伪造拒绝。记为 R3-01 遗留缺陷，交**观测入口层**（R3-03 `dynamic_obstacles_node` 已有 stamp 语义 / R3-02 局部观测入口）做入口级拒绝，或在宿主观测回调前加包装层——需主理人确认归属，未擅自扩 R3-01 范围。

## 18. 2.4 最终口径（唯一有效，2026-12-03）

**宿主新增观测入口守卫**（`planar_planner_node.cpp`）：`~observation_guard` 开启后，宿主订阅 `~raw_observation_topic`，按 stamp 丢弃 `> now+0.5 s`（未来）与 `> now-2.0 s`（过期）的观测，合规者转发到 `~filtered_observation_topic`；costmap 只订阅 filtered。**这是代码级拒绝，不是探针口径。**

**实测（`planar_dynamic.txt`，守卫二进制 `/tmp/planar_devel2/...`，BUILD_RC=0、0 error）**：

| 用例 | GlobalPlanner | Navfn |
|---|---|---|
| 动态障碍改变路径 | True | True |
| 断流后保留标记 | True | True |
| 错 frame 忽略 | True | True |
| 未来戳前置控制（注入点在 blocked 路径上） | True | True |
| **未来戳拒绝（路径与 blocked 逐点一致）** | **True** | **True** |

`exit_code=0`（两插件）。`obstacle_range/raytrace_range` 已回默认 3.0（不靠放大参数喂绿）。

**Support 服务原件**（`support_service_ramp.txt`，python 直调，避免 rosservice YAML 解析问题）：
- 正控：`poses=54`、`ok=true`、`map_id=ramp_scan10`、`map_version=2`
- 负控：`poses=0`、`ok=false`、`reason=E_PLAN_GOAL_INVALID`

**仍非本包**：`costmap_2d::ObstacleLayer` 自身不校验未来戳（源码不在库）；宿主守卫是本包的补齐，若其他消费方直连该层，仍需各自入口校验。

## 20. 十二轮 L1 阻断闭合（唯一口径，替代 §19 草案）

> **记录事故**：`f2df9bd0` 曾把本文件写成 0 字节（清单里落成空件哈希）。已从 `8e725ce3` 恢复全文并补齐本节；空哈希已重算。

| 阻断 | 处置 | 原件读数 |
|---|---|---|
| B1 NOTES 空件 | 从 `8e725ce3` 恢复 294 行，本文件即现行版 | 本节 |
| B2 未来戳注入点超出 obstacle_range | 选点同时约束 `dist(legit)>1.0` 且 `dist(原点)<2.5` | `future_point_precondition={dist_to_legit:1.067, dist_to_origin:1.68, obstacle_range:3.0}`（Navfn 1.089/1.491） |
| B3 注入点坐标系混用 | `publish_scan` 显式把 map 坐标扣 `(0.7,0.7)` 转 base 系 | **`marker_cost=100`（LETHAL）**，两插件 |
| B4 二进制不可绑 | `planar_binary_sha256.txt` 记 `sha256sum <path>` 原命令与 rc；`planar_guard_cmake.rc`/`planar_guard_make.rc`=0 | `42615bea…` |
| B5 只给布尔 | 落 `path_lengths` 与逐点 `max_delta` | baseline55/blocked61/legit62；`future_vs_legit=0.0`（长度相等逐点零偏差） |
| B6 无 rc | 新增两个 `.rc` | 均 0 |
| B7 Support 源码未入清单 | `ros_node.py`、`support_planner.py` 入 `HASHES.tsv` | 见清单 |
| B8 正控混入 negatives | 正控移入 `positive_controls` | `positive_controls=['legit_stamp_changes_path']` |

**边界登记（此前缺失，现入册）**：
1. `r3_map_probe` 在 `r3_map` 的平移恒为 `(0.7,0.7)`；观测点若按 map 坐标直发、frame 用 base，会整体偏 0.7 m（本批已修）。
2. `obstacle_range=3.0`：注入点距原点必须 <3.0 m 才可能被标记，否则"未拒绝"与"未达范围"不可区分。
3. 路径点数随重规划变化，`len` 不等时逐点偏差记为 `None`（不可比），改用长度差 + `future_vs_legit=0.0` 作判据。
4. `marker_cost` 只有在坐标换算正确后才有意义；此前恒 0 是口径错，不是"标记无效"。

**结论**：2.4 的四项（障碍消费/断流保留/错 frame 忽略/未来戳拒绝）在正确坐标系与可判伪选点下全部成立。

## 21. G1/G4 闭合（十三轮后）

| 项 | 处置 | 读数 |
|---|---|---|
| G1 守卫丢弃不可观测 | 宿主观测守卫新增 `~guard_stats`（`std_msgs/String`），四种计数每次变化即发布 | 实测 `{"forwarded":19,"future":1,"stale":0,"invalid":0}`（两插件一致）——**未来戳确实被入口丢弃 1 条**，不再靠反推 |
| G4 `far_node.py` 未入清单 | 已入 `HASHES.tsv` | 见清单 |
| G4 附：二进制换代 | 守卫版重建 `/tmp/planar_devel3`，`planar_binary_sha256.txt` 已更新命令/路径/rc | 文件内 |

**未闭（跨轮，R3-01 整包 done 的前置）**：R1 实采坡道 `b01↔b12` 3.6 m 空洞、R2 FAR 目标层未消费（Assembly 未按能力拒绝）、`reached` 字段缺失（转 R3-02）。

## 切片 2：三位置融合连续支撑源与真实 A*（2026-12-03）

**多位置采集**（每处 20 帧，`cloud_to_pcd --frames 20 --transform`，显式 rslidar→map）：

| spawn | map<-rslidar | 点数 | PCD |
|---|---|---|---|
| (-4.8, 0, 0.7) | t=(-4.838,-0.001,0.458), rpy=(0,12.60,-0.02) | 297325 | `ramp_multi_x48.pcd` |
| (-3.6, 0, 0.9) | t=(-3.790,0,0.619), rpy=(0,4.99,0) | 218894 | `ramp_multi_x36.pcd` |
| (-2.6, 0, 0.9) | t=(-2.704,0,0.810), rpy=(0,5.01,0) | 176269 | `ramp_scan10_multi.pcd` |

- 三份 `map<-rslidar` 平移与 spawn 一致 ⇒ LIO map 原点即 world，可直接融合（不是各自 map 拼贴）。
- 融合 692488 点，`--mode band --band-m 0.35` 生成 **15 段**：`b05(x -4.3..-3.9, z 0.126) … b19(x 0.6..1.0, z 0.731)`，**逐段相邻、无空洞**（此前单位置只有 9 段、b01↔b12 空 3.45 m）。

**真实 A*（`ramp_astar.json`）**

| 项 | 读数 |
|---|---|
| start / goal | b05 中心 / b19 中心 |
| points | **63** |
| transitions | **16** |
| 高差 | **0.6045 m** |
| 逐点 z == 面 z_reference | **True** |
| 逐点在合法 cells | **True** |
| 段序列 | b05→b06→…→b19 连续 |

**负控（`ramp_astar_negatives.json`）**：start 跨层 +0.30、goal 跨层 +0.25、start/goal 越界 —— 四项全部 `E_PLAN_GOAL_INVALID`（"no measured support within 0.10 m" / "不在任何支撑面足迹内"）。

**边界**：band 模式每 XY 格取最低点，图上不存在 z=0 的"坡下地面"面，因此路线不可能从坡下穿过；这是数据结构保证，不是判据放宽。地图登记 `ramp_scan10 v2`（三源版 sha `0051380e…`；早期单源版 `7f19f690…` **superseded**）。

## 切片 3：2D GlobalPlanner/Navfn 独立宿主（C 项，`planar_host.txt`）

**构建**：容器 catkin 未纳入该包（`build/navigation/...` 不存在），改独立构建：
`cmake ws/src/navigation/planning/global/planar -DCMAKE_PREFIX_PATH=/opt/ros/noetic -DCATKIN_DEVEL_PREFIX=/tmp/pd && make -j4`
→ `CMAKE_RC=0 / MAKE_RC=0 / 0 error`，产物 `/tmp/pd/lib/navigation_global_planar/planar_planner_node`。

**真实运行**（`r3_planar_probe.py`，独立 roscore）：

| 插件 | exit | 路径点 | 负控 |
|---|---|---|---|
| global_planner/GlobalPlanner | 0 | 55 | 10 |
| navfn/NavfnROS | 0 | 53 | 11 |

负控覆盖：`nonplanar`、`wrong_frame`、`occupied_goal`、`unknown_goal`、`unsupported_tolerance`、`static_map_replaced_closed`、`difference`（Navfn 多 `underinflated_navfn_footprint_blocked`）、动态层四项（`future_stamp_rejected`、`dynamic_obstacle_changes_path`、`stream_loss_keeps_marking`、`wrong_frame_scan_ignored`）。

**边界**：该宿主不经 move_base/MBF，Costmap 由宿主独占 `updateMap()`；构建债已登记（容器 catkin 未收该包）。

## 切片 4：B 项契约与 FAR 边界（`far_replay_nist.txt`）

**Route / WaypointStream 原生契约（B）**

- `route_contract.py`：`v9.waypoint_stream/1` 类型、`reference_identity` 绑定 mission/revision/generation；FAR 产 `waypoint_stream`，Support 产完整 Route。
- `local_planner/ros_node.py`：`REFERENCE_TYPES = ('path','waypoint_stream','trajectory','none')`，按类型分流消费。
- `docs/contracts/{planning_contracts.md,task_lifecycle.md}` 已写死语义：`waypoint_stream` 与 `path` 的到达判据不同（前者按段推进）。
- planner **146 OK**（含原生参考契约用例）。

**BT 解耦回归修正**：`test_T19_transient_list_matches_bt_console` 原断言"判定函数体内逐字包含算法码"，与 2.3 的装配声明化冲突。判据改为①判定函数只查装配集合②默认集合仍覆盖 FAR 的 transient 码（默认可被 `~transient_plan_reasons` 覆盖，但不得缺失）。**不是放宽**：缺失仍红。

**FAR 能力边界（真实运行复核，`far_replay_nist.txt`）**

| 项 | 读数 |
|---|---|
| 请求目标 | `(-0.85,-0.35, z=0.513317)` |
| 实收 tagged 航点 | `z=0.1163`（=起点层） |
| 计数 | atomic 22 / path 1 / status 7 / tagged 1 |
| 终态码 | `E_FAR_CANCEL_UNACKED`、`E_FAR_TERRAIN`（tf `far_waypoint_stale` 查不到 target_frame） |

- 结论：FAR 原生是**滚动航点流**（在机器人邻域出点），不承诺"跨层到达目标层"；要求它像 Support 那样给完整 Route 是错误期待。
- 处置：`far_node` 已加 `goal_layer_matched/goal_z/waypoint_z` 如实报告；跨层任务由 Assembly 按 `goal_layer_selection` 能力拒绝（`E_COMP_GOAL_LAYER`，composer 19 OK）。**不伪造 FAR 能力。**
- `E_FAR_TERRAIN` 的 `target_frame does not exist` 是 FAR 自身 tf 依赖缺失，属 FAR 兼容装配问题，登记为遗留（不在本包改 FAR 核心）。

**回归**：framework **493 OK**、planner **146 OK**。

## 切片 5：L1 阻断整改（B1–B4）

| 阻断 | 整改 | 原件 |
|---|---|---|
| B1「146 OK」无原件 | 在 `e8622d22` 与 `0dbe3f17` 两次重跑 planner 与 framework，原件头部写 `source=<SHA>`（最终版为 `0dbe3f17`） | 146 OK / 493 OK，rc=0 |
| B2 证据未绑定被审提交 | 两件原件头部现绑定 `source=0dbe3f17`（被审提交）；代码侧实测与 `e8622d22` 一致（该提交只含证据/笔记） | 同上 |
| B3 融合/A\* 不可复现、source 单源 | ①`scripts/verify/build_layered_support.py` 确在库（12981 B，git 跟踪）；②新增 `scripts/verify/ramp_astar_probe.py` 并入库；③融合图 `source.uri` 改为 `pcd+三份` 并逐份记 sha 前缀；④`ramp_capture_manifest.json` 升为三位置 692488 点口径（含各自 sha） | `ramp_capture_manifest.json`、`ramp_band/build_fused.txt` |
| B4 FAR 出口与装配 | ①`far_stack.launch` 显式传 `path_z_mode`；②`far_node` 默认改 `none`（仅显式 `fixed` 才平面化）；③D 项降级为"能力边界登记"，不计入通过；④`far_replay_m1.txt` 的 `result_associated=false`（assoc_diagnostic_fail 35→37、unnamed_results 35）登记为 FAR 关联遗留 | `far_node.py`、`far_stack.launch`、`far_replay_m1.txt` |

**A 项读数口径修正（L1 指出）**：
- `transitions=16` 中 **14 个是不同段界**，末尾 `b19→b18→b19` 是路径折返的 2 次回访；`sequence_contiguous=true` 指相邻段号差 ≤1。
- `height_span_m=0.604499` 是 **goal−start** 的口径（0.730710−0.126211），不是路径极值差（0.732275−0.126211=0.606064）。
- z 序列 0.126→0.732（b17 峰值 0.732275），b16/b17/b18/b19 为 0.732273/0.732275/0.732271/0.730710，末段有 1.6 mm 回落，**近单调而非严格单调**（step ≤1.6 mm，不影响跨段可达性）。

**D 项结论（不冒充通过）**：FAR 原生是滚动航点流，目标层不消费；跨层任务由 composer `E_COMP_GOAL_LAYER` 拒绝。R3-01 的 D 出口按"能力边界 + Assembly 拒绝"计，**不按"FAR 多层路径通过"计**。

## 切片 6：二轮 L1 阻断 R1–R3 整改

| 阻断 | 整改 |
|---|---|
| R1 证据里的融合图是单源旧字节 | 用 `--mode band` 在 `e8622d22` 重建三源版（`0dbe3f17` 未改代码）并**重新归档**到 `ramp_band/ramp_scan10_v2_fused.json`；现 `source.uri = pcd+<三份>?...sources=<name>@<sha12>,...`，文件 sha = `0051380e…`，与 `ramp_astar.json` 的 `map.sha256` 一致。旧的 `7f19f690…` **superseded**，不再作有效原件。 |
| R2 被 A* 读取的地图未按字节归档 | 同上：证据副本与 live 文件 sha 完全相同（`0051380e…`），已入 `SHA256SUMS`/`HASHES`。 |
| R3 回归原件是摘录 | `planner_tests.txt`（2344 B）与 `framework_tests.txt`（1887 B）改为**全量 stdout**：含 `source=`、`cmd=`、进度点、分隔行、`Ran N tests`、`OK`、`rc=0`。 |

**判据未变**：0.10 关联窗、1e-6 平票、0.25 到达、obstacle_range 3.0、min_clearance 0.05 全部保持。

## 切片 7：三轮 L1 阻断 B-1~B-4 整改

- **B-1**：`planner_tests.txt` / `framework_tests.txt` 在**被审提交 `0dbe3f17` 上重跑**并整件覆盖，头部 `source=0dbe3f177b5091ad4447ce40b6e31888ac4ac018`；146 OK / 493 OK、`rc=0`。
- **B-2**：本文件 §5 两行改指 `0dbe3f17`，与原件一致。
- **B-3**：§2 的 `7f19f690…` 更正为 `0051380e…` 并注明旧值 superseded。
- **B-4**：单源 `ramp_band/ramp_scan10_v2_band.json`（176269 点 / 9 段，sha `48ac40…`）标为 **superseded**，仅作"单位置对照"，不是本切片有效原件。

**结论口径**：A/C 项通过；B 项契约通过；D 项按"能力边界 + Assembly 拒绝"登记，不按"FAR 多层路径通过"计。
