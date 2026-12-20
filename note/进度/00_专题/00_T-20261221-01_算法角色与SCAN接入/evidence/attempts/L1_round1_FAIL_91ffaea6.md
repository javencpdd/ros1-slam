# L1 独立复核报告 · T-20261221-01（算法角色目录与 SCAN 全场景接入）

> 复核日期：2026-12-21 CST。复核者：独立 L1（agent review，独立上下文，未沿用施工方结论）。
> 方式：只读复核（git 只读命令、文件读取、公开单测与定向逻辑复跑）；除本报告外未改动任何文件，
> 未 add/commit/push，未启动容器/Gazebo/长进程，未触碰真机/ARM。
> 被审提交：`91ffaea69f7f85ce9acabfd1860e969fc3c91ca4`（`feat(T-20261221-01): 统一算法角色目录并接入 SCAN 全场景`）。
> 任务卡：`.ai/tasks/T-20261221-01.md`。

## 0. 结论

- 结论：**FAIL**（blocker 2 / 非阻断项若干）。
- 阻断项：
  - **B1** 新增 `scan_local_bridge` 的取消（`/nav/local/cancel`）不锁存：取消后只发一拍零速，下一拍继续把 SCAN 控制器命令转发为运动命令，违反
    `manifest_scan_local.json` 声明的 `cancellation: cooperative` 与已接线的 cancel/cancel_ack 契约；无单测、无证据覆盖。
  - **B2** `validation.py` 的 3 处判据门值被修改（且 8 格 matrix 的 PASS 依赖新门值），但未按 `note/05_复验作业单.md` F 段 P8 要求产出计划书补丁稿/登记行；
    证据 README §5 又写「未改门禁值/阈值」，与 diff 矛盾。任务卡验收第 4 条「涉及设计基线口径按 P8 登记」未闭合。

## 1. 复核范围（读过的文件/差异）

- 任务卡、证据 README 与全部引用证据（不含巨型 trace 全文逐行，按 JSON 解析核对）：
  - `.ai/tasks/T-20261221-01.md`
  - `note/进度/00_专题/00_T-20261221-01_算法角色与SCAN接入/README.md`
  - `evidence/matrix/{r1,r2}/{support,pct}_{local_native,scan_planner}/{result.json,result.app.json,rc.txt,result.preflight.log}`、`matrix.log`、`r1_rerun.log`
  - `evidence/scan_nav/{flat,ramp}/run/probe.json`、`harness.log`、`stack.log`、`stdout.log`
  - `evidence/far_scan/run/probe.json`、`stack.log`、`stdout.log`、`rc.txt`
  - `evidence/attempts/*`（排障追溯）、`evidence/tests/{console,platform,scan_bridge,two_floor_scene}.txt`
- 代码/配置差异（`git show --stat 91ffaea6`、`git diff 91ffaea6^ 91ffaea6 -- …`）：
  - `subprojects/console/console/{algorithm_catalog.py,scenario_adapters.py,scenarios.py,scenarios.json,test_tasks.py,test_scenarios_api.py,test_console_tasks_api.py}`
  - `navigation/platform/nav_platform/framework/nodes/{app_runner_prepare.py,app_runner_execute.py}`、`fixtures/manifests/manifest_scan_local.json`、
    `fixtures/package_index.json`、`contracts/expected_components.txt`、`framework/tests/{test_framework.py,test_scan_local_role.py}`
  - `navigation/robots/bringup/launch/{scan_local_graph.launch,scan_nav_sim.launch,scan_nav_real.launch}`
  - `navigation/algorithms/planning/local/spatial/scan/{CMakeLists.txt,scripts/scan_local_bridge.py,verify/v_scan_bt.sh,verify/bt_scan_probe.py,verify/test_scan_local_bridge.py}`
  - `scripts/sim/two_floor_nav.py`
  - `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/{scene.py,validation.py,test_scene.py,scene_manifest.json,graphs/navigation_bt.yaml,apps/*_bt.yaml}`
  - 关联对照：`navigation/platform/nav_platform/configs/robot/graph_3d_robot_bt.yaml`、`navigation/platform/navigation_safety/config/cmd_vel_mux.yaml`、
    `navigation/algorithms/planning/local/spatial/scan_planner/plan_manage/src/closed_loop_controller.cpp`、
    `navigation/algorithms/planning/local/spatial/local_native/path_goal_node.py`、`navigation/algorithms/planning/local/spatial/scan/scripts/scan_bt_bridge.py`、
    `navigation/algorithms/planning/local/spatial/scan/launch/scan_advanced_param_base.xml`（与上游 `advanced_param.xml` sha256 同为 `71760e5e742cfa5eb53fc68068964ac2a99992ff8a695fa4864843085f88b4ad`）。
