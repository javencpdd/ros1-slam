# T-20261209-11「T-65 高残差 Huber 加权（第九例外，默认关闭）3+3 A/B」独立 L1 复核报告

- 复核人：独立 L1 复核（独立 session，未参与 T-65 施工；全程只读，仅新建本报告；未重跑仿真、未重建代际、未 `git add/commit/push`）
- 时间：2026-12-09
- 被审提交：`ec6657805931f5900d341150120778b35c6cf082`（父提交 `52047902`；后续 `c900ee29` 仅新增 `evidence_robust/code_ref.txt` 8 行，已逐文件核实）
- 证据目录：`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_robust/`
- 临时目录：`/tmp/l1_t65/`（六跑分析器重生成件、summary 重生成件；均在仓外）
- 结论：**FAIL（1 条 blocking：矩阵 §25 与 README 的 A③ 配对表述与自引数据矛盾，须纯文档订正）**；除该表述外，代码、哈希/登记、单变量、六跑完整性、全部关键读数与「不晋级、保持默认关」判定均经独立复算**一致**。订正提交（不动数据/脚本）+ 窄口径二轮即可 PASS。

## 0. 总判

被审提交是纯新增、默认关闭的 Huber 行加权（`.h` +3/−0，`.cc` +16/−2；仅 `load 参数 / probe 计数 / gp 字段 / H 行与测量按 √(δ/|r|) 缩放` 四类 hunk），`en=false` 时唯一运行差异为 `sw=1.0` 乘法（IEEE 精确恒等），匹配/预测/更新/阈值/launch/world/生产均未动；诊断代际 `190597a5…` 构建 rc=0，identity 自洽且 `identity.json` 实物 sha256 与登记逐字节吻合（build_key 可自产复算）；六跑同代际/同场景/同起点/同限幅、A/B 唯一算法变量为 `debug/robust_residual_en`，`gp.robust/rw_n` 逐帧证明 A 零加权、B 加权生效；六跑 analysis 由原始 `update_probe.jsonl` 重生成逐值一致（JSON 完全相等），summary 重生成与归档件相等；首秒 under 2.655→2.130（−19.8%，B max 2.376 < A min 2.379）、残差 0.0497→0.0371 等读数全部复算成立。

**唯一 blocking**：README §3/§4、矩阵 §25「整段」行与卡笔记均写「A③ 漂移**三对全部变差/恶化（+0.08～+0.20 m）**」，但逐对实值为 **A1→B1 +0.178、A2→B2 −0.030、A3→B3 +0.203**（3 对中 1 对反降；均值 0.622→0.739，+0.117 m）。该句与同一行自引的 `0.580/0.687/0.600→0.758/0.657/0.803` 直接矛盾，且矩阵 §25 是结果判据载体，须先订正（改为「2/3 对变差、1 对反降 0.030、均值 +0.117 m」）再封存。该订正**不改变**「保持默认关、不晋级」结论（A③ 均值仍变差、A④ 仍 2/3 FAIL、under 仍约 2.1°）。

其余 6 条为 non-blocking 补注（N2–N7），不阻断技术结论。工作区唯一脏文件 `evidence_scan_obs/run8_diag/scan.log`（+4 行，2026-12-08，卡外）未入被审提交，与本卡无关。未推送数 57（`git branch -r --contains ec665780` 为空）。

## 1. 逐项核查（任务 6 项）

