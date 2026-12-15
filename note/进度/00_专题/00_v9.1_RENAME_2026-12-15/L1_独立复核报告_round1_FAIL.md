# L1 独立复核报告 · T-20261215-03 全仓去 lite3/v8

- 被审提交：`ca2fefba6ed52369362138769b2893dcabe90d40`（parent `48a991d3`）
- 复核者：`l1-t20261215-03-rename-r1`（未参与施工，只读审计）
- 时间：2026-12-15（CST）
- 方法：仓库内自取事实；命令批处理合并；宿主复跑 plan/单测/lint/selftest；容器与图 CLI 未复跑（宿主无容器/无 ROS，见各项注明）。本轮共 29 次工具调用（全部 Bash 批处理，内含约 120 条子命令），只写本文件，未 commit/push。

## 检查表

### A. 提交面

| 项 | 方法 | 读数 | 结论 |
| --- | --- | --- | --- |
| 文件面 | `git show --name-status ca2fefba` | 555 项：A 42 / D 5 / M 269 / R 239 | 记录一致 |
| 作用域 | 路径按任务卡白名单分类（navigation/ subprojects/ scripts/ tooling/ docker/ web/ configs/ README.md note/04 note/05 note/开发避坑指南/ note/架构/ note/10 note/进度/00_专题/） | 越界 0；note/ 54 项全部落允许子树（04×1、10×1、架构×13、进度×37 均在 00_专题、避坑×2） | PASS |
| `.ai/` 入库 | 同上 grep | 无 `.ai/` 路径 | PASS |
| note/ 可执行件 | 新增文件扩展名过滤 | 仅 .md/.txt/.log/.rc，无 .py/.sh | PASS |
| 受保护路径 diff（审方明示须为空） | `git diff 48a991d3 ca2fefba -- navigation/algorithms/mapping/faster_lio navigation/algorithms/mapping/super_lio scripts/verify/v3_isolation.sh` | **非空**：faster_lio/PROVENANCE.md 1 行（2±）、scripts/verify/v3_isolation.sh 26 行（14±）；super_lio 为空 | **不通过，见 F2/F3** |

### B. 命名闭合（批处理 grep，读数均为我方复跑）

| 项 | 读数 | 结论 |
| --- | --- | --- |
| 包名扫描（题述原命令） | 0 | PASS |
| 值面 `robot_id: lite3$` / `backend: lite3$` / `robot=lite3` / `闭包=lite3` | 0 / 0 / 0 / 0 | PASS |
| 实物目录 | `navigation/robots/{bringup,calibration,drivers/drivers}`、`navigation/algorithms/{localization/localization,perception/perception,tracking/tracking}`、`navigation/platform/task_tools`、`subprojects/simulation/ws/src/{description,gazebo_sim,simulation}`、`navigation/algorithms/common/geometry/nav_grid`、`navigation/platform/nav_platform/configs/robot` 均存在；`robots/lite3_bringup`、`configs/lite3`、`platform/v8_grid` 均不存在 | PASS |
| package.xml `<name>` | 27 个唯一名，14 个改名目标全部命中，无 lite3/v8 名 | PASS |
| profiles.json | targets = robot / m20 / x86_sim；全文件 lite3 token 0 | PASS |
| 目标名残留（题述清单外补扫） | `tooling/build/README.md` 目标表仍是 `lite3`；`scripts/build/target_workspace.py:278` 遗留前缀 守卫 `startswith(("lite3_","v8_"))`；测试名 `test_m20_cannot_borrow_lite3_...` | 见 F4/F6 |

### C. plan 复跑

| 项 | 读数 | 结论 |
| --- | --- | --- |
| `plan --target robot` | rc=0，packages=33，cache_conflicts=[] | PASS，与 plan_robot.txt 逐字节同（证据仅多一行追加 `rc=0`） |
| `plan --target x86_sim` | rc=0，packages=46，cache_conflicts=[] | PASS，与 plan_x86_sim.txt 同（同上） |

### D. 单测复跑（宿主，PYTHONPATH=/home/jack/sl03_ws/install/lib/python3/dist-packages）

