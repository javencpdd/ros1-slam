# L1 复核 · R5-01 正式出口评估 · 1499bd60

- 被审提交：`1499bd60d35d9b73138d39aaafca80f1cbb5f860`
  （docs(R5-01): 正式出口评估（未达，阻塞逐项登记））。
- 任务卡：`T-20261208-13`；安装代际 `ee805c11…`（identity `fb36267d…`）。
- 审验方式：独立 L1 子代理、只读复核；逐件读原件、解析证据 JSON 并实点路径，
  2026-12-08；未改被审内容、未 git commit，主代理未参与判断。
- 结论：**PASS（18/18，无阻断）**

## 清单与证据

1. **变更面 PASS**：`git show 1499bd60 --stat` 仅 1 件新增
   `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md`
   （+44 行，末行无换行）；无代码/脚本/阈值/门禁面改动；复核前工作树干净，
   分支领先 `origin/main` 8 提交（与 §4「未 push」相符）。
2. **任务卡与作用域 PASS**：`.ai/tasks/T-20261208-13.md` 作用域仅本专题目录、
   坑位预检豁免（docs-only）；验收三条（逐项映射/阻塞责任与退出/明确未达）
   与提交内容一致，未越界。
3. **12 计划矩阵 PASS**：`evidence_matrix_final2/matrix_summary.json` generation
   `10644a56…`、identity `e7662526…`；12 计划 actual=expected=61，实算合计
   **57 PASS / 2 FAIL / 2 NOT_RUN**；FAIL=`local.execution_known_red`(rc=1)、
   `local.pose_mux`(rc=0, known_red)；NOT_RUN=`integration.build_entrypoints`、
   `map_views.views`。与 `R5-01_RESULT_MATRIX.md` §1 表逐行一致。
4. **import 日志 PASS**：`evidence_matrix_final2/*.imports.json` 实点 **59 份**，
   逐份解析 `outside=[]`、`source_business=[]`，0 例外（61 套件 − 2 NOT_RUN）。
5. **登记红解释 PASS**：`local_planning.out` 审记 27 tests 6 FAIL/3 ERROR 基线、
   `local.pose_mux`「82 tests OK (rc=0)」known_red、`map_views.out` 原因 R3-03；
   `evidence_matrix_final/red_verbose.out`（15:10 代际）在盘与矩阵 §1 注记一致。
6. **M2 四工况 PASS**：`evidence_runtime2/*/result.json` 均 `ok=true` —— normal
   gt_distance **0.0061**（tol 0.15）、末 1 s 0、cmd 0；obstacle 箱 **81 帧**、
   穿透 0、清障后 0 位移；cancel ACK **0.061 s**、10 s 窗 **200 采样/0 非零**、
   新任务 0.4418 m；locloss 1 s 归零、恢复 10 s 0。复跑 3b normal **0.0192 m**、
   3c cancel **0.061 s / 202 采样 / 0 非零**；`runtime_identity.txt` 均指
   `23f4d62a…/install`；`L1_REPORT_runtime.md` PASS。
7. **代表加载 PASS**：`evidence_install/platform.out` 六项 checks A–F 全 true
   （install-only 6/6）；`localization.pose_contract`、`local.contracts` 记录均
   PASS rc=0；无源码探针 JSON 同目录在盘。
8. **G5 PASS**：`evidence_g5/probe.json` 安装态导入解析 `v8_m1_hdl` `@2`，
   entry sha=`f0cfe4a9…`、`sha_match=true`；`G5_MAP_CONSUMPTION.md` 全表 9/11 OK，
   `v8_m1_hdl@1`/`ramp_scan10@2` 登记数据债；`L1_REPORT_g5.md` PASS 11/11。
9. **门禁 PASS**：`evidence_matrix_final/dev_gate.out` 11 件、非零 2 →
   **ISO rc=1 / VCC rc=6**，其余 rc=0；`gate_chain.out` 同读数（ISO rc=1、VCC rc=6）；
   `evidence_gate_head/dev_gate_head.out`（HEAD 0d61f617 复跑）同。
10. **TF PASS**：`evidence_matrix_final2/localization.out` 7/7 PASS，含
    `localization.tf_negctl` rc=0、`localization.extrinsics` rc=0。
11. **SCAN 安装资源 PASS**：`evidence_scan/README_BUILD.txt`
    （commit 83f2518e、generation 10644a56、`param_copy=CMP_OK`）；
    `SCAN_INSTALL.md` §1 与 `L1_REPORT_scan.md`（PASS 8/8）记
    `v_scan_launch_expand.sh` 安装态 PASS=8 FAIL=0。
12. **lite3 PASS**：专题 `README.md` §3 记 I-5 代际 `2f3932ad…` 按 x86_64
    构建目标登记、**ARM 实载 NOT_RUN**，与出口表一致。