| # | 核查项 | 结果 | 核查依据（行号/命令/输出） |
|---|---|---|---|
| 1 | 代码最小性：默认关、仅 H/g 行加权、不改其他语义 | **PASS** | `git diff 52047902..ec665780 -- navigation/vendored/10_slam/faster_lio`：仅两文件 4 处 hunk（见 §2-A）。`.h` 成员 `robust_residual_en_=false`、`robust_residual_delta_=0.05`；`.cc` LoadParams 默认 false/0.05；probe 增 `n_rw`（仅 `valid_corr` 分支、`en && |r|>δ` 计数）；`gp` 增 `robust/robust_delta/rw_n`；测量 lambda：`sw=sqrt(δ/|r|)`（`en && δ>0 && |r|>δ`），`h_x.block<1,12>(i,0) *= sw`、`h(i) = -r*sw`。`h_x` 为 `effect_feat_num_×12` 且整行由同处写入（L822/L845–849），`block<1,12>` 即整行；`en=false` 时 `sw=1.0`，唯一差异为乘 1.0（精确恒等）。无阈值/选择/预测/更新其他改动 |
| 2 | 哈希/登记一致性（源码、note/04、build_key、identity、install.ready、lib） | **PASS**（安装树未复验） | 当前 `sha256sum`：`.h`=`1ba6f6cf…f478`、`.cc`=`070d4472…2c49`，与任务给定值逐字节相等。`git show 52047902:<file>|sha256sum` = `0a60ede6…fb8b7`/`5b198abb…d0dd`、`git show ec665780:<file>` = 改后值——与 note/04 第 11 行（第九例外）前后 sha 逐一吻合；行内 build_key `190597a5…daa`、identity `1d8c3e3a…02cf` 与证据一致。`sha256sum identity.json`=`1d8c3e3a…02cf`=`install.ready.json.identity_sha256`；由 `identity.generation` 去 build_key 后 `json.dumps(sort_keys=True)` 复算 build_key=`190597a5…daa` 精确相等；`install.ready.install_prefix` 与 `identity.paths.install` 同串且含 build_key；`faster_lio/package.xml` 提交内 sha256=`fdd7850a…341f`=`identity.packages[faster_lio].manifest_sha256`。`libfaster_lio.sha256` 记 `0871af3d…c6844`（仅记录一致；`/opt/ros1-slam/workspaces` 在宿主为空、安装树不可达，**.so 未复验**） |
| 3 | 单变量与六跑完整性（文件、A/B 参数、gp 统计、同代际/场景/限幅） | **PASS** | 六跑目录均含 `run.rc/console.out/update_probe.jsonl/analysis/update_analysis.json/roslogs/`（另 robust_param、cloud、state 等）。`robust_param.txt`：A1/A2/A3 `robust_global=false`、B1/B2/B3 `true`，delta 均 0.05；`params.txt` 六跑 `plane_global=0.1` 一致。逐帧 `gp`：A 臂 `robust` 全 0、`rw_n` 合计 0；B 臂 `robust` 全 1、`rw_n` 合计 17159/15267/19138（B1 首秒 670 与全程 17159 均复算成立；首秒三跑 670/743/668 ⇒ 实区间 **668–743**，见 N4）。六跑 console L11 `MODE=install prefix=…/190597a5…/install` 一致；L28 `stageA world=m1_world(default)`、L35 `start=(0.000,0.000)`；`meta.json` 六跑 `lin=ang=1.0`、turn `wz=0.6`。交错顺序由 `robust_param wall` 单调递增证实（A1…B3，间隔约 2.2 min），各跑 exitbase 四端口全 0 |
| 4 | 关键读数复算（首秒 under/Σgn/effect/残差、加权点数、loop/A④/飞点、首异常、rc=1 解释） | **PASS（读数全部复算一致）** | 见 §3 表。六跑 `update_analysis.json` 的 `onset_plus1` 逐值复算 = README/§25：under 2.866/2.719/2.379 vs 2.113/2.376/1.900（均值 2.6547/2.1297，−19.78%），B max 2.376 < A min 2.379；Σgn −1.509→−1.6297；effect 397.23→414.90；残差 0.0497→0.0371（−25.3%）；loop 143.24→24.99；fly 13.45%→4.37%；A④ A 3/3 FAIL、B 2/3 FAIL+1 PASS（B3 0.0%）；首异常 A +0.098/+0.161/+0.327 s（−0.61/−0.76/−1.35°）、B +0.191/+0.146/+0.204 s（−0.83/−0.62/−0.84°）逐值吻合。**但** README §3/§4 与 §25 的「A③ 三对全变差/恶化（+0.08～+0.20 m）」与数据矛盾（见 N1・blocking）。`[FAIL] A④` 判定经 grep 精确复核（脚本正则 `\[FAIL\]\s*A④`，非宽松子串）：B3 为唯一 `a4_fail=false`。smoke rc=1：六跑 run.rc=1，`SUMMARY marks` 5×`pass=8 fail=3`、B3 `pass=9 fail=2`；FAIL 行除 A③/A④ 外**每跑另有 `[FAIL] 退净/进程面：本跑派生未退净 PID …(own, defunct gzserver)`**（端口全 0），README「rc=1 为 A③/A④ 基线 FAIL，非工装错误」不完整（见 N2） |
| 5 | 边界与判定（作用域、无 launch/world/判据/阈值/生产、诊断代际、S3/M2、判定一致性） | **PASS**（以 N1 订正为前提） | `git show --name-status ec665780`：M `.h`/`.cc`/`note/04`（+1 行）/矩阵 §25（+16 行）；A `scripts/verify/lio_t65_robust_{ab,diag,run}.sh`+`summary.py`；其余 196 文件全在 `evidence_robust/`。`c900ee29` 仅 `code_ref.txt`（+8）。无 `*launch*/*.yaml/*.world`/判据/阈值/生产文件；/tmp 复制件注入 `esti_plane_threshold=0.10` 与生产 yaml 值相同（`faster_lio_outdoor.yaml:10`），限幅/探针属诊断工装。诊断代际（默认关、不晋级）表述成立；S3 挂账（0.180 m）、M2 未启动在 README §4 与 §25「判定」行均写明。判定「可重复改善但不达出口⇒保持默认关、不晋级」与数据一致（B 首秒 under 区间整体低于 A，但 A③ 均值 +0.117 m 变差、A④ 仍 2/3 FAIL、under 仍约 2.1°）；唯一问题是 A③ 配对表述错误（N1） |
| 6 | 过程披露（首轮路径错、次轮双实例、数据未混入） | **PASS**（附 N2/N7 观察） | 卡笔记三条过程披露（SIM_PKG 旧路径→修正默认路径；TaskStop 残留 wrapper 双实例互踩→按 PGID 清理、删 A1/B1；容器 env `ROS_MASTER_URI=11311` 卡探针→run 脚本显式 export 11313/11345，见 `lio_t65_robust_run.sh` L8–10）与实物一致。最终六跑 wall 1796799717→1796800384 单调、exitbase 端口全 0、run.rc 齐全，均为修正后 15:01–15:13 CST 单实例运行；被删轮次无有效数据入档。遗留：aborted 轮次的两个 defunct gzserver（PID 160704/264123）仍出现在各跑 exitbase（僵尸、不占端口），并导致每跑「退净/进程面」FAIL（N2） |

