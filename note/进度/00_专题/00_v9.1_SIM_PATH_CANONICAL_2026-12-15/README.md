# T-20261215-08 · 仿真单一路径收敛（C）与 two_floor 运行级

> 主理人裁定方案 C：仿真唯一权威路径 = 仓内 `subprojects/simulation/ws`（容器同址
> `/opt/ros1-slam/subprojects/simulation/ws`）；退役旧别名挂载与旧路径环境变量；重建 x86_sim
> 安装代际并尝试 two_floor 五例运行级。卡片范围与目标见 `.ai/tasks/T-20261215-08.md`。

## 0. 结论

- **单一路径**：`app_config._path()` 与 `nav_maps.registry.asset_path()` 删除旧 `V8_SIM_ROOT`/`sim_ws`
  特例；`sim_backends.yaml` allowlist 只留 canonical `subprojects/simulation/ws/src/gazebo_sim/launch/app_world.launch`；
  `scripts/sim/two_floor_nav.py`、`scene.py` 固定 canonical，`V8_SIM_RELATIVE*` 覆盖退役。
  7 个活根（`navigation subprojects scripts tooling configs docker README.md`）扫描：
  `sim_ws` 108→0、`sim_repo` 7→0、`V8_SIM_ROOT` 20→0、`V8_SIM_RELATIVE*` 3→0；未新增含 `v8` 的路径/变量。
- **容器/运行时**：`docker-compose.yml` 删除 `sim_ws`/`sim_repo` 别名挂载，只留 `../subprojects:/opt/ros1-slam/subprojects`；
  `Dockerfile` ENV、`runtime_env.sh`、`entrypoint.sh`、`sim.sh`、`sim_viz.sh`、`restart_slam_clean.sh`、`scripts/verify/*`、
  Console `agent.py`/`stacks.json`/`paths.py`/`ops/*` 与活文档全部改为 canonical；开发模式 source canonical sim devel
  用 `--extend` 保留主工作区包面。
- **two_floor 工件**：`scene.py --write` 后 `changed_or_missing=[]`；`apps/graphs/registry/scene.py/scene_manifest.json`
  canonical；`inspection_bt.yaml`/`upstairs_bt.yaml`/`graphs/navigation_bt.yaml` 与测试同步；`worlds/maps/geometry/tasks/configs`
  12/12 与 HEAD 逐字节相同，仅路径元数据与 `scene_manifest.json` sha 变（另修正 T-03 遗留的 manifest 过期 sha）。
- **安装代际**：新建 x86_sim `build_key=fc001114bcb690b8e0ab626e006ec3bdbbfa0263c7815e39e457902055f70ed2`
  （`BUILD_RC=0`，identity/ready `95b0cd92…`）；`install/share/simulation/config/sim_backends.yaml` 存在且与源同
  sha256 `642375cfe640174bff4c1311a882d8073365c7883f344272dc63801d3b5875f9`；容器 `verify_install.py` rc0。
  compose 本地 `docker/.env`（ignored）`NAV_INSTALL_PREFIX` 由旧 `c2e0fac6…` 改指新代际；`ros1-slam-sim` 按更新后
  compose 重建，无 `sim_ws` 挂载，exec 登录环境 RPP/plugin/model 指向新安装前缀。
- **two_floor 运行级**：新安装前缀下五例离线 plan（default/upstairs/downstairs/upper_detour/blocked）全部 rc0，
  blocked `expected_refusal=E_PLAN_NO_ROUTE`；**五例 `--execute` 全部在窗口预检被拒**（rc=2，preflight rc=5）：
  既有 `scripts/verify/nav_isolation.py` 期望冻结 ISO `LEGACY_SHA=e1c9984d…` 与仓内 `scripts/verify/v3_isolation.sh`
  实际 sha256 `56276460…` 失配（T-03 L1 已记基线；冻结件按纪律不改），且旧 ISO 仍检查旧布局/包名；预检在任何
  Gazebo/ROS 节点启动前拒绝。故运行级 **NOT_RUN**，无到达/拒绝判据，**不宣称运行级 PASS**；改动预检/判据载体需
  另行授权，本卡未改。
