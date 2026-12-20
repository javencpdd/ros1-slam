# T-20261221-01 算法角色与场景解耦 · SCAN 全 Gazebo 场景接入证据

> 最新更新时间：2026-12-21 CST。任务卡：`.ai/tasks/T-20261221-01.md`。
> 边界：仅 x86 仿真；真机与 ARM 执行保持 `NOT_RUN`；未越权上真机。

## 1. 交付内容

### 1.1 统一算法角色目录与场景解耦
- `subprojects/console/console/algorithm_catalog.py`：统一维护 `mapping/localization/global/local` 全角色选项；各选项引用 manifest 组件并在加载时校验存在（缺 manifest 直接报错），不再由各场景复制一份角色清单。
- `subprojects/console/console/scenario_adapters.py`：显式场景执行能力矩阵，按场景声明已接线的角色算法；不支持的组合在 preflight 阶段以 `TaskError/ScenarioError` 给出明确原因（fail-closed，不放假选项）。
  - `two_floor`：`prebuilt_map` / `carrier` / `support,pct` / `local_native,scan_planner`
  - `far_scan`：`super_lio,faster_lio` / `mcl_3dl` / `far_scan` / `scan_planner`
  - `scan_nav`：`super_lio,faster_lio` / `lio` / `scan_internal` / `scan_planner`
  - `p4_hdl`：`prebuilt_map` / `hdl` / `support,far` / `local_native`
  - `p4_hdl_suite`：`prebuilt_map` / `hdl` / `hdl_arrival005` / `local_native`
- `subprojects/console/console/scenarios.json`：删除场景硬编码 `roles` 选项块，仅保留 `default_roles`；`scenarios.py` 在加载目录时注入统一角色目录，`validate_request` 使用目录校验并用适配器矩阵 fail-closed。
- `subprojects/console/console/test_tasks.py`：固定任务（two_floor / far_scan / scan_nav 等）下拉选项统一取自 `algorithm_catalog.options(...)`；two_floor 增加 `mapping` 参数；新增 `scan_nav_flat` / `scan_nav_ramp` 固定任务；dispatch 前统一 `_check_roles`。
- `subprojects/console/console/scenarios.py`：`two_floor` dispatch 传 `--local`；新增 `scan_nav` execute dispatch（传递 `SCAN_BT_PROFILE` / `SCAN_BT_RUN` / `SCAN_BT_ESTIMATOR`）；`far_scan` 继续传 `FAR_SCAN_ESTIMATOR`。

### 1.2 SCAN local 适配（平台 local 角色 ↔ SCAN navi_mode=3）
- `navigation/platform/nav_platform/framework/fixtures/manifests/manifest_scan_local.json`：新增 `nav.fw.scan_local`（roles `local_planner/controller`，输出 `/nav/local/cmd_vel_3d` 与 `/cmd_vel_raw`，声明 `simulation`/`real_robot` 装配模式；真机执行 NOT_RUN）。
- `navigation/robots/bringup/launch/scan_local_graph.launch`：桥 + `navi_mode=3` 参考路径 + 闭环跟踪 + 到达观测；控制器放 `/scan_local` 命名空间避免直写 `/cmd_vel`，使用壳包 `scan_advanced_param_base.xml` 副本，避免依赖未安装的上游 launch 路径。
- `navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py`：
  - 消费 `/nav/local/{pose,goal,localization_ok,cancel}`、`/nav/3d/global/path`、SCAN `/scan_local/cmd_vel`、`/robot/scan/arrived`；
  - 发布 `/scan_local/odom`、`/scan_local/cloud_world`（TF 变换）、`/scan_planner/goal`、`/initial_path`（按当前位姿与当前局部目标裁剪全局路径）、`/nav/local/{cmd_vel_3d,trajectory,status,cancel_ack}`；
  - `arrived` 或 `localization_ok=false` 时命令 fail-closed 归零；不含直写 `/cmd_vel` 的 launch 文案；仅翻译，不规划。
