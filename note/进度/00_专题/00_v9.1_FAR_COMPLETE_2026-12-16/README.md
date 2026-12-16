# T-20261216-05 · FAR 全局规划补完：上游内迁与适配器闭环

> 任务卡：`.ai/tasks/T-20261216-05.md`；基线 `ae34ee8b`。目标：将上游 `far_planner` 与
> `visibility_graph_msg` 内迁至 `navigation/algorithms/planning/global` 并纳入构建闭包，
> 修复 FAR 适配器独立运行/身份/流/取消到达缺口，更新 manifest/graph/launch/验证与文档。
> 真机/ARM 保持 NOT_RUN；只 commit 不 push。

## 0. 结论

- **上游内迁**：`far_planner`（BSD，上游 SHA `2799b696…` + 既有本地身份适配提交）和
  `visibility_graph_msg` 从 `tooling/far_overlay/src/` 移入
  `navigation/algorithms/planning/global/spatial/`；`global_far/package.xml` 增加 `exec_depend far_planner`，
  `tooling/build/profiles.json` 登记两包；`far_planner/CMakeLists.txt` 增加 `config/` 安装，
  `far_stack.launch` 安装态 `$(find far_planner)/config/` 可解析。`target_workspace.py plan`
  x86_sim 48 包 / robot 35 包均含 `far_planner`、`visibility_graph_msg`、`global_far`。
- **适配器闭环**：`far_node.complete_task_identity` 为缺少 `reference_identity` 的 BT goal_task
  补出合法 `v9.waypoint_stream/1` 信封（显式身份保留；缺 mission 仍按原闸门拒绝）；
  `state.reference_frame` 缺省取 `~world_frame`；移除未被订阅且签名不匹配的旧 `on_waypoint`
  死回调（`seq=` 缺陷消除）；`WaypointStream` 在独立入口/旧调用方下可稳定产出。
- **仓外 overlay 清理**：删除 tracked `tooling/far_overlay/{build.sh,env.sh,src/CMakeLists.txt}` 与源码；
  更新 `p4_nav_hdl.sh`、`m2_loop_runner.sh`、`smoke_hook_nav.sh`、`ab_hdl_config.sh`、
  `far_planner_build.sh`、`far_kdtree_guard_test.sh`、`m2_no_motion_smoke.py`、`docker-compose.yml`
  与 `mode_sim_bt.launch` 注释/环境，不再 source/挂载仓外 overlay。
- **隔离守卫窄例外**：因 FAR 第三方 `.cpp/.h` 进入 `planning/global/spatial/far_planner`，
  重基 `v3_isolation.sh` [9] 仅 prune 该目录、`nav_isolation.py` 批准 6 包并把该目录列入
  `THIRD_PARTY_SOURCES` 白名单；其它 planning 目录仍禁止源码（T3 自测注入 `alg.cpp` 仍红）。
  `--selftest` 10/10，`test_nav_isolation` 39 OK。
- **L1 round1 范围订正**：round1 发现 `docker/docker-compose.yml` 改动越出任务卡初始白名单；
  已通过 bridge 扩围登记 `docker/`（overlay 挂载清理属用户总目标下旧 overlay 清理）并补工作笔记，
  原改动保留；`code_checks.txt` 范围声明与草稿行同步订正。
- **附带修复**：提交 `cef4f4ad` 一并修复 T-04 的 `map2d_test_double` 未入
  `framework/fixtures/package_index.json` 导致 `test_framework` 红的问题（index 计数 43 real/10
  test_double，31 项全绿）。
- **边界**：FAR 原生输出仍是两点 `Path` + 滚动 `WaypointStream`，不是完整 `GlobalRoute`；
  `goal_layer_selection=false` 保持；真机/ARM 未验证；仅保持上游算法与本地身份补丁，不宣称
  多楼层实际运行通过。

## 1. 主要改动

