# R4-07I-1 驱动组迁出 ws/src · 证据（2026-12-07）

- 任务卡：`T-20261207-62`；基线：`e08ab431`（R4-07I 裁决定稿）。
- 依据：`note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/裁决记录.md` §5.1/5.2。

## 1. 迁移与同字节判据

| 包 | 迁前 | 迁后 |
| --- | --- | --- |
| `lite3_drivers`（项目壳） | `ws/src/00_drivers/lite3_drivers` | `navigation/robots/drivers/lite3_drivers` |
| `livox_ros_driver2` | `ws/src/00_drivers/livox_ros_driver2` | `navigation/vendored/00_drivers/livox_ros_driver2` |
| `lslidar_driver` | `ws/src/00_drivers/lslidar_driver` | `navigation/vendored/00_drivers/lslidar_driver` |
| `lslidar_msgs` | `ws/src/00_drivers/lslidar_msgs` | `navigation/vendored/00_drivers/lslidar_msgs` |
| `message_transformer` | `ws/src/00_drivers/message_transformer` | `navigation/vendored/00_drivers/message_transformer` |

- 迁前受控文件 153 件（`pre_blobs.tsv`，`git ls-tree -r HEAD`）。
- 迁后 160 件（`post_blobs.tsv`，`git ls-files -s`）；逐件比对：
  **missing=[]、changed=[]**；新增仅 7 份登记文档（5 份各包 `PROVENANCE.md` + `navigation/vendored/README.md` + `00_drivers/README.md`）。
- 上游版本/许可/补丁清单见各包 `PROVENANCE.md`；未改写任何上游源码字节。

## 2. 构建发现与干净检出解析

- `tooling/build/profiles.json` 覆盖键改为
  `"navigation/vendored/00_drivers/livox_ros_driver2": "package_ROS1.xml"`（旧 `00_drivers/...` 键移除）。
- 宿主 `target_workspace.py plan`：`lite3` rc=0（30 包）、`x86_sim` rc=0（43 包）；
  迁后路径与清单见 `plan_moved_paths.txt`、`plan_lite3.json`、`plan_x86.json`。
- 干净检出（`git checkout-index -a` 物化暂存索引，无本地 `package.xml`、无顶层 `CMakeLists.txt` 链接）：
  两端 plan 均 rc=0；`livox_ros_driver2` 清单解析为 `package_ROS1.xml`（`plan_resolution.txt`）。
- `scripts/build/test_target_workspace.py`：36 tests OK。

## 3. 新代际构建与安装态探针

- 代际：`916f4e27aab94e537c01488f57e5f533bba1df63427bc7d5d7b0f5aad4f3ffdd`
  （`install.ready.json` identity_sha256 `08b757e43d399253dd356109cc7d2e65196b1ff70226dd25a6e8535270a0a1fb`）。
- 构建命令（builder 容器）：见 `build.log` 首部；结果 `BUILD_RC=0`（含 `make install`，`build_summary.txt`）。
- 仅挂安装树（无源码）探针（`install_probe.out`）：
  - `rospack find`：`lite3_drivers`、`livox_ros_driver2`、`message_transformer`、`nav_platform`、`nav_bt`
    全部落 `<install>/share/...`；
  - `lite3_bringup/launch/mode_mapping.launch` 存在；
  - `import nav_platform, local_motion` → `__file__` 均为 `<install>/lib/python3/dist-packages/...`。

## 4. 发现的既有安装布局缺陷（非本迁移引入，阻断 I-2 的无源码启动项）

- 现象：安装树 `share/livox_ros_driver2/launch_ROS1` 是**指向源码视图的符号链接**，落点越级、
  在宿主与容器内均不可解析；`roslaunch --files lite3_drivers 01_sensors.launch` 因
  `launch_ROS1/msg_MID360s.launch` 缺失而失败。
- 对照：旧代际 `44cfd73e…` 同样存在（链接指向旧 `ws/src/00_drivers/...`），见 `livox_install_symlink.txt`。
  根因在构建源的**覆盖包符号链接视图**（`prepare_view` 为带 `manifest_overrides` 的包生成逐入口符号链接），
  CMake `install(DIRECTORY launch_ROS1/ ...)` 把符号链接原样搬入安装树。
- 影响与处置：I-1 的迁移等价、解析与构建自身不受影响；但 I-2「无源码挂载核对扫描表/地图加载」
  需要该目录真实可解析。**需在 I-2 前增设构建工具修复片**（安装时对覆盖包目录物化/解引用），
  本卡不越界改 `scripts/build`。

## 5. 活跃引用同步（本卡差异清单）

- `tooling/build/profiles.json`（覆盖键）
- `scripts/verify/premap_check.sh`（lite3_drivers launch 路径）
- `scripts/verify/pyst_face.txt`（sim_adapter.py 路径）
- `navigation/platform/nav_platform/configs/lite3/{SENSOR_ODOMETRY_INVENTORY.md,GAIT_PARAM_CONTRACT.md,gait_param_contract.yaml.template,VENDOR_NAV_EVT_READINESS.md}`
- `ws/README.md`（分层表与包索引）
- 历史引用不追改：`scripts/verify/citation_known_pseudo_reds.tsv`（在册伪红登记，按 R426 裁定留证）。

## 6. 文件

```text
pre_blobs.tsv / post_blobs.tsv       迁前/迁后 blob 表
plan_lite3.json / plan_x86.json      宿主两端 plan 输出（含迁后路径与清单）
plan_moved_paths.txt                 迁后路径摘要
plan_resolution.txt                  干净检出解析读数
install_probe.out                    仅安装树探针（rospack/launch/import）
livox_install_symlink.txt            新旧代际 launch_ROS1 链接对照
build.log / build_summary.txt        新代际构建原始日志与 RC
```