# L1 增量复核 · R5-01 终版矩阵订正 · 9a83e9d9

- **被审提交**：`9a83e9d9a513180f75c58614f258db95666d24de`
  （docs(R5-01): 终版矩阵 L1 PASS 与非阻断订正；门禁 HEAD 复跑；parent
  `0d61f617`）。
- **审验方式**：独立 L1 子代理、只读复核（未改被审内容、未 git commit），
  2026-12-08；复核开始与结束时 `git status` 均空。
- **结论：PASS（7/7，无阻断）。**

## 逐条清单与证据

1. **变更面 PASS**：`git show --name-status 9a83e9d9` 共 5 文件，全部位于
   `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/`：`A L1_REPORT_final.md`、
   `M R5-01_RESULT_MATRIX.md`（+13/−8）、`A evidence_gate_head/README.md`、
   `A evidence_gate_head/dev_gate_head.out`、
   `A evidence_gate_head/dev_gate_head_attempt1_ro.out`；无代码/第三方/门禁面改动。
   矩阵 diff 仅 3 处 hunk（头部两代差异与证据根、§1 计数与 red_verbose 口径、
   §5 门禁 HEAD 复跑），其余正文与阻塞表为上下文未动。
2. **订正①（59 份 import 日志）PASS**：`ls evidence_matrix_final2/*.imports.json
   | wc -l`＝59；`matrix_summary.json` totals＝57 PASS/2 FAIL/2 NOT_RUN/61；
   非 NOT_RUN 套件 59 与 59 份文件双向集合相等（无缺无余）；59/59 均
   `outside=[]`、`source_business=[]`。表内 PASS=57 为判定数、59 为实跑日志数，
   与 61−2 NOT_RUN＝59、57 PASS+2 FAIL＝59 自洽。12 份 `.rc`：9 份 0、
   `local_planning.rc=1`、`integration.rc=9`、`map_views.rc=9`；12 份 `.out`
   的 `install_prefix` 全指 `…/x86_64/10644a56…/install`。
3. **订正②（门禁 HEAD 复跑）PASS**：`evidence_gate_head/dev_gate_head.out` 头
   `2026-12-07 17:17，身份 ros1-slam`，成员 11 件；非零仅 **ISO rc=1**
   （self-attest `at=2026-12-07 17:18:09`、`user=ros1-slam`）与 **VCC rc=6**，
   其余 **9 件 rc=0**，PYST rc=0（被检 69 件），汇总「11 件，非零 2 件」；
   与 15:10 初跑（`evidence_matrix_final/dev_gate.out`，身份 root，ISO
   self-attest 15:10:37）逐项读数相同。时间与提交：`0d61f617` 提交时间
   2026-12-08 01:08:31 +0800，`9a83e9d9` 01:19:11 +0800；gate 头 17:16–17:18
   为容器 UTC（＝01:16–01:18 +0800），恰在两者之间，且证据文件 mtime
   01:17:05/01:18:39/01:18:53 +0800 吻合；HEAD 0d61f617 由 README 声明＋该
   时间序成立（`.out` 未嵌入 commit hash，见非阻断 2）。`b638d61a` 确改
   syn_face 面内脚本：`scripts/verify/syn_face.txt` 第 62 行为
   `navigation/algorithms/planning/local/spatial/scan/verify/v_scan_launch_expand.sh`，
   该提交对其 +21/−5。
4. **订正③（red_verbose 历史口径）PASS**：`evidence_matrix_final/red_verbose.out`
   的 `local.pose_mux` reason 仍为「80 tests: 79 pass … reproduced at
   b04bb072」，同记录 stderr_tail 为「Ran 82 tests … OK」；`final2/local_planning.out`
   的 reason 为「82 tests OK (rc=0) … failure not reproduced」；矩阵新增
   「后者为 15:10 代际记录，其 `pose_mux` 旧文案以 final2 为准」与实物一致。
   同件 `local.execution_known_red` stderr「Ran 27 tests … FAILED (errors=3)」、
   3 个 `E_LOCAL_SUPPORT`，与矩阵一致。
