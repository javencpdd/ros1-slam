# R4-07I-2 建图/定位迁出 + 数据面归位 + 安装物化 · 证据（2026-12-07）

- 任务卡：`T-20261207-63`；基线：`924b1d6c`；实现提交：`3df45407`（迁移/数据面/物化）、`854cc309`（指纹允许 data 面链接）、`332491bb`（失效链接经 source_view 解析）。
- 依据：`note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/裁决记录.md` §5.1 #2/#4a/#4b、§5.2。

## 1. 迁移与同字节

| 包 | 迁后位置 |
| --- | --- |
| `faster_lio`（含 thirdparty/livox_ros_driver、doc） | `navigation/vendored/10_slam/faster_lio` |
| `pcd2grid`（离线 PCD→2D 工具） | `navigation/algorithms/mapping/pcd2grid`（裁决 5.1 #2） |
| `fast_gicp`（含 Sophus、nvbio） | `navigation/vendored/20_localization/fast_gicp` |
| `hdl_global_localization` | `navigation/vendored/20_localization/hdl_global_localization` |
| `hdl_localization` | `navigation/vendored/20_localization/hdl_localization` |
| `ndt_omp` | `navigation/vendored/20_localization/ndt_omp` |

- 逐件比对（`blob_compare.txt`）：**3175=3175 件，同 blob 3174，改动 1**，缺 0。
  唯一改动＝`hdl_localization.launch` 增 `globalmap_pcd` 参数（显式指向数据面），已在 §3 登记；其余均为**同字节 git mv**。
- 新增登记件：各包 `PROVENANCE.md`、`navigation/vendored/{10_slam,20_localization}/README.md`、`data/third_party_profiles/README.md`、`data/maps/README.md`。

## 2. 数据面

- 六个扫描表实物：`data/third_party_profiles/*.csv`，合计 **152,841,025 B**（`data_sha256.txt`）；xacro/SDF 的型号文件名 `mid360-real-centr.csv` 未变。
- 地图实物：`data/maps/hdl_localization_map.pcd`（`a54b84b5…`）。
- 指针：`livox_laser_simulation/scan_mode` → `data/third_party_profiles`；`hdl_localization/data/map.pcd` → `data/maps/hdl_localization_map.pcd`（均相对链接，构建指纹吸收目标内容）。
- 加载顺序（插件源码 `livox_points_plugin.cpp:53-73`）：`LIVOX_LASER_SIM_SCAN_DIR` → 已安装包 `share/scan_mode` → `__FILE__` 回退。

## 3. 安装物化修复（I-1 遗留缺陷一并闭合）

- `scripts/build/target_workspace.py` 新增 `materialize_external_symlinks(prefix, source_view)`：安装后把指向前缀外的链接物化为真实副本；失效链接经 source-view 同名条目重解析；其余失效链接判错。`source_fingerprint` 允许指向仓库 `data/` 的包内链接并吸收目标内容。
- 单测：`scripts/build/test_target_workspace.py` **42 tests OK**（新增物化 4 例、指纹 2 例）。
- 新代际：`ba68e43a8030412f4317ba62f8ccb91e58241e90e9de86ad16ee91557ce3c3a5`
  （identity_sha256 `fd6a83b5…`），`BUILD_RC=0`（`build.log`）。
- 安装审计（`install_audit.txt`）：`symlinks_total=0`、`broken_links=0`；
  `scan_mode` 与 `launch_ROS1` 两处已物化（`materialized.symlinks.txt`）；六个 CSV 安装副本哈希与数据面逐一相同；
  `livox_ros_driver2/launch_ROS1/msg_MID360s.launch` 在位（I-1 README §4 的缺口已闭合）。

## 4. 实载探针（非源码路径依赖）

1. **扫描表**（`gazebo_plugin_probe.out`）：仅挂安装树 + 自包含 world，gzserver 实载插件：
   `load csv file name: <install>/share/livox_laser_simulation/scan_mode/mid360-real-centr.csv`，
   `data size:800000`（CSV 已解析）。安装副本哈希 `aa486c66…` 与数据面一致。
2. **地图**（`hdl_map_load_probe.out`）：`GlobalmapServerNodelet` 以
   `_globalmap_pcd:=/opt/ros1-slam/data/maps/hdl_localization_map.pcd` 启动，
   订阅 `/globalmap` 实收 **width=1,436,367 / frame=map**。
3. 仅安装树 rospack/导入：`faster_lio`、`hdl_localization`、`fast_gicp`、`ndt_omp`、
   `livox_laser_simulation` 全落 `install/share`；`nav_platform/local_motion` 落 dist-packages。

## 5. R5-01 基线对照（受影响计划）

容器 `V8_VERIFY_CONTAINER=1` full：
- `mapping`：PASS **9/9**（`verify_mapping_container_full.out`）
- `localization`：PASS **7/7**（`verify_localization_container_full.out`）
与迁移前 58/61 基线中的两项一致；其余计划未受本片影响，未重跑。

## 6. 迁移等价与既有行为缺口（分别登记）

- 等价：包实现同字节（除 1 处登记的 launch 参数）；两目标 plan rc=0；受影响 R5 计划全绿。
- 既有缺口（不在本卡修复）：
  1. `hdl_localization` 上游无 `install()` 规则（nodelet 库、launch、data 不进安装树）——地图实跑探针使用 generation devel 的节点库，地图本身直接读数据面；该缺口另行立项。
  2. 注册表 `provenance_core.json` 仍有 `v8.controller.teb_adapter`（TEB 退役后 manifest 已移除），
     `registry/test_registry.py` 因此 20/21（1 项 `E_PROV_UNKNOWN_ID`）。属既有红，未在本卡改。
  3. 插件 `Load()` 在无 `gazebo_ros_api` 初始化的裸 gzserver 中会在 CSV 解析后触发
     `ros::init()` FATAL；正常 launch 链不受影响（本探针只取 CSV 读路径证据）。

## 7. 活跃引用同步

`registry/data/{provenance_core.json,manifests/manifest_odometry_faster_lio.json,manifests/manifest_global_localization_hdl.json}`、
`configs/lite3/SENSOR_ODOMETRY_INVENTORY.md`、`lite3_localization/verify/v_fd_h_name_contract.sh`（GITDIRS/NODE）、
`lite3_slam/README.md`（pcd2grid 链接）、`ws/README.md`、`.gitignore`、`a6_ndt_recovery_live_smoke.py`。
FD-H 复核：`LC_ALL=C` 下 **PASS=8 FAIL=0 ABSENT=1**（活体面按设计未跑）。

## 8. 文件

```text
pre_blobs.tsv / post_blobs.tsv     迁前/迁后受控文件 blob 表
blob_compare.txt                   3175 件对照与唯一改动说明
data_sha256.txt                    数据面 6 CSV + map.pcd 哈希
plan_lite3.json / plan_x86.json    两端 plan（迁后路径）
plan_moved_paths.txt               plan 摘要
install_audit.txt                  代际/identity/链接审计/安装副本哈希
materialized 清单随 install_audit
build.log                          新代际构建原始日志（BUILD_RC=0）
gazebo_plugin_probe.out            插件实载扫描表
hdl_map_load_probe.out             HDL 实载数据面地图
verify_mapping_container_full.out / verify_localization_container_full.out
```