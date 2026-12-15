# L1 独立复核报告（round2）— T-20261215-04（话题与组件 ID 去 v8/lite3）

- 被审最终提交：`8e43c6a1`（树 `5f4731b584d1e6ff921b9be940d0cf544bd15a81`；主审功能提交 `fabf98a0`，订正 `04b8fa9a`，父 `3bc88d3a`）
- 复核者：`l1-t20261215-04-topicid-r2`（独立只读，未参与施工）
- 复核时间：2026-12-15（CST）
- 结论：**PASS**（F1—F7、订正面、核心不回归全部闭合且可复算；余项 M1—M4 为低级别记录/叙述问题，见 §二）

复核方式：只读；不采信被审方叙述，事实自取。复跑 5 套宿主 pytest（含失败名对照共 11 次执行）、build
plan 2 次、三图 `cli check` 3 次（另有 4 次参数定位试跑不计）、`git grep` 复算若干、证据日志与 3bc88d3a
父版逐项对照；未 commit/push，除本文件外未写任何文件。

## 一、检查表（逐条对二轮首要验证项）

| # | 项 | 方法/读数 | 结论 |
| --- | --- | --- | --- |
| 1 | 提交面 | `8e43c6a1` 仅 1 件（round1 报告更名归档）；`04b8fa9a` 48 M＋1 A；`git diff 04b8fa9a 8e43c6a1` 仅 1 处 rename、0 行变更；全部文件在卡 scope 内；`.ai/` 入仓 0；note/ 提交内可执行件 0 | PASS |
| 2 | F1 主体 | `git grep -n 'note/进度/nav'` 全仓 6 行，全部为归档的 round1 FAIL 报告引文；排除 `00_专题` 后 0 行；`git ls-files 'note/进度/nav'`=0 且目录不存在；`note/进度/v8/` 实体在（抽核 `M0/26-10-25/R633.md`、`R635.md`、`M5/26-11-03/R1122.md` 均在） | PASS |
| 3 | F1 历史引用还原 | roots＝`residual_scan_final.txt` 首行同集；`git grep -n '/v8/' -- <roots> \| grep 'note/进度/v8'`=**116 行**（父提交同口径亦 116 行）；现行 `note/进度/v8/*` token 集与 3bc88d3a **diff 为空**（逐 token sort -u）；`00_专题/v8_map_loc_2026-11-24` 六处引用还原（`README.md:76`、`docker/foxglove/README.md:172`、`asan_hdl_repro.sh:33`、`p4_nav_hdl.sh:29`、`p4_regression.sh:17,25`），目标 `test -e` 全在（含 `evidence/foxglove_20261128/ws_check.log`、`collision_205409/frame.npy`）；`v8_platform`15／`v8_algorithm`11／`v8_ndt_odom`5／`v8_msgs`2（live roots）已还原 | PASS |
| 4 | F1 工具自洽 | `compile_notes.py:27` `V8 = note/进度/v8`，输出文案 `:150/:251` 同为 `note/进度/v8`；`collect_3d_runs.py:28` `NOTE = note/进度/v8/M5`；`lint_notes.py` HIST_PREFIX 恢复 `note/进度/v8/`；`manifest_local_planner_scan_planner.json` evidence 数组指回 `note/进度/v8/M0/...R633/R635`（文件均在） | PASS |
| 5 | F2 | `README.md:76` 链接目标 `note/进度/00_专题/v8_map_loc_2026-11-24/README.md` `test -f` 存在；`nav_map_loc_2026-11-24` 残留仅 round1 报告引文 | PASS |
| 6 | F3 | 避坑指南 04 与架构 doc 的 `ws/src[^...]` token 提取 vs 3bc88d3a **diff 为空**（0）；架构「## 90_platform 拆算法层…」整节（含「进展（2026-11-21）」段，:164 仍逐字保留 `ws/src/80_algorithm/v8_algorithm` 与「从 v8_platform 移到 v8_algorithm」）与父版 **diff 为空**；活面按对表更新：`nav.fw.*`（含 `nav.fw.carrier`/`nav.fw.robot`/`nav.fw.safety_mux`）、`global_planner`、`path_goal.py`、`carrier_node.py`、`/nav_support_map`、`/nav/bt/goal` 等均已就位；两文 `v8.` 组件 ID 残留 **0 行**；v8_ 残留仅「旧路径/旧名」列与 §6 旧→新映射表（历史语义） | PASS |
| 7 | F4 | `ls registry/data/manifests/ \| grep -c '^manifest_.*json$'`=**13**（另 README.md 1 件）；证据 README §1 与 `note/04:9637` 均写「registry 13 清单」 | PASS |
| 8 | F5 复算 | 按证据首行方法与 roots 自复算：pre(3bc88d3a)＝`/v8/`**2400**、`/lite3/`**159**、`/v8_`**279**、`\bv8\.[a-zA-Z]`**865**；post＝**122/0/27/0**；post `/v8/` 116 行全含 `note/进度/v8`、例外 0；`/v8_` 27 次＝19 行含 `ws/src`（历史）＋7 行（`00_专题/v8_map_loc_*` 与改名注，逐行在案），live=0；package-name：活动根 0（仅 `archive/` 2 件历史归档）；post `v8.` 余 32 次均为 `v8.*` 叙述与 `v8.1` 版本号（白名单 §6.6） | PASS |
| 9 | F6 | `sha256sum subprojects/simulation/ws/src/gazebo_sim/verify/m2_smoke.sh`=`cc35400f1382…dcf1341` 与 `m2_stageB2.log:2` `[m2] HARNESS sha256=` **逐字相同**（被测即所提交；补记 stageA 日志 HARNESS=7620a509…，见 M3）；`nav_grid/__init__.py:11` 已无 `v8_`（「不依赖任何 nav_* 包」）；`retake_driver.sh:257`「迁到 BT+nav」（去 v8_，订正提交信息已注明） | PASS |
| 10 | F7 | 证据 README §6 末条写明 `/robot/safety/cancel_cmd_vel` 仓内仅 mux 订阅者、写者为真机源、与父提交同态；独立核：当前与 3bc88d3a 均无 Publisher（仅 `scan_bt_bridge.py:134` 参数默认与 `cmd_vel_mux.yaml:29` 订阅） | PASS |
| 11 | 订正面 | `04b8fa9a` 代码类 diff 均为历史路径/注释/证据路径还原：`far_node.py`（注释）、`localization_compare_smoke.py`（证据路径）、`scan_nav_real.launch`（注释）、`docker/entrypoint.sh`（注释）、`scripts/ops/*`（V8/NOTE/HIST_PREFIX/文案）、`scripts/verify/*`（NOTE/EV 证据路径、legacy_source_present 路径）、manifest evidence 数组、`stacks.json` notes、`web/*` 路径、两处叙述（nav_grid/retake）；`+` 行组件 ID `v8.`=**0**，`+` 行 `/v8/` 仅 9 行元叙述（证据自述/round1 报告/扫描文件），无活面回退；`v3_isolation.sh`、`faster_lio`、`super_lio` 对 3bc88d3a diff **0**；`note/05`、`note/计划书v9.1`、`note/进度/v8` diff **0** | PASS |
| 12 | 核心不回归 | `x86_build2.log` `BUILD_RC=0`（:3607）、`Built target` **544**；宿主复跑 `target_workspace.py plan --target robot/x86_sim` rc=0、packages **33/46**；pytest 复跑 geometry **35P**、contracts **32P**、registry **3F/26P**、composer **2F/20P**、verify **3F/12P**，失败名集合与证据**逐字同集**（规范名 diff 空）；m2 stageA rc=0 **10/0**、stageB2 rc=0 **8/0**（stageB rc=1 为修复前环境失败，README §7 已披露）；framework 2F+12E 与 T-03 同件失败集 diff 空；local_native/support 失败集与 `_baseline_HEAD` diff 空；`navigation_safety` **201 passed**；三图 `cli check` 复跑 `ok:true`，digest `e9cb…/6910…/3257…` 与 `graph_check.txt` **逐字一致** | PASS |
| 13 | 红旗核 | 验收读数全部可复算；历史面零回改（唯一叙述改 2 处代码注释，已披露）；白名单外活面残留 0；记录层面见 M1/M2（低，非阻断） | 见 §二 |

