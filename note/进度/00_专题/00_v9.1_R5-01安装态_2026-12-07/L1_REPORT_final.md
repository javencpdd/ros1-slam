# L1 复核 · R5-01 终版安装态结果矩阵 · 0d61f617

- 被审提交：`0d61f617bf316b099bae29545644fe94ab8e3234`
  （docs(R5-01): 终版安装态结果矩阵与 10644a56 复跑证据）；被审实现提交
  `b638d61a985a6efc3668af940f2143528cc01dac`。
- 审验方式：独立 L1 子代理、只读复核（未改被审内容、未 git commit），2026-12-08；主代理未参与判断。
- 结论：**PASS（9/9，无阻断）**

## 清单与证据

1. **变更面 PASS**：`git show --name-only 0d61f617` 共 85 文件，全部位于
   `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/`（`R5-01_RESULT_MATRIX.md`
   + `evidence_matrix_final2/` 84 文件），无代码/第三方/门禁面改动；复核前 `git status` 空。
2. **12 计划矩阵 PASS**：`evidence_matrix_final2/matrix_summary.json` generation
   `10644a56558e95810172590200be98b96b1d475de985c7f147eb6930fd812678`、identity
   `e7662526e8088a269d899c1503f3746ceabb1c229a82363729b32212c83a0c1d`；12 计划 61 套件，
   合计 **57 PASS / 2 FAIL / 2 NOT_RUN / actual=expected=61**；FAIL=
   `local.execution_known_red`(rc=1)、`local.pose_mux`(rc=0, known_red)，
   NOT_RUN=`integration.build_entrypoints`、`map_views.views`。逐计划计数与文档 §1 表全同
   （mapping 9、localization 7、global_planning 6、local_planning 4/2、tracking/perception/
   terrain/traversability 各 1、navigation 5、safety 15、integration 7/0/1 INVALID、
   map_views 0/0/1 INVALID）。12 份 `.out` 的 counts/verdict 与 summary 全一致，手工求和与
   totals 一致；12 份 `.out` 均 `environment=install`、`scenario=install_full`、
   `install_prefix` 指向 `…/10644a56…/install`；rc 文件 9 份 0、`local_planning.rc=1`、
   `integration.rc=9`、`map_views.rc=9`（INVALID 档）。对照源矩阵
   `note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/evidence_formal/formal_full_container.json`
   totals **58/2/1**、`integration.build_entrypoints` PASS(rc=0)、`map_views.views` NOT_RUN，
   与文档 §1 对照说明一致。
3. **import 日志 PASS**：59 份 `*.imports.json` 与 59 个实跑套件一一对应（61 − 2 NOT_RUN，
   双向无缺无余），逐份解析 `outside=[]`、`source_business=[]`（0 例外）。登记红实读：
   `evidence_matrix_final/red_verbose.out` 中 `Ran 27 tests … FAILED (errors=3)`，3 个 ERROR
   均为 `E_LOCAL_SUPPORT: start requires a matching z support`（原 6 FAIL 未复现）；
   pose_mux `Ran 82 tests … OK`、rc=0，known_red 恒记 FAIL。
4. **代表用例与无源码 PASS**（`evidence_install/`）：`platform.out` A–F 检查全 true
   （`resolved_under_install=true`、`sys_path_repo_entries=[]`、`repo_source_visible=false`）；
   `localization.out`/`local_planning.out` 为单套件 `localization.pose_contract`、
   `local.contracts` PASS；两份 `*.imports.json` 均 `outside=[]`/`source_business=[]`；
   `nosource_probe.out` 15 个 ROS 包行全落 install share，CSV sha256
   `aa486c66092af45e…`；lite3 I-5 代际 `2f3932ad…` 按 x86_64 构建目标登记、ARM 实载
   NOT_RUN（本目录 `README.md` §3）。
5. **门禁 PASS**：`evidence_matrix_final/dev_gate.out`（2026-12-07 15:10）与
   `gate_chain.out`（15:02）同为 11 件：SYN/GTC/DC/PYST/VAR/PARITY/账构/规矩⑨/PATCHLAND
   rc=0，**ISO rc=1、VCC rc=6**，汇总「11 件，非零 2 件」；与仓库
   `scripts/verify/gate_chain.txt` 11 成员一致。文档 §5 已注明其早于 SCAN 资源提交
   83f2518e（提交时间 2026-12-08 00:08:53，仅 `70_scan.launch`、
   `scan_advanced_param_base.xml`、SCAN README 三件，不落 SYN/PYST 面）；generation
   `23f4d62a…` 由 `MATRIX_INSTALL.md` 绑定。
