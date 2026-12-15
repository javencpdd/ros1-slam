# 全仓去 v8/lite3：包名、目录与路径改名（T-20261215-03，2026-12-15）

> 总说明书 §5。本卡把 ROS 包名/目录/文件名/构建 target/配置键一次改净；话题名与组件 ID
> 留给 T-04。历史 note 证据零回改；默认 estimator 仍 faster_lio。

## 0. 结论

- 14 个 ROS 包改名（bringup/calibration/drivers/description/gazebo_sim/global_planning/
  global_far/local_planning/scan/localization/perception/tracking/task_tools/simulation），
  11 个目录 git mv（含 drivers/drivers、localization/localization 等同名嵌套）；
  `configs/lite3`→`configs/robot`；`v8_grid`→`nav_grid`（目录+pyproject+import）。
- 构建 target `lite3`→`robot`；`plan --target robot` 33 包、`x86_sim` 46 包均 rc=0；
  容器内 x86_sim 全量 `-j4 --install` **rc=0（544 targets/0 error）**。
- 包名 token 扫描 0；残留 token 全部落白名单（topic/ID 归 T-04；硬件专名、data 资产、
  历史叙事、a5_v8x1、哈希冻结件见 `residual_scan.txt`）。
- 启动面回归（新包名 install 视图）：四个入口 `--nodes` 全解析；m2 smoke 读数见 §1。
- 文档：`lint_notes.py` 断链 40（基线）；note/架构 活文档链接已随改名同步。

## 1. 验收表

| 判据 | 读数 |
| --- | --- |
| 14 包 name/目录改完，profiles/plan 无重名缺包 | `plan_robot.txt` 33 包 0 冲突、`plan_x86_sim.txt` 46 包 0 冲突，rc=0；对照表 `mapping_table.md` |
| 构建 target lite3→robot；configs/graph/app 去 lite3；v8_grid→nav_grid | 见 `mapping_table.md`；`x86_build2.log` rc=0（首轮 rc=2 见 `x86_build.log`：v8_grid 目录未改名所致，git mv 后复跑通过） |
| 节点/脚本/URDF/systemd 文件名去前缀，package:// 与 launch/测试路径改净 | `residual_scan.txt`：package-name 扫描 **0**；白名单逐条分类 |
| 前后 grep 计数与白名单落证据 | `pre_counts.txt`（前）＋`residual_scan.txt`（后/白名单） |
| plan rc=0；容器构建通过；单测与启动面回归（失败项给基线） | plan 见上；构建 `x86_build2/3` rc=0 544 targets；单测见 §4；启动面 `launch_nodes.txt`＋`m2_smoke2.log/rc`（PASS）＋三图 `graph_check.txt` |
| 活文档同步；历史零回改；note/04 登记；只 commit | note/架构/项目架构与目录.md 4 链接修复（lint 40）；note/04 已追加；历史 note 未动 |

## 2. 启动面读数

`launch_nodes.txt`（新 install `/sl03ws/install`，`roslaunch --nodes`）：

- `gazebo_sim lio_sim.launch` → `/faster_lio_online`
- `gazebo_sim m1_mapping.launch` → `/faster_lio_online`
- `gazebo_sim m1_mapping.launch estimator:=super_lio` → `/velodyne_relay` `/super_lio_online` `/super_lio_output`
- `bringup mode_mapping.launch` → `/lite3_supervisor /base2livox /livox_lidar_publisher2 /qnx2ros /liveness_m0 /faster_lio_online /liveness_m1`
  （节点名 `lite3_supervisor` 为组件 ID 面，归 T-04）

m2 smoke（install 视图 `/sl03ws/install`、`--network none`，stageA）：

- 首跑 `m2_smoke.log/rc`：漂移 0.492（=GT）、点云 10.0 Hz、IMU 200 Hz、RTF 0.442、退净全过，
  仅 A④ 飞点 **0.2564** 红。判为已知偶发（2026-12-14 反控组 3 两次 0.2579/0.2591，drift 同样
  正常；记录于项目记忆「m2 stageA 连续多跑偶发 A④≈26%」）；首跑时并行了 launch/plan 检查。
- 冷启复跑 `m2_smoke2.log/rc`（不并发其他负载）：漂移 0.484、飞点 **0.0001**、RTF 0.449，
  **10/10 PASS**。两次读数除飞点外同级，确认偶发与改名无关。
- 三张真机图 `assembly.cli check`：`graph_3d_robot/robot_bt/robot_far` 全部 `ok:true`
  （digest 2334b265…／d8625085…／1a117100…），`graph_check.txt`。

## 2.1 值面补漏（首轮扫漏，L1 前置自查发现）

首轮只按“包名/文件名/target”替换，漏了三类**值面**标识符；framework 对照暴露后已修：

- `robot_id: lite3` / `carrier.backend: lite3`（configs/robot 三图两 app）→ `robot`；
  graph `name: nav3d_lite3_real*` → `nav3d_robot_real*`；
- `robot=lite3`（test_mission 断言、nav_bt test_task_identity.cpp 14 处）→ `robot=robot`；
- 清单/来源 `闭包=lite3+x86_sim` → `robot+x86_sim`（5 文件）；`m2_extrinsic_ab_fields.md`
  验具默认值 `lite3` → `robot`（脚本默认已为 robot）。
- 活文档同步：configs/robot README（backend/robot_id）、MIGRATION_READINESS.md 顶部加
  T-03 改名注（正文为 11-24 快照，不回改）。
- 复扫 `residual_scan2.txt`：package-name 0；`robot_id: lite3$`／`backend: lite3$`／
  `robot=lite3`／`闭包=lite3` 均 0；余 141 处为话题/组件 ID 面（T-04）。

