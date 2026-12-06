# R4-01B M2 独立仿真环境安装与 headless 验证（T-20261206-12）

> 基线：`db44c949`（2026-12-06）。性质：仿真环境安装面修复＋可复跑 headless 探针；不启 SLAM/规划/BT/在线 CAP。
> 依据：用户 R4-01 目标（M2 独立仿真环境）；07 号 Gazebo 架构 SIM-01/05/10；R4-01A 已验证场景资产。

## 1. 结论

**M2 独立仿真环境已验证**：在仅挂载仿真安装产物＋已安装公共依赖＋显式场景资产的隔离容器中（源码树与旧 `ws` 遮蔽），
headless 启动 M2 世界/载体/虚拟设备成功；同一次运行采集到 `/clock` 推进、`/livox/lidar` 与 `/rslidar_points`
约 10 Hz、`/livox/imu` 200 Hz、GT `/sim/odom_gt` 50 Hz 且 `gt_odom→gt_base` 可查；仅仿真节点在列；退出后端口与进程退净。

## 2. 修改（以独立启动实际缺件为准）

| 文件 | 改动 |
|---|---|
| `subprojects/simulation/ws/src/Mid360_simulation_plugin/livox_laser_simulation/CMakeLists.txt` | 新增 `install(TARGETS livox_laser_simulation)`、`install(DIRECTORY include/...)`、`install(DIRECTORY scan_mode ...)`——此前插件与扫描表只产在 devel，安装态缺件；移除硬编码 `libprotobuf.so.9` 链接（无直接 protobuf API 调用，符号经 Gazebo/PCL 传递满足；镜像为 .17/.23，版本钉死不可链接） |
| `.../livox_laser_simulation/src/livox_points_plugin.cpp` | CSV 解析改为**安装优先**：`LIVOX_LASER_SIM_SCAN_DIR` 环境覆盖 → `ros::package::getPath("livox_laser_simulation")/scan_mode` → 源码回退；缺表改 `ROS_ERROR` 明确报错并返回（原按编译期 `__FILE__` 找源树，安装态必缺） |
| `.../lite3_gazebo_sim/scripts/m2_env_probe.sh`（新） | 隔离前置检查（缺件逐条 `[MISSING]`）、端口/资源/插件/扫描表来源记录、headless 启动与数据采集、退净判定 |
| `.../lite3_gazebo_sim/scripts/m2_env_collect.py`（新） | `/clock`、`/livox/lidar`(CustomMsg)、`/rslidar_points`、`/livox/imu`、`/sim/odom_gt` 与 TF 采集；按**消息源时间戳**算频率、记录坐标系 |

两脚本经既有 `scripts/*.{py,sh}` 安装规则落 `install/lib/lite3_gazebo_sim/`，L1 可从安装产物直接复起。
`m2_gazebo.launch` 未改（已具备 `world`/`model_path`/GT 帧参数）。

## 3. 安装产物与来源

- 仿真安装：`subprojects/simulation/ws/install`（`VERSION=0.1.0`，容器内 `/opt/sim-install`）。
  干净重建：`rm -rf ws/{build,devel,install}` 后 `make build && make install`（`r4m2_build.log`；容器 `ros1-slam:noetic-sim`，仅 ROS Noetic，无 P1 源码/devel）。
- 公共已安装依赖：x86_sim 代际 `b196871f…` 的 `install`（容器内 `/opt/public-install`），提供 `lite3_drivers/sim_adapter.py` 等；
  不挂 Navigation 源码树、不挂 `ws` 旧 devel。
- 关键件 sha256（`install_identity.txt`）：`m1_world.world fb52d5e6…`、`lite3_planar.urdf.xacro a5834937…`、
  `liblite3_planar_drive.so a01ed0b2…`、`liblivox_laser_simulation.so d0e5d976…`、
  `mid360-real-centr.csv aa486c66…`、探针 `2d629530…`、采集器 `6aa7286a…`。

## 4. 隔离复跑配方（L1 可直接执行）

```bash
cd /home/jack/ysc-code/ros1-slam
mkdir -p /tmp/r4m2/empty_ws /tmp/r4m2/empty_nav   # 遮蔽卷（空目录）
EV="note/进度/00_专题/00_v9.1_R4-01B_M2独立仿真环境_2026-12-06"
G="workspaces/navigation/x86_sim/x86_64/b196871f15b9c537a65937909a27343d096edc4195534ef63d013d28ea4b6581/install"
docker run --rm --name r4m2-run \
  -e SIM_INSTALL_PREFIX=/opt/sim-install -e PUBLIC_INSTALL_PREFIX=/opt/public-install \
  -v "$PWD/subprojects/simulation/ws/install:/opt/sim-install:ro" \
  -v "$PWD/$G:/opt/public-install:ro" \
  -v /tmp/m2_run:/work \
  -v /tmp/r4m2/empty_ws:/opt/ros1-slam/ws \
  -v /tmp/r4m2/empty_nav:/opt/ros1-slam/navigation \
  ros1-slam:noetic-sim \
  bash -lc 'bash /opt/sim-install/lib/lite3_gazebo_sim/m2_env_probe.sh --out /work/rerun --duration 15'
```
> 运行输出挂 `/tmp/m2_run`（`mkdir -p` 即可），证据目录保持只读；遮蔽卷为两个空目录；探针断言
> `/opt/ros1-slam/ws/src` 不存在、`navigation` 为空。端口 11313/11345 为本窗专用。

