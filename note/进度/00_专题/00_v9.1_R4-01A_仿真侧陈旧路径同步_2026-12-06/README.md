# R4-01A 仿真侧陈旧路径同步与场景自检恢复（T-20261206-05）

> 基线：`84fd1106`（2026-12-06）。口径：修复 R3 迁移后仿真侧消费者的陈旧路径与场景一致性红态，
> 不改场景几何/判据；重建 x86_sim 代际验证安装面。依据：施工计划 R4-01、07 号 Gazebo 架构 SIM-01/07/09。

## 1. 基线红态（修复前，实测）

| 项 | 读数 | 成因 |
|---|---|---|
| `make test`（v8_simulation） | 17 项 OK/1 skipped | `test_support_cells` 的 PLATFORM 路径仍指 `ws/src/80_algorithm/v8_algorithm/representation`，R3-03A 迁 geometry 后不存在 ⇒ parity 守卫被跳过 |
| `two_floor_nav/test_scene.py`（容器内） | 15 项 3 红（manifest 失败＋`import map_registry` 缺失＋CLI 红） | `scene_manifest.json` 哈希块陈旧；`map_registry` 已并入 `nav_maps.registry`（R3-03C 族） |
| `two_floor_nav/scene.py` 自检 | rc=1 `changed_or_missing: [scene_manifest.json]` | 同上：17 件场景产物逐字节相同，仅清单内 4 条 app 哈希陈旧 |
| 陈旧路径 | 3 处 `ws/src/80_algorithm/v8_algorithm` | R3-06I 已删该目录：`ramp_nav/scene.py`、`two_floor_nav/scene.py` 的未用 `ALGO`；`dynamics/mj_navigation_stop.py` 的 `ALGO` 与 `sys.path` |

## 2. 修改（6 文件）

- `v8_simulation/test/test_support_cells.py`：PLATFORM → `navigation/algorithms/common/geometry`（parity 守卫恢复执行）。
- `scenarios/ramp_nav/scene.py`、`scenarios/two_floor_nav/scene.py`：删除未使用的 `ALGO` 定义。
- `dynamics/mj_navigation_stop.py`：删除 `ALGO` 与 `sys.path.insert(ALGO/representation)`（support_planner 自解析 geometry）。
- `scenarios/two_floor_nav/test_scene.py`：补 `navigation/maps/nav_maps` 与 `navigation/interfaces` sys.path；
  私有 registry 负控由 mock `DEFAULT_PATH` 改为 `NAV_MAP_REGISTRY_PATH` 指缺件（`nav_maps.registry` 的公开环境开关），
  并 `from nav_maps import registry` 证明公开模块可达。
- `scenarios/two_floor_nav/scene_manifest.json`：由 `scene.py --write` 重生成；17 件产物逐字节不变，仅 4 条 app 哈希修正。

代码 diff：`r401a_code.diff`；diffstat：`r401a_diffstat.txt`。

## 3. 验证

- Host `make test`：v8_simulation 17 项 OK（skipped=0）、lite3_gazebo_sim 2 项 OK（`r401a_make_test.log`）。
- 容器 `two_floor_nav/test_scene.py`：15 项 OK；两场景自检 rc=0（`r401a_scene_inner.log`）。
- `py_compile` 5/5 通过（`r401a_pycompile.log`）；仿真活动源码 `80_algorithm|v8_algorithm` 0 命中（`r401a_retired_path_audit.txt`）。
- 既有红（非本卡引入）：`dynamics/test_mj_navigation_stop.py` 31 项 1F（`test_collision_checks_whole_remaining_segment_every_policy_tick` 期望 3 实得 0），
  基线 `HEAD` 同文件复跑同值 1F，登记不改（`r401a_mj_existing_failure.log`）。
- x86_sim 新代际 `1aa607f7b46ea363a3338b1772e49b442bfc2b64a03abc61716e15638c57587a`
  （roots 31/packages 43，`X86_SIM_BUILD_RC=0`；identity sha256 `032e0b61…`、ready `204b14c4…`；
  `package_sources_sha256` 由 `52355238…` 变为 `7a6834d8…`，只含本次仿真源码改动）。
  安装树 `share/lite3_gazebo_sim/{scenarios,dynamics}` 四件与源码逐字节一致
  （`r401a_install_parity.txt`）；从**安装树**实跑两场景自检 rc=0（`r401a_install_scene.log`）。
  lite3 闭包不含仿真包（identity 30 包无 `lite3_gazebo_sim`/`v8_simulation`），代际 `811c6b0a…` 不受影响。
  构建/元数据：`r401a_build_x86_sim.log`、`r401a_build_traces.txt`、`r401a_gen_meta_x86_sim.txt`。

## 4. 作用域与授权

- 任务卡作用域：上列 6 文件＋本证据目录；未改场景几何/世界/任务/判据，未改冻结标准、外参或 ROS2 写法。
- 场景产物由生成器确定性重建（`--write` 后立即自检 rc=0）。

## 5. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。