- `app_runner_prepare.py` / `app_runner_execute.py` / `scripts/sim/two_floor_nav.py`：增加 `--local choices=(local_native,scan_planner)`；two_floor 图实例 `local` 切换为 `nav.fw.scan_local`（清 `config`、裁参数）；真机图选择 `local_native` 时保留原 `nav.fw.local_native_raw` 变体；真机 `graph_3d_robot_bt.yaml` 选择 `scan_planner` 通过离线 graph/execution 检查，不执行硬件。
- `navigation/robots/bringup/launch/scan_nav_sim.launch` / `scan_nav_real.launch`：`flat_adv` 指壳包已安装副本 `$(find scan)/launch/scan_advanced_param_base.xml`（与上游 `advanced_param.xml` 逐字节一致，安装树缺少上游 launch 时不再断链）。
- `navigation/algorithms/planning/local/spatial/scan/verify/bt_scan_probe.py`：发布目标前等待 `/nav/bt/goal` 订阅连接（最多 5 s），避免新代际启动时序下首条目标丢失；同时支持 `--goal-x/--goal-y`。
- `navigation/algorithms/planning/local/spatial/scan/verify/v_scan_bt.sh`：传递 `estimator`（`SCAN_BT_ESTIMATOR`）；devel 快照缺 `velocity_limit.py` 时补入同代际 `install/lib/navigation_safety` 到 `PYTHONPATH`；`profile=ramp` 默认探针目标改为 (1.5, 0)（沿用斜坡诊断口径），并支持 `SCAN_BT_GOAL_X/Y` 覆盖。
- `navigation/algorithms/planning/local/spatial/scan/verify/bt_scan_probe.py`：增加 `--goal-x/--goal-y` 参数（默认保持平地步 (`-0.474, 3.598`)），避免斜坡场景用平地目标触发误判。

### 1.3 two_floor 楼梯 snap 与结果校验
- `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/scene.py` 与生成图/应用/清单：载体 `snap_m` 从 `.03` 改为 `.25`，允许跨 11cm 单级台阶的支撑面切换（原 `.03` 在第一级边界无法吸附导致 `E_LOCAL_SUPPORT`）。
- `validation.py`：阶梯 snap 允许量按声明场景常量表达——水平位移仍限 `.8*dt + .08`；单帧垂直允许 `.8*dt + STEP_RISE + .02`（11cm 单级 + 余量）；模型/ROS 配对同量级；总 Z 误差允许 `STEP_RISE * STEP_COUNT + .05`（10×11cm + 余量，实测累计 1.1m）。未放宽水平积分、到达容差、障碍碰撞或失败证据。
- 新增 `test_scene.py` 回归：单级 11cm snap 通过，0.5m 跳变拒绝；`test_scan_local_bridge.py` 覆盖参考路径裁剪与定位/到达归零。

### 1.4 真机装配选择路径
- `test_scan_local_role.py`：真机 `graph_3d_robot_bt.yaml` 离线选择 `scan_planner` 通过 `graph_mod.check`（`execution_mode=real_robot`），选择 `local_native` 保持 `nav.fw.local_native_raw`；不启动硬件、不触发 `--execute --real`，真机执行保持 **NOT_RUN**。

## 2. two_floor_upstairs 两轮矩阵实测（最终代码）

命令：`scripts/sim/two_floor_nav.py --case upstairs --algorithm <support|pct> --local <local_native|scan_planner> --execute --window-id T20261219-BT-upstairs --port 11657`（容器内 source overlay 运行）。
范围：上述 4 个兼容组合 × 2 轮 = 8 次独立 Gazebo 运行，全部 `rc=0`、`result.json ok=true`、`validation_error=null`。

