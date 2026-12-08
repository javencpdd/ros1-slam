# T-20261208-41 L1 独立复核报告

- 复核对象：提交 `283e9678a1dca3dce437849c87f5081910b4b623`（T-20261208-41，卡 B 代际 `1c678d77…`，dump 默认关）
- 父提交 `c3090b59`；卡 B 代码提交 `a004b613` 为其祖先（`git merge-base --is-ancestor` 成立）
- 复核方式：只读仓库 + 只读 `docker exec`（r5-builder / ros1-slam-sim）；未改仓库、未跑仿真
- **总评：PASS（阻断 B=0，非阻断 O=4）**
- 未代签 done；任务卡仍为 `in_progress`

## 逐项核验

| # | 项 | 核验方法与读数 | 结论 |
| --- | --- | --- | --- |
| 1 | 提交内容边界 | `git show --name-status 283e9678`：162 个文件全部为 A，无 D/M；仅 `MATRIX_INSTALL_1c678d77.md`(1)、`manifest_1c678d77.sha256`(1)、`evidence_matrix_1c678d77/`(85)、`evidence_runtime_1c678d77/`(75)。扩展名仅 md/sha256/out/rc/json/jsonl/log/txt/urdf.xacro；无 `*.py/*.sh/*.launch/*.h/*.cpp`，无判据/launch 改动 | PASS |
| 2 | 代际/身份 | host `/home/jack/ysc-code/ros1-slam/workspaces/navigation/x86_sim/x86_64/1c678d77…/identity.json` sha256=`edebd4c12e9561cb9e033d94fd29c2c5c66fe06cf16439fa70bdfaf01cc2d1af`（host 与 r5-builder 复算一致；与 `evidence_lio_internal/install_identity.txt` 一致）；`install/lib/libfaster_lio.so` sha256=`175f45ca2f1eebe7c410f261363b363c3354aed246bcbbe126eeca6153f43b36`（host/r5-builder 一致）。追加绑定：代际 `src/faster_lio/{include/laser_mapping.h,src/laser_mapping.cc}` sha256=`008a47ba…`/`f7fa5c25…`，与 `git show a004b613:<同路径>` 完全一致 | PASS |
| 3 | 12 计划矩阵 | 12 份 `*.rc`：mapping/localization/global_planning/tracking/perception/terrain/traversability/navigation/safety=0，local_planning=1，integration=9，map_views=9，`matrix.rc: matrix_rc=1 m2_rc=0`。12 份 `*.out` JSON 逐计划 verdict/PASS/FAIL/NOT_RUN 与文档表完全一致（mapping 9、localization 7、global 6、local 4/2、tracking/perception/terrain/traversability 各 1、navigation 5、safety 15、integration 7/0/1、map_views 0/0/1），合计 **57/2/2，61 套件**；local 两项红为 `local.execution_known_red`/`local.pose_mux`，integration NOT_RUN=`integration.build_entrypoints`。与 f54652f5 证据逐计划比对 12/12 相同。59 份 `*.imports.json` 全部 `outside=[]`、`source_business=[]`，`install_prefix` 全部落 1c678d77 install；494 个模块路径（2 个 null）全部落代际 install；抽查 `local.contracts`（cancel_policy/contact_egress/gait_switch）、`mapping.map_bundle`（map_bundle/map_service）落 1c678d77 `install/lib/...` | PASS |
| 4 | M2 四工况 | 四例 `result.json` 均 `ok=true` 且 checks 无 false（normal 7/obstacle 6/cancel 13/locloss 7）；normal `gt_distance=0.0023`；obstacle `penetration_samples=0`、`min_center_to_box_m=0.2125`；cancel `ack_latency_s=0.049`、`cmd_samples_10s=201`、`cmd_nonzero_10s=0`；locloss `recovery_10s_disp=0`。四份 `runtime_identity.txt` 均含 7 包（nav_platform/nav_maps/lite3_local_planning/nav_bt/navigation_safety/hdl_localization/livox_laser_simulation）且路径全落 1c678d77 install；节点 exec 路径 60 处全落代际 install（另 app/launch config yaml 2 处为仓库配置，非业务代码） | PASS |
| 5 | dump 默认关 | `evidence_matrix_1c678d77/` 与 `evidence_runtime_1c678d77/` 全树 `find` 无 `state*.jsonl`、`grep` 无 `[state-dump]`；`runner_console.out`/`runtime_identity.txt` 无 `state_dump_*` 传参（far_stack 仅 `debug_output:=false` 8 处）；`scripts/verify/r5_install_matrix.sh`、`m2_loop_runner.sh` 未传 dump 参数；源码 `navigation/vendored/10_slam/faster_lio/include/laser_mapping.h:176` `bool state_dump_en_ = false;`（HEAD 与 a004b613 同）；代际 src 同 sha；安装 `libfaster_lio.so` 含 `[state-dump]` 字符串但默认不启用 | PASS |
| 6 | 退净复核 | `teardown_check.txt`（2026-12-08T01:30:03Z=09:30:03 CST）：端口 11537/11345 清空、核心进程零残留、按 4 个日志 ID（6c0f5e72/9f3402bc/0a60366e/44299322）kill 8 个辅助节点 pid 并记 auxiliary-clear、state-dump 无。当前 ros1-slam-sim 复核：11537/11345 无监听、无 gzserver/rosmaster/roslaunch/app_runner/run_mapping_online、无 1c678d77 进程、无 /tmp state dump；T41 四跑的辅助节点已不在 | PASS（见 O3） |
| 7 | 文档一致性/边界 | 文档各数字（identity edebd4c1、代际 1c678d77、12 计划/57/2/2/61 套件/59 imports、M2 四读数、7 包、四跑各 1 对辅助节点）与证据逐项一致；f54652f5 对照值 0.0037/0/0.216/0.043/201/0/0 与其档案一致。§4 明确“不改判据、阈值、launch；Stage A FAIL 与 LIO 阻塞不变；P4/SCAN/多层按原阻塞登记；不写正式出口”；`R5-01_EXIT_ASSESSMENT.md`(09:16) 早于本卡且未被提交触及 | PASS |
| 8 | manifest | `manifest_1c678d77.sha256` 284 行，全部位于两个证据目录；5 点抽查通过，且 `sha256sum -c` 全量 **284/284 成功**；矩阵 85 件与 commit tree 完全一致；runtime 已跟踪 75 件均有清单项（tracked_not_manifest=0） | PASS |