## 2. 复算命令与输出摘录

A. 源码 diff（`git diff 52047902..ec665780 -- navigation/vendored/10_slam/faster_lio`，numstat）：

```
3   0   include/laser_mapping.h
16  2   src/laser_mapping.cc
```

4 处 hunk：`.h` 两成员默认 false/0.05；`.cc` LoadParams 两 `nh.param`；probe `n_rw` 计数（`if (robust_residual_en_ && ar > robust_residual_delta_) n_rw++;`）与 `gp` 三字段；测量 `sw = sqrt(δ/|r|)`、`h_x.block<1,12>(i,0) *= sw`、`h(i) = -r*sw`。基线→被审的 `.h`/`.cc` 内容 sha256：`0a60ede6…`/`5b198abb…` → `1ba6f6cf…`/`070d4472…`，与 note/04 第 11 行一致。

B. 代际身份自洽：

```
$ sha256sum identity.json
1d8c3e3a9101981f36e255bb3273d205cf93a8089f9085fe19e1731b49a502cf  identity.json
$ python3  # build_key 复算
recomputed build_key: 190597a5d2c9bef688a170490d96a1625b147a21da47413516c0e3689a454daa
recorded          : 190597a5d2c9bef688a170490d96a1625b147a21da47413516c0e3689a454daa  match: True
$ sha256sum package.xml（ec665780）
fdd7850a9f53b2781df16d52b82c653ecf051acd8f8cb7b19283ec24d82e341f  （= identity manifest_sha256）
```

`build_t65.rc`=0；`build_t65.log` 5547 行、`190597a5` 命中 1886 次、含 `Built target faster_lio`（L3798）；`generation_identity.txt`（generation=build_key、build_rc=0）与 `install.ready.json` 一致。`/opt/ros1-slam/workspaces` 宿主为空 ⇒ 安装树与 `libfaster_lio.so`（记 `0871af3d…`）**未复验**。

C. 六跑原始数据独立重算（仓外 `/tmp/l1_t65/`）：

