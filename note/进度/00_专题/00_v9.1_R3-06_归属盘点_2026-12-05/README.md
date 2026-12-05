# R3-06A 全组件归属盘点与阶段迁移完整性矩阵（2026-12-05）

任务卡：`T-20261205-18`（plan_id `R3-06A`），基线 `e6b073e0`。
性质：**只读盘点**，不移动、不删除任何源码；本目录只落证据与矩阵。

## 0. 口径与判据

- 目标归属依据：`note/计划书v9.1/施工计划.md`、`note/计划书v9.1/23_v9.1任务队列.md`（任务卡 source_refs）。
- 实物判据：以 git HEAD 工作区为准，路径均相对仓库根 `/home/jack/ysc-code/ros1-slam`。
- 迁移"已收口"须同时满足：目标树源码存在 ＋ 该代际构建/安装探针通过 ＋ 独立 L1 PASS ＋ 任务卡 done；**只有代码不算收口**。
- 本盘点覆盖：50 个 Catkin 包、13 条 `python_packages` 映射、13 条 Manifest、全部旧目录残留。
- Notion 写回：本机无可用 Notion 连接器，本轮以仓库证据为唯一写回面，待工具可用后补登。

## 1. 目标树已落包（实物清单）

### 1.1 Catkin 包（13 个，`find` 实测）

| # | 目标根（包根即目录） | 包名 | 版本 |
|---|----------------------|------|------|
| 1 | `navigation/algorithms/mapping/lite3_slam` | lite3_slam | 0.1.0 |
| 2 | `navigation/algorithms/perception/semantic` | navigation_semantic | 0.1.0 |
| 3 | `navigation/algorithms/planning/global/spatial/far` | lite3_global_far | 0.1.0 |
| 4 | `navigation/algorithms/planning/global/spatial/support` | lite3_global_planning | 0.1.0 |
| 5 | `navigation/algorithms/planning/local/spatial/local_native` | lite3_local_planning | 0.1.0 |
| 6 | `navigation/algorithms/tracking/lite3_tracking` | lite3_tracking | 0.1.0 |
| 7 | `navigation/maps/nav_maps` | nav_maps | 0.1.0 |
| 8 | `navigation/maps/navigation_maps_service` | navigation_maps_service | 0.2.0 |
| 9 | `navigation/platform/nav_bt` | nav_bt | 0.1.0 |
| 10 | `navigation/platform/nav_platform` | nav_platform | 0.1.0 |
| 11 | `navigation/robots/lite3_calibration` | lite3_calibration | 0.1.0 |
| 12 | `ws/src/navigation/planning/global/planar` | navigation_global_planar | 0.1.0 |
| 13 | `ws/src/navigation/safety` | navigation_safety | 0.1.0 |

### 1.2 Python 包映射（13 条，`tooling/build/profiles.json` 实测）

| 模块名 | 目标目录 |
|--------|----------|
| elevation | `navigation/algorithms/perception` |
| local_motion | `navigation/algorithms/common/local_motion` |
| map_service | `navigation/maps/navigation_maps_service` |
| nav_maps | `navigation/maps/nav_maps` |
| navigation_geometry | `navigation/algorithms/common/geometry` |
| navigation_interfaces | `navigation/interfaces` |
| navigation_localization | `navigation/algorithms/localization` |
| navigation_traversability | `navigation/algorithms/common/traversability` |
| pose_safety | `navigation/algorithms/common/pose_safety` |
| robots_capability | `navigation/robots/capability` |
| robots_gait | `navigation/robots/gait` |
| semantic_map | `navigation/algorithms/perception/semantic` |
| trajectory_validation | `navigation/algorithms/common/trajectory_validation` |

另有 `ws/src/navigation/verification`（pyproject，未列入 python_packages，由 verification catalog 直接以路径驱动），归属目标树 `navigation/verification` 尚未落位，见 G9。

## 2. 第三方与保留原位清单（不擅移）

