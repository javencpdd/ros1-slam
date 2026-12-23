# T-20261223-13：A 离线通行能力地图静态障碍编译与使用一致性

> 边界：仅 x86 仿真策略、离线编译/受控测试与场景派生物；真机与 ARM **NOT_RUN**；仅本地提交，不 push；未触碰既有无关改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）。保持 operator-confirmed Lite3 能力上限（12cm/15°/3cm、height 0.436、footprint 0.31×0.19、min_clearance 0.35）与 `lite3_x86_sim_policy.json` 既有仿真政策，未改任何能力数值或 safety 阈值。

## 1. 根因与遗漏点

- 失败场景 `upper_detour`（PCT + SCAN）：全局参考 16 点正确绕行（y=-2.1），但实际 Gazebo 轨迹穿过 `upper_detour_box`（X[-6,-5.5] Y[-3.4,-2.6] Z[1.1,2.0]；失败原件 `run-20261223-220658-7fab1c` 的 59 帧模型中心在箱体内）。
- 离线视图检查：`open.json` 的 11 个静态 obstacle（上层箱/柜/栏杆、地面柜/桌/柱等）**完全未被 builder / geometry_observation / compiler 消费**：
  - `builder.observation_from_support_geometry()` 仅遍历支撑面 cell，`overhead_clearance_m` 直接写入常量 `10.0`，不读 `support_map['obstacles']`；
  - `open.geometry_observation.json` 因此 `upper_floor` 的 (-30/-29,-17…-14) 8 格 `passable` 观测 `overhead_clearance_m=10.0`，`open.x86_sim.v1.json` 全 6000 格 passable（blocked=0），`content_sha256=ceab888e...`；
  - `map_v1.compile_view()` 也未将 `support_map.obstacles` 纳入静态评价，任意 clear 的 observation/PCD/live 数据都会把静态障碍格标为可通行。
- 运行 Route 的 `traversability.content_sha256=ceab888e...` 与旧视图一致，说明下游确实绑定了同一份不含静态障碍的视图；仅修某一个 planner 不能保证一致。

## 2. 实现

- `navigation/algorithms/common/traversability/navigation_traversability/map_v1.py`
  - 新增 `static_obstacle_clearance(support_map, surface, ix, iy, resolution)`：
    - 静态障碍盒与 cell 同一 map frame；按支撑面 cell **中心**半开区间 `[min, max)` 命中 XY（不按机器人半径/侧向余量做水平膨胀；机身水平扫掠仍由既有 `verify_route_path(..., radius=circumscribed_radius_m)` / 各 planner 统一执行，避免重复膨胀）；
    - 按支撑面 `z_reference` 判断垂直关系：`max_z <= z_reference` 的障碍位于该层下方，完全忽略（不误封障碍下方独立地层）；`max_z > z_reference` 的障碍计算地面到障碍底面的自由净空 `max(0, min_z - z_reference)`，障碍穿过/落入支撑层时为 0；
    - 校验障碍字段/数值/边界，异常 fail-closed。
  - `compile_view()` 对每个 supported cell 调用该 helper；若 cell 已有 observation 且存在静态障碍净空，则将有效 `overhead_clearance_m = min(observation 值, 静态障碍净空)` 后交给 `evaluate_cell()`；由既有能力判据 `height_m + min_clearance_m`（0.436+0.35=0.786m）决定 blocked；observation 缺失/unknown 的格保持 unknown（不改成 passable）；静态 blocked 在 `live.evaluate_live()` 中继续走 `static_blocked_locked`，live 心跳/观测无法覆盖开放。
  - 未改 `resolve_capability`/profile/policy 任何能力数值与 policy schema；未加水平膨胀。
- `navigation/algorithms/common/traversability/navigation_traversability/builder.py`
  - `observation_from_support_geometry()` 对每个 supported cell 调用 `static_obstacle_clearance()`，将 `overhead_clearance_m` 取 `min(explicit_clearance, 静态障碍净空)`；显式空高 net 仍要求 positive（缺省不默认可通行）；未知/未支持面行为不变。
