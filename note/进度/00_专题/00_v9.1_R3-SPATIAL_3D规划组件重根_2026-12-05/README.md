# R3-SPATIAL：3D 规划组件重根（support / far / local_native）

- 任务卡：T-20261205-16（qoder，generation 1）
- 迁移提交：`bfd489279946370f86c278ecd2c432ffb5bb0bfd`（R3-SPATIAL 重根，130 文件）
- 基线提交：`3266365b`（T-15 独立 L1 文档）
- 收口日期：2026-12-05

## 1. 目录重根结果

| 组件根（即 Catkin 包根） | 兼容包名 | 职责 |
| --- | --- | --- |
| `navigation/algorithms/planning/global/spatial/support/` | `lite3_global_planning` | 自研支撑面全局规划，输出 Route |
| `navigation/algorithms/planning/global/spatial/far/` | `lite3_global_far` | FAR 项目侧适配与启动资源，输出 WaypointStream |
| `navigation/algorithms/planning/local/spatial/local_native/` | `lite3_local_planning` | 原生三维局部规划（跟踪由 `navigation/algorithms/tracking/` 提供） |

- 三个目录本身就是组件根，未再嵌套 `lite3_*_planning/`。
- 旧聚合目录 `navigation/algorithms/planning/global/lite3_global_planning/` 与
  `navigation/algorithms/planning/local/lite3_local_planning/` 在工作树与 HEAD 中均不存在
  （`git ls-tree -d HEAD` 无输出；`r3spatial_tree.txt` 含 ABSENT 标记）。
- 迁移映射由 `git diff --find-renames=50% bfd48927^ bfd48927 -- navigation/algorithms/planning`
  复核：57 项 R100，其余为加包名/import 同步的 R064–R099，另 4 项为 far 新增 `CMakeLists.txt`、
  `README.md`、`package.xml` 与目录结构。文件级迁移明细见 `r3spatial_tree.txt`。
- Support 的 `package.xml` 仅声明 rospy/std_msgs/nav_msgs/geometry_msgs/sensor_msgs/visualization_msgs/
  tf2_ros/actionlib/numpy 等运行依赖，不含 `lite3_global_far`；`tooling/build/profiles.json` 中三包
  独立成项，构建/运行 Support 可省去 FAR 依赖。

## 2. 同步的构建、Manifest、launch 引用

- `tooling/build/profiles.json`：`lite3_global_planning`、`lite3_global_far`、`lite3_local_planning`
  三项独立条目，源路径指向新组件根。
- Manifest：`manifest_global_far.json` 的 `package` 为 `lite3_global_far`；`manifest_global3d_topic.json`、
  `manifest_local_native.json`、`manifest_local_native_raw.json`、`manifest_path_goal3d.json` 均引用
  `lite3_global_planning` / `lite3_local_planning` 兼容包名。
- launch：`far/launch/far_stack.launch` 内自研节点 `pkg="lite3_global_far" type="run_global_far.py"`，
  并保留第三方 `far_planner` 节点；该 launch 已随包安装到
  `install/share/lite3_global_far/launch/far_stack.launch`（见安装树）。

## 3. FAR WaypointStream 输出缺口修复

迁移前的原子入口 `on_waypoint_tagged` 只发布 `/global_path`/gait path/task，未发布 Manifest 声明的
`/v8/local/waypoint_stream`（仅旧版 `on_waypoint` 发布）。本次在原子结果发布处补齐
`state.waypoint_reference(...)` 的 `v9.waypoint_stream/1` 输出（`far_node.py` +4 行），
使"唯一结果入口"完整兑现声明输出。安装态探针已实测收到 schema/流字段齐全的 WaypointStream。

## 4. 主机单元回归（迁移后源码）

| 套件 | 命令范围 | 读数 | 日志 |
| --- | --- | --- | --- |
| Support 专属 | support/tests | `Ran 73 tests ... OK` | `r3spatial_support_unittest.log` |
| FAR 专属 | far/tests | `Ran 73 tests ... OK (skipped=1)` | `r3spatial_far_unittest.log` |
| local.pose_mux 子套件 | catalog 判定范围 | `Ran 85 tests ... OK` | `r3spatial_local_native_unittest.log` |
| verification catalog | 全量 | `Ran 33 tests ... OK` | `r3spatial_catalog_unittest.log` |
| `verify local_planning` CLI | 6 套件 | 合计 247 tests；4 PASS + 2 已知红 FAIL（`local.execution_known_red` 27 tests 报 3 errors、`local.pose_mux` 85 tests 实跑 rc=0 但按登记仍记 FAIL） | `r3spatial_local_planning_cli.log` |