- 提交面：152 files changed（2,472,163 insertions / 276 deletions，其中绝大部分为 `note/进度/00_专题` 下 8 份 `result.trace.json`）；
  36 个非 `note/` 文件全部落在任务卡作用域 6 个目录内，越界 0；`.ai/` 0；`note/` 内无代码副本；未跟踪的 `evidence/build_x86_sim.log` 按要求忽略。

## 2. 逐项复核

| # | 检查项 | 结论 | 读数与说明 |
|---|---|---|---|
| 1 | 统一算法角色目录、场景解耦、fail-closed、无假选项 | PASS（含 O-1） | `scenario_adapters.py` 5 场景矩阵与 README §1.1 逐项一致；`scenarios.json` 已无 `roles` 块，仅 `default_roles`；`scenarios.py` 注入 `algorithm_catalog.catalog()` 并在 `validate_request` 调 `scenario_adapters.check`。实测：`two_floor` + `local=scan_planner` 通过；`two_floor` + `mapping=super_lio` 拒 `scenario two_floor has no mapping adapter for super_lio (supported: prebuilt_map)`；`localization=hdl` 拒；`scan_nav` + `localization=carrier` 拒；`scan_nav` + `mapping=faster_lio` 接受且 dispatch 带 `SCAN_BT_ESTIMATOR=faster_lio`。p4_hdl/p4_hdl_suite 仅 `local_native` 且 `scan_planner` 在 prepare/preflight 明确拒绝（O-1：各场景 API/固定任务下拉仍展示全目录而非场景可用子集，靠 preflight 拒绝，属设计选择但易被读成「可选项」） |
| 2 | 8 格 two_floor matrix 一致性 | PASS（含 O-4/O-5） | 8 格 `rc.txt=0`、`result.json` `ok=true`、`app_rc=0`、`preflight_rc=0`，无 `validation_error`；独立解析 `result.app.json`：`checks` 六项全 true，`local_trajectory.reason=arrived`，`carrier_distance_to_local_goal_m`、`carrier_final`、`max_xy/max_z` 与 README 表数值逐项吻合（例：r1 support/local_native 距 0.127、终态 (-5.774,1.118,1.100)、xy 0.0199、z 1.0262；r1 support/scan_planner 距 0.0578、(-5.842,1.100,1.100)、xy 0.0604、z 1.1）。`scan_planner` 四格 `local_status_tail` 为桥格式（仅 `map_version/reason/stop/velocity`）且 graph digest 与 local_native（`67e135…/5098a6…`）不同（`daadbb…/b96cca…`），确系真实切换，非伪造。r1 SCAN 两格最终文件与 `r1_rerun.log`（17:34:53/17:35:47）一致，旧跑留在 `attempts/r1_*_pre_loc_gate/`（17:27-17:29）。**README 表缺陷见 O-2** |
| 3 | validation.py 阶梯允许量合理性与 P8 | **FAIL（B2）** | 合理性：`scene.STEP_RISE=.11`、`STEP_COUNT=10`、`snap_m=.25`（scene.py:38-40；scene.py/graph/apps/manifest 同步）；水平仍 `.8dt+.08`、XY 积分仍 `.15`、到达 `position_m+.03`、碰撞函数未改，垂直/总 Z 以声明阶梯常量表达，量级有界（单帧 ≤ `.8dt+.13`；总 Z ≤ `1.15`，实测 1.015–1.100），旧 `.35` 门值必拒当前结果（`attempt2/3_old_validation` 与 `attempt2` pose jumped 记录）。但：①配对门值由 `.8dt+.10` 放宽到 `.8dt+.13`（3D 合并距离，XY 同增 3cm），README §1.3 未点明；②§5 称「未改门禁值/阈值」与 diff 直接矛盾，且 matrix PASS 依赖新门值；③未按 `note/05_复验作业单.md:72-76` P8 触发面②（改判据/门值）产出计划书补丁稿并在 `note/00_README.md` 登记一行，仅在证据 README 写条件式声明（README:80），按 F 段「只写进进度文档而不动计划书 ⇒ 视为流程未完成」。`test_scene.py` 新增用例只覆盖单点 Z 跳变（+0.11 过、+0.5 拒），未覆盖配对门值、max_z 上限、水平门值未变（O-6） |
| 4 | scan_local_bridge 安全/正确性 | **FAIL（B1，另见 O-7~O-10）** | 无直写 `/cmd_vel`：桥与 `scan_local_graph.launch` 均无 `/cmd_vel` 发布，控制器在 `/scan_local` 命名空间发 `/scan_local/cmd_vel`，桥输出 `/nav/local/cmd_vel_3d` + `/cmd_vel_raw`（生产 mux 的 `navigation` 源，唯一 `/cmd_vel` 写者仍是 mux）；`localization_ok` 默认 False 且仅在 True 时放行、否则零速（`command_velocity`）；`arrived` 后零速并保持到新 goal；参考路径按当前位姿/局部目标裁剪（含单测）；`localization` 边 `carrier.localization → local.localization` 已接线且桥真实消费。**但取消不锁存**：`on_cancel`（scan_local_bridge.py:301-310）只发一次零速+ack+status，不置任何 cancelled 状态；`on_scan_cmd`（:277-299）只判 `arrived/localization_ok`，而 `closed_loop_controller.cpp` 以 10ms 定时器持续发 `cmd_vel`（:239/:166-233），故取消后下一周期即恢复非零命令。与 `manifest_scan_local.json:12`（`cancellation: cooperative`）、graph 边 `bt.cancel_cmd→local.cancel`、`local.cancel_ack→bt.cancel_ack` 及 `local_native`/`scan_bt_bridge` 的取消锁存语义不一致；`test_scan_local_bridge.py` 5 项未覆盖 cancel |
| 5 | scan_nav flat/ramp 与 far_scan 证据诚实性 | PASS（含 O-3/O-11） | flat：`probe.json` PASS/reached/goal (-0.474,3.598)/reached_s 40.5/dist 0.03/arrived true，rc=0；ramp：PASS/reached/goal (1.5,0)/14.69s/0.012/arrived true，rc=0；目标 (1.5,0) 系 2026-11-12 斜坡诊断在册口径（见 `note/进度/v8/M5/26-11-12/SCAN-P4接入BT与斜坡诊断.md:302/343/396`），首轮误用平地目标失败留在 `attempts/scan_nav_ramp_attempt1_flat_goal/`，stack.log 确有 `Local target in collision`，README 描述成立。far_scan：`probe.json` verdict=FAIL/reason `未通过: bt_reached`，rc=1，`stack.log` 有 `[bt] localization lost: mission aborted`，README §3 明确「本卡不宣称 far_scan PASS」，与实物一致；本提交未改 FAR 代码。未见把 FAIL/attempt 写成 PASS 的表述 |
| 6 | 真机/ARM NOT_RUN 边界、真机装配选择测试、白名单 | PASS（含 O-12） | `test_scan_local_role.py` 仅做 `load_graph` + `apply_graph_overrides` + `graph_mod.check`（`real_robot`），不启动节点/硬件、无 `--execute --real`；证据无真机/ARM 执行产物；`graph_3d_robot_bt.yaml` 本体未改。作用域逐文件核对：全部非 note 改动落在任务卡 6 个白名单目录；证据位于允许的 `note/进度/00_专题`；`.ai/` 无改动 |
| 7 | 测试与证据一致性 | PASS | 独立复跑与证据计数一致：console 3 文件 **19 passed**；two_floor `test_scene.py` **18 passed**；`test_scan_local_bridge.py` **5 passed**；platform 三项（`test_manifest_v3.py` + `test_scan_local_role.py` + `test_framework.py::test_launch_specs_and_index_counts`，需 `PYTHONPATH=navigation/interfaces:navigation/platform/nav_platform/src:navigation/maps/nav_maps`）**13 passed**。证据 `tests/*.txt` 计数相符 |

