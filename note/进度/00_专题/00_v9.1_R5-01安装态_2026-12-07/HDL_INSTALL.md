# R5-01 HDL nodelet 安装补装（2026-12-08）

- 任务：`T-20261208-04`；新安装代际 `ee805c1189…`（identity `fb36267d…`）。
- 问题来源：P4 HDL 安装态探针原始控制台
  `evidence_hdl_probe/hdl_first_probe_console.log` 报
  `nodelet_plugins.xml has no Root Element` 与
  `Failed to load nodelet [hdl_localization/...]`；安装树缺
  `share/hdl_localization/nodelet_plugins.xml`。同目录 `hdl_probe.out` 为该次
  探针的摘要输出（话题/频率/尾日志）。
- 约束：`hdl_localization` 属 vendored 第三方，源件保持字节不变；修复只在
  构建工具的安装后处理。

## 1. 根因与修法

- 根因：上游 `package.xml` 以 `<export><nodelet plugin="${prefix}/nodelet_plugins.xml"/>`
  声明插件 XML，但 CMakeLists 无对应 `install(FILES)`；catkin 安装后该文件缺失，
  pluginlib 解析失败。
- 修法：`scripts/build/target_workspace.py` 新增
  `backfill_declared_plugin_assets(prefix, source_view)`，在
  `materialize_external_symlinks` 之后执行：
  - 遍历 source view 顶层包目录（符号链接布局），解析 `package.xml`；
  - 仅对已安装 share 目录存在的包，复制 `export/nodelet` 声明的 XML；
  - 已存在非空目标不覆盖；零字节目标重拷；写
    `install/backfilled.plugin_assets.txt`（sha256 + 路径）。
- 单测：`scripts/build/test_target_workspace.py` 新增符号链接布局、幂等与零字节修复用例；
  **43 tests OK**。
- 真实包干跑：对 `navigation/vendored` 复制 `hdl_localization/nodelet_plugins.xml`
  sha256 `d31bcc59…`，manifest 一致。

## 2. 构建与安装结果

- 正式构建容器：`ros1-slam:noetic-sim-builder`（setuptools 69.5.1，6 GB）。
- 新代际：`ee805c1189edb19224090f6903dbff4b56559b289dbb1c85727a357b5c45a2ed`，
  identity `fb36267d…`，install 内 symlinks=0，rc=0。
- 安装树：`share/hdl_localization/nodelet_plugins.xml` 401 B，
  sha256 `d31bcc59…` 与源件一致；`backfilled.plugin_assets.txt` 记录同一条。
- 过程失败保留：
  - `build_aborted_oldcode.log` / `build_aborted_no_guard.log`：补装逻辑修正前中止；
  - `build_rglob_miss.log`：`Path.rglob` 不跟随包级符号链接，安装缺 XML；
  - `build_r4c_setuptools_fail.log`：非正式 runtime 镜像 setuptools 45.2 拒绝 public 包；
  - `build.log`：正式 builder 成功。

## 3. 安装态 HDL 探针

- 探针复跑姿势（容器 `ros1-slam-sim`，显式前缀；`<gen>`＝上述代际目录）：
  `docker exec -e NAV_INSTALL_PREFIX=<gen>/install ros1-slam-sim bash -lc
  'source "$NAV_INSTALL_PREFIX/setup.bash"; export ROS_MASTER_URI=...:11313;
  GAZEBO_MASTER_URI=...:11345; GAZEBO_PLUGIN_PATH="$NAV_INSTALL_PREFIX/lib:/opt/ros/noetic/lib";
  roslaunch lite3_bringup mode_sim_hdl.launch gui:=false'`。
- 代际实物抄录：`install.ready.json`、`identity.json`、`backfilled.plugin_assets.txt`、
  `install_hdl_nodelet_plugins.xml`（401 B，sha256 `d31bcc59…`）。

- `rospack plugins --attrib=plugin nodelet` 解析到安装树 XML
  （`…/ee805c11…/install/share/hdl_localization/nodelet_plugins.xml`）。
- `mode_sim_hdl.launch` 启动后无 plugin 加载错误，`/hdl_odom` 话题已注册
  （`hdl_probe2.out`）。
- **出流未证**：`hdl_probe3.out` 等待 180 s 无 `/hdl_odom` 消息；日志显示
  `Spawn service failed` 与 `m2_cmd_relay` 因 TF `base_link←rslidar` 不可得阻断 IMU。
  即本次失败在 Gazebo spawn/机器人 TF 前置，不再是 nodelet 安装问题。
- 退净：探针后残留进程 0、11311/11313/11345 监听 0（`teardown.txt`）。

## 4. 判定与阻塞

- **已修复并验证**：nodelet 插件 XML 随安装分发、pluginlib 能解析、
  Nodelet 类可加载。
- **未证**：HDL `/hdl_odom` 实际出流与 P4 HDL 组合；阻塞为 Gazebo spawn
  竞态/机器人 TF 未就绪（与本卡安装补装无关）。退出条件：spawn 成功、IMU/TF
  就绪后复跑同一探针并取得 `/hdl_odom` 频率。
- 不把“nodelet 可加载”记作 P4 通过；不构成真机许可。