## 阻断项 B

- 无。

## 非阻断项 O

- **O1（作用域登记）**：`manifest_1c678d77.sha256` 不在任务卡 T-20261208-41「作用域」白名单（卡仅列两个证据目录与 `MATRIX_INSTALL_1c678d77.md`），但本复核清单明确要求该件入库，且属证据配套；建议后续把 manifest 写入作用域或按证据目录配套惯例登记。
- **O2（提交外证据）**：manifest 含 124 个 `*/runner_trace.json.runtime/` 文件，被 `.gitignore:92 *.runtime/` 忽略、不在提交内（f54652f5 同为 124 个，属既有惯例）；全量磁盘校验通过，但仅凭 commit 无法重建这些日志，证据绑定依赖当前工作区磁盘态。
- **O3（容器存量）**：ros1-slam-sim 现有 2 个辅助节点 `robot_state_publisher`(120750)/`map_to_lio_world`(122097)，日志 ID `6487d308…`，启动于 2026-12-07 21:23（本地时），早于 T41 四跑且不在 teardown 的 4 个日志 ID 内——不归因本卡，但说明容器绝对态仍有他卡存量，建议后续清理以免混淆。
- **O4（夹具副本）**：提交含 4 份 `evidence_runtime_1c678d77/*/payload/urdf/lite3_planar.urdf.xacro`，为 m2_gazebo `payload_dir` 的 staged 夹具副本（非产品 launch/代码，R4-01C 有先例），符合 note/ 夹具数据定位，但需留意 note/ 代码副本红线。

## 绑定

- 本报告结论绑定提交 `283e9678`（父 `c3090b59`，卡 B 代码 `a004b613`）；证据目录 `evidence_matrix_1c678d77/`、`evidence_runtime_1c678d77/` 与 manifest 全量校验一致。
- L1 结论仅作复核意见，不代签 done。
## 复核绑定（归档补记，2026-12-08）

- 被审提交：`283e9678`（完整 SHA 见下）
- 复核后订正：manifest 移入 `evidence_matrix_1c678d77/`（原在专题根，越出卡作用域）；不改变 PASS 结论。
283e9678a1dca3dce437849c87f5081910b4b623