- **门禁/测试**：平台路径套件（容器内新安装前缀）`test_sim_backends` 5、`test_asset_paths` 13、
  `test_navigation_app` 20、`test_app_carrier_mode` 16 全 OK；`test_scene` 15/15；`test_inspection_task` 2/2；
  `test_sim_scene` 6 OK + `sim_scene.py --list` 9 场景；Console 43 passed + ops 7 passed + JS ALL PASS；
  `world_registry --check` PASS；Docker entrypoint 11 OK；`check_console.sh` 仅既有 BT 基线红。
  `docs --check` 既有 `04 段数 559≠537`；`lint` 快照 725 md/断链 41/孤儿 569/戳失真 24/空件 0（`docs_lint.txt`；含本订正提交归档的 r1 报告；后续归档 r2 报告 md/孤儿各 +1）。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| 唯一权威路径：`app_config._path` 去掉 `sim_ws` 与旧环境变量特例，world_launch/sim_backends allowlist/声明/场景工件统一按仓根 `subprojects/simulation/ws` 解析；平台路径相关单测通过 | `scans.txt` 活面 `V8_SIM_ROOT` 20→0、`sim_ws` 108→0；`code_checks.txt`：`app_config.py`/`registry.py`/`two_floor_nav.py`/`scene.py` old_token_hits=0、`sim_backends.yaml` allowlist 仅 canonical；`tests.txt`：容器内 `test_sim_backends` 5/5、`test_asset_paths` 13/13、`test_navigation_app` 20/20、`test_app_carrier_mode` 16/16 OK；`two_floor_artifacts.txt`：scene 工件/字节对比 |
| 容器与运行时单路径：compose/runtime_env/Dockerfile/entrypoint/sim 脚本只用 `/opt/ros1-slam/subprojects/simulation/ws`，`/opt/ros1-slam/sim_ws` 别名挂载与活面引用清零（历史 note 白名单逐条列） | `code_checks.txt`：`docker compose --env-file docker/.env config` rc0 且渲染 `sim_ws`/`sim_repo` 行=0、canonical 路径行存在（Dockerfile/runtime_env/sim.sh/sim_viz/agent/stacks）；`build_generation.txt`：重建后 `ros1-slam-sim` 挂载清单无别名、无 `/opt/ros1-slam/sim_ws`；`scans.txt` 历史 note tracked 白名单 363 件逐条列，活面 0 |
| 活面 `sim_ws` 与旧环境变量引用清零：navigation/subprojects/simulation/ws/src/scripts/tooling/configs/docker 等，前后计数与白名单落证据；不新增任何含 v8 的新命名 | `scans.txt`：7 活根 `sim_ws` 108→0、`sim_repo` 7→0、`V8_SIM_ROOT` 20→0、`V8_SIM_RELATIVE` 2→0、`V8_SIM_RELATIVE_ROOT` 1→0；新增路径含 v8 = 0、改动路径含 v8 = [] |
| two_floor apps/graphs/registry/scene.py/scene_manifest 等重新生成且路径一致；worlds/maps/geometry/tasks 内容逐字节不变（仅路径元数据/manifest sha 变） | `two_floor_artifacts.txt`：`scene.py` check rc0 `changed_or_missing=[]`；`git diff --name-only` 对 `worlds/maps/geometry/tasks/configs` 为空、12/12 SAME；apps/graphs/registry 全部 canonical 路径；`scene_manifest.json` sha 更新（同时补齐 T-03 后过期 manifest）；`tests.txt`：`test_scene` 15/15、`test_inspection_task` 2/2、`sim_scene` 6 OK + 9 场景 |
| 重建 x86_sim 安装代际并验证容器运行 `NAV_INSTALL_PREFIX` 的 `share/simulation/config/sim_backends.yaml` 与源一致（canonical allowlist），不再落旧 c2e0 副本 | `build_generation.txt`：`BUILD_RC=0`、build_key `fc001114…`、identity/ready `95b0cd92…`；源/安装 sim_backends sha256 均 `642375cf…`（`source==install=True`）；容器 verify_install rc0；容器 `rospack find simulation/gazebo_sim` 命中新安装；`docker/.env` 指向新代际（旧 c2e0 不再被 env 选中） |
| two_floor 运行级五例 `--execute`（default/upstairs/downstairs/upper_detour/blocked）有真实结果、窗口回执/日志、Gazebo/节点/到达或拒绝判据；跑不了写清阻塞，不得用 plan rc=0 当运行级 PASS | `windows/*/` + `runtime_blocked.txt`：五例均登记窗口回执并发起 `--execute`，均在预检拒窗（rc=2，preflight rc=5；`ISO_RC=1 legacy ISO hash mismatch`），预检日志落盘、无 Gazebo/ROS 进程、端口空闲；**运行级 NOT_RUN/阻塞**，无到达或拒绝判据，不宣称 PASS；五例离线 plan 仅作路径/配置可解析性证据（`two_floor_offline.txt`） |
| 回归：test_scene 15/15、sim_scene、Console 相关测试与 agent smoke、受影响单测通过；R5-01 矩阵/出口评估以新增节更新、旧节不回改 | `tests.txt`：test_scene 15 OK、test_inspection 2 OK、test_sim_scene 6 OK + 9 场景、平台 5/13/20/16 OK、Console 43 + ops 7 + JS ALL PASS、registry PASS、Docker 11 OK、check_console 仅 BT 基线红；`agent_smoke.txt`：重启 agent 后 health 16 栈、无 `sim_nist`、stairstudy `test_yard.world`、页面/数据/资源 200；R5-01 矩阵 §36 与出口评估 §2b.14 新增（旧节未改） |
| note/04 追加；证据落 `00_v9.1_SIM_PATH_CANONICAL_2026-12-15`；L1；只 commit 不 push 报未提交/未推送数 | `note/04_配置改动diff.md` T-08 段；本目录证据；独立 L1 报告另存；只本地 commit 不 push |