## 二、Findings

### F1—F7：全部闭合

- **F1 闭合**：`note/进度/nav` 活面 0 行（全仓仅归档 round1 报告引文 6 行）；`note/进度/v8/` 116 行引用与父提交 token 集完全一致；`v8_map_loc_*` 六处引用与目标实物两两存在；`ws/src/.../v8_platform|v8_algorithm|v8_ndt_odom|v8_msgs` 历史引用按类还原；`compile_notes.py` 读写文案同为 v8。
- **F2 闭合**：根 `README.md` 的 `v8_map_loc_2026-11-24/README.md` 链接目标存在。
- **F3 闭合**：两文档 `ws/src` token 集与父版 diff 为空；架构 2026-11-21 整节（含 B0—B5 与「进展（2026-11-21）」）diff 为空；活面 ID/入口名按对表更新（nav.fw.*、global_planner、path_goal.py、carrier_node.py、/nav_support_map、/nav/ 话题）。
- **F4 闭合**：manifest 实数 13，README/note04 均写 13。
- **F5 闭合**：pre/post 四个读数按证据首行方法与 roots 逐一复算通过（2400/159/279/865 → 122/0/27/0；余行全历史口径）。
- **F6 闭合**：被测字节＝提交字节（stageB2 HARNESS sha=cc3540…）；nav_grid/retake 叙述已去 v8_。
- **F7 闭合**：证据 README §6 已写 cancel_cmd_vel 无仓内写者（父提交同态），独立复核一致。

