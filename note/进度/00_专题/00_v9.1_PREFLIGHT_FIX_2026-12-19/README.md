# T-20261219-04 · 清理 scan_far_sim.launch 注释触发 ISO 预检误报并复验 Console 任务链

> 最新更新时间：2026-12-19；负责人：qoder；边界：x86 仿真/宿主 Console；真机/ARM **NOT_RUN**；只 commit 不 push；不改判据阈值。

## 1. 实现与根因

- `navigation/robots/bringup/launch/scan_far_sim.launch` 头部注释含 `/scan_planner/cmd_vel` 与 `/cmd_vel` 字面量；
  `v3_isolation.sh` 第 [6] 项按全文 grep 命中该注释，导致 `nav_window_preflight.sh` 的 `ISO_RC=1` 拒窗。
  仅将注释改写为「scan_planner 速度输出 → 60_safety mux → 最终速度输出（本 launch 不直写）」，未改任何 launch 节点/参数/判据。
- 复核还发现当前运行中的 `ros1-slam-sim-viz` 容器缺少 compose `&ros-volumes` 已声明的
  `archive:/opt/ros1-slam/archive:ro` 挂载（sim-viz 服务的显式 volumes 列表遗漏），`nav_isolation` 报
  `moved costmap plugin package missing from both canonical live path and archive`；本次以 `docker cp` 将
  `archive/2026-11-22_lite3_costmap_layers` 注入当前容器完成预检/实跑验证（compose 持久化修复另开后续卡，不在本卡作用域）。

## 2. 验证

- 预检（容器内默认 `NAV_INSTALL_PREFIX`，见 `preflight_after.txt`）：`ISO_RC=0`、`numpy` 在 `/usr/local`、load1≤36、
  `PREFLIGHT VERDICT rc=0`、勾对 3/3。
- 临时 Console（新 `/api/tasks/dispatch` + `/api/tasks/runs` + live relay，隔离端口/数据目录）实跑：
  - 固定任务 `two_floor_upper_detour`（`navigate_with_planner.xml`、`support`、`local_native`、`carrier`、可视化）：
    `status=done rc=0`，`result.ok=true`、`local_arrived=true`、`carrier_at_local_goal=true`、
    `carrier_final=[-6.868,-2.742,1.6]`；live 快照含 pose/global_path(18)/local_trajectory(3)/bt_status（`console_fixed_state.json`）。
  - 自由场景 `two_floor_open`（初始 `-4.5,-3,1.6,0`、目标 `-6.9,-2.9,1.6,0`、`prebuilt_map/carrier/support/local_native`、
    `navigate_with_planner.xml`、可视化）：`status=done rc=0`，`result.ok=true`，live 全字段收到（`console_free_state.json`）。
  - 已知后续项：live relay 在任务结束后残留（`pkill` 模式未可靠终止容器内进程，已手工清理）；`navigate_single_goal.xml`
    在 BT 图无 `RequestPath` 时不发 goal_task 身份，局部规划器拒收（本卡未改）；compose sim-viz archive 挂载遗漏。
    以上三项另开后续小卡修复并复验。
- 本卡不改 Console/导航判据、阈值、旧证据；真机/ARM NOT_RUN；只 commit 不 push。
- 证据：`README.md`、`preflight_after.txt`、`console_fixed_state.json`、`console_free_state.json`、`docs_gates.txt`、L1 报告（后置归档）。