## 2. 改动文件

- **平台/脚本**：`navigation/platform/nav_platform/src/nav_platform/assembly/app_config.py`（去 `V8_SIM_ROOT`/`sim_ws` 分支）；
  `navigation/maps/nav_maps/nav_maps/registry.py`（同上）；`scripts/sim/two_floor_nav.py`（固定 canonical SIM_ROOT/SCENE）；
  `navigation/platform/nav_platform/framework/localization_compare.py`（避免硬编码旧路径串）；
  `navigation/platform/nav_platform/framework/tests/test_sim_backends.py`、`test_asset_paths.py`、`test_framework.py`、
  `verify/test_decoupling.py`（canonical 断言/去旧环境变量）；`scripts/ops/sim_viz.sh`、`passability_pre_acl.sh`；
  `scripts/verify/*.sh` 与 `test_a1_sensor_chain_probe.py`/`check_map_combo.py`/`smoke_hook_nav.sh` canonical 路径；
  `scripts/verify/_window_receipt.tsv` 追加 T-08 五窗口回执。
- **Docker**：`docker/docker-compose.yml`（去别名挂载）、`Dockerfile`（canonical ENV）、`runtime_env.sh`、
  `entrypoint.sh`、`sim.sh`、`restart_slam_clean.sh`、`README.md`、`test_build_entrypoints.py`；
  `docker/.env`（ignored 本地 env）`NAV_INSTALL_PREFIX` 更新为新代际。
- **仿真场景/配置**：`subprojects/simulation/ws/src/simulation/config/sim_backends.yaml`（canonical allowlist 单条）；
  `subprojects/simulation/ws/src/gazebo_sim/launch/m2_gazebo.launch` 插件路径 canonical；
  `subprojects/simulation/ws/src/gazebo_sim/verify/m2_smoke.sh` 路径/注释 canonical；
  `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/scene.py` + 重新生成 `apps/*.yaml`/`graphs/navigation.yaml`/
  `registry.json`/`scene_manifest.json`，并更新 `inspection_bt.yaml`/`upstairs_bt.yaml`/`graphs/navigation_bt.yaml` 与
  `test/fixtures/test_inspection_task.py`；`ramp_nav/scene.py` RELATIVE canonical；`subprojects/simulation/README.md`、
  `two_floor_nav/README.md`。
- **Console**：`subprojects/console/README.md`、`console/agent.py`（setup canonical+`--extend`）、`stacks.json`（cmd_template canonical）、
  `paths.py`/`start_agent.sh`/`check_console.sh`/`ops/build_maps_index.py`/`ops/build_world_scenes.py`/`ops/world_registry.py`
  （去 `V8_SIM_ROOT`，默认 derive canonical）。
- **文档/证据**：`note/开发避坑指南/01_容器与构建.md`、`04_算法与路径映射.md`（路径与日期）；`note/04_配置改动diff.md` T-08 段；
  `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md` §36、`R5-01_EXIT_ASSESSMENT.md` §2b.14；本目录证据。

## 3. 测试与门禁读数

- 容器内（新安装前缀）平台路径套件：`test_sim_backends` 5 OK、`test_asset_paths` 13 OK、`test_navigation_app` 20 OK、
  `test_app_carrier_mode` 16 OK；`test_scene.py` 15 OK；`test_inspection_task.py` 2 OK；`test_sim_scene.py` 6 OK；
  `sim_scene.py --list` 9 场景；`ramp_nav/scene.py` OK。
- Console（宿主）：6 套 pytest 43 passed；ops 7 passed；`node test_mission_events.js` ALL PASS；
  `world_registry.py --check` PASS；`check_console.sh` 仅 `FAIL BT config profile keys`（既有基线）rc=1；
  agent 重启（PID 1829483）后 smoke `{"ok":true,"stacks":16}`、无 `sim_nist`、stairstudy `test_yard.world`、资源 200。