6. **M2 四工况 PASS**：`evidence_runtime2/{normal_r1,obstacle_r1,cancel_r1,locloss_r1}/result.json`
   均 `ok=true`——normal `gt_distance=0.0061`（tol 0.15）、`stopped_last_1s`/`cmd_zero`；
   obstacle `box_frames=81`、`penetration_samples=0`、`after_clear_disp=0.0`；cancel
   `ack_latency_s=0.061`、`cmd_samples_10s=200`/`cmd_nonzero_10s=0`、
   `new_task_motion=0.4418`；locloss `v_at_kill_plus_1s=0.0`、`sustained_stop_5s`、
   `recovery_10s_disp=0.0`。与文档 §3 表逐项一致；四份 `runtime_identity.txt` 的 PRODUCT
   均 23f4d62a 代际、app_runner 仍 repo（`RUNTIME_INSTALL.md` §1 已披露）。
7. **安装树派生复跑 PASS**：`evidence_runtime3b/normal_r1` `gt_distance=0.0192`、`ok=true`；
   `evidence_runtime3b/cancel_r1` `ok=false`、`cancel_ack=false`（首跑失败，文档 §3 已披露
   且保留不改）；`evidence_runtime3c/cancel_r1` `ok=true`、`ack_latency_s=0.061`、
   202 采样/0 非零。三份 3b/3c `runtime_identity.txt` 的 app_runner、launch、各节点均
   `…/23f4d62a…/install`。
8. **SCAN 安装态 PASS**：`evidence_scan/README_BUILD.txt` commit=83f2518e、
   build_key=10644a56…、identity=e7662526…、symlinks=0、param_copy=CMP_OK；三工况
   `gazebo.log` 均 `load csv file name:<10644a56>/install/…/mid360-real-centr.csv`、
   `harness.log` 均「节点: 7/7」。normal `probe.json` FAIL（`dist_end_m=3872.659`、
   `arrived=false`；`scan.log` start 由 `-0.0918,-0.00295` 漂至 `1.43,-2.64`／
   `2.63,-5.2`／`3.36,-8.09`）、cancel FAIL（`still_disp_m=0.4983`、`cancel_ack=null`、
   `cancel_unacked`）、locloss PASS（`kill_to_zero_s=3.572`、`still_disp_m=0.0`）、
   障碍无证据目录=NOT_RUN，与文档 §4 一致，未见失败洗成 PASS；安装态展开
   `v_scan_launch_expand.sh` PASS=8 见同目录 `L1_REPORT_scan.md`。
9. **绑定与出口 PASS**：文档头 b638d61a 标「被审实现提交」、本卡提交时 HEAD 4573151a
   （`git show 4573151a` 证实仅 `L1_REPORT_scan.md`/`SCAN_INSTALL.md` 两件）；文档 §5 指向
   `evidence_matrix_final/dev_gate.out`/`gate_chain.out` 实物在位；阻塞表各项有据——
   P4 HDL（`scripts/verify/p4_regression.sh` `WS=$REPO/ws`、source `$WS/devel/setup.bash`；
   `evidence_matrix_final/p4_judge_historical.out` 四项 1 PASS/3 未通过）、Stage A/G5
   （`docker/sim.sh smoke` 用 ws/devel 库）、two_floor（`RUNTIME_INSTALL.md` §3）、
   SCAN 缺口（probe 与 `SCAN_INSTALL.md` §3）、FAR/Safety/OPN-03（`SCAN_INSTALL.md` §3 登记）；
   「R5-01 未达正式出口」成立，无虚假正式出口。

## 发现的非阻断/更正说明

1. §1「57 份套件 import 日志」实为 **59 份**（57 PASS + 2 known-red），59 份全空；
   `MATRIX_INSTALL.md` 与 `L1_REPORT_matrix.md` 均记 59，建议更正计数（不影响结论）。
2. §5「最终门禁」早于实现提交 b638d61a（00:47:25），该提交修改的
   `navigation/algorithms/planning/local/spatial/scan/verify/v_scan_launch_expand.sh`
   在 `scripts/verify/syn_face.txt` 第 62 行面内（83f2518e 不入面属实，但门禁未覆盖
   实现提交面）；建议正式出口前在 HEAD 重跑门禁串。本条不影响本次矩阵读数判定。
3. §1 引用的 `evidence_matrix_final/red_verbose.out` 中 pose_mux reason 仍是旧文本
   「80 tests: 79 pass … reproduced at b04bb072」，与其自身 stderr「Ran 82 tests … OK」
   及 final2 summary「not reproduced」不一致；文档读数取实跑输出正确，属明细文件未同步
   （`L1_REPORT_matrix.md` 已登记过 80→82 更正）。
4. 「两代差异仅 SCAN scan_advanced_param_base.xml 资源」表述偏窄：`lite3_scan` CMakeLists
   有 `install(DIRECTORY launch scripts)`，83f2518e 的 `70_scan.launch` 默认改指同样随装，
   两代 install 差异还应含该 launch 默认值；文档「证据根」列表亦漏列正文两处引用的
   `evidence_matrix_final/`。均不影响 M2 证据复用结论（M2 不启动 70_scan）。

**L1 判定：PASS。**