- 派生物重新生成（`open.json` 原障碍几何未改）：
  - `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/maps/traversability/open.geometry_observation.json`（sha256 `968946ab...009ddc`）
  - `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/maps/traversability/open.x86_sim.v1.json`（view_id `tm-4d2486bb29e16a51`，content_sha256 `4d2486bb29e16a518a115069332e2324aebf4597d7ea1a44bb526707eefca647`，artifact sha256 `4752970e...ddcab6`，2372622 bytes）
  - `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/maps/traversability/views.json` 登记新 view_id/content_sha256/sha256/capability_version；`navigation/maps/nav_maps/tests/test_view_registry.py` 与 `subprojects/console/console/test_scenarios_api.py` 的精确绑定 ID 同步更新。
- 测试：
  - `navigation/algorithms/common/traversability/tests/test_map_v1.py` 新增 3 项 `StaticObstacleViewTests`：跨层静态障碍只封对应支撑层/不误封下层、垂直 0.7m 低顶被 `height+min_clearance=0.786` 拒绝而 0.9m 通过、无水平重复膨胀；builder 观测与 build_view 可重现、同一 XY 低层 clearance 反映障碍高度但保持 passable；live 可通行观测不能重开静态 blocked，unknown 保持 unknown；
  - `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/test_traversability_view.py` 改为由 `open.json` 重算 geometry_observation 并逐字节比对 OBS/VIEW；断言 `upper_detour_box` 8 格 blocked（`overhead_clearance_m=0`）且 ground_floor 同 8 格仍 passable（净空 1.1m）；新增扫掠正负控（直接穿箱路线 `verify_route_path` 失败、绕行 y=-2.1 路线通过）。

## 3. 验证结果

### 3.1 视图前后读数（`evidence/view_summary.json`）

| 项 | 修复前 | 修复后 |
| --- | --- | --- |
| view_id / content_sha256 | `tm-ceab888e5f5f1869` / `ceab888e...` | `tm-4d2486bb29e16a51` / `4d2486bb...` |
| summary cells | passable 6000 / blocked 0 / unknown 0 | passable 5778 / blocked 222 / unknown 0 |
| summary edges | passable 236 / blocked 0 / unknown 0 | 保持 236 / 0 / 0 |
| upper_floor 箱体 8 格 (-30/-29,-17…-14) | 全 passable=true，overhead_clearance_m=10.0 | 全 blocked，overhead_clearance_m=0，constraints=`overhead_clearance_m` |
| ground_floor 同 8 格 | passable=true，clearance=10.0 | **仍 passable=true**，clearance=1.1（不误封下层） |
| blocked 分布 | 0 | upper_floor 93（箱 8 + 柜 40 + 栏杆 45）、ground_floor 129（柜 60 + 桌 60 + 柱 9） |

- 视图重建可复现：`test_traversability_view.py` 由 `maps/open.json` 的声明几何+obstacles 重算 observation 与 view，逐字节等于盘上 `open.geometry_observation.json` 与 `open.x86_sim.v1.json`；`--verify` 通过。
- 静态障碍不被 live 覆盖：`StaticObstacleViewTests.test_live_observation_cannot_reopen_static_obstacle_or_open_unknown` 用全通行 live 观测仍得 `static_blocked_locked`，未知格仍 `unknown`。
- 无重复膨胀：blocked 集合严格等于障碍命中 cell（cell 中心 half-open），未额外按半径/侧向余量扩格；水平机身扫掠由视图路径校验与各 planner 既有半径判据承担。
- 分层不误封：静态障碍仅按 `z_reference` 与障碍垂直范围判断；`upper_detour_box` 在 upper_floor blocked、ground_floor 同 XY 保持 passable；障碍完全位于支撑面下方（`max_z<=z_reference`）对高层无影响（测试覆盖）。