| 文件/目录 | 改动 |
| --- | --- |
| `navigation/algorithms/planning/global/spatial/far_planner/` | 上游 `far_planner` 源码/配置/launch/rviz 内迁；CMake 安装 `config/`；PROVENANCE 记录内迁与本地身份提交 |
| `navigation/algorithms/planning/global/spatial/visibility_graph_msg/` | 上游消息包内迁 + PROVENANCE |
| `navigation/algorithms/planning/global/spatial/far/far_node.py` | `complete_task_identity`、默认 `reference_frame`、删除死 `on_waypoint(seq=)` 回调 |
| `far/package.xml`、`far/launch/far_stack.launch`、`far/README.md`、`tooling/build/profiles.json` | `far_planner` 依赖、无 overlay 注释、构建闭包登记、完整性边界 |
| `scripts/verify/p4_nav_hdl.sh`、`m2_loop_runner.sh`、`smoke_hook_nav.sh`、`ab_hdl_config.sh`、`far_planner_build.sh`、`far_kdtree_guard_test.sh` | 去除 overlay source/env 依赖，改使用构建闭包/安装前缀 |
| `navigation/platform/nav_platform/framework/smokes/m2_no_motion_smoke.py`、`docker/docker-compose.yml`、`mode_sim_bt.launch` | 去 overlay 路径/挂载与注释 |
| `scripts/verify/v3_isolation.sh`、`nav_isolation.py`、`test_nav_isolation.py`、`note/07 §九` | FAR 上游 `.cpp/.h` 窄白名单，[9] 重基与正反控 |
| `far/tests/test_native_references.py`、`far/tests/test_far_packaging.py`、`verification/catalog.py` | 独立身份信封正反控 + 打包/闭包静态检查 + catalog 登记 |
| `framework/fixtures/package_index.json`、`framework/tests/test_framework.py`（`cef4f4ad`） | T-04 回归修复：补齐 `map2d_test_double` 与计数 |

## 2. 验证（`tests.txt`）

- FAR 套件：`test_far_node`、`test_far_task_identity`、`test_native_references`、
  `test_far_packaging` 共 79 项 OK（1 skip 为既有环境条件）。
- 隔离/校验：`scripts/verify/test_graph_readiness.py` 16 OK；`navigation/verification/tests/test_verification.py`
  33 OK；`test_nav_isolation.py` 39 OK；`v3_isolation.sh --selftest` PASS=10/10；
  `framework/tests/test_framework.py` 31 OK。
- 构建计划：`target_workspace.py plan --target x86_sim` rc=0（48 packages，含 far 三包）、
  `--target robot` rc=0（35 packages，含 far 三包）。
- 语法/卫生：`bash -n` 6 个脚本、`py_compile` far_node/m2_no_motion_smoke、`git diff --check` 0。
- 已关闭回归：T-04 后 `test_framework` 5 errors/2 failures（`map2d_test_double` 未入 index、计数
  44/9→43/10）已由 `cef4f4ad` 修复，31 项全绿。

## 3. 构建与安装代际

- 最终代际 `build_key=0da3e4aeb90c65b30872fc7176e5f321af82ff24a093854656ea10258c2771ec`
  （`identity_sha256=a7c1a933e5d46542b103c62240056b3f3a8f0467813bb0693ac60da2f02164b4`，
  `profiles_sha256=57cb92f35c1ae707c4a67a0f9c8d0676f1d1c5f1c84701493d33df52b3ded826`，
  `package_sources_sha256=9d405895992cb345bf427cdd87c98756978b675b0641ff52733b5b1dc1b4107d`，
  `environment_sha256=09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`）；
  `build_rc=0`，`install.ready.json`（`setup_sha256=42e35f97…`、`python_inventory_sha256=e4be182b…`），
  `verify_install.py` rc=0（容器内以绝对 install 前缀执行，stdout/stderr 空）。
- 构建命令轨迹见 `build/build_log.txt.gz`：`ros1-slam:noetic-sim` 隔离容器，
  `JOBS=16 bash docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 09e90299…`。
  过程中首轮 4-job 构建在 3% 被人工停止（其 `9bc0467b…` 半成品不采用），最终代际为 16-job 完整构建。
- 安装产物核对：`install/lib/far_planner/far_planner`（ELF，sha256 `f5ba7430…`）、
  `install/share/far_planner/config/{default,matterport}.yaml`、`install/share/global_far/launch/far_stack.launch`、
  `visibility_graph_msg` 头文件/消息在 install/share/include；安装态 `rospack find` 三分别命中
  `install/share/{far_planner,visibility_graph_msg,global_far}`；`roslaunch --nodes global_far far_stack.launch`
  列出 `/far_planner` 与 `/global_far`；`far_planner` 进程可启动（仅因无 master 报 register 重试，已即停）。
- 源/install 同哈希：`far_node.py` `8893c61a…`、`far_stack.launch` `aa2c0044…` 两侧逐字相等；
  `build/` 归档 `identity.json`、`install.ready.json`、`build_key.txt`、`build_rc.txt`、`build_log.txt.gz`、
  `verify_install.txt`、`verify_install_rc.txt`。

## 4. 证据清单

`README.md`、`tests.txt`、`code_checks.txt`、`build/*`、`L1_独立复核报告_T05_r*.md`（后置归档）。
