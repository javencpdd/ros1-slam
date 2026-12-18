# T-20261219-05 · 修复 live relay 清理、sim-viz archive 挂载与 single_goal BT 树身份

> 最新更新时间：2026-12-19；负责人：qoder；边界：x86 仿真/宿主 Console；真机/ARM **NOT_RUN**；只 commit 不 push；不改冻结判据阈值。

## 1. 实现与根因

- **live relay 结束清理（PID 文件）**：`subprojects/console/console/live_telemetry.py` 新增 `--pid-file`，启动即写 PID 并注册 `atexit` 删除；
  `subprojects/console/console/agent.py` 的 `_start_live_relay` 在容器内传入 `<container_out>.pid`，`_stop_live_relay`
  通过 `docker exec` 读取该 PID 执行 `TERM`/`KILL` 并删除 pid 文件，替换原先未可靠命中容器子进程的 `pkill -f --tag` 模式。
- **compose sim-viz archive 持久挂载**：`docker/docker-compose.yml` 的 `sim-viz` 服务显式 volumes 补
  `../archive:/opt/ros1-slam/archive:ro`（与 `&ros-volumes` 对齐）；按既有 compose 配置重建 `ros1-slam-sim-viz`，
  运行中容器已由 bind mount 提供 `/opt/ros1-slam/archive/2026-11-22_lite3_costmap_layers`，不再依赖 `docker cp` 注入。
- **navigate_single_goal.xml 身份链路**：`navigation/platform/nav_bt/trees/navigate_single_goal.xml` 在
  `CheckLocalization` 后补 `RequestPath` + `WaitForPath timeout="30"` 再 `SendGoal`，使 BT 发起全局路径请求并收到路径状态，
  随后 `FollowPath` 发布局部目标/任务身份（`/nav/local/goal_task` / `goal_meta`），`local_native` 接受该任务；
  保留其不进入 dwell/recovery 的既有语义；`navigation/platform/nav_bt/README.md` 同步说明。
- **边界**：不改冻结阈值/判据、不改旧证据、不反向写入 A6 面；真机/ARM NOT_RUN；只 commit 不 push。

## 2. 验证与证据

- **预检（重建容器后、无注入）**：容器内 `scripts/verify/nav_window_preflight.sh` 输出 `ISO_RC=0`、`numpy=1.19.4 /usr/local`、
  `load1=4.07≤36`、`PREFLIGHT VERDICT rc=0`、勾对 3/3（`preflight_after.txt`）；`docker inspect` 显示
  `/home/jack/ysc-code/ros1-slam/archive -> /opt/ros1-slam/archive`，容器内 archive 目录在位（`compose_mount.txt`）。
- **树与场景测试**：`scripts/verify/check_bt.sh` 全 PASS（`TASK IDENTITY OK`、`TREE OK ...navigate_with_planner.xml (15 nodes)`、
  `TREE OK ...navigate_single_goal.xml (14 nodes)`，`check_bt.txt`）；`two_floor_nav/test_scene.py` 17 tests OK（`scene_tests.txt`）。
- **Console 宿主验证**：15 模块 94 tests OK（`console_all.txt`）；`node --check console.js` rc=0、`node test_mission_events.js` ALL PASS
  （`node_check.txt`/`node_events.txt`）；`scripts/verify/v_py_static.sh` 检查 `agent.py`/`live_telemetry.py` rc=0（`py_static.txt`）；
  `check_console.sh` ALL PASS（`check_console.txt`）。
- **端到端自由任务（single_goal）**：临时 Console `/api/tasks/dispatch`（flow=free、`two_floor_open`、初始 `[-4.5,-3,1.6,0]`、
  目标 `[-6.9,-2.9,1.6,0]`、`navigate_single_goal.xml`、`prebuilt_map/carrier/support/local_native`、`visualize=true`）：
  `run-20261219-031819-8ab520`，`status=done rc=0`、`result.ok=true`、`preflight_rc=0`、`app_rc=0`、检查六项全 true；
  `carrier_final=[-6.8636,-2.7182,1.6]`、路径终点 `[-6.9,-2.9,1.6]`、局部轨迹终点 `[-6.9,-2.9,1.6]`；
  live 收到 pose/global_path(18 点)/local_trajectory(3 点)/bt_status（`console_free_single_state.json`、
  `console_free_single_live.json`、`console_free_single_result.json`、`console_free_single_log.txt`）。
- **relay 清理复核**：任务完成后容器内 `pgrep -af "[l]ive_telemetry.py"` 无进程、运行目录无 `*.pid` 残留（`relay_cleanup.txt`）。
- **边界**：真机/ARM NOT_RUN；旧证据不回改；只 commit 不 push。
- 证据：`README.md`、`preflight_after.txt`、`compose_mount.txt`、`check_bt.txt`、`scene_tests.txt`、`console_all.txt`、
  `node_check.txt`、`node_events.txt`、`py_static.txt`、`check_console.txt`、`console_free_single_state.json`、
  `console_free_single_live.json`、`console_free_single_result.json`、`console_free_single_log.txt`、`relay_cleanup.txt`、L1 报告（后置归档）。