## 5. 同一次 headless 运行读数（`run5_*`，duration=15 s）

| 项 | 读数 |
|---|---|
| 资源来源 | gzserver cmdline：`/opt/sim-install/share/lite3_gazebo_sim/worlds/m1_world.world`；URDF sha `a5834937…` |
| 插件实载 | `/opt/sim-install/lib/liblite3_planar_drive.so`、`/opt/sim-install/lib/liblivox_laser_simulation.so`（`/proc/<gzserver>/maps`） |
| 激光扫描表 | `ROS_INFO load csv file name:/opt/sim-install/share/livox_laser_simulation/scan_mode/mid360-real-centr.csv`，sha `aa486c66…` |
| 世界模型 | `get_world_properties` 模型含 `lite3_planar`（另有地面/围栏/obstacles），`success=True` |
| `/clock` | 5605 帧，stamp 3.783→10.635（推进），源时间戳率 ~818 Hz（Gazebo 时钟节拍） |
| `/livox/lidar`（CustomMsg） | 69 帧，**9.99 Hz**（源 stamp），frame `rslidar` |
| `/rslidar_points`（PointCloud2） | 68 帧，**9.99 Hz**（源 stamp），frame `rslidar`（sim_adapter 转换） |
| `/livox/imu` | 1369 帧，**200.0 Hz**（源 stamp），frame `rslidar` |
| GT | `/sim/odom_gt` 342 帧，**50.0 Hz**，`frame_id=gt_odom`、`child_frame_id=gt_base`；TF `gt_odom→gt_base` 可查 |
| 窗口 RTF | Δclock 6.852 s / 15.015 s wall ≈ **0.456** |
| 节点面 | 仅 `/gazebo /robot_state_publisher /rosout /sim_adapter`；无 SLAM/规划/BT/CAP |
| 退净 | 端口 11313/11345 已释放；相关进程 0（`run5_probe_result.txt`） |

缺件负控：以空前缀运行探针 → `[MISSING] SIM_INSTALL_PREFIX 未设置或缺少 setup.bash`、`NEG_RC=2`
（`r4m2_negative_missing.log`）；插件级负控（`LIVOX_LASER_SIM_SCAN_DIR` 指空目录）实测
`[ERROR] cannot get csv file! … (install scan_mode or set LIVOX_LASER_SIM_SCAN_DIR)`（`r4m2_plugin_missing_csv.log`）。
L1 两次独立复跑的 `/rslidar_points` 源时间戳频率为 8.81/8.30 Hz（施工 run5 为 9.99 Hz），均 ≥5 Hz 阈值；
波动归因于宿主负载/队列与 RTF 差异（D6），不改变“持续出帧”结论。

## 6. 回归与边界

- `cd subprojects/simulation && make test`：v8_simulation 17 项 OK、lite3_gazebo_sim 2 项 OK（`r4m2_make_test.log`）。
- 本窗只验仿真环境；0.15 m 正式到达、步态实际反馈、移动建图质量留给对应业务运行窗（不在此声称）。
- 场景复用：R4-01A 已验场景生成/一致性；M2 入口世界 `m1_world.world` 与 R4-01A 场景同属本安装 share，未改动场景内容。

## 7. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。

## 8. 独立 L1 复核

- 复核单元 `l1-r401b-r1`，session `1c6a0379-f4de-5e68-ad22-deaa07dbfeee`；被审提交
  `e22293d7f2f2ff8d3b77d26659b75c005a91db93`；报告 `L1_独立复核报告_e22293d7.md`（本轮收口提交入库）。
- 总评：PASS（0 阻断，D1–D7）。L1 按同一安装产物在隔离容器独立复跑两轮：rospack/遮蔽、世界/插件/CSV
  来源、clock、~10 Hz 云、200 Hz IMU、50 Hz GT 与 `gt_odom→gt_base`、退净均通过；缺件负控 rc=2；
  `make test` 17+2；证据索引 15/15。
- 接受 D1–D7：D1 配方输出改 `/tmp`；D2 负控日志补 `NEG_RC=2`；D3 protobuf 措辞订正；D4 sha 自断言
  留作后续增强（当前由 `install_identity.txt` 与 L1 人工核对）；D5 两个新脚本已 `+x`；D6 频率波动已登记；
  D7 插件级缺 CSV 负控已补跑并留日志。
