# 2026-12-20 · 清理旧安装代际并中性化活跃环境变量命名

> 最新更新时间：2026-12-20 CST。任务 T-20261220-05。基线 HEAD `fd104a07`（T-20261220-04）。

## 范围与改动

### 1. 旧安装代际清理（宿主数据面，不入 Git）

- 目录 `/data/ros1-slam/workspaces/navigation/x86_sim/x86_64`：清理前 106 个 64 位 hex 安装代际目录、约 108 GB；按存活进程 `/proc` 引用与 Console 配置核对后只保留两个活跃代际：
  - `553e41ce76d1c4e8ee32adc007bdc7a50cbf4111b21a0dc88ab978fbf9bd192b`：`identity_sha256=70b89f90cc3c1a348deab23b8417e8a38bf21922ea190089839d69fded8c4ae0`，Console 进程 `HDL_INSTALL_PREFIX` / `FAR_SCAN_INSTALL_PREFIX` 与 R5 默认最新代际（2026-12-19 00:11）。
  - `d76385a555375dfd40fa94a9c3d32df0eb149d1beb0e832bd9a5c95f2873fb5a`：`ros1-slam-sim-viz`、`ros1-slam-sim`、`ros1-slam-dev` 的 `NAV_INSTALL_PREFIX` 与 `docker/.env` 所指（2026-12-18 02:15）。
- 删除其余 104 个 64 位 hex 代际目录，以及旧的 `linux-amd64-noetic/eb60a068c394a2566e811768a440e4b564b7b5f1b9a345317a8d04af2e440fdc`（仅余空父目录）。清理后 `x86_64` 仅余上述 2 个代际，占用约 2.5 GB。`/data/ros1-slam/ws` 为容器活跃绑定挂载，未触碰。
- 复验：`/api/r5/summary` 仅列 2 个代际且默认 `553e41ce76d1`；`/api/health` 返回 `{"ok": true, "sim_tools": 7}`；`docker ps` 5 个容器均为 Up（其中带 healthcheck 的 `ros1-slam-roscore`、`ros1-slam-rosbridge` 为 healthy，其余 3 个无 healthcheck）；`ros1-slam-sim-viz` 与 `ros1-slam-dev` 容器内 `source "$NAV_INSTALL_PREFIX/setup.bash"` 均成功。
- 说明：旧安装代际及历史 R5 运行结果由用户明确表示可重新测试；本次只删安装代际目录，未改历史 `note/`、`data/`、`archive/` 证据文件。

### 2. 活跃 `V8_*` 环境变量与控制台通用名中性化

- 在 T-20261220-05 作用域内修改 49 个已跟踪文件（另加本记录），将活跃 `V8_*` 环境变量统一改为中性名：

| 原变量 | 新变量 |
| --- | --- |
| `V8_REPO_ROOT` | `ROS1_SLAM_ROOT` |
| `V8_CONTAINER_ROOT` | `ROS1_SLAM_CONTAINER_ROOT` |
| `V8_CONSOLE_DATA` | `ROS1_SLAM_CONSOLE_DATA` |
| `V8_CONSOLE_RUN` | `ROS1_SLAM_CONSOLE_RUN` |
| `V8_CONSOLE_ROOT` | `CONSOLE_ROOT` |
| `V8_RUN_RECORDS_DIR` | `ROS1_SLAM_CONSOLE_RUNS_DIR` |
| `V8_FOXGLOVE_DIR` | `ROS1_SLAM_FOXGLOVE_DIR` |
| `V8_R5_WORKSPACES_ROOT` | `WORKSPACES_ROOT` |
| `V8_P4_HDL_INSTALL_PREFIX` | `HDL_INSTALL_PREFIX` |
| `V8_FAR_SCAN_INSTALL_PREFIX` | `FAR_SCAN_INSTALL_PREFIX` |
| `V8_SIM_INSTALL_PREFIX` | `SIM_INSTALL_PREFIX` |
| `V8_VERIFY_CONTAINER` | `VERIFY_CONTAINER` |
| `V8_HOT_SWAP_STATE` / `INSTANCE` / `EPOCH` / `*` | `HOT_SWAP_STATE` / `INSTANCE` / `EPOCH` / `*` |
| `V8_PROBE` | `TEST_PROBE` |
| `V8_SIM_LAUNCH` | `SIM_LAUNCH` |
| `V8_PLATFORM_ROOT` | `NAV_PLATFORM_ROOT` |
| `V8_LAB_ROOT` | `LAB_ROOT` |
| `V8_FORMAL_ALIAS_ROOT` | `FORMAL_ALIAS_ROOT` |
| `V8_HDL_USE_IMU` / `REG_METHOD` / `SEARCH` / `NDT_RES` / `ODOM_WINDOW` / `PCD` | `HDL_USE_IMU` / `HDL_REG_METHOD` / `HDL_SEARCH` / `HDL_NDT_RES` / `HDL_ODOM_WINDOW` / `HDL_PCD` |