## 3. 阻断项（blocker）

### B1 · `scan_local_bridge` 取消不锁存，取消后运动命令恢复

- 位置：`navigation/algorithms/planning/local/spatial/scan/scripts/scan_local_bridge.py:277-310`。
- 事实：`on_cancel` 只构造并发布一拍零速 `cmd_pub/twist_pub`、`cancel_ack`、status(`stop/cancel`)，不保存取消态；`on_scan_cmd` 仅以 `state['arrived']` 与 `state['localization_ok']` 决定是否归零。
- 后果：BT/上层发出 `/nav/local/cancel` 后，`scan_planner` 的 `closed_loop_controller`（10 ms 定时器，持续 advertise 相对 `cmd_vel`，经 `scan_local_graph.launch:61` 的 `ns=scan_local` 为 `/scan_local/cmd_vel`）继续输出，桥下一拍即把非零速度重新发布到 `/nav/local/cmd_vel_3d` 与 `/cmd_vel_raw`；取消实际只生效约 10–20 ms。与 `manifest_scan_local.json:12` 的 `cancellation: cooperative` 以及 graph 中 `bt.cancel_cmd→local.cancel`、`local.cancel_ack→bt.cancel_ack` 的契约不符（对照 `scan_bt_bridge.py:203-219` 的 `cancelled` 锁存与持续发零；`local_native` 亦锁存）。
- 覆盖缺口：`verify/test_scan_local_bridge.py` 无 cancel 用例；8 格 matrix 与 scan_nav 证据均未执行取消。
- 修复方向：`on_cancel` 置锁存标志并持续/逐拍零速，直至新 goal 到达才复位；`scan_arrival_monitor` 侧同步重置；补单测覆盖「取消→后续 scan cmd 仍为零→新 goal 解锁」。

