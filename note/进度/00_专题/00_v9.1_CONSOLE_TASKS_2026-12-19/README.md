# T-20261219-03 · Console 固定任务/自由场景拆分与导航全 BT 及过程可视化

> 最新更新时间：2026-12-19；负责人：qoder；边界：x86 仿真/宿主 Console；真机/ARM **NOT_RUN**；只 commit 不 push；不改冻结判据阈值。

## 1. 实现

- **two_floor 导航全 BT / 清除 direct**：
  - 删除 direct `apps/{upstairs,downstairs,upper_detour,blocked}.yaml` 与 `graphs/navigation.yaml`；
    `scene.py` 只生成 `apps/<case>_bt.yaml`（四例统一 BT），`apps/upstairs_bt.yaml` 由生成器同步；
  - `graphs/navigation_bt.yaml` 补齐仿真夹具接线：`local.obstacles`/`mux3d.hold` source=`layer1_fixture`、
    `goal_meta_topic=/nav/local/goal_meta`、`goal_task_topic=/nav/local/goal_task`、`reference_type=path`；
    BT app 声明 `layer1_fixture_inputs: true`；
  - `scripts/sim/two_floor_nav.py` 去掉 `--orchestrator`（仅 BT app），窗口回执必须含 `orchestrator=bt`；
    新增 `--initial-pose x,y,z,yaw`（覆盖任务起点/初始定位位姿）与 `--goal-pose x,y,z,yaw`（自由场景目标，
    自动解析支撑面）；自定义任务时在运行目录生成独立 `inputs/app.yaml`/`task.json`，不改仓库固定任务 JSON；
  - `validation.validate_trace` 支持传入 custom task + `custom` 标记（自由/覆盖任务跳过固定用例的楼梯/绕行硬编码，
    仍检查碰撞、路径端点、到达容差与过程观测）；`_window_receipt.tsv` 登记 `T20261219-BT-{upstairs,downstairs,upper_detour,blocked}`
    四个 BT 窗口（指向 `windows/`）。
- **Console 两套完全隔离入口**：
  - 新增 `test_tasks.py`：固定任务目录（`two_floor_upstairs|downstairs|upper_detour|blocked`、`p4_hdl_suite`、
    `far_scan_m1`、`r5_gate`、`r5_matrix`）扁平列出；每个任务只声明自身参数；算法选项同时给名称与 ID，
    后端接受 id/name/label；`two_floor` 参数为全局规划 `support/pct`、局部规划 `local_native`、定位方式 `carrier`、
    初始定位位姿 `x,y,z,yaw`、BT 树、可视化；`far_scan` 只列其真实 mapping/localization/global/local 选项；
    `r5_matrix` 代际来自有效安装代际列表。
  - 自由场景目录 `free`：场景/地图 `two_floor_open`/`two_floor_blocked`、算法（mapping/localization/global/local）、
    BT 树、随机/手填初始点与目标点、可视化；`prepare_dispatch(flow='free')` 生成专用 `two_floor` 请求。
  - `agent.py` 新增 `GET /api/tasks/catalog`、`POST /api/tasks/dispatch`、`GET /api/tasks/runs[/<run_id>]` /
    `.../live`；两套入口复用既有 scenario/r5 运行存储与单活跃/审计/幂等机制；`scenarios.py` 移除 orchestrator 配置，
    拒绝 `direct`，two_floor 命令增加 `--initial-pose=`/`--goal-pose=`（负坐标用 `=` 形式）与 live 元数据。
  - UI：①「固定测试任务」扁平任务选择 + `fixed-task-params` 动态条件参数 + 日志/状态；②「自由场景测试」独立页签
    （场景/地图、BT 树、四角色算法、初始点/目标点/随机按钮、可视化、下发/日志）；BT 树卡片移至「③ Gazebo 视图与遥控」，
    并新增 3D/Gazebo 与 BT 状态展示；原场景混合卡片、P4 单独卡片、⑦ R5 页签已从页面移除（旧 API 保留兼容但拒绝 direct）。
- **过程可视化**：新增 `live_telemetry.py`（容器内按任务隔离 ROS master 订阅 `/nav/local/pose`、`/nav/3d/global/path`、
  `/nav/local/trajectory`(String JSON)、`/nav/bt/status`，5 Hz 原子写 `live.json`）；`agent.py` 在 `visualize=true`
  时启动/收尾清理 relay，`GET /api/tasks/runs/<id>/live` 暴露快照；Console JS 轮询该接口，将载体位姿、全局/局部路径、
  BT status 注入现有 3D/Gazebo canvas 与 BT 树状态渲染。

## 2. 验证与证据

- 宿主/容器测试：
  - `subprojects/console/console` 15 模块 **101 tests OK**（旧 `/api/tasks` 10 项测试保留在 `test_tasks_api.py`，新固定/自由目录与 task dispatch 测试在 `test_console_tasks_api.py`，并含 `test_voxel_stream.py`；覆盖目录/固定参数/自由场景/负控/委托/builder/live 元数据）；`node --check console.js` rc=0、`node test_mission_events.js` ALL PASS、
    `check_console.sh` ALL PASS、核心改动 8 个 Python 文件经 `v_py_static.sh` rc=0（全量 diff 另有 4 个测试/配置相关 Python 由单测/文档门禁覆盖；`t03_*`）。
  - `two_floor_nav/test_scene.py` 17 tests OK（含 BT-only、无 direct 文件、custom initial/goal plan、窗口回执要求
    `orchestrator=bt`、夹具输入标记）。
- BT 实跑（容器 `ros1-slam-sim-viz`，`553e41ce…` 安装前缀，直跑 `app_runner.py` + live relay，`t03_bt_live_summary.json`）：
  - `upper_detour_bt`：`ok=true`、`local_arrived=true`、`carrier_at_local_goal=true`、`carrier_final=[-6.864,-2.718,1.6]`；
    live 快照 `pose`/`global_path`(18 点)/`local_trajectory`(3 点)/`bt_status`(`NavigateWithPlanner`) 全部收到；
  - `upstairs_bt`：BT 可下发 goal_task 并驱动至 x≈3.99 台阶口后触发既有 `E_LOCAL_SUPPORT`（与 T-11 在册的
    `navigation/tracking` v3 互斥 cell 跨面过渡缺陷一致，不在本卡作用域、未改判据）；如实不宣称 upstairs PASS。
  - 注：Console `two_floor` execute 走 `nav_window_preflight.sh`，当前被既有 `scan_far_sim.launch` 注释行含
    `/cmd_vel` 导致 `ISO_RC=1` 拒窗（T-07 引入的基线红，T-20261219-03 之外），实跑链路本身已用直跑验证；后续单卡清理该预检误报。
- L1：首轮 FAIL（3 medium/4 low）已订正，二轮 PASS（0 blocker/0 medium，报告见 `L1_独立复核报告_round2.md`）；文档门禁见 `docs_gates.txt`；真机/ARM NOT_RUN；旧证据不回改；只 commit 不 push。
- 证据：`README.md`、`windows/README.md`、`t03_console_all.txt`、`t03_scene_tests.txt`、`t03_node_check.txt`、`t03_node.txt`、
  `t03_static_changed.txt`、`t03_check_console.txt`、`t03_bt_live_summary.json`、`docs_gates.txt`、L1 报告（后置归档）。