| 套件 | 复跑读数 | 证据读数 | 结论 |
| --- | --- | --- | --- |
| geometry | 35 passed | 35 passed | PASS |
| contracts | 32 passed | 32 passed | PASS |
| registry | 3 failed, 26 passed；失败集与 `tests_registry_baseline_HEAD.txt` 的 FAILED 名逐条 `comm` 为零差 | 3F/26P | PASS（既有红同集） |
| localization | 35 passed | 35 passed | PASS |
| scripts/build（target_workspace） | 44 passed | 44 passed | PASS |
| framework（容器，未重跑） | — | now-only 失败集为空（now 14 项 vs 基线 18 项，`comm -23` 输出空） | PASS（子集成立） |
| composer（证据文件对照） | — | 两文件仅 pytest 计时行不同（1.01s/0.86s），失败集同名同数 | PASS |
| verify（证据文件对照） | — | 3F（decoupling ×2、port_conformance ×1）名集与基线同 | PASS |
| bt host | — | `tests_bt_host.txt` 尾 `OK rc=0` | PASS |

### E. 启动面证据（文件核对；单容器/图 CLI 未复跑）

| 项 | 读数 | 结论 |
| --- | --- | --- |
| m2 复跑 | `m2_smoke2.rc` = `SMOKE_RC=0`；日志 `SUMMARY marks pass=10 fail=0`、`fly_ratio=0.0001`、`drift=gt_drift=0.484`、RTF 0.449 | PASS |
| m2 首跑 | `m2_smoke.rc` = `SMOKE_RC=1`；`drift=gt_drift=0.492`、`fly_ratio=0.2564`、退净四项 PASS，仅 A④ FAIL | 与 README 披露一致 |
| A④ 先例 | `00_v9.1_SUPERLIO_MAPPING_2026-12-14/vendored_evidence/controls/control_kindr_rviz.txt:39` 同型读数 drift 0.492 / fly 0.2591 / RTF 0.449 | 先例成立 |
| launch_nodes.txt | 四入口：lio_sim→/faster_lio_online；m1_mapping 默认→/faster_lio_online；estimator:=super_lio→super 三节点；bringup mode_mapping→含 /faster_lio_online | PASS（节点名 lite3_supervisor 属 T-04 面） |
| graph_check.txt | 三图 ok:true，digest 2334b265…/d8625085…/1a117100… | 文件核对通过；未复跑（宿主无容器/CLI） |

### F. 文档自洽

| 项 | 读数 | 结论 |
| --- | --- | --- |
| lint 复跑 | `lint_notes.py`：706 份 md，断链 40 | PASS（基线 40） |
| note/04 T-03 段 | 33/46、544 targets、m2 0.0001/首跑 0.2564、值面补漏、registry/verify/composer 同集、framework 子集——与证据逐项一致 | PASS |
| 证据抽样（≥8 条） | 33/46（plan 文件+复跑）、544（x86_build2/3.log 尾）、m2 两跑（日志+rc）、值面 4×0（residual_scan2 复算）、framework 14⊂18（comm）、registry 3F 名集（comm）、lint 40（复跑）、launch 四入口、三图 digest、套件计数（8 套 tails 逐对） | 逐项命中（除 F5） |
| 孪生句 | README / note/04 / residual_scan2 数字同口径（141、40、33/46、544、0.2564/0.0001） | 一致；但 README §5 的 nav_isolation 基线句与实物不符（F1） |

## Findings

**F1（FAIL 级）· nav_isolation 新套件在 HEAD 红，披露读数不可复算且与套件不符**
- 本提交新增 `scripts/verify/nav_isolation.py`、`scripts/verify/test_nav_isolation.py`（name-status 均为 `A`）。HEAD 实跑：`9 failed, 28 passed`（37 项），失败项含 `test_legacy_approved_snapshot`、`test_only_section_nine_changes`、`test_full_derived_*`×4、`test_rospack_*`×3。
- 根因确定性存在：`nav_isolation.py:13` 的 `LEGACY_SHA='e1c9984d…'` 是历史脚本 blob（`c1c06f84`，2026-12-05）的 sha，而 `nav_isolation.py:138` 读取仓内现行 `scripts/verify/v3_isolation.sh` 并要求同哈希（`:116`）。该脚本在改前（`48a991d3`）已是 `56276460…`，改后为 `efdf1ced…`，均 ≠ `e1c9984d…` ⇒ `derive_legacy` 在改前/改后都必然拒绝（"legacy ISO hash mismatch"）。
- 证据 `README.md:97` 写「`nav_isolation` 测试基线红：改名前 HEAD 工作树即 2F+12E」：其一，该套件 37 项，2F+12E=14 与之数量不匹配（该 profile 实为 framework 套件读数）；其二，我方按「改前脚本（48a991d3 blob）＋新测试」对照复跑为 `12 failed, 25 passed`（宿主），亦非 2F+12E。criterion「相关单测…通过（失败项给基线证明）」未获有效基线证明；证据目录无 tests_nav_isolation 记录件。此属**记录与实物不符＋新增红未按口径披露**。
- 另：`--selftest` 在宿主改前/改后均 rc=9（T0 因 `/home/ros1-slam` 不在宿主而无基线，环境性，未据此判回归）。

