# T-20261223-08：固定/自由测试任务停止与取消接口及按钮

> 边界：仅 x86 仿真与受控测试；真机与 ARM **NOT_RUN**；仅本地提交，不 push；未触碰既有他人改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）。

## 1. 问题与目标

- 用户反馈：任务台只有自由建图的「结束建图并保存」可停止；固定任务（two_floor、自动建图/观察、R5）与自由导航任务没有停止按钮；`POST /api/tasks/runs/<id>/stop` 仅接受手动 `mapping_save`，对固定任务返回 `400 only mapping_save tool runs can be stopped`，用户无法在页面主动停止卡住/长时任务。
- 目标：
  1. 后端 `/api/tasks/runs/<run_id>/stop` 支持活跃的固定/自由任务统一停止；
  2. 停止后安全清理运行进程/栈并记录 `cancelled` 终态；
  3. ①固定任务卡与②自由导航卡增加停止按钮，显示「停止中 / 已停止」；
  4. 保持手动自由建图原有停止并归档 PCD 语义。

## 2. 实现

- `subprojects/console/console/agent.py`
  - 新增 `stop_task_run()`：按 `sim_tool` / 场景（`two_floor` 固定或自由导航、`selfbuilt` mapped_app）/ R5 分发；未知运行 404、已结束（`done/failed/cancelled`）409、重复停止 202 `already_requested`、非活跃 409；请求先落盘 `stop_requested=true`，所有返回分支（404/409/重复 202/202/503）统一写 `task_stop` 审计（round2 加固）。
  - `sim_tool`：为全部工具运行创建运行级 `stop_event` 并放入 `TOOL_STOP_EVENTS`；停止置事件并写 `stop_requested`；手动 `mapping_save` 仍调用 `reset_teleop_for_run()` 并保持 `done` + PCD 归档；定时工具（如 `mapping_auto`）停止后状态 `cancelled`、`success=false`、`stopped=true`、`error='stopped by user'`，若导出 PCD 仍归档。
  - 场景：新增 `_container_run_pids()`/`_signal_scenario_run()`，按精确 `run_id` 在容器内向对应 `two_floor_nav.py` 或 `app_runner.py` 发 SIGINT（`pgrep -f` 锚定模式避免误伤其他 run；容器内无匹配时回退宿主进程组 SIGINT）；信号失败回滚 `stop_requested` 并返回 503，成功返回 202 与 `signal` 说明。`_scenario_watch` 对 `stop_requested` 运行写 `status=cancelled`、`success=false`、`stopped=true`、`error='stopped by user'`。
  - R5：对进程组发 SIGTERM，`_r5_watch` 同样写 `cancelled` 终态。
  - HTTP 停止路由替换为调用 `stop_task_run()`（保留同源/Content-Type 校验）。
- `subprojects/console/console/sim_tools.py`
  - `execute_tool(..., manual_event=None, stop_event=None)`：启动每个栈前检查停止事件（可跳过未启动栈）；定时模式使用 `stop_event.wait(duration)` 可被提前唤醒；手动模式保持等待 `manual_event`；结果增加 `stopped`。
- `subprojects/console/console/ui/console.html` & `ui/assets/console/console.js`
  - 固定任务工具栏新增「停止任务」`#fixed-task-stop`；自由导航工具栏新增「停止导航任务」`#free-stop`，默认禁用；
  - 新增 `runStatusLabel`（`cancelled→已停止`，带 `stop_requested` 的 starting/running→停止中）、`syncRunStop`（仅活跃且未请求停止时启用）、`stopTaskRun`/`stopFixedTask`/`stopFreeScenario`（调用 `/api/tasks/runs/<id>/stop`，成功后显示停止中）；轮询把 `cancelled` 视为终态；自由导航最新运行匹配放宽到所有 `task_kind=free_nav`（含 `selfbuilt` mapped_app）；自由建图原有「结束建图并保存」保留。