## 5. 正式构建与安装代际

- 构建命令：`docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64
  --environment-sha256 3ea6015f...`，`BUILD_RC=0`（`r3spatial_build.log`）。
- 代际 build_key：`94f1a7e7a2074a595b52b4d131588677e32592ab4b23e66109c9b7de25bf6d72`
- 身份文件 sha256：`5636bb4afe96693ab7c40d6774d40dbfc4a660106981d9e45c46167eb8971fab`
  （`r3spatial_generation_identity.json`，内含 `package_sources_sha256=a9d033aa...`、
  `profiles_sha256=235ebabb...`、`builder_sha256=b2f42a4b...`）
- 安装就绪：`install.ready.json` sha256 `380db3de3cd47b2c075206ad5b73da209394f994345a09037ccb1b0c6629b3fa`
  （`r3spatial_install_ready.json`）。
- `identity.json` 中三包源路径与 manifest 摘要：
  - `lite3_global_planning` → `.../global/spatial/support/package.xml` `f338d7ff...`
  - `lite3_global_far` → `.../global/spatial/far/package.xml` `909cdc50...`
  - `lite3_local_planning` → `.../local/spatial/local_native/package.xml` `9a48a963...`
- 安装树（`r3spatial_install_tree.txt`，40 项）：三包 `install/lib/<pkg>/` 各含入口与模块闭包，
  `install/share/<pkg>/package.xml` 与 cmake 配置齐全，FAR launch 在位。

## 6. 无源码安装态运行验收

容器只挂载 `workspaces/`（只读）与 `/tmp`，不挂载仓库源码；source 该代际 `install/setup.bash`
后执行 `/tmp/installed_runtime_probe.py`，`PROBE_RC=0`，`ok=true`（`r3spatial_probe.json`，
sha256 `9270f7d90850dae642ecf57741cba6e4bd4141fc04ae0bfe714411f4aaf2acbd`）。

- 包解析：`rospkg` 三包路径均落在该代际 `install/share/<pkg>`；入口解析：
  - `lite3_global_planning` → `install/lib/lite3_global_planning/run_topic_node.py`
  - `lite3_global_far` → `install/lib/lite3_global_far/run_global_far.py`
  - `lite3_local_planning` → `install/lib/lite3_local_planning/run_local_ros_node.py`
- Support：`/global_path` 6 点，末点 `[3.45, 1.95, 0.6]`，frame `map`，status `ok=true`、
  `map_version=2`、`expansions=5`。
- FAR：`/global_path` 2 点，末点 `[3.5, 2.0, 0.6]`；`/v8/local/waypoint_stream` 为
  `v9.waypoint_stream/1`，`stream_id=m1-r1@415-823961`，`seq=1`，waypoints `[3.5, 2.0, 0.6]`，
  `end_state=running`。
- Local：`/v8/local/trajectory` `ok=true`、`reason=arrived`，4 点（3.0→3.5 m），
  `checker.ok=true` 且 `checked_points=4`，支撑关联 surface `mezz`、`map_version=2`。

运行时日志噪声说明（不影响判定）：
- FAR 启动时打印 `far_result_topic(/global_path) 与 path_topic 同名` 后停止结果订阅；这是迁移前
  既有配置语义，探针以 `/global_path` + WaypointStream 判定输出。
- Local 日志有启动瞬态 `localization lost > 0.80s`（探针预热前）；预热后任务被接受并输出轨迹。

## 7. 证据清单

`r3spatial_tree.txt`、`r3spatial_support_unittest.log`、`r3spatial_far_unittest.log`、
`r3spatial_local_native_unittest.log`、`r3spatial_catalog_unittest.log`、
`r3spatial_local_planning_cli.log`、`r3spatial_build.log`、`r3spatial_generation_identity.json`、
`r3spatial_install_ready.json`、`r3spatial_generation_sha256.txt`、`r3spatial_install_tree.txt`、
`r3spatial_probe.json`、`r3spatial_probe_support.log`、`r3spatial_probe_far.log`、
`r3spatial_probe_local.log`。

## 8. 复核状态

独立 L1 复核报告另件提交（`docs(verify)`），结论在该报告中给出；本文件不预判复核结论。
