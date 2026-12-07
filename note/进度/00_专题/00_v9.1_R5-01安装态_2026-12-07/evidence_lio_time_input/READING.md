# T-20261208-26 · sim_adapter 逐点 time 透传（run1）

- 时间：2026-12-08 06:23–06:25 CST；宿主/容器 `ros1-slam-sim`。
- 基线：`2babe13a`；改动只涉及
  `navigation/robots/drivers/lite3_drivers/scripts/sim_adapter.py`。
- 安装代际：`6e2319fcf370aca81cef98696e84c3859066987843aade03bee5f3beb7717163`，
  identity `45f517a7793a3eaa436e4d854b806cc3d1390e94793d3c68718b424064353078`；
  `install/lib/lite3_drivers/sim_adapter.py` sha256
  `8dd08f0a52519b034cea398df77c6cd15bd5a74182f53d219bd39de309623e02`，与源码同 sha。
- 构建：`r5-builder`，`PROFILE=sim bash docker/build.sh --workspaces-root
  /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f…`；`build_generation.rc=0`。

## 1. 变更口径（单变量）

- `fratopa Mid360` 的 `CustomMsg.points[i].offset_time` 是相对基准的纳秒值，插件按
  `5000 ns/点` 生成（0…0.1 s，源码 `livox_points_plugin.cpp:615`）。
- `sim_adapter.on_custommsg` 把它换算为秒写入内部 `time` 字段；`repack_cloud`
  将该值写入 `/rslidar_points` 的 `time`（float32@20）。`sensor_cloud` 模式没有逐点时间，
  保持 0。
- 未改 C16Handler、未改 Velodyne 路径、未改 launch/阈值；faster_lio 消费侧仍是
  `pointcloud_preprocess.cc:219` 的 `curvature=0.0f`。

## 2. selfcheck

`python3 sim_adapter.py --selfcheck` →
`|acc|误差峰值=0.0000 |w|峰值=0.000000 点云布局=True time透传=True zcut剔除=True → PASS`
（rc=0）。自检用 `0…0.1 s` 的合成逐点时间验证非零保序、零输入仍为 0。

## 3. Stage A 安装态实跑（代际 6e2319fc）

- `MODE=install`，四个 rospack 包均落该代际 install；`docker/sim.sh smoke stageA`。
- 采集：`lio_turn_capture.py`，294 帧（out 99/turn 52/back 88/post 55），
  `/rslidar_points` 的 `time` 字段逐帧统计：
  - **time_nonzero=0 的帧：0 / 294**；
  - 全场 `time_min` 最小 **0.005840 s**、`time_max` 最大 **0.094495 s**；
  - 逐帧跨度（`time_max-time_min`）中位 **0.0656 s**，min 0.0487 s、max 0.0873 s；
    首尾点被 `min_range=0.1` 等过滤，跨度不必等于 0.1 s。
- 同轮 Stage A 判据：`rc=1`、A④ **0.1220 FAIL**、`lio_loop=114.714 m`、
  `gt_loop=0.482 m`、IMU 200 Hz、点云 10 Hz。
- 判读：**输入侧 time 已从“全 0”变为真实逐点扫描时间**；但消费侧 C16Handler 仍把
  `curvature` 置 0，因此本轮 LIO 未改善、A④ 仍 FAIL，符合本卡“单变量、不碰消费侧”的边界。
- 退净：四口零新增监听、本跑派生零残留；样张 `lite3.pcd` 起前=退后
  （`raw_logs/exitclean.A.txt`、`pcd.sha256.*`）。`m1_world.world` 本跑未留前后 sha，
  不作“未变”声明。

## 4. 证据

- `run1/cloud_time.jsonl`：294 帧 time 字段 min/max/nonzero/phase；
- `run1/meta.json`、`run1/imu.jsonl`、`gt.jsonl`、`odom.jsonl`、`cmd.jsonl`；
- `run1_console.out`、`run1.rc`、`install_identity.txt`；
- `build_generation.log`/`.rc`、`build.log`（早期直装，未用于本结论）；
- `run1/raw_logs/`（m2 原始日志）。

## 5. 下一步边界

- C16Handler / 消费侧（含 Velodyne 路径评估）按裁定另开单卡，不和本卡合并。
- 本卡不声称 LIO 发散已解决；R5-01 出口仍按原判据。