### B2 · validation.py 判据门值变更未完成 P8 登记，且证据 README 声明与 diff 矛盾

- 位置：`subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/validation.py:134-143,160-161,196-200`；
  `note/进度/00_专题/00_T-20261221-01_算法角色与SCAN接入/README.md:34,77-81`；`note/05_复验作业单.md:57,72-76`。
- 事实：
  1. 3 处判据门值被改：pose 跳跃由 3D `≤.8dt+.08` 改为水平 `≤.8dt+.08` + 垂直 `≤.8dt+STEP_RISE+.02`；模型/ROS 配对由 `>.8dt+.10` 放宽为 `>.8dt+.13`；max_z_error 由 `≤.03*10+.05=.35` 放宽为 `≤STEP_RISE*STEP_COUNT+.05=1.15`。8 格 matrix 实测 max_z 为 1.0147–1.1000，旧门值 `.35` 必拒；`attempts/attempt2_old_validation` 与 `attempt3_old_validation` 记录旧门值下的拒绝（`pose jumped…` / `Gazebo/ROS pose mismatch…`），最终 PASS 明确依赖新门值。
  2. README §5 第 79 行写「未改门禁值/阈值」，与上述 diff 直接冲突；第 80 行只作条件式声明「若主理人认定…属于设计基线口径变更，本证据先行登记…可被撤回」。
  3. `note/05` F 段触发面②为「改判据或门值」，要求「必须同批产出计划书补丁稿，并在 `note/00_README.md` 登记一行」，并明确「只写进…进度文档而不动计划书 ⇒ 视为流程未完成」。本提交未触及 `note/00_README.md`/`note/05`/计划书；任务卡第 4 条验收明列「涉及设计基线口径按 P8 登记」。
