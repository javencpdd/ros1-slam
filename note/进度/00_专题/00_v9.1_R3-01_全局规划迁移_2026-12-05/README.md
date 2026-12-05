# v9.1 R3-01 全局规划迁入目标目录 · 证据

- 任务卡：`T-20261205-07`（基线 `573262c0`，Qoder 代次 1）
- 执行日期：2026-12-05 CST
- 目标：`ws/src/80_algorithm/v8_algorithm/planner` → `navigation/algorithms/planning/global/lite3_global_planning`，包名改为 `lite3_global_planning`，实现体保持字节等价，仅同步路径解析、构建引用、launch/manifest 与测试入口。
- FAR 正式验收口径不变，本片不新增能力或语义断言。

## 一、扩围登记（用户授权）

用户 2026-12-05 正式授权 `T-20261205-05` 最小范围扩围，并追加常设条款：“后续同类纯路径迁移、构建引用及测试入口同步问题，允许在登记精确扩围范围后自主修复，无需重复请示。”

本片登记的精确扩围文件（均为旧路径同步，无契约语义变化）：

- `navigation/interfaces/tests/test_reference_type_ids.py`（授权点名的门禁扫描目标）
- `navigation/interfaces/tests/test_reference_contracts.py`（sys.path 指向迁移后源码）
- `navigation/platform/nav_platform/delivery/delivery.py`（sys.path 指向迁移后源码）
- `ws/src/80_algorithm/v8_algorithm/calibration/test_calibration.py`（sys.path 指向迁移后源码）
- `navigation/platform/nav_platform/{regression,scenarios,validator}/*`（旧 planner 路径字符串同步）
- `navigation/platform/nav_bt/README.md`（BT 文档内 `planner/topic_node.py` 路径说明）
- `scripts/verify/*.py`（探针默认节点路径同步）
- `scripts/verify/pyst_face.txt`（静态门禁面清单中的两行旧路径）

契约断言、参考类型标识与门禁判据未改动；未增加任何旧路径回退。

## 二、迁移清单

见 `migration_inventory.txt`（由提交前工作区的 git 状态生成，含重命名、修改与新增三类）。

旧路径残留检索：

```bash
git grep -n "v8_algorithm/planner\|v8_algorithm/launch/far_stack\|v8_algorithm/scripts/run_topic_node\|v8_algorithm/scripts/run_global_far" -- ':!note' ':!workspaces'
```

结果：无输出（0 处残留）。

## 三、离线回归（196 主机，无 ROS1 消息包）

| 套件 | 命令（仓库根执行） | 结果 | 日志 |
| --- | --- | --- | --- |
| 全局规划新包 | `PYTHONPATH=navigation/interfaces:navigation/robots/capability:navigation/algorithms/common/trajectory_validation python3 -B -m unittest discover -s navigation/algorithms/planning/global/lite3_global_planning/tests -p 'test_*.py'` | `Ran 146 tests … OK`，rc=0 | `global_tests.txt` |
| interfaces 全量 | `PYTHONPATH=navigation/interfaces python3 -B -m unittest discover -s navigation/interfaces/tests -p 'test_*.py'` | `Ran 66 tests … OK`，rc=0 | `interfaces_tests.txt` |
| 参考类型门禁 | `python3 -B -m unittest navigation.interfaces.tests.test_reference_type_ids` | `Ran 2 tests … OK`，rc=0 | `gate_reference_type_ids.txt` |
| 平台框架全量（宿主，无 ROS） | `PYTHONPATH=navigation/interfaces:navigation/platform/nav_platform/src:navigation/algorithms/common/trajectory_validation:navigation/robots/capability:navigation/maps/nav_maps python3 -B -m unittest discover -s navigation/platform/nav_platform/framework/tests -p 'test_*.py'` | `Ran 468 tests`，`errors=1 skipped=1` | `framework_tests.txt` |
| 平台框架全量（`ros1-slam-sim` 容器，Noetic） | 先 `source /opt/ros/noetic/setup.bash`，再追加 `PYTHONPATH=navigation/interfaces:navigation/platform/nav_platform/src:navigation/algorithms/common/trajectory_validation:navigation/robots/capability:navigation/maps/nav_maps:navigation/algorithms/localization:$PYTHONPATH`，同一 discover 命令 | `Ran 498 tests … OK`，rc=0 | `framework_tests_noetic.txt` |
| 标定测试 | 同上 PYTHONPATH，`python3 -B ws/src/80_algorithm/v8_algorithm/calibration/test_calibration.py` | `Ran 63 tests … OK`，rc=0 | `calibration_tests.txt` |