- 以提交内 `scripts/verify/lio_t54_update_analysis.py`（blob `c17bf7fc…`）对六跑 raw 重生成：`gt_onset_005/onset_plus1/first_post_abnormal` 与归档 `update_analysis.json` **逐值相等**；`update_turn.csv` 5/6 全等，A1/B2 各 1 个浮点末位差（≤1e-13，宿主 libm/版本差，JSON 四舍五入后相等）。
- `scripts/verify/lio_t65_robust_summary.py --base …/evidence_robust --out /tmp/l1_t65/summary_rerun.json` → `rows/stats/decision` 与归档 `summary.json` **全等**。
- 六跑 `cd <run> && sha256sum -c roslogs/data_sha256.txt` 全部 OK；`pcd.sha256.before==after` 六跑全 same；`update_probe.jsonl` 行数 429/431/429/428/427/431。
- `gp` 统计（逐帧）：A 臂 `robust={0}`、`rw_n` 总和=0；B 臂 `robust={1}`、`robust_delta={0.05}`、`rw_n` 总和=17159/15267/19138；B1 首秒（onset 25.892≤stamp<26.892）=670。
- `code_ref.txt` 7 条 blob 与 `git rev-parse ec665780:<path>` 全部一致（`.h` 955ee222、`.cc` e9ca0d68、run 100235c5、diag 9abb25b6、ab 56371ad4、summary 926b436f、analyzer c17bf7fc）。
- 未推送：`git branch -r --contains ec665780` 空；`git rev-list --count origin/main..HEAD`=57；工作区仅 `evidence_scan_obs/run8_diag/scan.log` 脏（+4 行，2026-12-08，卡外）。

D. 逐跑复算表（`analysis.update_analysis.json` + raw probe；under=−Σd_yaw@onset_plus1）：

| 跑 | robust | δ | onset(s) | n | under° | Σgn° | effect | 残差 | rw_n 首秒 | rw_n 全程 | loop(m) | fly% | A③(m) | A④ | 首异常 Δt(s)/post_err° |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | 0 | 0.05 | 25.956 | 11 | 2.866 | −1.800 | 392.3 | 0.0487 | 0 | 0 | 114.765 | 10.95 | 0.580 | FAIL | +0.098 / −0.608 |
| B1 | 1 | 0.05 | 25.892 | 10 | 2.113 | −1.700 | 414.8 | 0.0345 | **670** | **17159** | 25.970 | 2.76 | 0.758 | FAIL | +0.191 / −0.827 |
| A2 | 0 | 0.05 | 25.791 | 10 | 2.719 | −1.353 | 401.5 | 0.0454 | 0 | 0 | 216.390 | 16.67 | 0.687 | FAIL | +0.161 / −0.762 |
| B2 | 1 | 0.05 | 25.529 | 10 | 2.376 | −2.013 | 410.2 | 0.0396 | **743** | 15267 | 35.179 | 10.35 | 0.657 | FAIL | +0.146 / −0.621 |
| A3 | 0 | 0.05 | 25.647 | 10 | 2.379 | −1.374 | 397.9 | 0.0550 | 0 | 0 | 98.564 | 12.72 | 0.600 | FAIL | +0.327 / −1.349 |
| B3 | 1 | 0.05 | 25.856 | 9 | 1.900 | −1.176 | 419.7 | 0.0372 | **668** | 19138 | 13.831 | 0.00 | 0.803 | PASS | +0.204 / −0.838 |

统计：under A 2.6547 / B 2.1297（−19.78%）；残差 0.04970 / 0.03710（−25.3%）；effect 397.23 / 414.90；Σgn −1.509 / −1.6297；loop 143.24 / 24.99；fly 13.45% / 4.37%。A③ 配对：**+0.178 / −0.030 / +0.203**（均值 0.6223→0.7393，**+0.117**）。

## 3. 发现的问题分级

