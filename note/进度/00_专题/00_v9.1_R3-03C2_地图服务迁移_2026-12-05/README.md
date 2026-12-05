# R3-03C2 地图服务族余量迁入 navigation/maps（navigation_maps_service）

> 2026-12-05 CST。卡片 T-20261205-14（gen=2，qoder，host=jack）。基线 HEAD `cd805a422fad4a377c7025815119191a7fc37b0b`。
> 三态口径：本目录读数均为实跑留存；未执行的项一律写明「未做」，不冒充 PASS。

## 1. 范围与授权

- 职责分界（用户 2026-12-05 目标第 3 条）：地图版本、查询、缓存、增量服务与地图节点归
  `navigation/maps/navigation_maps_service`；语义感知及支撑、障碍转换归
  `navigation/algorithms/perception/semantic`（R3-03D 已落地，提交 `d8778786`，L1 `cd805a42`）。
  本卡**不含**语义桥，工作稿中「语义桥写入 Maps」的表述以本分界为准纠正。
- 授权依据：用户目标（R3-03C 收口）＋`note/09` 第 9 节常设授权＋纯路径迁移扩围授权
  （T-20261205-05）；卡片 T-20261205-14 作用域白名单。
- 本卡为纯路径迁移 + 构建/消费者/测试入口同步 + `map_bundle` 夹具路径红态修复；
  无算法语义改动。

## 2. 迁移明细（12 模块 git mv）

源目录 `ws/src/80_algorithm/v8_algorithm/representation/` → 目标 `navigation/maps/navigation_maps_service/`。
逐文件 pre（HEAD blob）与 post（工作树）sha256 见 `sha256_inventory.txt`：**SAME 7 / DIFF 5**，
DIFF 均为 sys.path 头部改写（`parents[5]` → `parents[3]`，逐行 diff 见 `path_rewrite_diffs.diff`）。

| 模块 | 差异 | 说明 |
| --- | --- | --- |
| delta_map_node.py | DIFF | 头部 2 处 |
| map_bundle.py | DIFF | 头部 2 处 |
| map_node.py | DIFF | 头部 2 处（geometry 与 maps 目录解析） |
| map_router.py | DIFF | 头部 2 处 |
| open_data_import.py | DIFF | 头部 1 处 |
| map_cache.py / map_cache_node.py / map_delta_relay.py / map_merge_node.py / multi_map_node.py / occupancy_adapter.py / ros_map_codec.py | SAME | 字节一致 |

`map_service.py`（R3-03C 已迁入本目录）对迁移前旧路径 blob 复核：
`fa0517a6^:ws/src/80_algorithm/v8_algorithm/representation/map_service.py` 与工作树
sha256 同为 `a0816acb0efc30300deba6ddc7049d1c15f19d0cd72aabd5ad9a1b62ac9fd05c`（字节一致）。

## 3. 测试与冒烟随迁

- 8 个测试 `test_*.py` + 4 个 `*_smoke.py` 随迁至 `navigation/maps/navigation_maps_service/tests/`；
  差异仅为仓根相对路径改写（`parents[6]` → `parents[4]`；`nav_platform/src/...` →
  `nav_platform/contracts/...`），见 `sha256_inventory.txt` 与 `path_rewrite_diffs.diff`。
- 旧 `representation/tests/__init__.py` 删除；新 `tests/__init__.py` 为平铺 import 垫片
  （append 本目录到 `sys.path`，保留包内 discover 与目录内直跑两种跑法）。
- **map_bundle 红态修复**：`test_map_bundle.py` 原 `FIXTURE` 指向不存在的
  `nav_platform/src/fixtures/map_single_floor.json`（基线失败，非本迁移引入；实际文件在
  `nav_platform/contracts/fixtures/`）。本卡将夹具基准统一为 `parents[4]/'navigation/platform'`。

## 4. 包与构建接入

- `pyproject.toml`：dist 名 `navigation-maps-service` 0.2.0，`packages = []`，
  `py-modules = [map_service, map_bundle, map_cache, map_router, occupancy_adapter,
  open_data_import, ros_map_codec]`（7 个顶层纯 Python 模块）。
- `package.xml`（format 2）：`navigation_maps_service`，依赖 catkin/rospy/std_msgs/std_srvs/v8_msgs；
  geometry 由 dist-packages 提供（注释声明）。