- Docker/脚本：`python3 -B docker/test_build_entrypoints.py` 11 OK；`code_checks.txt`：`bash -n` 覆盖 docker/sim/verify/sim 脚本 rc0、`docker compose --env-file docker/.env config` rc0、渲染无 `sim_ws`/`sim_repo`、`NAV_INSTALL_PREFIX` 指向 `fc001114…`。
- 文档门：`dev.py docs --check` 报 `04 段数 559 ≠ 期望 537`（本卡追加后 559，`scripts/ops/compile_notes.py` 不在 scope）；
  `dev.py lint` 快照 725 md/断链 41/孤儿 569/戳失真 24/空件 0（含本证据 README 与 r1 L1 报告；既有基线，`docs_lint.txt`）。
- 既有基线失败（未改判据；均落 `tests.txt`）：`test_nav_isolation.py` 37 例 2F/12E（冻结 ISO 哈希 e1c9984d≠56276460 既有失配）、
  `test_decoupling.py` 1F（console `test_executor_ros.py` 的 `rospy.Publisher` 既有读面）、`test_paths.py` 2F（旧 fixture 缺
  build markers 既有）；均非本卡新增，未改其判定脚本。

## 4. 运行级阻塞披露

- 环境：按更新后 `docker-compose.yml` + `docker/.env` 重建 `ros1-slam-sim`（新 `NAV_INSTALL_PREFIX=…/fc001114…/install`；
  无 `sim_ws` 挂载；容器 exec 登录环境由 `runtime_env.sh` 给出新安装前缀的 RPP/plugin/model；`rospack find simulation/gazebo_sim` OK）。
- 五例离线 plan（新安装前缀）：default/upstairs/downstairs/upper_detour rc0、blocked rc0 `expected_refusal=E_PLAN_NO_ROUTE`
  （`two_floor_offline.txt`；仅配置/全局规划可解析性，不是运行级 PASS）。
- 五例 `--execute`：均进入窗口回执校验后，在 `scripts/verify/nav_window_preflight.sh` 被拒（attempt rc=2、preflight rc=5），
  日志尾 `[v8-isolation] rejected: legacy ISO hash mismatch; refusing a different base`；五个窗口目录仅
  `attempt.{rc,stdout,stderr}` + `result.preflight.log`，无 `result.json`/trace/app 输出；本次传参端口
  default=11661/upstairs=11662/downstairs=11663/upper_detour=11664/blocked=11665；预检后 `ros1-slam-sim` 内进程扫描
  无本次派生 gzserver/roslaunch/navigation_app，五端口空闲（主服务容器既有 rosmaster/rosbridge 为常驻基线，非本次启动；
  命令/端口见 `runtime_blocked.txt`）。
- 根因：`scripts/verify/nav_isolation.py:13` `LEGACY_SHA=e1c9984d…` 与仓内冻结 `scripts/verify/v3_isolation.sh`
  实际 sha256 `56276460…` 失配；T-03 L1 已记录同一基线（批准快照 e1c9984d≠56276460；冻结件按纪律不改）。
  另旧 `v3_isolation.sh` 仍按旧布局/包名（如 `ws/src`/`lite3_bringup`）检查，与 canonical 布局不兼容。
  修改预检/ISO 判据载体属另行授权项，本卡**未改** `v3_isolation.sh`/`nav_isolation.py`/`test_nav_isolation.py`；故运行级
  如实记 **NOT_RUN/阻塞**，并列 R5-01 出口未达不变。
- 镜像未重建（Dockerfile 源已更新 canonical ENV；当前运行容器来自既有镜像 + 仓库挂载 entrypoint/runtime_env，
  `docker inspect .Config.Env` 静态 env 仍残留镜像旧 `GAZEBO_*` 路径，但 `docker exec bash -lc env` 登录环境已由
  `runtime_env.sh` 覆盖为 canonical/新安装前缀，见 `build_generation.txt`）；旧安装代际保留在 `workspaces/` 历史目录；
  `V8_*` 中除目标旧路径变量外的历史环境变量（如 `V8_REPO_ROOT`/`V8_CONSOLE_RUN`）未在本卡范围改动；真机/ARM 实载未做。

## 5. 证据清单

`README.md`、`scans.txt`、`code_checks.txt`、`two_floor_artifacts.txt`、`two_floor_offline.txt`、`build_generation.txt`、`runtime_blocked.txt`、
`tests.txt`、`agent_smoke.txt`、`docs_lint.txt`、`pitfall_validate.txt`、`windows/{default,upstairs,downstairs,upper_detour,blocked}/`
（`attempt.rc`/`attempt.stdout`/`attempt.stderr`/`result.preflight.log`）。