| # | 级别 | 问题 | 证据 | 处置建议 |
|---|---|---|---|---|
| N1 | **blocking** | README §3（L36）/§4（L43）、矩阵 §25「整段」行（L402）、卡笔记（L58）称 A③ 漂移「**三对全部变差/恶化（+0.08～+0.20 m）**」；逐对实值为 **A1→B1 +0.178、A2→B2 −0.030（B2 反降）、A3→B3 +0.203**，均值 +0.117 m。该句与同一行自引数值（0.580/0.687/0.600→0.758/0.657/0.803）自相矛盾，且 §25 为判据载体 | console L40/42（六跑 drift 与 A③ 行）；`summary.json` rows.a3_drift；本报告 §2-D | 纯文档订正为「2/3 对变差（+0.178/+0.203）、1 对反降 0.030，均值 0.622→0.739（+0.117 m）」（或仅写「均值 +0.117 m，2/3 对变差」）。订正不改变「整段未达不恶化 / 不晋级」结论；不改数据与脚本 |
| N2 | non-blocking | README §2（L22）与 §25「代际/运行」行称「smoke rc=1 为 A③/A④ 基线 FAIL（同历次基线工况），**非工装错误**」不完整：六跑每跑另有 `[FAIL] 退净/进程面：本跑派生未退净 PID …=own`（自身 gzserver 僵尸未回收；端口 11311/12/13/45 全 0）。另 aborted 轮次遗留 defunct gzserver 160704/264123 持续出现在各跑 exitbase。对比：T-64 三跑（evidence_geom）与 T-58 deskew 均 PASS 该面 | 六跑 console L72/73/74/75/76/77 区（own defunct）；`roslogs/exitbase.txt` 累积 PIDS；T-64 `evidence_geom/run*/console.out` 无此 FAIL | 订正表述为「A③/A④ 基线 FAIL + 退净/进程面僵尸 FAIL（端口零新增、不影响测量）」；与 N1 同批纯文档提交。数据有效性不受影响（defunct 不占端口/不发布，交错单实例、RTF 0.452–0.454 稳定） |
| N3 | non-blocking | 「strings 实载两参数」无归档输出；`libfaster_lio.so` sha `0871af3d…` 仅有登记，安装树（`/opt/…/190597a5…/install`）宿主不可达，**本报告未复验安装树/未复算 .so**。运行链已由 `update_probe.jsonl` 的 `robust/robust_delta/rw_n` 字段与 rosparam 实读（A=false/B=true）间接证明新代码在载入库中 | README L15；`install.ready.json`；`/opt/ros1-slam/workspaces` 为空 | 后续代际收口时补 `strings`/`sha256sum libfaster_lio.so` 归档（沿用 T-54 做法） |
| N4 | non-blocking | README §2（L21）与 §25「单变量」行「首秒 670–743」低端应为 **668**（B3=668；三跑 670/743/668）；「B1 全程 17159」正确 | 本报告 §2-D | 与 N1 同批改「668–743」或列三值 |
| N5 | non-blocking | 「`rw_n`=本帧 \|r\|>δ 的加权点数」口径不精确：计数位于 `valid_corr` 分支（有效对应），而权重作用于全部入选行（陈旧行按旧残差 `residuals_[i]` 同样被缩放）。数值/机制不受影响 | `.cc` L738 计数行 vs L853–861 加权行 | 后续表述改「有效对应中 \|r\|>δ 的点数」 |
| N6 | non-blocking | /tmp launch 复制件与 `/tmp/m2_t65.diff` 未归档（仅 console 记录 sha）。可由 `lio_t65_robust_diag.sh` 完整重建；base 源件 sha 与仓内 `subprojects/.../lite3_gazebo_sim` 实物逐字节相等（7c1e4211/857075f8/590427f5），A/B 仅 robust_en 值不同（/tmp mapping sha 逐跑不同亦含逐跑 probe 路径） | console L1–L7 | 后续卡可考虑归档 /tmp diff |
| N7 | 观察 | 工作区 `evidence_scan_obs/run8_diag/scan.log` +4 行（2026-12-08 12:07，卡外、先于被审提交）；§25「未动」指提交面成立，提交本报告时勿带入 | `git status`；`git show --name-status ec665780` 无该文件 | 提交报告时显式列路径 |

## 4. 边界与未复验项

- 纯仿真、3+3、单代际（`190597a5…`）、单场景（Stage A / m1_world）、起点 (0,0)、限幅 lin=ang=1.0、turn180 wz=+0.6；GT 仅评估；生产默认关、行为不变；诊断代际，不构成晋级。
- **未复验**：安装树 `/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/190597a5…/install`（宿主不可达）⇒ `libfaster_lio.so` sha、`setup_sha256`、`python_inventory_sha256` 未独立复算；`strings` 实载无归档件。其余全部证据链（源码、note/04、identity、build_key、六跑 raw→analysis→summary、console 读数）均已独立复算。
- 未重跑仿真（按任务约束）；六跑数据未重采集，仅从提交内 raw 重建分析件。

## 5. 总评

**FAIL**（一条 blocking：N1 A③ 配对表述与自引数据矛盾，矩阵 §25 为判据载体须先订正）。

- 卡面 5 条验收中，1/2/3/5 条全部成立（代码最小性、默认关；新诊断代际 rc=0 与代际/场景/参数一致、实载与加权点数日志；关键读数与判定；作用域与只 commit 不 push）；第 4 条「保持默认关」分支成立，但其载体 §25 的 A③ 表述需按 N1 订正后方可随 L1 封存。
- 本报告所据全部读数已复算无误；N1 订正（+ 建议同批 N2/N4/N5 表述）为**纯文档、不动数据/脚本**，提交后按窄口径二轮即可 PASS。