- `CMakeLists.txt`：
  - `catkin_install_python(PROGRAMS delta_map_node.py map_cache_node.py map_delta_relay.py
    map_merge_node.py map_node.py multi_map_node.py DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})`；
  - `install(DIRECTORY .)` 发布兄弟模块闭包，排除 `tests/`、`test_*.py`、`__pycache__`、`*.pyc`、
    `CMakeLists.txt`、`package.xml`、`README*`、`pyproject.toml` **及 6 个入口脚本**——
    否则 0644 副本覆盖 `catkin_install_python` 的 0755，`roslib.packages.find_node` 可执行过滤为空
    （R3-03D 首轮实证，本卡按同规则规避）。
- `tooling/build/profiles.json`：`targets.x86_sim.roots` 追加 `navigation_maps_service`；
  `python_packages` 键 `map_service` 已在 R3-03C 注册指向本目录，未再改动。
- 分发表计划（`r303c2_plan.json`）：`navigation_maps_service: True`（manifest sha256
  `6e73c697…`）、`map_service` python 包 → 新目录、`cache_conflicts: []`。

## 5. 消费者改写

- 验证目录：`ws/src/navigation/verification/verification/catalog.py` 6 处 suite 入口
  （map_bundle / map_cache_delta / multi_map / open_data / occupancy 的 cwd 与 elevation_router 的 pythonpath）。
- 装配清单：4 份 manifests（delta_map_provider / map_cache_ros / map_delta_relay / map_merge_ros）
  `package` → `navigation_maps_service`、`type` → 顶层裸文件名；`package_index.json` 从
  `v8_algorithm.executables` 移除 4 个旧 representation 脚本，新增 `navigation_maps_service` 段
  （4 个可执行）。
- 框架测试/回归：`test_framework.py` types 期望、`test_runtime.py` rosrun 前缀、
  `regression/a3_runtime.py` map_node 路径、`framework/smokes/local_native_graph_smoke.py`
  delta_map_node 路径同步。
- 旧包：`ws/src/80_algorithm/v8_algorithm/CMakeLists.txt` 停止发布 `representation`；
  `representation/README.md` 重写为迁出指针（R3-03A/B/C2/D 归属 + 链接新 README）。
- 旧路径功能引用审计：除 `archive/`（冻结历史证据）外零残留；`representation/` 仅余
  `tests/test_terrain_s4.py` 与 README。

## 6. 回归读数（host）

| 项 | 读数 | 证据 |
| --- | --- | --- |
| map_service 两份测试 | `Ran 21 tests … OK`（21 ok） | `r303c2_map_service_21.log` |
| mapping 九套（迁移前基线） | FAIL：`PASS 8 / FAIL 1`，红项 `mapping.map_bundle` rc=1 | `r303c2_mapping_baseline.log` |
| mapping 九套（迁移后） | **PASS**：`PASS 9 / actual 9 / expected 9`，9 条记录全 rc=0 | `r303c2_mapping_after.log` |
| nav_platform framework | `Ran 59 tests … OK`（显式 PYTHONPATH 含 navigation_interfaces；catalog 宿主缺包属既有环境债） | `r303c2_framework_after.log` |
| 源码树导入探针 | 6 模块均解析到新源码目录，rc=0 | `source_import_probes.txt` |

## 7. 代际构建与安装验证

构建入口：一次性 builder 容器（`ros1-slam:noetic-sim-builder`；repo 只读挂载、workspaces 读写挂载）：
`docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f…`。
（运行时 `ros1-slam-sim` 容器对 workspaces 为只读挂载，容器内构建报 Errno 30，故不用于代际产出。）