- `subprojects/console/console/README.md` 增补停止接口/按钮说明与语义。

## 3. 自动化验证

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| 受影响 7 个 Python 套件（含新增 `test_task_stop.py`） | **67 tests OK**, rc=0（6.367 s） | `evidence/tests/console_selected.txt` |
| Console 全量 unittest discover | **134 tests, 1 error**（`test_executor_ros` 导入 `rospy` 失败，既有宿主无 ROS 基线；其余 133 项通过） | `evidence/tests/console_discovery.txt` |
| `node test_mission_events.js` | ALL PASS | `evidence/tests/test_mission_events.txt` |
| `bash subprojects/console/console/check_console.sh` | ALL PASS | `evidence/tests/check_console.txt` |

- 文档门禁基线（新 note 暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有）/ 孤儿 72（既有 69 + 本专题 README 与两轮 L1 报告 3 份未建入口）/ 戳失真 33（既有）/ 空件 0 / 同名 4 组（新增 `L1_独立复核报告_r2.md` 与 T-07 同名，属专题报告命名口径）；未修改既有基线。
- 新增/更新测试要点：
  - `test_task_stop.py`：sim_tool 停止置事件/写 `stop_requested`/重复请求/已结束 409；404/409/重复 202 的 `task_stop` 审计落盘；手动映射停止调用 teleop 复位；场景停止 202 与信号失败回滚 503、非活跃 409；mapped_app 与 two_floor 的容器匹配模式（`app_runner.py` / `two_floor_nav.py`）、容器无 pid 回退宿主进程组、pgrep 错误传播；R5 killpg SIGTERM；未知 404、错 Content-Type 415、跨源 403；`_scenario_watch`/`_r5_watch` 在 `stop_requested` 下写 `cancelled` 终态并清理注册表。
  - `test_sim_tools.py`：`mapping_auto` 定时 `stop_event` 提前唤醒并逆序停栈；预置停止事件跳过启动；launch 定时工具被停止后 state/result 记 `cancelled/stopped` 且清理 `TOOL_RUNS/TOOL_STOP_EVENTS`。
  - `test_console_ui_features.py`：固定/自由停止按钮 ID、`stopFixedTask`/`stopFreeScenario`/`stopTaskRun`/`runStatusLabel`/`syncRunStop`、`已停止`/`停止中` 与按钮绑定静态断言。

## 4. 运行态验证（x86 仿真，Console 8780 新代码）

### 4.1 固定工具任务停止（`sim_mapping_auto` 120 s 提前停止）

- 运行 `run-20261223-172921-fbd338`（`duration_s=120`，`world=m1_world.world`），待日志出现 `start mapping_drive: ok` 后调用 `POST /api/tasks/runs/<id>/stop`（见 `evidence/runtime/fixed_tool_stop/`）：
  - 首次 202 `stopping=true`；立即重复请求 202 `already_requested=true`；
  - 日志：`stop requested before duration elapsed` → `stop mapping_drive` → `stop mapping_save（saved PCD）` → `stop sim_m1` → `tool mapping_auto finished: cancelled`；
  - state：`status=cancelled, success=false, stopped=true, cancelled=true, error='stopped by user', stop_requested=true, returncode=0`；result：`ok=true, cancelled=true, stopped=true, failures=[]`；PCD 归档 `m1_world/map2026122305`（33432 点，哈希见 `collection_pcd_sha256.txt`）；
  - 清理后容器无 `m1_gazebo / m2_mapping / mapping_drive / console_demo_mux / safe_cmd_vel_mux` 残留（`evidence/runtime/leftover_all.txt`）。

### 4.2 自由导航任务停止（`free_nav_two_floor_open`）

