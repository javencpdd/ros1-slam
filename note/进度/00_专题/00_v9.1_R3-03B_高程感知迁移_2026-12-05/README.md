# v9.1 R3-03B 高程感知基座迁入 `navigation/algorithms/perception` · 证据

- 任务卡：`T-20261205-11`（Qoder 代次 1）
- 基线提交：`11a74e5a`（证据比对基线 `cc996b52`）
- 执行日期：2026-12-05 CST
- 目标：把 `elevation.py`（高程建图算法层）与其单测从 `ws/src/80_algorithm/v8_algorithm/representation/` 迁入 R3 目标目录 `navigation/algorithms/perception/`（施工计划行 127 "terrain→perception"），以既有 python 发行先例（`navigation_geometry`）新增 `navigation_perception` 发行（pyproject `py-modules=["elevation"]`）；全部消费者与验证/构建引用同步，实现体保持字节等价。

## 一、扩围登记（T-20261205-05 常设授权）

本片登记的精确扩围面（全部为旧路径同步，无契约语义变化）：

- 新包本体：`navigation/algorithms/perception/{pyproject.toml,elevation.py,tests/{__init__.py,test_elevation.py}}`
- 原址移出：`ws/src/80_algorithm/v8_algorithm/representation/elevation.py`、`representation/tests/test_elevation.py`（`git mv`；representation 其余用例不动，`representation/tests/` 目录仍存在属正常）
- 消费者/路径同步：`navigation/platform/nav_platform/regression/gazebo3d_mapping.py`（sys.path 由 representation 改指 perception）
- 验证域：`ws/src/navigation/verification/verification/catalog.py`（`mapping.elevation_router` 套件 cwd 改指 `navigation/algorithms/perception/tests`；`test_map_router` 仍驻旧目录，以 PYTHONPATH 依赖补足）
- 构建面：`tooling/build/profiles.json`（`python_packages` 新增 `"elevation": "navigation/algorithms/perception"`，注册键=顶层可导入名）；`scripts/build/target_workspace.py`（公共包产物断言由“仅认顶层包目录”放宽为“包目录或单文件模块 `<name>.py`”，否则 `py-modules` 发行会被误判为空壳——首轮构建即在此判据失败）

## 二、迁移清单与旧路径残留检索

- 迁移清单：见 `migration_inventory.txt`（提交前 `git status --porcelain` 快照；两文件为 rename）。该快照早于构建面修复，实际提交另含 `scripts/build/target_workspace.py` 与 `tooling/build/profiles.json` 的登记改动（L1 D2）。
- 旧路径检索：`git grep "representation/elevation" -- ws navigation scripts subprojects tooling docker` 仅 2 处，均为冻结来源注记（非功能性），按“历史快照不回改”保留：
  1. `navigation/algorithms/common/geometry/v8_grid/indexing.py:31`
  2. `navigation/algorithms/common/geometry/tests/test_differential.py:29`
- 实现体等价：`elevation.py` 迁移前后 sha256 均为 `7c26bee6…`（见 `post_migration_sha256.txt`）。`test_elevation.py` 仅文件头注释与 sys.path 前导段按新位置改写（旧表达式在新位置会解析到仓库外），测试体零变更（L1 复算测试体 sha `e453ad94…` 两侧相同）。

## 三、迁移后回归与基线对比（源码树视图）

同一验证入口：`PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify <plan>`。

| 套件计划 | 基线 `cc996b52` | 迁移后（本片） | 结论 |
|---|---|---|---|
| mapping 计划（9 套件） | 8 PASS + `mapping.map_bundle` FAIL | 同左，逐套件 DIFF: NONE | PASS（与基线等价） |
| terrain 子计划（1 套件） | `terrain.observer` PASS | 同左 | PASS（与基线等价） |