## 3. 白名单（残留 token 归类，详见 residual_scan.txt）

1) T-04 待改：`/lite3/*`、`/v8/*` 话题与 `v8.*` 组件 ID、ID 派生 manifest/fixture 文件名；
2) 硬件专名：`lite3_planar(_drive)`、`Lite3*.urdf`、主机名 `lite3-01`、`lite3.local`、
   `lite3_ros_bridge` 部署进程名；
3) 数据资产：`data/maps/lite3.pcd`（data/ 不在本卡 scope）；
4) 历史/退役叙事：`lite3_navigation`、registry 历史注记、`note/进度/v8/`；
5) 研究代号：`a5_v8x1_*`；
6) 冻结/探针：`v3_isolation.sh`（哈希冻结）、`nav_isolation` LEGACY_SHA、探针拼接 token。

## 4. 单测与文档读数（定稿）

宿主 `python3 -m pytest`（`PYTHONPATH=/home/jack/sl03_ws/install/lib/python3/dist-packages`）：

| 套件 | 读数 | 备注 |
| --- | --- | --- |
| geometry | 35 passed | `tests_geometry.txt` |
| scripts/build（target_workspace） | 44 passed | `tests_build.txt` |
| contracts | 32 passed | `tests_contracts.txt` |
| localization | 35 passed | `tests_localization.txt`（含 extrinsics 9 项） |
| adapters | 48 passed | `tests_adapters.txt` |
| orchestrator | 15 passed | `tests_orchestrator.txt` |
| validator | 33 passed | `tests_validator.txt` |
| framework（容器内 unittest，ROS 环境） | 401 项：2F+12E | 与 HEAD 基线（2F+16E）比：失败集为基线子集、0 新增；`tests_framework2.txt` vs `tests_framework_baseline_HEAD.txt` |
| composer | 2F/20P | 与基线同集（`tests_composer*.txt`） |
| verify | 3F/12P | 与基线同集（解耦/端口面既有红）；删空目录 `scripts/console` 后恢复基线集 |
| registry | 3F/26P | 与基线同集（TEB 适配器 2D 退役遗留陈旧 provenance，8f575c06 时代既有）；`tests_registry.txt` vs `tests_registry_baseline_HEAD.txt` |
| nav_isolation（`scripts/verify/`） | 9F/28P | 与 HEAD 基线同集（失败名逐项一致；根因是被测 `v3_isolation.sh` 的批准快照哈希 e1c9984d 与 HEAD 实际 56276460 失配，冻结件不改）；`tests_nav_isolation.txt` vs `tests_nav_isolation_baseline_HEAD.txt` |
| nav_bt 主机测试 | rc=0 | `tests_bt_host.txt`（含 test_task_identity 改名样例编译运行） |

`lint_notes.py`：范围 707 份 md、断链 **40**（基线 40），`lint_notes.txt`。

## 5. 披露

- `nav_isolation` 基线红：HEAD 工作树（旧 `v8_isolation` 脚本+旧测试）与改名后
  （还原后的 `v3_isolation.sh`+新测试）均为 **9F/28P 且失败名逐项同集**；根因是
  测试把 `v3_isolation.sh` 的批准快照钉在 e1c9984d，而 HEAD 实际字节是 56276460，
  冻结件按纪律不回改。本卡严格不动该脚本（见下条）。
- **首轮提交订正**：`ca2fefba` 曾把 `v3_isolation.sh` 卷入批量替换（26 行）；L1 发现后
  已按 `48a991d3` 原字节还原（sha256 56276460…），白名单「哈希冻结」前提恢复成立。
- `faster_lio/PROVENANCE.md` 仅改第 13 行路径引用（`robots/lite3_bringup`→`robots/bringup`，
  随改名同步）；上游算法源码字节未动（除该行外 `git diff 48a991d3..` 为空）。
- 节点名 `lite3_supervisor`、liveness 话题 `/lite3/liveness/m1_slam` 等运行时标识属 T-04。
- 删除了工作树遗留空目录 `scripts/console`（root 属主、零内容、12-04 拆仓残留、未入库；
  fresh checkout 无此目录）——verify 解耦测试据此恢复基线集。
- x86 构建幂等坑：旧 install 树 `livox_ros_driver2/launch_ROS1` 等实目录与源视图符号链接
  冲突，`file INSTALL cannot duplicate symlink`；按“源为符号链接、install 侧实件”清理
  （`[clean]` 三件）后 `x86_build3` rc=0（544 targets）。仅清安装产物，不动源码。
- m2 A④ 偶发口径：全时段累计（含启动/静置段），历史同型读数 0.2579/0.2591；两次读数
  其余指标同级，按运行态观察单列，不据此改判据。
- 旧前缀防呆守卫（`target_workspace.py` 的 `lite3_`/`v8_` 缺失包检查）、测试名
  `test_m20_cannot_borrow_lite3_*`、fixture `robot_model: lite3` 按硬件模型/守卫族
  归白名单，见 `residual_scan2.txt`「观察项归一」。

## 6. 证据

`mapping_table.md`、`pre_counts.txt`、`residual_scan.txt`＋`residual_scan2.txt`（值面补漏后重扫）、
`plan_robot.txt`、`plan_x86_sim.txt`、`launch_nodes.txt`、`graph_check.txt`、
`x86_build.log`/`x86_build2.log`/`x86_build3.log`（rc 见文尾）、`lint_notes.txt`、
`m2_smoke.log/rc`（首跑偶发红）＋`m2_smoke2.log/rc`（复跑 PASS）、
`tests_*.txt`（含 `_baseline_HEAD` 对照件、`tests_nav_isolation*.txt`）。
