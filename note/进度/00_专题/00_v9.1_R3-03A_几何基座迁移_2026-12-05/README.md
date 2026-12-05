# v9.1 R3-03A 几何基座迁入 `navigation/algorithms/common/geometry` · 证据

- 任务卡：`T-20261205-10`（Qoder 代次 1）
- 基线提交：`cc996b52`（证据比对基线；会话开工时 `main` HEAD 为 `2d9421dd`）
- 执行日期：2026-12-05 CST
- 目标：把 `support_map.py`（support/contact 栅格基座）与 `v8_grid` 包从 `ws/src/80_algorithm/` 迁入 R3 目标目录 `navigation/algorithms/common/geometry/`，归入既有 `navigation_geometry` Python 发行（pyproject `packages = ["navigation_geometry", "v8_grid"]` + `py-modules = ["support_map"]`）；全部消费者同步到安装态 `dist-packages` 或迁移后源码路径。实现体保持字节等价，不新增能力或语义断言。

## 一、扩围登记（T-20261205-05 常设授权）

用户 2026-12-05 常设授权：“后续同类纯路径迁移、构建引用及测试入口同步问题，允许在登记精确扩围范围后自主修复，无需重复请示。涉及公共契约语义、安全判据、机器人能力边界及真机权限的变更，仍须单独裁定。”

本片登记的精确扩围面（全部为旧路径同步，无契约语义变化）：

- 新包本体：`navigation/algorithms/common/geometry/{support_map.py,v8_grid/,tests/{__init__,test_differential,test_support_map,test_support_assoc_s5}.py,pyproject.toml}`
- 原址拆除：`ws/src/80_algorithm/v8_grid/{CMakeLists.txt,package.xml}` 删除；`ws/src/80_algorithm/v8_algorithm/representation/support_map.py` 移出；`ws/src/80_algorithm/v8_algorithm/package.xml` 去掉 `v8_grid` exec_depend。
- 消费者/入口路径同步：`navigation/algorithms/planning/global/lite3_global_planning/{mesh_support.py,support_planner.py,scripts/run_topic_node.py,scripts/run_global_far.py,package.xml,tests/test_*}`；`navigation/algorithms/planning/local/lite3_local_planning/{fixtures.py,scripts/run_local_ros_node.py,package.xml,tests/*}`；`navigation/algorithms/tracking/lite3_tracking/package.xml`；`navigation/algorithms/common/local_motion/local_motion/base.py`（源码树回退候选目录）。
- Platform 回归/场景/校验器/烟测：`navigation/platform/nav_platform/{delivery/delivery.py,framework/{smokes/*,terrain_observer.py,tools/map_from_pcd.py},regression/*,scenarios/scenarios.py,validator/*}`。
- 验证域：`ws/src/navigation/verification/verification/catalog.py`（`mapping.support_map` 套件 cwd 与 PYTHONPATH 指向迁移后目录）。
- `scripts/verify/*.py`（探针默认路径与回退目录）；`subprojects/simulation/ws/src/{lite3_gazebo_sim/scenarios/{ramp_nav,two_floor_nav}/scene.py,v8_simulation/scripts/support_cells.py}`。
- 构建面：`tooling/build/profiles.json`（`v8_grid` 从 local_packages 移除、`navigation_geometry` python_packages 指向 geometry 目录）。
- 表征层：`ws/src/80_algorithm/v8_algorithm/representation/{elevation.py,map_service.py,semantic_support_bridge.py,open_data_import.py,tests/test_terrain_s4.py}`（`import support_map as rep` 前追加 geometry 路径插入）。
- 文档：`ws/README.md`（`v8_grid` 行改为 `navigation_geometry` 行）。

## 二、迁移清单与旧路径残留检索

- 迁移清单：见 `migration_inventory.txt`（提交前工作区 `git status --porcelain` 快照，65 项：7 项重命名、2 项删除、56 项修改+新增证据）。
- 活跃代码旧路径检索：`git grep "80_algorithm/v8_grid\|v8_grid/v8_grid\|representation/support_map" -- ws navigation scripts subprojects tooling docker` 仅 4 处，均为非功能性引用，逐条登记：
  1. `navigation/algorithms/common/geometry/navigation_geometry/__init__.py:12` — 冻结来源注记（`冻结自 representation/support_map.py:157`），按“历史快照不回改”保留。
  2. `navigation/algorithms/common/geometry/tests/test_differential.py:33` — 同上，差分金标来源注记。
  3. `navigation/platform/nav_platform/contracts/README.md:30` — `map.v3` 配套说明的历史陈述。
  4. `ws/src/80_algorithm/v8_algorithm/scripts/run_cmd3d_mux.py:20` — 注释称 `v8_grid` 在 `lib/v8_grid/v8_grid/` 下；迁移后 `v8_grid` 由 `navigation_geometry` wheel 装入 `dist-packages`，该注释过期但代码为“目录存在才追加”的防御式写法，功能不受影响。**登记到 E 切片（docs/comments）清账，本片不改**（改动会与已启动构建的安装字节脱钩）。
- 其余 `note/`、`archive/`、`docs/` 内历史记录按“不回改”纪律保留。

## 三、迁移后回归与基线对比（源码树视图）