- 补充：geometry 单测 28 项 OK（`geometry_unittests_after_migration.log`）；elevation 单测直跑 5 项 OK（`elevation_unittest_after_migration.log`）。
- 原始 JSON：`mapping_plan_after_migration.json`、`terrain_plan_after_migration.json`、基线清单 `baseline_suites_cc996b52.json`。
- `mapping.map_bundle` FAIL 属既有红态（基线即红），归 R3-03 后续切片，见 §五。

## 四、构建与安装代际

- **构建镜像纪律**：x86_sim 构建在 `ros1-slam:noetic-sim-builder`（setuptools 69.5.1）内执行，与 R3-03A 同例。
- 构建过程：首轮后台任务在 catkin 编译完成后被执行超时中断（安装阶段未完成，无源码/产物损坏）；第二轮暴露公共包产物断言误判（模块式发行被当空壳，见 §一 构建面），修复后第三轮一次通过。第二轮日志 `workspaces/r303b_build2.log`、第三轮 `workspaces/r303b_build3.log`。
- 世代目录：`workspaces/navigation/x86_sim/x86_64/f54cc0304e3ebde9745c3fdb349b2ef572c85e859d29850286ed919bb63a8d40/`
- 身份读数（`generation_identity.json`）：`build_key=f54cc030…`，`package_sources_sha256=a9b78102…`，`profiles_sha256=9786afd1…`（因 profiles.json 键变更与 R3-03A 的 35eb1914 不同，属预期），`builder_sha256=b2f42a4b…`（因 target_workspace.py 断言适配而变，属预期），`environment_sha256=3ea6015f…`（与 R3-01/R3-03A 同环境），python 3.8.10 / noetic。
- `bash docker/build.sh --workspaces-root … --abi x86_64 --environment-sha256 3ea6015f…` → `BUILD_SH_RC=0`；`docker/verify_install.py <prefix>` → `VERIFY_RC=0`。
- `install.ready.json`（`generation_install_ready.json`）：`identity_sha256=96f5af13…`，`setup_sha256=42e35f97…`（与 R3-03A 同值），`python_inventory_sha256=d398159a…`。
- 安装态探针（builder 容器内，`PYTHONPATH=<prefix>/lib/python3/dist-packages`）：`import elevation, support_map, v8_grid` → `IMPORT_RC=0`，三者均解析到 `dist-packages`（`installed_import_probe.log`）。
- 安装字节与源码 sha256 逐位一致：`elevation.py=7c26bee6…`（与迁移前一致）；回归抽查 `support_map.py=7def8f04…`、`v8_grid/indexing.py=2cd51c77…`（与 R3-03A 代际一致）。
- 原始证据：本目录 `generation_identity.json`、`generation_install_ready.json`、`installed_import_probe.log`、`build_log_excerpt.txt`。

## 五、剩余义务

| 编号 | 内容 | 归属 |
|---|---|---|
| R1 | `mapping.map_bundle` 红态（fixture 路径）| R3-03 后续切片 |
| R2 | `elevation.py` 自插入 sys.path 段在安装态为防御式空操作；源码树内已解析为仓外路径（如 `/home/jack/navigation/algorithms/common/geometry`），注释过期（"representation" 语境）；修注释时一并决定是否改寻根表达式（L1 D1） | E 切片（docs/comments）|
| R3 | geometry 两处冻结来源注记（不回改） | 按历史快照纪律保留 |
| R4 | `terrain.observer` 之外的地形能力（elevation_mapping 第三方包、斜坡证据链） | R3-03 后续切片 |
| R5 | `representation/README.md` 的 elevation 行与运行命令死链清账（L1 D3） | E 切片 |
| R6 | 构建产物断言可加固：按 dist-info `top_level.txt` 校验，恢复目录型包与单文件模块的形态区分强度（L1 D4，可选） | 构建域后续切片 |

## 六、下一切片

- R3-03C：maps service（`representation/map_service.py` 等）迁入 `navigation/maps/` 目标域，先核职责与资产边界再动。
- 其后：R3-03D semantic；E docs/comments；局部规划迁出待 Safety 切片联动。