| 位置 | 内容 | 处置 |
|------|------|------|
| `ws/src/00_drivers/` | lite3_drivers、livox/lslidar、message_transformer | 设备驱动保留原位（R3-06 不迁） |
| `ws/src/10_slam/faster_lio`（含 thirdparty/livox_ros_driver）、`pcd2grid` | 第三方 SLAM 原件 | 保留原位，Manifest 继续指向 |
| `ws/src/20_localization/fast_gicp`、`hdl_localization`、`hdl_global_localization`、`ndt_omp` | 第三方定位原件 | 保留原位；只迁项目侧适配（G7） |
| `ws/src/30_3rd/`（elevation_mapping、scan_planner 族、kindr 等） | 第三方算法原件 | 保留原位 |
| `ws/src/30_perception/libraries/`（kindr 族） | 第三方库 | 保留原位 |
| 外部 `ros1-slam-simulation/ws/src/lite3_gazebo_sim` 等 | 外部仿真仓 | 保留外部，不改 A6 边界 |
| apt：dwa/teb/global_planner/map_server | 系统包 | 继续由 apt 提供 |

## 3. 旧路径残留与缺口登记（G1–G10）

行数/文件数来自 `r306a_old_dir_counts.txt` 实测；消费方来自 `r306a_manifests.txt` 与 `r306a_references.txt`。

| 编号 | 旧路径（残留） | 实测事实 | 目标归属 | 当前消费方 | 退出条件 | 责任包 |
|------|----------------|----------|----------|------------|----------|--------|
| G1 | `ws/src/40_navigation/lite3_scan` | 81 文件（scan_arrival_monitor、scan_bt_bridge、cloud_ground_filter、segment 等） | `navigation/algorithms/tracking/lite3_scan`（SCAN 适配族） | `manifest_local_planner_lite3_scan.json`；`lite3_bringup/launch/scan_nav_real/sim.launch`、`scan_bt_nav.launch`；`deeprobotics_local_height_map/launch/height_map_mini.launch` | 源码+专属测试迁入；manifest/launch 改指向；构建安装探针验证入口与输出；旧目录退出业务源码 | R3-06B |
| G2 | `ws/src/60_safety/lite3_safety`、`ws/src/90_supervisor/lite3_supervisor` | 13 + 8 文件（safe_cmd_vel_mux.py、velocity_limit.py、health_monitor.py） | `ws/src/navigation/safety`（safety_core 已落 9 模块/9 测试，需并入适配层） | `manifest_safety_arbiter_lite3.json`；`lite3_bringup/launch/mode_*.launch` | 适配层并入并做等价性核验；manifest/launch 改指向；旧目录退役 | R3-06C |
| G3 | `ws/src/80_algorithm/v8_algorithm`（cmd3d_mux_node.py、kinematic3d_node.py 等，共 463 文件） | 含 256 个 json、local_planner、scripts | cmd3d_mux → `navigation/algorithms/common/local_motion`；kinematic3d → `navigation/algorithms/tracking` | `nav_platform/framework/fixtures/manifests/manifest_cmd3d_mux.json`、`manifest_carrier3d.json`、`test_node_entrypoints.py`、`test_graph_wiring.py`、`runtime.py`、`assembly/render.py` | 按职责拆分迁入；fixtures/manifest 改指向；构建安装探针；仅剩存档数据后退出业务源码 | R3-06D |
| G4 | `ws/src/80_algorithm/v8_algorithm`（calibration/、representation 残留） | calibration.py/calibration_data.py/flat2d/test_calibration.py；representation 仅 README+tests/test_terrain_s4.py | 标定 → `navigation/robots/lite3_calibration`；表示层残留先核等价再归 perception | `calibration/flat2d/*.launch`；`navigation/platform/nav_platform/framework/tests/test_stair_ahead.py` 等 | 等价性核验后迁入或退役；launch 改指向；不留孤儿 | R3-06I |
| G5 | `ws/src/90_platform/v8_msgs` | 7 文件（MapDelta/MapOp/SupportMap/SupportSurface/SurfaceEdge 等 msg） | `navigation/interfaces`（需增 Catkin msg 载体） | `nav_platform/package.xml`；10+ fixtures（graph/manifest）；`navigation_interfaces/type_registry.json` | 消息迁入并纳入构建；源码名/类型注册/fixtures 同步；安装态验证 | R3-06E |
| G6 | `ws/src/30_perception/lite3_perception` | 6 文件（w3_elevation_node.py 等） | `navigation/algorithms/perception` | 无 launch/manifest 消费者；但 `lite3_bringup/config/elevation_costmap.yaml` 注明由 w3_elevation_node 以 `~elevation/...` 私有命名空间读取（S1/S2 同批，缺一半件） | 等价性核验：迁入并保持配置命名空间契约，或按死代码退役；两者都须登记 | R3-06F |
| G7 | `ws/src/20_localization/lite3_localization`、`ws/src/90_platform/v8_ndt_odom` | 项目侧适配 + ndt_odom_node.cpp/ndt_score_probe.cpp | `navigation/algorithms/localization`（第三方 fast_gicp/hdl/ndt_omp 不动） | `manifest_global_localization_lite3.json`；`configs/lite3/graph_3d_lite3_bt.yaml`；`adapters/tests/a6_ndt_recovery_live_smoke.py`；`runtime_lab.py` | 适配源码迁入；manifest/config/测试入口改指向；构建安装探针 | R3-06G |
| G8 | `ws/src/50_task/pipeline_tracking` | 13 文件（Task.py/RobotCommander.py/MoveBase.action/TaskTransfer.py） | `navigation/platform`（任务执行适配） | `TaskTransfer.py` 引用 lite3_navigation；`lite3_bringup/launch` | 任务适配归 platform 后迁入；action 类型纳入构建；旧目录退役 | R3-06H |
| G9 | `ws/src/navigation/verification` | pyproject + catalog/CLI（33 测试） | 目标树 `navigation/verification`（施工计划"正式验收"归属） | `traversability.public` 等 catalog 套件按相对路径驱动 | 目录迁入目标树并同步 profiles/catalog 路径；CLI 与 catalog 测试复跑 | R3-06J |
| G10 | `ws/src/40_navigation/lite3_navigation`、`ws/src/80_algorithm/v8_algorithm/calibration/flat2d` | 27 文件 2D 栈（costmap/mbf/navfn/teb/dwa 配置与 launch）；flat2d launch | 2D 栈按计划 **R4-07 暂缓**，不迁 | `manifest_controller_teb_adapter.json`；`nav_bt/test`；`mode_*.launch` | R4-07 启动时整体处置；期间保持原位、不改写语义 | R4-07 |