宿主框架套件唯一错误：`test_localization_contract` 导入 `localization_node` 时缺 `nav_msgs`（196 宿主未安装 ROS1 消息包）。该文件本片未改动，不是本片回归。已在带 Noetic 的 `ros1-slam-sim` 容器内补 `navigation/algorithms/localization` 源根复跑，`Ran 498 tests … OK`（`framework_tests_noetic.txt`），与 `T-20261203-02` 基线 498 一致。

## 四、构建与安装态

### 4.1 安装代际

| 项 | 值 |
|---|---|
| build_key | `3c8ae4df3217604482ef12627a91409d91bebfdee3b24bc0a715054c07acdc14` |
| profiles_sha256 | `114783a118ee5918440fb092f532fb0249aaf5a70f362916e0468237ff87aa06` |
| package_sources_sha256 | `fc6a00b4f34020b58ae9020bafa555ffb916b06543ff01e1f9cde899f4579f90` |
| environment_sha256 | `3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86` |
| builder_sha256 | `8ecdf7ba6cf0b811e960dd4f4a799baa26651ad6a5fc3add2bbb0de017f07985` |
| python / ros | 3.8.10 / noetic |
| install_prefix | `/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/3c8ae4df3217604482ef12627a91409d91bebfdee3b24bc0a715054c07acdc14/install` |

- 身份原件：`generation_identity.json`（sha256 `8a837099778b9c267f82115f8ca9e32e317e15937d326c0e2633019fa366d507`）；就绪记录：`generation_install_ready.json`（`identity_sha256=8a837099…`、`setup_sha256=42e35f97c20127488ca0b80af92e9711e37a5cadcd381e5a8b7968dba58864a9`、`python_inventory_sha256=b18dbbc828437ab6d7be4c452853506212467feabe34b5ca41f3f8760dcc314a`）。
- 本代际由 `docker/build.sh` 在该生成工作区一次性产出；构建容器 `ros1-v91-build-r301`（一次性 `--rm`，`--entrypoint /bin/bash`），命令 `bash docker/build.sh --workspaces-root … --abi x86_64 --environment-sha256 3ea6015f…`。
- 容器内 `python3 docker/verify_install.py <prefix>` 静默通过（rc=0，无输出），随后打印 `R301_BUILD_OK`；`set -euo pipefail` 保证前序任一步失败不会到达该行。

### 4.2 安装树核验

- `install/lib/lite3_global_planning/`（12 项）：`run_topic_node.py`、`topic_node.py`、`v8_global_planner.py`（`install(PROGRAMS … RENAME)` 入口）、`route_contract.py`、`support_planner.py`、`repo_paths.py`、`ros_node.py`、`far_node.py`、`run_global_far.py`、`mesh_support.py`、`offline_capability_cost.py`、`scene_map.py`。
- `install/share/lite3_global_planning/launch/far_stack.launch` 已装。
- 旧 `install/lib/v8_algorithm/` 仅存 `local_planner`（R3-02 迁移范围），无 `planner`/`topic_node`/`far`/`route_contract` 条目，旧全局规划安装入口已随包退出。

### 4.3 安装态探针读数

运行环境：`ros1-slam-sim` 容器（noetic，python 3.8.10），先 `source /opt/ros/noetic/setup.bash` 再 `source <prefix>/setup.bash`；前缀与上表一致（容器内同一路径）。

