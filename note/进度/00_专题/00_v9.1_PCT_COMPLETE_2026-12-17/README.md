# T-20261217-01 · PCT 全局规划补完：仓内洁净室多层断层规划器

> 任务卡：`.ai/tasks/T-20261217-01.md`；基线 `6922aaab2cb434734f88749745a51e6f6b954e7c`。
> 目标：在 `navigation/algorithms/planning/global/spatial/pct/` 实现洁净室、CPU 可运行的
> 多层断层（tomogram）全局规划器及 Route/ROS 接口，补齐 manifest/构建/测试/文档；
> 不引入外部 GPLv2 源码或 CUDA 依赖。真机/ARM 保持 NOT_RUN；只 commit 不 push。

## 0. 结论

- **新包位置**：`navigation/algorithms/planning/global/spatial/pct/`（catkin 包 `global_pct`），
  纯 CPU Python 洁净室实现，仅借鉴公开 PCT 的「同 XY 多层断层 + 分层搜索」思路，
  不含外部 GPLv2 `pct_planner` 源码、不依赖 CUDA/CuPy/GTSAM。
- **规划器**：`pct_planner.py` 消费 `support_map` v1/v2/v3（复用
  `navigation_interfaces.validator`、`navigation_geometry`、`nav_grid` 口径），构造每 XY
  tomogram column 与层；面内 8 邻（斜向不切未知角），跨面只走显式 `edges`（portal 最近格对、
  `step` 高度/`slope` 角度限制、`bidirectional` 方向），3D 障碍按 `robot_radius_m`/`robot_height_m`
  膨胀并做线段包围盒检查，`min_clearance_m` 做点/线段/portal 净空核验；预算/取消分别返回
  `E_PLAN_BUDGET_EXCEEDED` / `E_PLAN_CANCELLED`。
- **Route/ROS**：`reference_route` / `plan_reference` 产出 `v9.route/1`（`backend="pct"`，
  经 `route_contract.validate_reference_route`，支持 deadline/clock 过期与 `ALREADY_AT_GOAL`）；
  `pct_node.py` 提供 map/start/goal 输入，输出 `nav_msgs/Path`、Route JSON 与 status JSON，
  默认话题与 `manifest_global_pct.json` ports 逐字一致。
- **装配/闭包**：`route_contract.py` 后端允许集合扩为 `support|far|pct`；
  `manifest_global_pct.json`（`nav.fw.global_pct`）新增；`contracts/expected_components.txt`、
  `framework/fixtures/package_index.json`/`test_framework.py`（54 components、44 real、10 test_double）、
  `tooling/build/profiles.json`（local_packages + x86_sim/robot roots）、
  `verification/catalog.py`（`global.pct`，suite 61→62）、`nav_isolation.py`（PACKAGES 7 包）、
  `docs/contracts/planning_contracts.md` 均已登记。
- **独立 L1**：PASS（`L1_独立复核报告_T01.md`，被审提交 `fd07cfae11a7c894d595ef15e8caf409ea0033ae`；4 条非阻塞项如实记录，无阻塞）。
- **边界**：洁净室实现不宣称与外部上游轨迹数值一致；PCT ROS 节点尚未接入现有场景图/未做
  端到端 Gazebo 运行（NOT_RUN）；真机/ARM NOT_RUN。

## 1. 主要改动

| 文件/目录 | 改动 |
| --- | --- |
| `navigation/algorithms/planning/global/spatial/pct/pct_planner.py` | 多层断层规划器、障碍/净空校验、A*、Route 构造 |
| `.../pct/pct_node.py`、`scripts/run_pct_node.py`、`launch/pct_stack.launch` | ROS1 适配节点与入口、可配置话题 |
| `.../pct/package.xml`、`CMakeLists.txt`、`README.md` | 包声明、安装闭包、边界说明 |
| `.../pct/tests/test_pct_planner.py`、`test_pct_packaging.py` | 11+4=15 项正反控/打包测试 |
| `navigation/algorithms/planning/global/spatial/support/route_contract.py` | backend 允许 `pct` 并沿用 surface/transition 校验 |
| `navigation/platform/nav_platform/framework/fixtures/manifests/manifest_global_pct.json` | 新组件 manifest（include/pct_stack.launch） |
| `.../fixtures/package_index.json`、`contracts/expected_components.txt`、`test_framework.py` | 组件计数与索引 |
| `tooling/build/profiles.json` | `global_pct` 纳入 local_packages 与 x86_sim/robot roots |
| `navigation/verification/verification/catalog.py`、`tests/test_verification.py` | `global.pct` suite 与计数 62 |
| `scripts/verify/nav_isolation.py`、`note/07 §十` | canonical planning 7 包守卫同步 |
| `docs/contracts/planning_contracts.md` | Route backend 文档更新 |
| `scripts/verify/pyst_face.txt`、`note/04` | 面件与变更登记 |

