# T-20261216-04 · 2D 算法残留清理

> 任务卡：`.ai/tasks/T-20261216-04.md`；基线 `973841e7`。目标：清理仓库内残留的 2D 导航/算法执行资产、
> 注册声明与失真引用，保留历史证据与守卫反控，使当前 3D 主链不再保留 2D 算法代码、入口或构建依赖。
> 真机/ARM 保持 NOT_RUN；旧失败证据不回改；只 commit 不 push。

## 0. 结论

- **执行资产清理**：删除 2D `move_base` Action 执行器及其 launch/tree/test/runtime test
  （`nav_bt/scripts/navigation_executor.py`、`bt_navigation.launch`、`navigate_with_action.xml`、
  `nav_bt/scripts/test_navigation_executor.py`、`scripts/verify/test_bt_navigation_runtime.py`）；
  nav_bt 移除 `actionlib`/`actionlib_msgs`/`move_base_msgs` 依赖；删除仿真孤儿 `mbf_goal_bridge.py`、
  `mj_bridge_nav.launch`、`m2_free_map.py`；`m2_teb.launch` 去除 2D 残留并更名 `m2_sim_base.launch`
  （`mode_sim_bt.launch` 等引用同步）；`sim_pose.py` 仅保留 `--start/--status`（删除 move_base/MBF 目标与取消分支）；
  `retake_driver.sh` 移除 DWA 段并更新模式名；`precheck.py` 去除旧 2D costmap 路径；`console/bt_tree.py`
  内置树列表移除已删 action 树。
- **注册声明清理**：删除 `registry/data/manifests/` 的 `manifest_controller_dwa_adapter.json`、
  `manifest_global_planner_apt.json`、`manifest_map_server_apt.json` 及 provenance 对应条目（含孤儿 teb 条目）；
  新增 3D 在册声明 `manifest_map_file.json`、`manifest_global3d_topic.json`、`manifest_local_native.json`
  （共 13 件，替代 2D 声明以保留组合/接线测试基栈）。`adapters/declarations.py` 去掉 2D 损失声明并改用 3D 矩阵；
  `adapters/io_match.py` 支持 schema 精确匹配与任务外部端口白名单；`composer.py` 锁输出按规范顺序排序保证选择序无关；
  registry/composer/adapters/orchestrator/regression 测试同步为 3D 栈并保持正反控。删除死脚本 `regression/a1_combo_matrix.py`。
  冻结分母 `calibration_data.py` 的 `denominators.combos` 显式解封登记（4 个 2D 组合→2 个 3D 组合，cell 112→56），
  unfreeze_log/digest 同步，回归测试恢复与 FROZEN 分母绑定的锚定断言；note/07 追加 §八登记（M2 harness 轴不变）。
- **构建与文档**：`docker/Dockerfile` 删除 2D 导航 apt 包（costmap-2d/nav-core/global-planner/base-local-planner/
  move-base/teb/dwa/mpc/stvl/sob-layer/map-server；保留 `move-base-flex` 仅因 3D Support 兼容接口仍引用
  `mbf_msgs/GetPathAction`，保留 `grid-map` 供 gait_guard 的 `grid_map_msgs`）；活跃 README/契约/参数表/网页/
  console stacks 去掉把 2D 栈描述为现行的内容；`docs_lint` 基线红继续如实记录。
- **明确保留的测试替身/契约夹具**：`framework/fixtures/manifests/manifest_{global2d,local2d,map2d,nav2d_mux}.json`
  中 `manifest_map2d` 已改为 `nav_platform/map2d_test_double`（`test_double: true`，不再引用已删 map_server），
  `manifest_global2d/local2d` 为 `*_test_double`；`manifest_nav2d_mux` 是边界链测试夹具，include 现行共享
  `navigation_safety/launch/60_safety.launch`（安全 mux，不是 2D 算法）。`framework/fixtures/graphs/graph_2d*.yaml`、
  `contracts/fixtures/*2d*`、`registry/fixtures/*2d*` 等均为离线契约/维度/负控测试夹具，本卡不删以避免削弱平台
  维度/装配测试；无真实 2D 导航包、launch、apt 算法或注册声明留在生产链接入面。