### 3.1 已收口切片（复核基线，避免重复迁移）

| 切片 | 内容 | 收口提交/依据 |
|------|------|----------------|
| R3-01 | 全局平面规划 → `planning/global/planar` | `9734d461`（记忆：双探针通过、L1 复核） |
| R3-02 | 接口/注册族前置 | `f2e81f49`/`08391c7f` 系列（任务卡 done） |
| R3-03A | 公共几何 → `common/geometry` | `f4a9ae63`＋`6a96de2c` |
| R3-03B | 高程感知 → `perception/elevation` | `5185790e`（L1 PASS，报告 `b6a90379`） |
| R3-03C | 地图服务 → `maps/navigation_maps_service` | `fa0517a6`（L1 PASS，报告 `18b57240`） |
| R3-04A | `dad4aa6a`（任务卡 T-20261205-15 done） | — |
| R3-SPATIAL | Support/FAR/local_native 三根落位 | `bfd48927`（T-20261205-16 done） |
| R3-05A | 公共通行评估离线纯库 → `common/traversability` | `199b8b00`（L1 PASS，报告 `e6b073e0`） |

结论：**"三个 3D 规划组件迁入精确目录"目标已由 R3-SPATIAL 收口**；剩余缺口集中在适配层、消息、标定残留与 verification 目录（G1–G9），2D 栈按计划延后（G10）。

## 4. 暂留项（带依赖与退出条件）

