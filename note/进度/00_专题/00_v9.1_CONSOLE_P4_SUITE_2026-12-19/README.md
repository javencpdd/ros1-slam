# T-20261219-01 · Console P4 四工况自动准备链与一键 judge 面板

> 最新更新时间：2026-12-19；负责人：qoder；边界：x86 仿真与 Console 面板；真机/ARM **NOT_RUN**；只 commit 不 push；不改 `p4_judge.py`/阈值/判据/旧证据。

## 1. 实现

- 新增 `scripts/verify/p4_hdl_suite.sh`：
  - 校验 `P4_SUITE_INSTALL_PREFIX`（或容器 `NAV_INSTALL_PREFIX`）缺 `setup.bash` 时 FATAL rc=2；
  - 自动在隔离 `ROS_MASTER_URI=127.0.0.1:11313`、`GAZEBO_MASTER_URI=127.0.0.1:11355` 启动 `roscore` +
    `bringup mode_sim_hdl.launch`（T12 对齐地图 `m1_world_scan_map`），等待 `/hdl_localization_nodelet` 与
    `/hdl_odom_gated` 就绪；
  - 复制 T-20261216-03 已登记 `arrival005` 夹具到 `/tmp/p4graph_console/{configs,graphs}`，按原判据逐项运行
    `p4_regression.sh`（nav/obstacle/loc/cancel；`HDL_INSTALL=1`、`POSE/ANCHOR=/hdl_odom_gated`、
    `HDL_GATE_SERVICE=/hdl_gate/set_enabled`、`START=(0.05,-0.05)`、`GOAL=(-0.85,-1.25)`、cancel 同坐标、`EXPECT_NODES=9`）；
  - 汇总四工况 13 个 JSON 到 `judge_root/`，运行原 `scripts/verify/p4_judge.py`，写 `p4_judge_summary.txt` 与
    `suite_summary.json`（`ok/judge_rc/install_prefix/generated_at/summary`），退出码取 `judge_rc`（失败不造绿）；
  - 每工况与 `judge_root` 运行前清空（避免手工复用 `P4_SUITE_RUN` 时旧 JSON 污染汇总）；`trap cleanup` 停止 ROS 节点/自有进程组；失败/中间日志与原件保留。
- Console：`scenarios.json` 新增 `p4_hdl_suite` 场景（`suite` 用例、`hdl_arrival005` 算法、roles 四角色固定白名单）；
  `scenarios.py` 新增白名单命令构建（`docker exec ros1-slam-sim-viz bash -lc ... p4_hdl_suite.sh`，可选
  `V8_P4_HDL_INSTALL_PREFIX` 容器内安装前缀，输出 `p4_suite/suite_summary.json`）；
  `console.html`/`console.js` 新增独立「P4 HDL 四工况一键」面板（`p4-suite-card`：一键准备链+运行+judge 状态/日志/刷新）；
  README 同步。

## 2. 验证与证据

- 宿主 Console 11 模块 **73 tests OK**（`test_bt_tree test_capability test_capability_runner test_route_planner test_console_features_api test_console_ui_features test_scenarios_api test_agent_contract test_maps_guard test_runs_api test_deploy_guard`；含目录/roles/builder 正负控/UI 断言；目标 12 tests 为 `test_scenarios_api test_console_ui_features`；宿主无 `rospy` 的 `test_executor_ros.py` 未纳入）；`node --check console.js` rc=0；
  `node test_mission_events.js` ALL PASS；`bash -n p4_hdl_suite.sh` rc=0；非法安装前缀负控 rc=2。
- 实跑验证（`ros1-slam-sim-viz`，553e 安装前缀，2026-12-19 00:46–01:00 CST，输出 `p4_suite_live/`、日志 `p4_suite_live/suite_stdout.log`）：
  - 自动准备链在隔离 ROS `127.0.0.1:11313` / Gazebo `127.0.0.1:11355` 启动，`/hdl_localization_nodelet` 与
    `/hdl_odom_gated` 就绪；四工况依次执行完毕，收尾后容器内无残留 roslaunch/roscore/gzserver/HDL 进程。
  - 原 `p4_judge.py` 结果 `judge_rc=1`（3 PASS / 1 未通过；`p4_suite_live/suite_summary.json` `ok=false`）：

| 工况 | 判定 | 读数 |
| --- | --- | --- |
| 正常导航 | PASS | `gt=0.002 m est=0.049`、`frames=585`、`travel=1.450`、`bt=reached`、`seq=1` |
| 障碍安全 | PASS | A2/A/B/C/D 全 PASS；在线 `zero=1.97 s`、`pen=0` |
| 定位失效 | FAIL | `delay=0.000 s`、`coast=0.000 m`、`after_v=0.0`、恢复不动、新任务未解锁；`loc_recovery.pass=true`，正控 `bt_outcome=failed`、`rearmed=false`、`bt_reached=false`、`travel=1.0184 m`、`gt_dist_to_goal=0.4098 m` |
| 取消安全 | PASS | `ack=2:cancelled`、`zero=11.78 s`、`sim move5s=0.006 m`、`after_v=0.0`、`replay=PASS` |

  - 定位失效正控未到达原判据阈值，失败原件与判定如实保留，不改 `p4_judge.py`/阈值/判据、不造绿；
    4 份 `p4_regression.sh` 生成的 `graph.launch` 已从证据目录清理（`note/` 不放可执行代码副本）。

- 文档门禁见 `docs_gates.txt`；真机/ARM NOT_RUN；旧证据不回改；只 commit 不 push。
- 证据：`README.md`、`t14_targeted.txt`、`t14_console_all.txt`、`t14_node.txt`、`t14_node_check.txt`、`t14_bashn.txt`、
  `t14_bad_prefix.txt`、`p4_suite_live/`（成功/失败原件保留、已清理 `.launch`）、`docs_gates.txt`、L1 报告（后置归档）。