- 要求：由主理人裁定是否属设计基线口径变更；若属，补计划书补丁稿与 `note/00_README.md` 登记行并订正 README §5 的「未改门禁值/阈值」表述；若不属，也应明确书面裁定而非以条件句留在证据文档。

## 4. 非阻断项（O）

- **O-1** 场景/固定任务/自由场景的可选算法下拉展示统一全目录（如 `two_floor` 展示 `mapping=super_lio/faster_lio`、`far_scan` 展示 `mapping=prebuilt_map`），不支持的组合只在 prepare/preflight 拒绝。行为满足「preflight 明确拒绝原因」，但与「不以假选项充数」的字面读法有张力，建议后续把可选项按适配器矩阵过滤或在 UI 标明「preflight 会拒绝」。
- **O-2** 证据 README §2 表头 11 列（含「到达原因」）而 8 行数据均只有 10 格，缺少「到达原因」单元，数值整体左移一列（如「到达原因」列显示 0.127、「载体距局部目标」列显示坐标三元组）。数值本身与 `result.json`/`result.app.json` 一一吻合，但表头错位，应补齐或删列。
- **O-3** scan_nav flat 证据时序早于最终脚本/launch：flat 运行 17:36:35–17:37:55 UTC，而 `scan_nav_sim.launch` mtime 17:37:14 UTC、`v_scan_bt.sh`/`bt_scan_probe.py` mtime 17:40:55 UTC（ramp 17:40:59 起跑，晚于脚本落盘 4 s，且 goal 为 1.5/0 与最终脚本一致）。flat 跑使用的是旧的 `flat_adv=$(find scan_planner)/launch/advanced_param.xml` 与旧脚本（未传 estimator）；因新旧参数文件 sha256 相同（`71760e5e…`）且默认 estimator 同为 `super_lio`，功能等价，但提交后的 `flat_adv=$(find scan)/launch/scan_advanced_param_base.xml` 路径在 flat 场景未被实际跑过（ramp 用的是未改的 `slope_adv`）。
- **O-4** matrix 8 格不是同一文件快照：preflight `canonical_src_files` 依次为 r1 support_local_native=3134（17:26:00）、r1 pct_local_native=3141（17:28:01）、r2 support_local_native=3141（17:30:03），其余 5 格=3143。`validation.py`/`scene.py` 在首跑前已定稿（17:25:30/01:06），`app_runner_prepare.py` 在 r1 support_local_native 起跑后 11 s（17:26:11）有写入；`scan_local_bridge.py` 在 r2 support_local_native 之后落盘（17:30:44），但其后的 r2 scan_planner 两格与 r1 rerun 为 3143。README「8 次…（最终代码）」字面不严，建议注明各格实际文件计数/覆盖关系；r2 覆盖了全部 4 组合。
- **O-5** `scan_local_bridge.py` 在 goal 回调无条件 `state['arrived']=False`（:248-251）；而真机图 `graph_3d_robot_bt.yaml` 用 `nav.fw.path_goal3d` 作为 `/nav/local/goal` 唯一写者，`path_goal_node.py:71,440-446` 在末点距位姿 >0.03 m 时每 0.5 s 重发末点；`scan_arrival_monitor.py` 收到 goal 即重置窗口，`settle_s=1.0`（而 SCAN 控制器 `finish_dist=0.15`）。若在真机图选择 `scan_planner`，到达信号可能永远无法稳定锁存（goal 每 0.5 s 清窗），且桥的 arrived 被反复清除。真机执行 NOT_RUN 故列非阻断，但属真实图适配的已知风险，复工前需联调或把 `path_goal` 的末点刷新策略与桥/到达观测对齐。
- **O-6** `test_scene.py` 新增回归只验证单点 Z 跳变 ±0.11 与 +0.5，未覆盖配对门值（`.8dt+.13`）、max_z_error 上限（1.15）、水平门值仍 `.8dt+.08`，也未验证新门值下合法/非法边界反例的成对断言。
- **O-7** `manifest_scan_local.json` 声明输入 `map`（`/nav_support_map`）与 `obstacles`（`/nav/local/obstacles`），但 `scan_local_bridge.py` 两者均未订阅；`scan_local_graph.launch` 的 `map_topic` 参数无消费者；two_floor 图无 `/cloud_registered` 发布者（6 个实例），桥实际以空感知栅格+参考路径跑通。SCAN 局部在 two_floor 当前是「参考路径跟踪」，`supports_dynamic_obstacles: true` 与障碍响应未被接线/验证。
- **O-8** `scan_local_graph.launch:36` 固定 `<arg name="is_real_world" value="false"/>`、`cloud_is_world=true`、`need_extrinsic=false`，而 manifest 声明同时支持 `real_robot`；真机仅通过 graph 检查，真实传感器的 `is_real_world`/点云 frame/外参路径未做真机适配与验证（NOT_RUN 下可接受，但不宜被读成真机可用）。
- **O-9** 桥对 `localization_ok` 变 False 不即时发零，只在下一拍 `/scan_local/cmd_vel` 到达时归零；若控制器停发仍可能保留上一拍命令（mux 有 0.4–0.5 s 超时兜底）。建议在 `on_localization(False)` 立即发零并锁存。
- **O-10** `scan_local_bridge.py` 丢弃 `closed_loop_controller` 的 `angular.z` 与 `linear.z`；two_floor 校验本就要求零角速度（fixed-heading），但真机/3D 语义下航向控制未平移，属已知能力边界。
- **O-11** scan_nav 的 `mapping=faster_lio` 选项已接线（`SCAN_BT_ESTIMATOR`→`scan_nav_sim.launch estimator`→`m2_mapping.launch`）但本卡证据只跑了默认 `super_lio`；非假选项，建议在后续回归中至少补一次 faster_lio 或标明未复测。
- **O-12** 提交体量 152 文件 / 约 247 万行新增，主因是 8 份 `result.trace.json` 入库；属既有证据范式，但建议后续对 trace 采用摘要+关键片段/索引以控制仓库体积。
- **O-13** far_scan 的既有 FAIL 归因「R5-01 已在册残余」仅有 `stack.log` 的 `localization lost` 与 `E_FAR_STALE_WAYPOINT` 现象支撑；本复核未独立回归验证其确非本卡引入（本卡未改 FAR/地图，改动面核对支持该归因）。

## 5. 复核读数原件摘要

- HEAD=`91ffaea69f7f85ce9acabfd1860e969fc3c91ca4`；`git status --porcelain` 仅有未跟踪 `note/进度/00_专题/00_T-20261221-01_算法角色与SCAN接入/evidence/build_x86_sim.log`（按要求忽略）。
- `pytest` 复跑：console `19 passed`；`two_floor_nav/test_scene.py` `18 passed`；`test_scan_local_bridge.py` `5 passed`；platform 三项 `13 passed`。
- 8 格 matrix：`rc=0` 全过、`ok=true` 全过、`checks` 六项全 true、无 `validation_error`；表值逐项与 JSON 相符（仅表头错位，见 O-2）。
- 代码差异核对：`validation.py` 3 处门值变更；`scan_local_bridge.py` 无 `/cmd_vel` 发布、无取消锁存；`scan_advanced_param_base.xml` 与上游 `advanced_param.xml` 同 sha256。