基线与迁移后均使用同一验证入口：`PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify <plan>`。

| 套件计划 | 基线 `cc996b52` | 迁移后（本片） | 结论 |
|---|---|---|---|
| mapping 计划（9 套件） | 8 PASS + `mapping.map_bundle` FAIL | 同左，逐套件状态一致 | PASS（与基线等价） |
| global_planning 计划（6 套件） | 5 PASS + `global.support_planner` FAIL | 同左，逐套件状态一致 | PASS（与基线等价） |

- 补充复跑（卡片验收“planning/local/tracking/geometry 单测复跑”，与基线 `baseline_suites_cc996b52.json` 逐套件比对差异均为 0）：
  - `local_planning` 计划（6 套件）：`local.native/contracts/execution_known_red/dynamic/pose_mux` FAIL + `local.trajectory_validation` PASS，与基线一致（`local_planning_after_migration.json`，rc=1 属既有红态）。
  - `tracking` 子计划：`tracking.monitor` FAIL，与基线一致（`tracking_after_migration.json`，rc=1 属既有红态）。
  - geometry 迁移后单测直跑：`python3 -m unittest discover -s tests -t .` 共 28 项 `OK`，rc=0（`geometry_unittests_after_migration.log`）。
- 原始 JSON：`baseline_plan_runs_cc996b52.json`、`baseline_plan_runs_prior.json`、`mapping_plan_after_migration.json`、`global_plan_after_migration.json`；全套件基线清单 `baseline_suites_cc996b52.json`。
- `mapping.map_bundle` 与 `global.support_planner` 的 FAIL 属既有红态（基线即红），非本片引入；归 R3-03 后续切片与全局规划切片各自清账（见 §五）。

## 四、构建与安装代际

- **构建镜像纪律**：`x86_sim` 构建必须在 `ros1-slam:noetic-sim-builder`（setuptools 69.5.1）内执行。运行时镜像 `ros1-slam:noetic-sim` 的 setuptools 为 45.2.0，`target_workspace.py::_require_modern_setuptools` 会在 public python 包装阶段以 rc=2 拒绝。本片两次误用运行时镜像均在该守门处失败（make 已全部通过，仅阻于装包阶段，无源码/产物损坏）；换 builder 镜像后增量续跑一次通过。
- 世代目录：`workspaces/navigation/x86_sim/x86_64/9b70296b7c798dd9596a474e651ff224ca943c498fb75e9150b645e9bd2eb78e/`
- 身份读数（`generation_identity.json`）：`build_key=9b70296b…`，`package_sources_sha256=02c5246e…`，`profiles_sha256=35eb1914…`，`builder_sha256=8ecdf7ba…`，`environment_sha256=3ea6015f…`（与 R3-01 代际同环境），python 3.8.10 / noetic。
- `bash docker/build.sh --workspaces-root … --abi x86_64 --environment-sha256 3ea6015f…` → rc=0；`docker/verify_install.py <prefix>` → rc=0，输出 `R303A_BUILD_OK`。
- `install.ready.json`（`generation_install_ready.json`）：`identity_sha256=01f6cfa3…`，`setup_sha256=42e35f97…`，`python_inventory_sha256=ec8e2b87…`。
- 安装态探针（builder 容器内，`PYTHONPATH=<prefix>/lib/python3/dist-packages`）：`import support_map` 与 `from v8_grid import indexing` 均 **rc=0**，均解析到 `dist-packages`（`installed_import_probe.log`）。安装字节与源码 sha256 逐位一致：`support_map.py=7def8f04…`，`v8_grid/indexing.py=2cd51c77…`。
- 原始证据：本目录 `generation_identity.json`、`generation_install_ready.json`、`installed_import_probe.log`、`build_log_excerpt.txt`；完整构建输出另存于当次任务日志（摘要已入 excerpt）。
- 补记：§一登记的 `catalog.py` 路径同步在迁移时已改好并参与了上述全部复跑，但漏入切片提交 `f4a9ae63` 的暂存清单；以独立 `fix(verify)` 提交补齐。补齐后 HEAD 树与复跑取数时的树逐位一致，构建代际不受影响（构建不读 catalog.py）。

## 五、剩余义务

| 编号 | 内容 | 归属 |
|---|---|---|
| R1 | `mapping.map_bundle` 红态（fixture 路径）| R3-03 后续切片 |
| R2 | `global.support_planner` 红态（trajectory_validation PYTHONPATH）| R3-01 后续切片 |
| R3 | 其余 12 项基线红态（local.*、tracking.monitor、navigation.*、integration.*）| 各责任切片，本片不动 |
| R4 | `run_cmd3d_mux.py:20` 过期注释；`contracts/README.md:30` 历史陈述复核 | E 切片（docs/comments）|
| R5 | `local_planner/` 既有实现迁出与 Safety 切片联动 | R3-02 局部规划切片 |

## 六、下一切片

- R3-03B：`elevation.py` 迁入 `navigation/robots/` 或 perception/terrain（按 32 包 AND 依赖定目标），先核职责归属再动。
- 其后：R3-03C maps service、R3-03D semantic、E docs/comments；局部规划迁出待 Safety 切片联动。
