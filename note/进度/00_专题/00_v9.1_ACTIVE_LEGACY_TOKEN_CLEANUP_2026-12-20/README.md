# 2026-12-20 · 清理活跃代码/脚本/文档中的剩余中性外命名残留

> 最新更新时间：2026-12-20 CST。任务 `T-20261220-06`。真实基线 HEAD `bfa3e34a3472e1c7b5c5ba6bb8075fb561ed7913`（创建任务卡时元信息误填了一个不存在的 SHA，已在本卡工作笔记与本文订正，不改 bridge 生成字段）。

## 范围与改动

仅修改任务卡白名单内 25 个已跟踪文件；把活跃内部变量/构建变量/头文件 guard/文档标题中的 `V8*`、`LITE3*` 命名改为中性名，不改变原有逻辑与配置值。

| 文件 | 改动 |
| --- | --- |
| `navigation/platform/nav_platform/framework/README.md` | `V8_HOT_SWAP_*` → `HOT_SWAP_*`（与 `runtime/hotswap.py` 现有 `HOT_SWAP_*` 实装对齐） |
| `navigation/platform/nav_platform/CMakeLists.txt` | `V8P_RUNTIME_DIRS` → `NAV_RUNTIME_DIRS`；`V8P_SCRIPTS` → `NAV_SCRIPTS`；`V8P_NODES` → `NAV_NODES` |
| `navigation/platform/nav_platform/framework/tests/test_asset_paths.py` | 局部常量 `V8P` → `PLATFORM`（5 处） |
| `navigation/platform/nav_platform/framework/tests/test_graph_wiring.py` | 局部常量 `V8P` → `PLATFORM`（13 处）；docstring「lite3 两张 BT 图」→「载体两张 BT 图」 |
| `navigation/platform/nav_platform/framework/tests/test_node_entrypoints.py` | `V8P` → `PLATFORM`（2 处） |
| `navigation/platform/nav_platform/framework/tests/test_p2_probe_contract.py` | `V8P` → `PLATFORM`（3 处） |
| `navigation/platform/nav_platform/framework/tests/test_execution.py` | 局部常量 `LITE3` → `ROBOT_GRAPH`（路径值不变，仍为 `configs/robot/graph_3d_robot.yaml`） |
| `navigation/platform/nav_platform/framework/tests/test_robot.py` | `LITE3` → `ROBOT_PROFILE`；`LITE3_V2` → `ROBOT_V2_PROFILE`（路径值不变） |
| `navigation/platform/nav_platform/framework/tests/test_hotswap.py` | docstring 去 `V8-X3`；测试夹具路径 `/nonexistent/v8-hotswap-new` → `/nonexistent/nav-hotswap-new` |
| `navigation/platform/nav_platform/framework/tests/test_select.py` | docstring 去 `V8-X3` |
| `navigation/platform/nav_platform/framework/tests/test_stair_ahead.py` | 注释中的旧包名 `v8_algorithm` → 「FAR 算法侧」 |
| `navigation/platform/nav_platform/framework/tests/test_platform_dependency_policy.py` | docstring 去具体旧包名；`FORBIDDEN` 保留旧包名作为依赖回归守卫（见保留边界） |
| `navigation/platform/nav_platform/framework/tests/test_capability_selection.py` | 注释「real_robot/lite3」→「真机 profile」 |
| `navigation/platform/nav_platform/configs/robot/check_gait_contract_template.py` | `V8 = HERE.parents[1]` → `PLATFORM_ROOT = HERE.parents[1]`（值不变） |
| `navigation/platform/nav_platform/src/nav_platform/runtime/selector.py` | docstring 去 `V8-X3 v0.1`；HTML `<title>` 与 `<h1>` 的「V8 组件选配」→「导航组件选配」 |
| `navigation/platform/nav_bt/include/nav_bt/arrival_budget.hpp` | include guard `LITE3_BT_*` → `NAV_BT_*` |
| `navigation/platform/nav_bt/include/nav_bt/arrival_progress.hpp` | 同上 |
| `navigation/platform/nav_bt/include/nav_bt/bt_policy.hpp` | 同上 |
| `navigation/platform/nav_bt/include/nav_bt/cancel_origin.hpp` | 同上 |
| `navigation/platform/nav_bt/include/nav_bt/goal_queue.hpp` | 同上 |
| `navigation/platform/nav_bt/include/nav_bt/task_identity.hpp` | 同上 |
| `navigation/platform/nav_bt/README.md` | `the V8 3D planner` → `the 3D planner` |
| `subprojects/simulation/ws/src/gazebo_sim/CMakeLists.txt` | `LITE3_GAZEBO_SCRIPTS` → `GAZEBO_SIM_SCRIPTS`（保留 `lite3_planar_drive` 目标/插件名） |
| `subprojects/simulation/ws/src/gazebo_sim/scripts/m2_env_probe.sh` | `LITE3_DRIVERS` → `DRIVERS_DIR` |
| `scripts/verify/v_platform_install_smoke.py` | `/tmp/v8p_probe` → `/tmp/nav_platform_probe`；局部变量 `v8p` → `platform_path` |

## 保留边界

