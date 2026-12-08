# T-20261208-35 L1 独立复核报告（R5-01 f54652f5 安装态矩阵与 M2 四工况）

- 被审提交：`3b74f18ed792b1e234c0ad9390ab965e6e35da9c`（HEAD；父 `7b47e0f3`；工作树干净）
- 任务卡：`.ai/tasks/T-20261208-35.md`（基线 `7b47e0f3`，代次 1，负责人 qoder）
- 复核方式：独立只读。git 原件、证据逐件解析、`docker exec r5-builder` / `docker inspect` 只读复算；
  未改仓库、未跑仿真、未写正式出口、未代签 done；仅写本报告 `/tmp/T35_L1_REPORT.md`。
- 总评：**FAIL（仅 1 项文档/证据阻断 B1；矩阵、登记红、M2 读数、代际身份、边界面均 PASS）**

## 逐项检查表

| # | 检查项 | 实查证据 | 结论 |
|---|---|---|---|
| 1 | 提交面仅任务目录、无 scripts/业务代码/判据改动 | `git show --name-status 3b74f18e`：169 文件、+101226/−2，全部在 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/` 内；仅 `MATRIX_INSTALL.md`、`RUNTIME_INSTALL.md` 两处指针 M，其余 A；无 `scripts/`、`ws/`、`note/04`、`note/05`、`*.py/*.sh/*.launch`、判据文件；`git status --porcelain` 为空 | PASS |
| 2 | 代际/身份 | 容器复算 `.../f54652f571dd004da4b9bdbcee1d775102594e4f71fb9a8283c5a03aa0ce1717/identity.json` sha256=`797c0b1a652aae459126e5f97eca92e5d3a71f1a4fe11d5bcd3a977c8d7dbc9e`，`install.ready.json` 同值；`install/lib/libfaster_lio.so`=`5e4ec9bf9f63169990c99bfc88bec977e6610c901b6be719a7f674e262df641c`；旧代际 `6e2319fc…` 为 `8d76dcfa64abc6102a883a6c728eb5de2905222861fbba85cf8e6ac85569c0c3`；基线 `23f4d62a…/identity.json`=`cb0afd77b3b721960eed2ce63f09b62d24a1b14f37731ca0bcd6fc5017cd2dc8` | PASS |
| 3a | 12 计划 verdict/计数 | `evidence_matrix_f54652f5/*.out` 逐计划：mapping 9/0/0 PASS、localization 7/0/0、global_planning 6/0/0、local_planning 4/2/0 FAIL、tracking 1、perception 1、terrain 1、traversability 1、navigation 5、safety 15、integration 7/0/1 INVALID、map_views 0/0/1 INVALID；合计 57 PASS / 2 FAIL / 2 NOT_RUN / 0 INVALID，61 个 records；与 `MATRIX_INSTALL_f54652f5.md` 表逐格一致；`*.rc` 与 `matrix_console.out` 一致（integration/map_views=9，其余 0，local_planning=1）；与 `evidence_matrix_final/` 基线逐计划 verdict+计数全部相同 | PASS |
| 3b | 导入闭包 | 59 份 `*.imports.json`（57 PASS + 2 known-red）全部 `outside=[]`、`source_business=[]`；494 个模块路径中 492 个落 `f54652f5…/install`，2 个为已知 namespace `__file__=None`；抽查 `mapping.map_service`→`<install>/lib/python3/dist-packages/map_service.py`（容器内存在，24627 B）、`localization.status_contract`→`<install>/share/nav_platform/framework/localization_contract.py`；`navigation.app` 亦落 install | PASS |
| 3c | NOT_RUN 原因 | `integration.build_entrypoints`：`source build-entrypoint suite; not an installed-tree case`；`map_views.views`：`map views suite is R3-03 scope`；两计划 rc=9 与文档一致 | PASS |
| 4 | 三项登记红 | `red_local_execution_known_red.out`：`Ran 27 tests`、`FAILED (errors=3)`、0 FAIL、record rc=1/expected 1；3 条 traceback 均为 `LocalError: E_LOCAL_SUPPORT: start requires a matching z support`，`planner_core.py` 路径为该代际 `<install>/lib/lite3_local_planning/planner_core.py`；`red_local_pose_mux.out`：`Ran 82 tests ... OK`、record rc=0/expected 1、`known_red=true`、status FAIL（仍登记红）；`map_views` 未跑，NOT_RUN 原因同上 | PASS（附 O6 侧车 rc 口径） |
| 5a | M2 四例读数 | 四份 `result.json` 全 `ok=true` 且 checks 全 true：normal `gt_distance=0.0037` m（tol 0.15）、`last_1s_disp=0`、`outside_active=0`；obstacle `box_frames=81`、`penetration_samples=0`、`min_center_to_box_m=0.216`、`after_clear_disp=0`；cancel `ack_latency_s=0.043`、`cmd_samples_10s=201`、`cmd_nonzero_10s=0`、`replay_motion=0`、`new_task_motion=0.2634`；locloss `v_at_kill_plus_1s=0`、`recovery_10s_disp=0`、`bt_failed_record=false`、`last_cmd_vx=0`。基线 `evidence_runtime2`：normal 0.0061、obstacle 81/0/0.208、cancel 0.061/200/0/0.4418、locloss 恢复 0，文档对照值一致（locloss 基线 `bt_failed_record=true`，见 O7） | PASS |
| 5b | 运行身份 | 四例 `runtime_identity.txt` 均 `PRODUCT=…/f54652f5…/install`；7 包（nav_platform、nav_maps、lite3_local_planning、nav_bt、navigation_safety、hdl_localization、livox_laser_simulation）全落该代际 install；无任何业务节点命令行落仓库路径；`map.log` 含 `lidar_type 4` / `Using C16 Lidar`，证明 C16 路径实载；LIO 配置按允许范围读仓库夹具 | PASS |
| 5c | 退净 | `teardown_check.txt` 仅两行：`2026-12-08T00:14:02Z`、`ports-clear`（33 B）。端口清零有记录；**无 pgrep/ps 的进程清零记录**；文档 §3 却明确声称“无残留 gzserver/rosmaster/roslaunch/app_runner/run_mapping_online 进程”。`runner_console.out` 的 Killed 行与 `m2_loop_runner.sh` 的 `clean_stack`（pkill -9 + sleep 3）只能作间接支持，不能替代清零检查 | **FAIL → B1** |
| 6 | 边界与声明 | `MATRIX_INSTALL_f54652f5.md` §4 明写 Stage A 本代际 FAIL（A④ 0.1182/0.1398/0.1515、lio_loop 113.2/148.7/199.7 m，`evidence_lio_c16/READING.md` final1–3 原件一致且 `MODE=install` 指向该代际）；P4 HDL（定位发散+hdl_gate 缺失）、G5、two_floor、SCAN 阻塞措辞与基线一致；明写“不改判据、阈值、生产件；FAIL 原件保留；不写正式出口”；`R5-01_EXIT_ASSESSMENT.md`/`R5-01_RESULT_MATRIX.md` 未被本提交修改；`manifest_f54652f5.sha256` 抽查 5 件（matrix_summary.json、local_planning.out、red_local_execution_known_red.out、normal_r1/result.json、teardown_check.txt）`sha256sum -c` 5/5 成功，165 个本卡证据文件全部在 289 条 manifest 内 | PASS |
| 7 | 文档一致性与夹具/业务区分 | 除 O1（“60 套件”应为 61）与 O2（未明写测试文件来自 `/opt/harness` 源码夹具）外，逐项数字均与证据一致；`r5_install_matrix.sh` 以 `-v repo:/opt/harness:ro`、`-v gen:/<profile>:ro`、`-v empty:/opt/ros1-slam/navigation:ro`、`V8_VERIFY_CONTAINER=1`、`ros1-slam:noetic-sim-builder` 运行，业务模块只从 install，测试文件为源码只读夹具；证据中 red 记录 cwd=`/opt/harness/.../tests`、traceback 测试文件来自 `/opt/harness` 而 `planner_core.py` 来自 install，区分成立但新文档未明写 | PASS（附 O1/O2） |

## 阻断（B）

### B1 · 退净“无残留进程”声明超出所引证据

- 证据位置：`MATRIX_INSTALL_f54652f5.md:67-68`（“退净（`teardown_check.txt`，2026-12-08T00:14:02Z）：11537/11345 无监听；无残留 gzserver/rosmaster/roslaunch/app_runner/run_mapping_online 进程。”）；`RUNTIME_INSTALL.md:4-5` 指针亦称“退净无残留”；提交信息称“退净无残留”。
- 实查：`evidence_runtime_f54652f5/teardown_check.txt` 全文仅 2 行、33 B：时间戳 + `ports-clear`；无 `pgrep`/`ps`/`rosnode` 输出，未列出任何端口号或进程名。`runner_console.out` 有各例进程 `Killed` 行，`scripts/verify/m2_loop_runner.sh` 的 `clean_stack` 有 `pkill -9` + `sleep 3`，可在一定程度上支持“已清理”，但不是“清零复核”，且 `teardown_check.txt` 本身不支持进程面无残留。
- 影响：不影响矩阵 57/2/2 与 M2 四例读数；影响“退净无残留”这一声明及提交信息的可复核性。卡片检查第 5 项的后半（进程清零）无法按所引证据确认。
- 处置建议（可补正、不需重跑仿真）：向 `teardown_check.txt` 补 `pgrep -af 'gzserver|rosmaster|roslaunch|app_runner|run_mapping_online'` 空输出（或 `ps` 过滤结果），或把文档/提交信息收窄为“端口清零已记录；进程清理由 runner clean_stack 与 Killed 记录间接支持”。补正后可复评。

## 非阻断（O）

- **O1 · “60 套件”应为 61**：`MATRIX_INSTALL_f54652f5.md:36` 写“57/2/2，60 套件”；`matrix_summary.json` 分计划计数求和为 61（9+7+6+6+1+1+1+1+5+15+8+1），基线 `MATRIX_INSTALL.md:27` 与 `L1_REPORT_matrix.md` 均记 61。建议改为 61；不影响 57/2/2 判定。
- **O2 · 源码测试夹具与业务 install 的区分未在新文档明写**：`MATRIX_INSTALL_f54652f5.md` §1/§2 只写“业务包只从 install 解析”和 traceback 的 `planner_core.py` 来自 install；未写测试文件来自 `/opt/harness` 源码只读夹具。证据本身可区分：red records cwd=`/opt/harness/navigation/algorithms/planning/local/spatial/local_native/tests`、`test_execution.py` 来自 `/opt/harness`，业务 `planner_core.py` 来自 install；494 模块中 492 install、2 个 namespace null。建议补一句口径，避免读者把测试夹具误算成源码业务加载。
- **O3 · §0 “运行环境”行混装矩阵与 M2**：`MATRIX_INSTALL_f54652f5.md:16` 写“镜像 ros1-slam:noetic-sim-builder；V8_VERIFY_CONTAINER=1”；该组合是矩阵 `r5_install_matrix.sh` 的 `docker run` 环境。M2 证据的进程 hostname=`4999c7bb25e2`，实为 `ros1-slam-sim` 容器（镜像 `ros1-slam:noetic-sim`），非 builder。建议拆成“矩阵环境 / M2 运行环境”两行。
- **O4 · manifest 文件名简写**：`MATRIX_INSTALL_f54652f5.md:79` 写“`manifest.sha256`”，实际文件为 `manifest_f54652f5.sha256`；建议改全名。
- **O5 · `matrix_summary.json` totals 的 INVALID=0 与两计划 verdict=INVALID 口径**：summary 分计划 integration/map_views 为 INVALID，但 totals 的 INVALID=0（NOT_RUN 计入 totals）。与基线同口径，不影响 57/2/2；建议注明。
- **O6 · `red_local_pose_mux.rc` 与文档 rc 的口径**：`red_local_pose_mux.rc` 为 1（harness 计划退出码），而 `red_local_pose_mux.out` 的 record rc=0、expected_rc=1、known_red=true；文档“rc=0（期望 1）”指 record 层，正确但易与侧车 `.rc` 混淆。建议注明“record rc”或“harness rc”。
- **O7 · locloss 基线 `bt_failed_record` 差异未说明**：基线 `evidence_runtime2/locloss_r1/result.json` 的 `bt_failed_record=true`，本代际为 `false`；文档基线列只写“同型，恢复 0”。`bt_failed_record` 不在 result checks 中，不影响 PASS，但“同型”表述略宽，建议补出该差异。
- **O8 · 2 个 namespace 模块 `__file__=None`**：与基线/前轮 L1 相同（`nav_platform.runtime.validation` 类），非本卡新增，不影响 outside/source_business 空判据。

## 关键绑定与复算摘要

- 提交：`3b74f18ed792b1e234c0ad9390ab965e6e35da9c`（父 `7b47e0f3`；`eae1b172`、`f0a8c8a6` 均为其祖先）。
- 代际：`f54652f571dd004da4b9bdbcee1d775102594e4f71fb9a8283c5a03aa0ce1717`；identity `797c0b1a…`（容器 sha256 复算一致）。
- LIO：install `libfaster_lio.so`=`5e4ec9bf…`；旧代际 `6e2319fc…`=`8d76dcfa…`；与文档/`evidence_lio_c16/READING.md` 一致。
- 矩阵：12 计划、61 records、57 PASS / 2 FAIL / 2 NOT_RUN；59 imports；494 模块（492 install + 2 null）；M2 四例全 ok=true；基线逐计划一致。
- 证据：`manifest_f54652f5.sha256` 抽查 5/5 复算成功；165 个本卡证据文件全在 manifest；`git show` 无越界文件；工作树干净。

## 结论

- **总评：FAIL（B1）。** 数据面（代际/身份、12 计划矩阵、59 份导入闭包、三项登记红、M2 四工况、Stage A 边界、manifest）全部通过；唯一不通过的是退净“无残留进程”声明缺少所引证据的直接支持。
- 本报告只绑定提交 `3b74f18e`；不代签 done，不写正式出口，不改判据。