5. **订正④（两代差异与证据根）PASS**：`83f2518e` 仅 3 文件：`70_scan.launch`
   默认值 `$(find scan_planner)/launch/advanced_param.xml` →
   `$(find lite3_scan)/launch/scan_advanced_param_base.xml`（+1/−1）、新增
   `scan_advanced_param_base.xml` 121 行、SCAN README +1/−1；
   `navigation/algorithms/planning/local/spatial/scan/CMakeLists.txt:11`
   为 `install(DIRECTORY launch scripts`，launch 随装，故两代 install 差异＝
   该 launch 默认值＋资源。证据根清单现含 `evidence_install`、`evidence_build`、
   `evidence_matrix_final`、`evidence_matrix_final2`、`evidence_gate_head`、
   `evidence_runtime{2,3b,3c}`、`evidence_scan`，七类目录均实存。
6. **结论与绑定 PASS**：「**R5-01 未达正式出口**」保留；阻塞表 6 行完整
   （P4 HDL、Stage A/G5、two_floor、SCAN 正常/取消、SCAN 障碍、
   FAR/Safety/OPN-03）。头 `b638d61a985a6efc3668af940f2143528cc01dac`、
   代际 `10644a56558e9581…`（identity `e7662526…`）与
   `matrix_summary.json` 的 generation/identity 全值相等；
   `evidence_scan/README_BUILD.txt`：commit=83f2518e、build_key=10644a56…、
   identity=e7662526…、symlinks=0、param_copy=CMP_OK。
7. **L1_REPORT_final.md 完整性 PASS**：`git diff 0d61f617..9a83e9d9` 中它为
   `A`（纯新增，+95/−0），无更早 git 版本可再比对；commit blob 与工作区 blob
   同为 `5fd54ae9…`，工作区此后无改动；内容为 PASS（9/9）＋四项非阻断，
   与本轮被审订正一一对应；其引用的 `0d61f617` 共 85 文件，实核为 85。

## 非阻断项

1. **attempt1 细节不可由档案复核，README「7 个文件」与只读复现不符**：
   `dev_gate_head_attempt1_ro.out` 只有汇总行「PYST rc=123 ｜ PY STATIC FAIL
   （被检件数=69）」，无逐件 FAIL 名单与 OSError 文本（`run_gate_chain.sh`
   只打印 tail -1 并删原始 out；`v_py_static.sh` 对 py_compile stderr
   重定向 2>/dev/null）。本次在容器 `ros1-slam-dev` 只读复现
   （`docker inspect` 证 `navigation` 为 ro 挂载）：对 pyst_face 的 26 个
   `navigation/*.py` 逐个 py_compile，**26/26** 均「[FAIL] 语法编译 … OSError:
   [Errno 30] Read-only file system」；设 `PYTHONPYCACHEPREFIX=/tmp/pycache_review`
   后 26/26「PY STATIC OK」。即 EROFS 归因正确、rc=123 是 `grep | xargs bash`
   调用式对成员 rc=1 的换码（非 PYST 件自身退出码），但「7 个文件」不可复现
   （按现面应为 26 件、11 个目录），建议改数并落逐件明细。不影响最终门禁读数
   与矩阵结论。
2. **HEAD 绑定未写入证据件**：`dev_gate_head.out` 无 commit hash；
   「提交 0d61f617」由 README 声明＋时间序（17:17 UTC＝01:17 +0800，晚于
   0d61f617 01:08:31、早于 9a83e9d9 01:19:11）及 mtime 支持。建议下次在
   `.out` 内嵌 `git rev-parse HEAD`。
3. **L1_REPORT_final.md 实际在本提交 diff 内**（`A` 新增），与「不在本提交
   diff 内」的预期不同；已按 git 实际核对为纯新增、blob 与工作区一致、无后续
   改动。因上一轮未入库，无法做入库前字节比对，仅能以内容与证据互证。
4. **溯源小节**：`red_verbose.out` 自身无时间戳，「15:10」由其所在 cohort
   （`dev_gate.out` 15:10）与 23f4d62a 路径推定；不影响「以 final2 为准」口径。

## L1 判定

**PASS（7/7，无阻断）**。四项非阻断订正逐条落实，门禁 HEAD 复跑读数成立，
矩阵结论与实现/文档/代际绑定未被改变；上述非阻断项不改变本次判定。