- 真实机型/模型资产名保留：`configs/robot/lite3_robot_v2.json`、`Lite3.urdf` / `Lite3.xml`、`lite3_policy.onnx`、`a5_v8x1_*`、仿真载体 `lite3_planar` / `lite3_planar_drive` / `assets/robots/lite3/`、`LITE3_DEMO_*`（Lite3 策略交互演示）、`tooling/systemd` 真机服务 `LITE3_*` 环境与协议资产路径。
- 协议 magic 保留：`V8BD` / `V8TM`。
- 历史面不改：`note/`、`data/`、`archive/` 内的旧证据、旧 R5 结果、旧失败记录与历史链接路径；`framework/README.md`、`nav_bt/README.md` 中指向 `note/进度/v8/`、`note/计划书v8/` 的链接为历史文档路径，仅作追溯。
- 功能性遗留字面量保留：`test_platform_dependency_policy.py` 的 `FORBIDDEN = ('v8_algorithm', 'nav_grid', 'simulation')`（旧依赖包名守卫）；`scripts/verify/v_platform_install_smoke.py` 的 `legacy_source_present` 检查旧源码路径 `/opt/ros1-slam/ws/src/90_platform/v8_platform`（用于确认容器未挂旧源码）；`gazebo_sim` 资产 `.world` 中 `<visual name="v8">`/`v80…v89` 为几何可视对象编号，与版本名无关，未改。
- 作用域外仍余若干历史切片式 docstring/注释（如 `runtime/hotswap.py` 首行），本卡不越界修改；如需进一步中性化，另开任务卡按白名单处理。

## 独立 L1 复核与低项处置

- 首轮独立 L1（`L1_独立复核报告.md`，被审提交 `f20fef6dbc10c10c6cd9b3a2853370de212a78bc`）：结论 PASS，blocker 0 / medium 0 / low 4 / info 4。
- 白名单内低项 L-01（`framework/README.md` 仍写 `real_robot/lite3`）、L-02（`gazebo_sim/README.md` 与 `m2_mapping.launch` 的 `v8`/`V8-X1` 文字）、L-03（`nav_bt/README.md` 的旧包名说明）已在后续文档订正提交处理；仅文档/注释，不改逻辑与配置。
- 低项 L-04（白名单外活跃源码/文档仍有历史切片号等文字，约 118 行/73 文件）按任务卡红线不越界修改，留待后续按白名单另卡清理；本卡保留边界中的历史链接与资产名不变。

## 验证读数

- 语法/静态：修改的 14 个 `.py` 经内存 `compile()` 通过（`PY_SYNTAX_OK 14`）；`bash -n subprojects/simulation/ws/src/gazebo_sim/scripts/m2_env_probe.sh` 通过；`git diff --check` rc=0。
- 旧 token 残留：对 25 个修改文件的 `git diff --name-only | xargs grep -nE '\bV8P\b|\bV8P_[A-Z]|V8_HOT_SWAP|LITE3_BT_|LITE3_GAZEBO_|LITE3_DRIVERS|\bv8p\b|/tmp/v8p_probe'` 零命中。
- nav_bt 纯头文件 C++ 测试（`g++ -std=c++17 -Wall -Wextra -I navigation/platform/nav_bt/include`）：`test_arrival_budget`、`test_arrival_progress`、`test_bt_policy`、`test_cancel_origin`、`test_goal_queue`、`test_task_identity` 全部 rc=0。
- nav_bt Python 测试（`test_navigation_contract.py` + `test_bt_stage_marker.py` + `test_goal_gate_policy.py`，带 `PYTHONPATH=navigation/platform/nav_bt/scripts`）：`Ran 24 tests ... OK`。
- Framework 定向 11 模块（`test_asset_paths`、`test_graph_wiring`、`test_node_entrypoints`、`test_p2_probe_contract`、`test_execution`、`test_robot`、`test_select`、`test_hotswap`、`test_stair_ahead`、`test_platform_dependency_policy`、`test_capability_selection`，带 `ROS1_SLAM_ROOT` / `NAV_ASSET_ROOT` / 完整 `PYTHONPATH`）：`Ran 122 tests in 49.027s, FAILED (errors=4)`。4 个 error 为同一既有校准配置缺件（`E_CALIBRATION_PROFILE: E_EXTRINSIC_NO_PROFILE: no profile for simulation/lite3/mid360/faster_lio/extrinsic_est_en=False/robot=generic_sim`），命中 `test_graph_wiring.GraphWiringTest.test_supported_graphs_render_connected` 的 3 张 `graph_3d_m2_lio_*` 图与 `test_execution.ExecutionTests.test_calibration_profile_is_selected_from_context_and_fails_closed`；与本次变量重命名无关。
- 既有失败归因复核：在 `/tmp/t06_base` 以 `git worktree add --detach ... bfa3e34a3472e1c7b5c5ba6bb8075fb561ed7913` 检出未修改基线，运行 `test_graph_wiring` + `test_execution`：`Ran 47 tests ... FAILED (errors=4)`，4 个 error 用例名与异常文本完全一致（复核后已移除临时 worktree）。
- `check_gait_contract_template.py`：主测/注入有效性/反控/字段一致性 4 步通过；注入点存在性断言失败 `('注入点文件不存在', 'navigation/algorithms/common/local_motion/scripts/cmd3d_mux_node.py')`。基线 worktree 同一断言同样失败，且本次仅将 `V8` 改名为等值 `PLATFORM_ROOT`（`HERE.parents[1]`），属既有路径漂移，未在本卡顺手改逻辑。
- 文档门禁：`python3 -B scripts/dev/dev.py docs --check` 输出 `一致`（rc=0，43 页、缺失/过期 0、多余 0、断链 0）；`python3 -B scripts/dev/dev.py lint` rc=0（仅既有孤儿/戳失真提示）。

## 边界

- 未进真机、未跑 ARM，真机/ARM NOT_RUN；未启动 Gazebo 运行。
- 只 commit 不 push；旧失败证据不回改；`/home/ysc` 只读未写。
- `note/` 仅放本文档，无代码/脚本副本。