| 暂留项 | 依赖 | 退出条件 | 当前处置 |
|--------|------|----------|----------|
| R3-05 在线通行防火墙 | OPN-03/原权限裁决（计划行 E 延后） | 裁决签发后按 R3-05 在线切片实施 | 禁止提前接入在线消费者 |
| Safety 最终授权 | L2 真人裁决 | 正式 A0/授权面签发 | 仅做离线契约与等价性，不代签 |
| 2D 调优（G10） | R4-07 | R4-07 启动 | 保持原位 |
| 第三方原件 | 无（纪律约束） | 不迁移、不改写 | 仅登记引用 |
| 外部仿真仓 | A6 单向流 | 外部仓自行升级 | 仓内只读引用 |
| Notion 写回 | 无连接器工具 | 工具可用后补登 | 仓库证据为准 |

## 5. 证据清单与复算命令

| 文件 | 行数 | sha256 |
|------|------|--------|
| `r306a_catkin_packages.txt` | 50 | `62512bc03692f1794e1b50d7b27d927ede619f94f3b7bc575d0e250bddebdddf` |
| `r306a_profiles_dump.txt` | 152 | `c66ece9c8cd51358f37a3ea940fb157896e79ba4005b3a35777c5a7b4fe759b3` |
| `r306a_manifests.txt` | 13 | `d111a25755579c5c7f5d168be9dda147f0fb647321d245b7a8bda99c659032bb` |
| `r306a_old_dir_counts.txt` | 42 | `44d0d347de572fe48e06557875b2a1f48911c40e9a39af7c41505639a08a503e` |
| `r306a_references.txt` | 119 | `181c484c407a9a6ecd21e992c7aec0c81aad70c204154f56d8a7f3a9fd303f65` |

复算：

```bash
# 1) Catkin 包清单（输出应与 r306a_catkin_packages.txt 逐字节一致）
cd /home/jack/ysc-code/ros1-slam && python3 - <<'PY'
import glob, xml.etree.ElementTree as ET
for p in sorted(glob.glob('ws/src/**/package.xml', recursive=True) + glob.glob('navigation/**/package.xml', recursive=True)):
    r = ET.parse(p).getroot()
    print('%s\t%s\t%s' % (r.findtext('name'), r.findtext('version'), p))
PY

# 2) profiles 映射（应含 13 条 python_packages、52 条 local_packages）
python3 - <<'PY'
import json
p = json.load(open('tooling/build/profiles.json'))
print(len(p['python_packages']), len(p['local_packages']))
print(json.dumps(p['python_packages'], indent=1, sort_keys=True))
PY

# 3) Manifest source 清单（registry 下 13 个 JSON，另含 README.md）
python3 - <<'PY'
import glob, json
rows = []
for p in glob.glob('navigation/platform/nav_platform/registry/data/manifests/*.json'):
    d = json.load(open(p))
    rows.append((d.get('id'), (d.get('source') or {}).get('uri') or '?'))
for mid, uri in sorted(rows):
    print('%s\t%s' % (mid, uri))
PY

# 4) 旧目录文件数
for d in ws/src/40_navigation/lite3_scan ws/src/60_safety/lite3_safety ws/src/90_supervisor/lite3_supervisor ws/src/80_algorithm/v8_algorithm ws/src/50_task/pipeline_tracking ws/src/90_platform/v8_msgs ws/src/90_platform/v8_ndt_odom; do
  echo "$d $(find "$d" -type f | wc -l)"; done
```

## 6. 下一批可自主接续的切片（按依赖已满足排序）

1. **R3-06B（G1）**：`lite3_scan` → `tracking/lite3_scan`，含 3 个 launch 与 1 个 manifest 改指向。
2. **R3-06C（G2）**：safety/supervisor 适配层并入 `navigation/safety`，先做等价性核验。
3. **R3-06D（G3）**：cmd3d_mux/kinematic3d 拆分迁入 `local_motion`/`tracking`，同步 nav_platform fixtures。
4. **R3-06E（G5）**：`v8_msgs` → `interfaces`，涉及构建载体与 type_registry。
5. **R3-06F/G/H/I/J**：perception 残留、localization 适配、pipeline、calibration、verification。

每片统一验收：目标源码＋专属测试迁入 → 旧路径退出业务源码 → profiles/manifest/launch 同步 → 一次性 builder 构建 RC=0 产生新代际 → 无源码挂载安装探针（入口＋输出）→ 证据目录 → 独立 L1 → `bridge.py done` 绑定被审提交。