- Console 通用名同步：`LITE3_AGENT_BIND`→`CONSOLE_AGENT_BIND`、`LITE3_AGENT_PORT`→`CONSOLE_AGENT_PORT`、`LITE3_LOCAL_CIDRS`→`CONSOLE_LOCAL_CIDRS`；`start_agent.sh` 的 PID/日志改为 `/tmp/ros1-slam-console-agent.pid`、`/tmp/ros1-slam-console-agent.log`；`paths.py` / `task_executor.py` 默认运行目录改为 `/tmp/ros1-slam-console`；`test_process_runner.py` 临时 PID 名改为 `/tmp/ros1-slam-process-runner-child-*.pid`；`test_asset_paths.py` 的旧环境变量忽略用例改成中性 `SIM_ROOT` 名称。
- 保留真实机型/模型资产名与相关回归名不变：`navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json`、`Lite3.urdf`/`Lite3_prim.urdf`/`Lite3.xml`、`lite3_policy.onnx`、`a5_v8x1_*` 及 `LITE3_DEMO_*`（Lite3 策略交互演示资产边界）。
- 作用域外仅剩 `navigation/platform/nav_platform/framework/README.md:99` 一处 `V8_HOT_SWAP_*` 文档文字提及；本卡不改越界文件，另卡跟进。
- 已重启 Console agent（旧 PID 3366776 → 新 PID 3436241，启动参数 `--bind 0.0.0.0 --port 8780`），新进程环境为 `ROS1_SLAM_ROOT`、`WORKSPACES_ROOT`、`HDL_INSTALL_PREFIX`、`FAR_SCAN_INSTALL_PREFIX`，不再含 `V8_*`；`/api/tasks/catalog` 响应未出现 `V8_`。

## 验证读数

- 静态检查：修改的 39 个 `.py` 经 `py_compile` 通过；5 个 `.sh` 经 `bash -n` 通过；`scenarios.json` 可解析。
- 环境变量残留：`git grep -n -E '(^|[^A-Za-z0-9_])V8_' -- ':!note/**' ':!data/**' ':!archive/**'` 仅余上述作用域外 `framework/README.md:99`（`subprojects/simulation/ws/src/local_sensing/include/GL/glew.h` 的 `GL_DU8DV8_ATI` 为第三方宏名，非环境变量）。
- Console 宿主 unittest（16 个模块，排除宿主机无 `rospy` 的 `test_executor_ros.py`）：`106 tests OK`；`test_bt_config.py` 独立运行 `ALL PASS`；`test_tasks.py` 为被 `agent.py` 导入的固定任务/场景目录模块（逻辑由 `test_console_tasks_api.py` 覆盖）；`bash subprojects/console/console/check_console.sh`：`ALL PASS`。
- 重启后接口：`/api/health` ok；`/api/r5/summary` 两个代际（`553e41ce76d1`、`d76385a55537`），默认 `553e41ce76d1`。
- Nav 定向：`test_hotswap.py` 12 tests OK；`test_process_runner.py` 13 tests OK；`test_asset_paths.py`（带 `ROS1_SLAM_ROOT`/`NAV_ASSET_ROOT`/`PYTHONPATH`）13 tests OK；`navigation/verification/tests` 38 tests OK；`test_support_cells.py` 1 test OK。
- `test_decoupling.py`：7/9 通过；两项既有失败与本卡无关（`scripts/console` 是宿主机已存在的空目录；`test_executor_ros.py` 含 `rospy.Publisher` 被该测试的只读扫描命中），本次仅改其 `CONSOLE_ROOT` 环境变量名。
- 文档门禁：`python3 -B scripts/dev/dev.py docs --check` 一致；`python3 -B scripts/dev/dev.py lint` rc=0（既有孤儿/戳失真提示见输出）。

## 边界

- 只在宿主执行离线验证与 Console/容器健康检查；未启动 Gazebo 运行、未跑真机/ARM，真机/ARM NOT_RUN。
- 本次未重建新安装代际；仅清理旧代际与改代码/环境变量。
- 旧失败证据不回改；只 commit 不 push。