| 项 | 读数 |
| --- | --- |
| build_key | `2e7ebcc7dd820e9d245bf132e2f9b821127029d07348bbd752cc3c0669003232` |
| environment_sha256 | `3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86` |
| package_sources_sha256 | `cbcca9711a7e91110090cbd2db957ff4cd7af4efd4443e8deac4f261aef81fe3` |
| profiles_sha256 | `083bdf196bc1fd828c867059cc6df641b3f9765e26a71903cafec17c8b4279ad` |
| install.ready.identity_sha256 | `2a05bb70d79f3b3de06fd938950a167cce450963382d2ad4a255bf24bd69ecb6` |
| install.ready.setup_sha256 | `42e35f97c20127488ca0b80af92e9711e37a5cadcd381e5a8b7968dba58864a9` |
| install.ready.python_inventory_sha256 | `2fb919e4b31e77e259695a0e30859253ee2755ea5ed7a88c336dcb867e2bc609` |
| identity.roots 含 navigation_maps_service | True（manifest sha256 `6e73c697…`） |
| BUILD_SH_RC / VERIFY_RC | 0 / 0 |
| 独立导入（容器内，无源码树：`navigation/` 与 `ws/src` 以空目录屏蔽后 `FALLBACK_FILES=0`） | 7 模块全部 OK；`map_service.__file__` = `<GEN>/install/lib/python3/dist-packages/map_service.py`（7 模块同式） |
| roslib.packages.find_node('navigation_maps_service', 6 入口) | 6/6 命中 `<GEN>/install/lib/navigation_maps_service/<node>.py`（FINDNODE_RC=0） |
| rospack find navigation_maps_service | `<GEN>/install/share/navigation_maps_service`（ROSPACK_RC=0） |
| 入口执行位 | EXEC_OK ×6（delta_map_node / map_cache_node / map_delta_relay / map_merge_node / map_node / multi_map_node） |
| 字节一致 | 7 个 py-module 的 src=lib=dist sha256 三者一致（`r303c2_install_tree_sha.txt`） |

探针环境说明：首轮探针因 `set -u` 与 ROS setup 冲突、以及误寻代际根 `setup.bash`（实际在
`install/setup.bash`）而中断，日志保留为 `r303c2_build_markers_attempt1_envfix.txt`；
修正后读数见 `r303c2_build_markers.txt`。全部探针在一次性容器内完成，未改动代际。

## 8. 范围与扩围登记

- 卡片白名单：`navigation/maps`、`navigation/verification`、`navigation/platform/nav_platform`、
  `navigation/algorithms/common/geometry`、`ws/src/80_algorithm/v8_algorithm`、
  `tooling/build/profiles.json`、`subprojects/simulation`、`note/进度/00_专题`。
- 实际改动面（提交 57 文件：43 项代码/元数据改动 + 14 份证据文件）：上述目录内的路径迁移、消费者同步、包元数据与证据；
  `subprojects/simulation` 无引用改动，未改。代际输出位于 `workspaces/`（root 所有，构建产物，不入库）。
- 扩围类型：纯路径迁移的构建引用与测试入口同步，按常设授权自主执行并在此登记精确范围。

## 9. 遗留与边界

- `map_bundle` 基线红态已在本卡修复（夹具目录错位）；修复后 mapping 九套全 PASS。
- 既有债（不在本卡范围，仅登记）：`navigation/README.md` 组件表未更新；R3-03D 观察到的
  `lite3_*` 入口 0644 复制问题未处理。
- 未做真机、未做 A3；CAP 在线禁用、`/home/ysc` 只读等红线未触碰。
- Notion 写回：仓库内无 Notion API/CLI 通道，本目录与 README 已按可同步结构落盘，待人工同步。

## 10. 证据文件清单

| 文件 | 内容 |
| --- | --- |
| sha256_inventory.txt | 24 文件 pre/post sha256（10 SAME / 14 路径改写） |
| path_rewrite_diffs.diff | 模块/测试/冒烟逐文件 diff 头 |
| r303c2_map_service_21.log | map_service 两份测试 21 项 |
| r303c2_mapping_baseline.log / r303c2_mapping_after.log | mapping 九套基线（8+1 红）与迁移后（9/9 PASS） |
| r303c2_framework_after.log | nav_platform framework 59 项 |
| source_import_probes.txt | 源码树导入链探针 |
| r303c2_plan.json | x86_sim 分发计划（包、python 包、缓存冲突） |
| build_full.log | 代际构建完整日志（BUILD_SH_RC=0） |
| r303c2_build_markers.txt | 安装态探针（verify/导入/find_node/rospack/ready/identity） |
| r303c2_build_markers_attempt1_envfix.txt | 首轮探针中断记录（set -u 与 setup 路径） |
| r303c2_nosource_container.txt | 无源码树容器探针（FALLBACK_FILES=0，7 模块 + find_node） |
| r303c2_install_tree_sha.txt | 入口执行位与 src=lib=dist sha256 |