### 余项（低级别，均非阻断）

- **M1（记录级）**：证据 `README.md §0:12` 写「组件 ID：784 处 `v8.*`」，与同包规范口径 `residual_scan_final.txt`（865）及 `note/04:9633`（865）不一致；865 可复算（842 `navigation/platform`＋13 simulation ws＋8 scripts＋1 docker＋1 web），784 无可复算口径（`inventory_ids.txt` 频次和 824 亦非 784），属订正遗漏的旧数。建议改为 865。按 round1 F4/F5 同类判例（计数不符，非阻断）处理。
- **M2（记录级）**：证据 `README.md §2:33`「全仓活面替换 500 文件」；`fabf98a0` 实物触及 577 件（M 516／A 50／R 11）。500 无口径定义，建议写 516（内容修改）或 577（含新增/改名）。
- **M3（观察）**：`m2_stageA.log` HARNESS sha=7620a509… 与提交字节 cc3540…（stageB2 一致）不同，说明 stageA 跑在 m2 工具链修复前的 harness 代次；其物理/频率判据不受修复影响，F6 要求的「stageB2 被测即所提交」成立。建议注明代次。
- **M4（观察，F6 邻接）**：`scan_bt_bridge.py:2` 与 `scan/README.md:24` 仍留「SCAN ↔ v8/BT」叙述（非话题/ID 标识符，不含 `/v8/`）；round1 F6 建议的「注明或并入白名单」未落实，不影响残扫口径与验收。

## 三、Verdict

**PASS（round2）**。F1—F7 全部闭合且有可复算证据；订正提交 `04b8fa9a` 为还原/文档/证据/注释面，
无活面回退与功能改动，冻结件、上游件、历史 note 零 diff；核心不回归（构建 544/rc=0、plan 33/46、
pytest 失败集同集、m2 stageA 10/0 与 stageB2 8/0、三图 ok 且 digest 逐字一致）独立复跑通过。
M1—M4 为低级别记录/叙述问题（M1 建议将 784 订正为 865），不承载验收读数、不改变工程结论，按既有
判例列非阻断。