| 轮次 | 全局 | 局部 | ok | rc | 到达原因 | 载体距局部目标(m) | 载体重心终态 xyz(m) | max_xy误差(m) | max_z误差(m) | 证据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r1 | support | local_native | True | 0 | arrived | 0.127 | (-5.774, 1.118, 1.100) | 0.020 | 1.026 | `evidence/matrix/r1/support_local_native/result.json` |
| r1 | support | scan_planner | True | 0 | arrived | 0.069 | (-5.831, 1.100, 1.100) | 0.060 | 1.100 | `evidence/matrix/r1/support_scan_planner/result.json` |
| r1 | pct | local_native | True | 0 | arrived | 0.182 | (-5.720, 1.126, 1.100) | 0.021 | 1.029 | `evidence/matrix/r1/pct_local_native/result.json` |
| r1 | pct | scan_planner | True | 0 | arrived | 0.052 | (-5.848, 1.100, 1.100) | 0.060 | 1.100 | `evidence/matrix/r1/pct_scan_planner/result.json` |
| r2 | support | local_native | True | 0 | arrived | 0.166 | (-5.736, 1.123, 1.100) | 0.025 | 1.015 | `evidence/matrix/r2/support_local_native/result.json` |
| r2 | support | scan_planner | True | 0 | arrived | 0.058 | (-5.842, 1.100, 1.100) | 0.074 | 1.100 | `evidence/matrix/r2/support_scan_planner/result.json` |
| r2 | pct | local_native | True | 0 | arrived | 0.169 | (-5.732, 1.124, 1.100) | 0.059 | 1.040 | `evidence/matrix/r2/pct_local_native/result.json` |
| r2 | pct | scan_planner | True | 0 | arrived | 0.050 | (-5.850, 1.100, 1.100) | 0.064 | 1.100 | `evidence/matrix/r2/pct_scan_planner/result.json` |

证据目录：
- 每格 `result.json`、`result.app.json`、`result.trace.json`、`result.preflight.log`、`rc.txt`；
- 总日志 `evidence/matrix/matrix.log`（首轮）、`matrix/r1_rerun.log`（r1 SCAN 两格在定位门控补齐后重跑）与 `matrix/post_b1_rerun.log`（B1 取消锁存修复后 r1/r2 SCAN 四格复跑）；尝试历史保存在 `evidence/attempts/`（仅作排障追溯，不作为验收）。

## 3. scan_nav / 其他场景接入验证

- `scan_nav flat`（`SCAN_BT_PROFILE=flat SCAN_BT_ESTIMATOR=super_lio`，容器 `ros1-slam-sim`，新安装代际 `69aedc…` + 最终 runner/probe）：
  - `evidence/scan_nav/flat/run/probe.json`：`verdict=PASS`，`outcome=reached`，goal `[-0.474, 3.598]`，`reached_s=40.56`，`dist_end_m=0.037`，`arrived=true`；`rc=0`。
- `scan_nav ramp`（`SCAN_BT_PROFILE=ramp`，`ramp_scan10`，参考路径模式，新安装代际 + 最终 runner/probe）：
  - 首轮误用平地固定目标被 planner 判目标碰撞（保留在 `attempts/scan_nav_ramp_attempt1_flat_goal/`，不当作验收）；
  - 修正 ramp 目标为 (1.5, 0)、并让探针在发布目标前等待订阅连接（避免首条目标早发丢失；保存竞态样本于 `attempts/scan_nav_flat_canonical_pub_race/`）后，`evidence/scan_nav/ramp/run/probe.json`：`verdict=PASS`，`outcome=reached`，`reached_s=14.97`，`dist_end_m=0.042`，`arrived=true`；`rc=0`。
- `far_scan`（既有 M1 官方案例，`FAR_SCAN_PROBE_S=70`）回归实跑：`evidence/far_scan/run/probe.json` 为 `verdict=FAIL`，`reason=未通过: bt_reached`；GT 已到 0.097 m、est_dist 0.141 m，但 `bt_outcome=failed`、`bt_path_state=failed`，`stack.log` 先出现 `[bt] localization lost: mission aborted` 与 `E_FAR_STALE_WAYPOINT`，属 R5-01 已在册 FAR 官方案例残余（非本卡引入；本卡未改 FAR 规划/地图，Console dispatch 仍保留 estimator 透传并有离线单测）。本卡不宣称 far_scan PASS。