- 运行 `run-20261223-173026-7fb8b3`（`task_kind=free_nav`, `scenario=two_floor`），待容器内 `app_runner.py` 启动后调用 `/stop`（见 `evidence/runtime/free_nav_stop/`）：
  - HTTP 202 `stopping=true`，`signal='SIGINT container pid(s) 352349'`；
  - state：`status=cancelled, success=false, stopped=true, error='stopped by user', stop_requested=true, returncode=2`；日志显示 `two_floor_nav.py` 收到 SIGINT 后向 `app_runner` 进程组转发 SIGINT，`app_runner` 执行 `finally` 清理并抛 `KeyboardInterrupt`（随后因未写 `result.app.json` 打印缺文件错误，属既有中断行为，清理完成）；清理后容器无 `two_floor_nav/app_runner/app_world.launch/gzserver` 残留。
  - 该 run 被停止时尚未到目标，因此无 `result.json` 成功产物，符合取消语义。

### 4.3 Console UI 固定任务停止按钮实测

- 页面 `http://127.0.0.1:8780/console.html` 加载后固定任务按钮存在；在 `run-20261223-173201-ad06b1`（`sim_mapping_auto` 120 s）运行中 `#fixed-task-stop` 可用、`#free-stop` 存在；DOM 点击停止按钮后立即显示禁用/「停止中」，轮询观测到后端 `status=cancelled, error='stopped by user'`、页面状态 `已停止`（见 `evidence/runtime/ui_fixed_stop/ui_browser_summary.txt`）。
- 该次在栈启动过程中停止：日志 `stop requested before starting mapping_drive`，已启动的 `mapping_save/sim_m1` 逆序停止并归档 `m1_world/map2026122306`，终态 `cancelled`，无进程残留。

## 5. 残余与边界

- 自由导航取消日志保留既有 `app_runner` `KeyboardInterrupt` traceback/缺 `result.app.json` 输出；最终清理与 `cancelled` 状态正确，如需无 traceback 的优雅中断需修改平台 `app_runner` 信号处理（本卡未扩大范围）。
- 场景停止通过容器内精确 `run_id` 匹配进程发送 SIGINT；`two_floor` 自由导航已实测，`selfbuilt` mapped_app 模式与 R5 killpg 仅单测覆盖（未单独真跑）。
- UI 方面：固定任务停止按钮已通过无头浏览器点击实测；自由导航停止按钮通过静态 UI 测试与同一后端接口的自由导航实跑覆盖，未在浏览器内单独点击。
- 真机与 ARM **NOT_RUN**；不 push；8780 agent 已重启加载新代码；未触碰既有 `M navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `?? docs/architecture/`。

## 6. 独立 L1 复核

- Round1：`L1_独立复核报告.md` 对提交 `6fd7e9f3` 四条验收判据 **PASS**；非阻断缺口包括 404/409/重复 202 分支未写 `task_stop` 审计、重启后陈旧 `stop_requested` 202、手动建图启动前停止记 done 无 PCD、mapped_app/R5/自由导航按钮未全部单独实跑、无 SIGKILL 升级、自由导航 `app_runner` traceback、leftover 证据偏简。
- Round2：`L1_独立复核报告_r2.md` 对 HEAD `3d2fd791`（含审计修复 `d014910e` 与 docs 基线同步）最终 **PASS**，确认所有 17 个返回分支均经 `finish()` 写 `task_stop` 审计且每次请求恰好一条，round1 审计缺口 **CLOSE**；只读复跑 67 tests OK、mission events ALL PASS、check_console ALL PASS、discover 134 tests/1 error（`test_executor_ros` 缺 rospy 基线）、pitfall preflight ok；三组运行证据、两份 PCD 哈希、leftover、UI 摘要、ACL/无代码件均核对一致。
- 其余残余保持非阻断并在 README/报告如实披露：重启后陈旧 `stop_requested` 202、手动建图栈启动前停止记 done 无 PCD、mapped_app/R5/自由导航按钮未全部单独实跑、无 SIGKILL 升级、自由导航 `app_runner` KeyboardInterrupt traceback/缺 result.app.json、重复 202 审计结果用 detail 区分。真机/ARM NOT_RUN，不 push。
