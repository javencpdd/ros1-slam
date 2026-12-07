# R5-01 Stage A 安装态冒烟（2026-12-08）

- 任务：`T-20261208-03`；安装代际 `10644a56…`（identity `e7662526…`）。
- 夹具：`subprojects/simulation/ws/src/lite3_gazebo_sim/verify/m2_smoke.sh`（本卡加
  `NAV_INSTALL_PREFIX` 安装分支）；判据 A0–A④ 与阈值一字未改。
- 运行容器：`ros1-slam-sim`（6 GB，Xvfb :99）；显式传入安装前缀，环境内
  `ROS_PACKAGE_PATH` 仅安装 share 与 ROS underlay。

## 1. 冒烟脚本安装模式

- `NAV_INSTALL_PREFIX` 非空时只 source 安装 `setup.bash`，不 source `ws/devel`、
  `sim_ws/devel`；`GAZEBO_PLUGIN_PATH` 首选安装 `lib`；开发模式旧口径不变。
- 运行头打印 MODE 与 `rospack` 解析：`lite3_gazebo_sim`、`lite3_bringup`、
  `lite3_slam`、`livox_laser_simulation` 均落安装 share。
- 实载指纹（`install_identity.txt`）：Gazebo 插件
  `liblite3_planar_drive.so` sha256 `71cc13b6…`；LIO 二进制 `run_mapping_online`
  `a8a832ac…`；LIO 配置 `faster_lio_outdoor.yaml` `b7caf5bd…`（与源码同 sha）；
  扫描 CSV `aa486c66…553`。

## 2. 实跑结果（`stagea_console_r2/r3.out`、`raw_run2/`、`raw_run3/`）

| 轮 | rc | A0 RTF | A① 点云 | A② IMU | A③ GT drift | A④ 飞点 | LIO 相对位移 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r2 | 1 | 0.441 | 10.0 Hz | 200.0 Hz | 0.496 ≤0.5 | **0.0223 ≥1%** | 14.665 m | FAIL |
| r3 | 1 | 0.436 | 10.0 Hz | 200.0 Hz | 0.487 ≤0.5 | **0.1023 ≥1%** | 79.425 m | FAIL |

- 两轮三相位 out/turn/back 均 done；A0–A③ PASS，唯一失败为 **A④ 飞点**。
- 同轮 `SMOKE_LIO lio_loop` 与 GT 回环差 14.169 / 78.938 m，即 LIO 轨迹发散；
  与 SCAN 正常工况登记的“里程计/规划发散”同族。
- 退净：两轮均零残留进程、11311/11312/11313/11345 零新增监听；样张
  `lite3.pcd` sha256 未变。
- 另三次环境尝试不计入判定：
  - 开发容器（1 GB）首跑：安装接线已证明（rospack/CSV/插件均落安装树），
    但 gzserver 被 cgroup OOM 杀死（exit 137，`oom_kill=1`，见 `oom_evidence.txt`）
    ⇒ 环境 INVALID。
  - `sim` 容器内 devel 模式与旧代际 `c2e0fac6…` 均因 `/rslidar_points` 未出停止；
    devel 面在该容器不可作为有效基线，旧代际缺扫描资源，均不构成对照结论。

## 3. 判定与阻塞

- **安装模式接线 PASS**：业务包、launch、Gazebo 插件、LIO 二进制、LIO 配置与
  扫描 CSV 全部从安装树解析/加载；未回退 devel/源码。
- **Stage A 验收 FAIL**：A④ 飞点两轮 2.23% / 10.23%，且 LIO 相对位移发散。
  不作 PASS，也不归因于安装资源缺陷。
- 阻塞：LIO/建图在仿真长走廊开环工况的发散；责任工作包＝算法/建图线
  （与 SCAN 正常工况同族），非 R5-01 安装接线。
- 退出条件：LIO 轨迹与 GT 回环一致、A④ <1% 可重复后，以同一安装代际复跑
  Stage A 并重取读数。

## 4. 诚实边界

- 仿真结果不构成真机许可；本卡未改判据、阈值或世界件。
- 首跑 OOM 与两次就绪失败如实保留，不并入通过串。