## 2. 验证（`tests.txt`）

- PCT 套件：`test_pct_planner` 11 项 + `test_pct_packaging` 4 项 = 15 项 OK。
- 回归：route_contract 9 OK；support planner/map_v3 19 OK；framework 31 OK；
  manifest v3 9 OK；manifest versions 4 OK；verification 33 OK；nav isolation 39 OK；
  `v3_isolation.sh --selftest` PASS=10/10；canonical `nav_isolation.py --navigation` rc=0
  （approved packages=7 sources=0）；graph readiness 16 OK；target_workspace 44 OK；
  build entrypoints 11 OK。
- 构建计划：x86_sim 49 包含 `global_pct`、robot 36 包含 `global_pct`。
- 文档基线：`compile_notes.py --check` `04 段数 570 ≠ 537` rc=9（既有基线 + 本卡新增 note/04 段）；
  `lint_notes.py` 断链 41/空件 0 rc=5（既有基线）。

## 3. 构建与安装代际

- 最终代际 `build_key=0ef274800ee7d32ded1da25c98ad3e0c517b9a1f46548be4c5b4a73cb98528b5`
  （`identity_sha256=8c8cd895756b524ab5bcef4f361f149685eb2b4aeba2bce3d4d4a20e57e507ec`，
  `profiles_sha256=be56a6127b6925775574d7ccef56107f2ea17608b179610af5dcce2c0ab75965`，
  `package_sources_sha256=b1a9615928455d07d36fb7fd72c30556a5833219d51eddf7bede760ac543cbd2`，
  `builder_sha256=27020372f42f785bb62488fe244fca33c9e307deb307cf71ce08d38e2995b122`，
  `environment_sha256=09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`，
  `python_version=3.8.10`）。
- 构建命令：`ros1-slam:noetic-sim-builder` 容器内
  `JOBS=16 bash docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 09e90299…`
  （挂载仓与 `/home/jack/ros1-slam-archive` 只读外部 root）；`build_rc=0`，
  `install.ready.json`（`setup_sha256=42e35f97…`、`python_inventory_sha256=e4be182b…`），
  `verify_install.py` rc=0（stdout 空）。
- 安装产物核对：`rospack find global_pct` 命中 install/share/global_pct；
  `roslaunch --nodes global_pct pct_stack.launch` 列出 `/pct_planner`；临时 master 下
  `roslaunch` 成功启动 `/pct_planner (global_pct/run_pct_node.py)`（4 s 后由 timeout 结束，期望退出码 124）；
  `py_compile` 安装态 `pct_node.py`/`pct_planner.py` rc=0。
- 源/install 同哈希：`pct_planner.py` `1675a834…`、`pct_node.py` `d9023aaf…`、
  `run_pct_node.py` `52231916…`、`pct_stack.launch` `4179a470…` 两侧逐字相等；
  `build/` 归档 `identity.json`、`install.ready.json`、`build_key.txt`、`build_rc.txt`、
  `build_log.txt.gz`、`verify_install.txt`、`verify_install_rc.txt`。
- 中间尝试：早期因 `package.xml` maintainer email 校验失败及源改动重算 build key 主动停止，
  半成品代际未采用；最终以上述 0ef274… 代际为准。

## 4. 证据清单

`README.md`、`tests.txt`、`code_checks.txt`、`docs_lint.txt`、`build/*`、
`L1_独立复核报告_T01_r*.md`（后置归档）。