**F2（FAIL 级）· v3_isolation.sh 被改，破坏「哈希冻结」白名单前提，且未按门禁件变更登记**
- 受保护路径 diff 非空：`scripts/verify/v3_isolation.sh` 26 行（[4] 探针 `lite3_bringup→bringup`、[5] 豁免 token `lite3_bringup→bringup`、selftest 夹具目录 `lite3_gazebo_sim/lite3_bringup→gazebo_sim/bringup`）。脚本 sha256 `56276460…→efdf1ced…`。
- 证据 `README.md:72` 将「`v3_isolation.sh`（哈希冻结）」列为白名单残留、`README.md:97` 称「本卡未修复冻结件」，与实物相悖；`note/04` T-03 段未登记该判据面（[4]/[5] 探针与豁免 token）变更。审计要求该路径 diff 必须为空，实际不满足。

**F3（中）· faster_lio 树内 PROVENANCE.md 被改，未披露**
- `navigation/algorithms/mapping/faster_lio/PROVENANCE.md:13`：路径引用 `robots/lite3_bringup/config/mapping/ → robots/bringup/config/mapping/`（1 行）。经核 faster_lio 上游源码字节未动（该目录 diff 仅此文件）。但该目录属 vendored 上游树（PROVENANCE 自述「除 §2 登记补丁外其余同字节」），改动未在 note/04/README 披露，且与审方「diff 须为空」相悖。定性：非上游源码、属本地溯源文档的路径同步，但属未披露改动。

**F4（中）· 活文档目标表未闭合：tooling/build/README.md 仍写 `lite3` 目标**
- `tooling/build/README.md:33-35` 目标表仍为 `| lite3 | … | WS/.profiles/lite3/src | WS/.profiles/lite3/`；`:42` 仍写「测试覆盖…`lite3`/`x86_sim` 的策略差异」。本提交 M 过该文件（只改了 :7/:48 一带命令示例），表体未同步；profiles.json 已无 lite3 target。该残留不在任何白名单内，与卡 AC「构建 target lite3→robot 全改」及 README §1「target lite3→robot」相悖，属**活面标识符残留（活文档）**。

**F5（低）· residual_scan2 的「141」不可独立复算**
- `residual_scan2.txt` 只落计数不落扫描命令；按题述近似模式复扫得 3329，无法还原 141 的口径。非载重判据（载重三项 0 与包名 0 均可复算），记为证据缺口。

**F6（观察，不单列红）**
- `scripts/build/target_workspace.py:278` 保留 `startswith(("lite3_","v8_"))` 防呆前缀（拒绝旧名缺包），语义为历史名守卫，非活面标识符；`scripts/build/test_target_workspace.py:219` 测试函数名仍含 `lite3`（同上，建议后续清理）；framework fixtures `robot_model: lite3`（硬件模型值，属白名单同族）。`scripts/verify/lio_velodyne_diag.sh`、`third_party_unbaselined.tsv` 等改名属本地件，非上游字节。

## 结论

**verdict: FAIL**

判定依据（对照判定口径）：
1. **记录与实物不符**：F1（nav_isolation 基线红写成 2F+12E，不可复算、与 37 项套件不符）；F2（「哈希冻结」表述与实际改动相悖）。
2. **新增红未按口径披露**：F1 的 `test_nav_isolation` 9F/28P 为 HEAD 实存红（含确定性 LEGACY_SHA 失配），证据未给有效基线证明。
3. **受保护路径被改（预检面）**：F2（v3_isolation.sh，且含判据 [5] 豁免 token 变更未登记 note/04）、F3（vendored 树内 PROVENANCE.md）。
4. **活面标识符残留**：F4（tooling/build/README.md 目标表 `lite3`，非白名单）。

除上述外，核心工程面均复算通过：作用域 0 越界、`.ai/` 未入库、note/ 无代码件、包名/值面扫描全 0、目录与 profiles 实物齐、plan 33/46 rc=0 conflicts 0、五套单测读数逐项同、framework 失败集为基线子集、composer/verify/registry 同集、m2 冷启 PASS＋首跑偶发有先例、lint 40、note/04 与证据数字同口径、历史 note 零回改、工作树干净（origin/main 落后 54 个本地提交，未 push，符合「只 commit」）。