## 4. 自动化测试与门禁

- Console：`PYTHONPATH=... pytest -q test_tasks.py test_console_tasks_api.py test_scenarios_api.py` → 19 passed（含场景解耦、scan_nav dispatch、角色 fail-closed 用例；日志 `evidence/tests/console.txt`）。
- two_floor：`pytest -q subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/test_scene.py` → 18 passed（日志 `evidence/tests/two_floor_scene.txt`）。
- SCAN：`pytest -q navigation/algorithms/planning/local/spatial/scan/verify/test_scan_local_bridge.py` → 5 passed（日志 `evidence/tests/scan_bridge.txt`）。
- Platform：`contracts/test_manifest_v3.py` + `framework/tests/test_scan_local_role.py` + 完整 `framework/tests/test_framework.py` → 43 passed（日志 `evidence/tests/platform.txt`）；`docker/verify_install.py` 新代际校验 rc=0（`evidence/tests/verify_install.txt`）。
- 隔离/预检：源码 overlay `scripts/verify/v3_isolation.sh` → `ISOLATION OK`（8 次执行前置均通过）；未改隔离门。

## 5. 设计基线 / P8 声明

- 本卡改动面＝运行装配组件清单、场景适配矩阵、SCAN local 适配，以及 two_floor 场景级 kinematic 校验允许量。
- `validation.py` 的改动属 **P8 触发面②（改判据/门值）**：单帧垂直与配对余量改为 `0.8*dt + STEP_RISE + 0.02`，命令积分 Z 误差上限由 `0.03*10+0.05=0.35` 改为 `STEP_RISE*STEP_COUNT+0.05=1.15`（水平门、到达容差、碰撞几何、正式验收门值与分母未动）。正文声明已更正，不再写“未改门禁值/阈值”。
- 已同批产出 P8 计划书补丁稿（未落册，落册/裁定权在主理人）：`note/计划书v9.1/26_T-20261221-01_楼梯snap场景校验补丁稿.md`；并在 `note/00_README.md` 追加 P8 登记行（2026-12-21，T-20261221-01）。`scripts/ops/verify_design_baseline.py` 通过（15 页基线未改，仍全绿）。
- 安全 mux 唯一 `/cmd_vel` 写者、真机授权边界与正式验收分母未改；历史失败证据未回改。

## 6. 残余 / NOT_RUN

- 真机执行、ARM 目标：**NOT_RUN**（仅离线装配选择与 graph/execution 检查；不运行硬件）。
- 目标安装代际：已用 canonical x86_sim 构建产出新代际 `69aedc65872daeb5fb81587477ece96ba78857e22722a683a2a183bfdb8d3efc`（`evidence/build_x86_sim.log`，`build_rc=0`，`docker/verify_install.py` rc=0；含 `manifest_scan_local.json`、`scan_local_graph.launch`、`scan_local_bridge.py`）；已更新 `docker/.env` 的 `NAV_INSTALL_PREFIX` 并重建 `slam/sim/sim-viz/rosbridge` 四容器，新容器默认环境 dry-run `two_floor --local scan_planner` 已通过，`scan_nav flat/ramp` 已在该代际实跑 PASS。该构建快照对应提交 `91ffaea6`（早于本卡 B1 取消锁存修复），安装树中的桥尚未包含取消锁存；最终源码已含 B1 修复与单测，需后续重建/增量构建使安装树与最终提交逐字一致（本卡验收 matrix 使用最终源码 overlay）。
- `p4_hdl` / `p4_hdl_suite`：现有 runner 固定 `local_native` 链路，Console 中选 `scan_planner` 会在 preflight 明确拒绝（无适配器），未伪造可用选项。
- `far_scan` 既有 M1 官方案例实跑仍为 FAIL（`bt_reached=false`，见 `evidence/far_scan/`）；R5-01 已在册残余，本卡不掩盖。
- 场景内 `localization_ok` 门控已接入 SCAN local 桥；未做真实激光/楼梯物理四足验证。