**wire probe（Route/GetPlan 安装入口）**：探针树 `/tmp/r301-wire-root` 中 `global/…/scripts`、`local/…/scripts` 软链到 `<prefix>/lib/lite3_global_planning`、`<prefix>/lib/lite3_local_planning`（`ls` 已验证），其余（nav_bt、fixtures、地图）软链仓库 ro 挂载。

```
python3 -B /tmp/r301-wire-root/scripts/verify/r3_02_route_v1_wire_probe.py \
  --bt <prefix>/lib/nav_bt/bt_console --port 11392        # rc=0
```

输出（`wire_probe.log` 原样）：

```json
{"type_id": "v9.route/1", "mission_id": "operator", "profile": {"robot_id": "robot_b_tested", "capability_version": "sha256:6829e3b18b9a5cb96e7e6f814aa8996ad3f80088e8e6940a595707dcdad0112d"}, "points": 10, "transitions": 4, "route_revision": 1, "selected_waypoint": 1, "unique_route": true, "capability_negative": "E_LOCAL_REFERENCE_CAPABILITY"}
```

**layer1 装配探针（应用 `nist_sensor_3d` → `v8.fw.global3d_topic` → `manifest_global3d_topic.json` → 本迁移包）**：

```
cd /opt/ros1-slam && NAV_INSTALL_PREFIX=<prefix> \
python3 -B scripts/verify/layer1_assembly_probe.py --app nist_sensor_3d.yaml \
  --out <专题>/assembly_probe.json --port 11537          # rc=0
```

- `assembly_passed=true`，`runner_returncode=0`，`probe_error=null`；session `layer1-l7yt30q4`，产物 `layer1-l7yt30q4/{runner.json,runner.log,trace.json}`。
- 六项（`runner.json.checks`）：`assembly_ready`/`map_configured`/`global_path`/`local_arrived`/`carrier_at_local_goal`/`markers_published` 全 `true`。
- 到达读数：`local_goal_xy_distance_m=0.1605`，`task_goal_distance_m=0.2948`，`task_position_tolerance_m=0.15`，`task_position_within_tolerance=false`，`formal_task_acceptance="not_evaluated"`。本片只验安装入口与装配闭环，任务级到达按施工指令第四部分另验；历史第一层同型读数 0.29–0.31 m，本次 0.2948 与之同量级。
- 安装身份复算（探针内）：`identity_sha256=8a837099…`、`ready_sha256=87229f7d25305ccc41bb5b548e0cff678a2a2d9c58b83673087af5f8666c70b1`、`runner_sha256=6db0d4f74b19e83322adb575b69991d33620070be94d1d8243d6fa7d06d723cf`、`app_sha256=9a5e4bd12fe20cd78a5aea946db19ffd3175ce21483b2f0616f0a2212437c19d`。

## 五、剩余义务

- FAR 跨层正式验收继续待裁，本片只做安装入口可启动与 Route/GetPlan 复验。
- `support_map` 仍由 `v8_algorithm/representation` 提供，属 R3-03 地图表示迁移范围。
- 框架全量宿主侧因缺 `nav_msgs` 报 1 error；已在 Noetic 容器内复跑 `Ran 498 tests … OK`，此项已闭合。
- L1 复核：`L1_review_9734d461.md`（unit `qoder-l1-r301-global`，session `l1-r301-20261205`），七项全 PASS，无阻断项；N1/N3 文档精度、N4–N6 证据完备性、N7/N8 行为面提示均不改结论。
- L1 发现 N2（作用域外，登记待办）：`subprojects/simulation` 4 个脚本与 `two_floor_nav/test_scene.py` 仍导入已删除的 `ws/src/80_algorithm/v8_algorithm/planner` 路径，实测导入失败。属本卡作用域外，列入后续纯路径同步切片（R3-06 汇总核查）。