### 3.2 自动化（宿主/`dev.py test`）

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability 全量 `tests/` | **113 tests OK**, rc=0（22.329 s；110 + 3 新静态障碍测） | `evidence/tests/traversability.txt` |
| `two_floor_nav/test_traversability_view.py` | **3 tests OK**, rc=0 | `evidence/tests/two_floor_view.txt` |
| platform `test_traversability_preflight.py` | **9 tests OK**, rc=0 | `evidence/tests/platform_traversability_preflight.txt` |
| nav_maps `test_views.py` + `test_view_registry.py` | **5 tests OK**, rc=0（新 view ID 精确解析） | `evidence/tests/nav_maps_views.txt` |
| Console `test_scenarios_api.py` + `test_console_tasks_api.py` | **18 tests OK**, rc=0（默认场景 API 新 view ID） | `evidence/tests/console_scenarios_tasks.txt` |
| `two_floor_nav/test_scene.py` | **18 tests OK**, rc=0 | `evidence/tests/two_floor_scene.txt` |
| 四组合离线 `two_floor_nav.py` upper_detour + view 绑定 | 4/4 `ok=true`（support/pct × local_native/scan_planner） | `evidence/offline_four_combos.txt` |
| Support/PCT 实际路由绑定新视图 | 两者 `traversability.view_id=tm-4d...`、`content_sha256=4d2486bb...` 与视图完全一致（support 18 点 / pct 16 点） | `evidence/planner_binding.txt` |

- 固定工作区构建：`python3 scripts/dev/dev.py build` rc=0；源码/安装副本 5 个文件 sha256 全一致（`map_v1.py`、`builder.py`、`open.geometry_observation.json`、`open.x86_sim.v1.json`、`views.json`，见 `evidence/runtime/install_hash_check.txt`）。
- 文档门禁基线（新 note 与 L1 报告暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有）/ 孤儿 85（既有 83 + 本专题 README 与 L1 报告 2 份未建入口）/ 戳失真 33（既有）/ 空件 0 / 同名 5 组（既有）；未修改既有基线。

## 4. 残余与边界

- 历史任务证据/文档中的旧 `tm-ceab...` 引用不回写（历史快照）；当前派生物、视图 registry、Console/平台绑定已更新；计划书 P8 补丁稿（`note/计划书v9.1/27_*`）不在本卡 scope，未改签批文，实现按现有 operator-declared 能力与 x86 仿真政策。
- 水平机身扫掠/运行时净空仍由 `verify_route_path(radius=circumscribed_radius_m)` 与各 planner 既有 obstacle/sweep 门控执行（A 不重复膨胀）；SCAN 参考路径短路径/转弯绕障与真实 B 样条执行在后续卡 `T-20261223-14`/`T-20261223-15` 处理；本卡仅保证共用视图静态判据与绑定。
- 真机与 ARM **NOT_RUN**；不 push；既有无关工作树改动未触碰。

## 5. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，复核对象提交 `b47e47bb`；复核单元 `independent-l1-subagent-T-20261223-13-r1`，会话 `review-T-20261223-13-r1`）：**PASS**（无阻断项）。独立核对作用域/ACL/无 note 可执行件、静态障碍编译按 z_reference 与 half-open cell 中心命中、无水平膨胀/下层不误封/unknown 保持/live 不可重开、畸形障碍 fail-closed、能力 profile/policy 未改；独立从 open.json 重建 observation/view 逐字节相同（view_id `tm-4d2486bb29e16a51`、content_sha `4d2486bb...`、artifact `4752970e...`），全图 6000 格 blocked 222/passable 5778/unknown 0，上层 8 格 blocked/地面同 XY 8 格 passable clearance 1.1；views.json 指纹、Support/PCT route 绑定、四组合离线、源码/安装 5 文件哈希与证据一致；独立重跑 traversability 113 / view 3 / platform 9 / nav_maps 5 / console 18 / scene 18 全 OK，docs 基线与证据一致。
- 非阻断观察（详见报告）：cell 仅有观测但缺 `overhead_clearance_m` 字段时静态净空补值可能改变旧 unknown(missing) 结果；畸形障碍 fail-closed 已实现但缺单测固化；install_hash_check 使用宿主 `/data/ros1-slam` 路径而容器内为 `/opt/ros1-slam`（哈希一致）；报告归档使 lint 孤儿/同名计数 +1；既有 default ACL 与历史旧 view_id 回写边界保持。
- 残余保持：水平机身扫掠仍由 `verify_route_path(radius=circumscribed_radius_m)` 与各 planner 既有门控执行，A 不重复膨胀；SCAN 参考路径短路径/转弯与真实 B 样条执行由 B/C 卡承接。