- 历史边界：`note/`、`archive/`、`data/maps/legacy/`、web 历史 2D MBF 账本与冻结校准值不回改；
  `scripts/verify/nav_isolation.py` 等退役守卫反控保留。真机/ARM NOT_RUN；无判据门值/阈值变更；
  仅冻结分母组合表按解封流程显式登记（见 §0/§1），note/07 追加登记。

## 1. 变更清单（主要）

| 类别 | 文件/目录 | 变更 |
| --- | --- | --- |
| 删除 | `navigation/platform/nav_bt/scripts/navigation_executor.py` 等 5 件 | 2D move_base Action 执行链与测试退役 |
| 删除 | `subprojects/simulation/ws/src/gazebo_sim/scripts/{mbf_goal_bridge.py,m2_free_map.py}`、`launch/mj_bridge_nav.launch` | 2D MBF/free-map 残留 |
| 更名/改造 | `launch/m2_teb.launch -> m2_sim_base.launch`；`sim_pose.py`；`retake_driver.sh`；`precheck.py`；`mode_sim_bt.launch` | 去 2D 打包与分支，仅保留仿真底座/3D 入口 |
| 注册/契约 | `registry/data/manifests` 3 删 3 增；`provenance_core.json`；`adapters/{io_match,declarations}.py`；`assembly/composer.py` | 2D 声明删除、3D 声明替换、负控更新 |
| 测试/目录 | `nav_platform` adapters/composer/registry/orchestrator/regression 测试与 README；`console/bt_tree.py`；`scripts/verify/check_bt.sh`；`verification/catalog.py`；`pyst_face.txt` | 同步 3D 栈、移除退役件入口 |
| 文档/镜像 | `docker/Dockerfile`；`docs/contracts/planning_contracts.md`；`navigation/platform/nav_platform/README.md`；`configs/robot/SIM_TO_REAL_PARAM_SHEET.yaml.template`；`gazebo_sim/README.md`；`web/index.html`；`stacks.json`；`cmd_vel_mux.yaml` | 去除 2D 现行描述与 2D apt |

## 2. 验证

- 通过：`adapters/tests/test_declarations.py` 4、`test_io_match.py` 6、`composer/test_composer.py` 22、
  `registry/test_manifest_versions.py` 4、`registry/test_registry_service.py` 4、`registry/test_registry.py` 21、
  `orchestrator/test_orchestrator.py` 15、`regression/test_regression.py` 9、
  `framework/tests/test_capability_selection.py` 22、`nav_bt/test/test_navigation_contract.py` 2、
  `nav_bt/scripts/test_goal_gate_policy.py` 17、`console/test_bt_tree.py` 5、`console/test_console_features_api.py` 4、
  `gazebo_sim/scripts/test_sim_pose.py` 4、`scripts/verify/test_nav_isolation.py` 39；`target_workspace.py plan --target x86_sim`
  rc=0（46 packages，external 列表无 2D 导航包）；shell 语法 `bash -n` 通过；`git diff --check` 0。
- 既有基线红（未在本卡引入/不属本卡）：`console/test_bt_config.py` 2 项参数键漂移（本卡未改 bt_console 配置/代码逻辑）；
  `scripts/ops/compile_notes.py --check` 04 段数 567≠537（本卡追加 note/04 节后 +1，基线 567 同源）；
  `lint_notes.py` 断链 41/空件 0 等既有基线（新证据无断链）。

## 3. 清理后的残留口径

`grep` 仍会命中的只分三类：①退役说明/守卫反控（如 `test_navigation_contract.py` 断言旧树不存在、
`nav_isolation.py` 的 costmap_2d 插件守卫、`v_scan_p*` 的 F9 互斥计数）；②历史证据/账本（note/、archive/、
web 历史 2D MBF 行、`calibration_data.py` 冻结标识）；③上述离线契约测试替身夹具与 Dockerfile 退役说明。
不再存在可执行 2D 导航算法包、launch、脚本入口或 `registry/data` 现行声明。

## 4. 证据清单

`README.md`、`tests.txt`、`code_checks.txt`、`docs_lint.txt`、`L1_独立复核报告_T04_r1.md`（后置归档）。