13. **LIO/Stage A 阻塞 PASS**：`evidence_pose/pose_summary.json` 0.15 m 首达
    **15.977 s（out，dz +0.161，norm 0.169）**、0.5/1/5 m 于 18.374/22.374/33.473 s、
    `error_end_m=173.9253`；`evidence_stagea/stagea_console_r{2,3}.out`
    A④=**0.0223/0.1023**、SUMMARY 10/11 rc=1；`evidence_flypoint_open/OPEN_SCENE.md`
    open-1/2 A④=**0.0973/0.1009**、LIO 109.068/134.160 m；`POSE_TIMESTAMP.md` §3
    raw 传感器系 B 判读撤回；出口表退出条件「A④<1% 可重复」在文。
14. **P4 HDL 阻塞 PASS**：`evidence_p4_probe/P4_HDL_PROBE.md` `/hdl_odom`
    9.93–10.56 Hz、零加载/spawn 错误；`evidence_p4_install/P4_INSTALL_ATTEMPT.md`
    place est_gt **11.829/31.951 m**（限 0.15）、四工况未进入、`hdl_gate` 缺失；
    `align_probe/align.out` t+3 (3.429, 2.254)、t+10 (-49.015, 11.795)、
    t+20 (-381.699, 24.458)，GT 恒定 (5.200, 2.450)；出口表读数与退出条件一致。
15. **SCAN 未闭合 PASS**：`evidence_scan/normal/probe.json` outcome=failed、
    `dist_end_m=3872.659`、arrived=false、120 点；`cancel/probe.json`
    `cancel_ack=null`、`still_disp_m=0.4983`；`locloss/probe.json` 3.572 s/0.0；
    `evidence_scan_obs/` 两跑注入 0.55 m 内占据点 **1/0（<20）** → INVALID，
    `SCAN_OBSTACLE_INSTALL.md` 在盘；正常运行/取消/障碍的阻塞、责任、退出条件
    均在表。
16. **多层/FAR/Safety/OPN PASS**：`R5-01_RESULT_MATRIX.md` §6 的
    `独立多层（two_floor）NOT_RUN`、`FAR/Safety 最终授权/OPN-03` 待裁两行与出口表
    对应；NOT_RUN 未冒充 PASS。
17. **判定与诚实性 PASS**：文首明判「**R5-01 未达正式出口**」并「不接续 R5-02」；
    FAIL/INVALID/NOT_RUN 全部保留原判，无洗白、无虚假正式出口；§4 边界
    （仿真不构成真机许可、ARM NOT_RUN、未 push）在文；3b cancel 中间 FAIL 记录
    保留于矩阵 §3/RUNTIME_INSTALL。
18. **证据与复跑入口 PASS**：`R5-01_RESULT_MATRIX.md` 及 `evidence_*` 目录均在盘
    且在 HEAD 跟踪；复跑入口实点存在并跟踪——`scripts/verify/r5_install_matrix.sh`、
    `r5_install_probe.sh`、`m2_loop_runner.sh`（`--product` 必填）、
    SCAN `v_scan_bt.sh`/`v_scan_p4.sh`（`SCAN_WS_SETUP` 分支）、
    `map_registry_probe.py`、`pose_divergence.py`；出口所列
    `L1_REPORT_{install_first,matrix,runtime,scan,stagea,hdl_install,open_scene,pose,g5,final}.md`
    10 份全部在盘且跟踪。

## 非阻断

- 出口表「未闭合项」无独立证据路径列，逐项路径在 `R5-01_RESULT_MATRIX.md`
  §4/§6（出流/探针/pose/SCAN 证据均可点到）；建议下版补路径列，不影响本判。
- L1 报告列表未列 3 份在盘且跟踪的 addendum：
  `L1_REPORT_final_addendum.md`、`L1_REPORT_open_scene_addendum.md`、
  `L1_REPORT_flypoint_raw.md`（共 13 份，列表 10 份）。
- SCAN 资源 8/8 的原始展开输出未归档在 `evidence_scan/`（该目录仅
  `README_BUILD.txt` 的 `param_copy=CMP_OK`），8/8 读数由
  `L1_REPORT_scan.md` 复跑记述承载。
- 出口表把 SCAN 正常归「与 LIO 同族；责任算法/建图线」，矩阵 §6 原文为
  「修复属 SCAN 行为决策」；责任措辞不完全对齐（事实与退出条件一致）。
- `evidence_install` 代表加载绑定代际 `23f4d62a…`、12 计划矩阵绑定 `10644a56…`、
  G5/P4/pose 绑定 `ee805c11…`；出口表未逐行注代际，仅 §3 列三键，建议逐行补注。
- `R5-01_EXIT_ASSESSMENT.md` 末行缺换行（44 行 diff，文件 43 个换行行）。

**L1 判定：PASS。**