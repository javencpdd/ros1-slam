# T-20261209-02（T-58）平面筛选与 `valid_corr` 淘汰观测（第六例外，默认关闭）· L1 独立复核报告

- 复核人：Qoder 独立 session（未参与 T-58 施工；本报告为本轮唯一仓内新增文件）
- 时间：2026-12-09
- 被审提交：`d62fc541`（完整哈希 `d62fc54109e9c601629335302c247ccc48a30b9f`，父 `072aa9b1629eb37a5592bb271d5410f84e284ba8`）；其后 `71e1284f`（完整哈希 `71e1284f6664730741941612e1f568ea0bf28ebe`）仅补 code_ref（主证据与 `run1/roslogs/` 各一份，内容相同）
- 复核对象：卡片 `.ai/tasks/T-20261209-02.md`；`evidence_gate_probe/README.md`、`run1/`（update_probe/analysis/gate/params/console/roslogs）、`evidence_gate_probe/{build_t58_full.log,build_t58.rc,identity.json,install.ready.json,generation_identity.txt,libfaster_lio.sha256}`；`R5-01_RESULT_MATRIX.md` §18；`note/04_配置改动diff.md` 第六例外；工装 `scripts/verify/{lio_t58_gate_run.sh,lio_t58_gate_analysis.py,lio_t54_update_analysis.py,lio_t57_plane_diag.sh}`；vendored diff（d62fc541 vs 父提交）
- 方法：只读命令 + 独立 Python 复算（heredoc，无仓内脚本落盘）；临时件仅 `/tmp/t58_recheck_gate/`、`/tmp/t58_recheck_ana/`。未重跑仿真、未重建代际、未改代码/README/矩阵/note04/证据，未 git add/commit/push
- 口径：`d_yaw` 按 README 声明用四元数复算（`Ry(15°)` 对齐），不用 JSONL `d_yaw_deg` 字段；GN 步长逐帧 `−g/h×57.3`，README §3 表中 `Σgn_valid/Σgn_stale_old/Σgn_prej` 为"逐帧步长窗内求和"，`gate_analysis.json` 另存"窗聚合步长 `−Σg/Σh×57.3`"（两者不同口径，下文分列）

## 结论：PASS

第六例外为只读、默认关闭观测：vendored 仅 `.h` +4 / `.cc` +97、0 删除，新增代码全部落在 `update_probe_en_` 条件内，无匹配/预测/更新算法与阈值/launch/yaml 改动；`note/04` 第六例外改前/改后 sha 与父提交/工作树实物逐一相等。新代际 `b4dec08e/identity d8280a87/lib a4cb2e11` 构建 rc=0，原 4.85 m 轨迹异常复现（`lio_loop=56.370`、A③ 0.559 FAIL、A④ 0.0849 FAIL、9 PASS/2 FAIL），probe 395/395 含 `gp`。首秒窗（onset 25.492）与 README §3 表、方位桶、占比、转前反向 +8.502、+1..+3 valid 转正全部独立复算一致；`gate_analysis.json`/`gate_scans.csv`/`update_analysis.json`/`update_turn.csv` 用仓内脚本重生成与提交件一致（前两者逐值/逐字节同）。结论边界（A 陈旧入选 vs B 有效几何负偏分开、无"平面门控是偏置源"反向表述、一致性限制披露、修复仅提案、第三方行为须裁定）成立；生产默认 0.10、S3 挂账、M2 未启动、`run8_diag/scan.log` 未入提交。**可作为 T-20261209-02 的 L1 收口，绑定 d62fc541。** 残余项均为非阻塞（见第五节）。

## 一、验收 3 条逐项

| # | 卡片验收 | 结论 | 证据 |
|---|---|---|---|
| 1 | 仅新增默认关闭观测（update probe 增 gp 门控分解），不改匹配/预测/更新算法与阈值；note/04 登记第六例外（改前/改后 sha、默认关） | **PASS** | `git diff d62fc541^ d62fc541 --numstat`：`laser_mapping.h` 4/0、`laser_mapping.cc` 97/0（全提交 44 件 +31087/−0）；新增仅 `#include <sstream>`、`.h` 3 个成员、`Run()` 里 `probe_pre_/gate_probe_json_` 置位（`:353-358`）、`ObsModel()` 的 `gp` 统计块（`:668-755`）、`DumpUpdateProbe` 输出 `gp`（`:894`），全部在 `if (update_probe_en_)` / `if (update_probe_en_ && probe_pre_valid_)` 内，`DumpUpdateProbe` 调用点（`:363`）与入口守卫（`:845`）双重默认关；无 launch/yaml/预测/匹配/更新/阈值改动。note/04 第六例外：`.h 9d39b938…→56521e8b…`、`.cc 81ee2566…→e665e8de…`，与 `git show d62fc541^:` 两份实物及工作树 `sha256sum` 逐一相等 |
| 2 | 新诊断代际构建 rc=0；原 4.85 m 复现异常，update probe 含 gp 字段（conv/cnt/near/valid/stale/stale_zero/plane_rej + GN 分解） | **PASS** | `build_t58.rc=0`；`identity.json` 自身 sha256=`d8280a87…`（=`generation_identity.txt` identity），build_key=`b4dec08e…`，lib sha256=`a4cb2e11…`（`libfaster_lio.sha256` 前缀同，README 三前缀全一致）；`install.ready.json` identity_sha256=`d8280a87…`（`open("x")` 成功路径才写）。console：`SMOKE_LIO lio_loop=56.370 gt_loop=0.559 lio_gt_delta=55.811 samples=223`、`[FAIL] A③ 0.559>0.5`、`[FAIL] A④ 0.0849≥1%`、`SUMMARY pass=9 fail=2`、`[m2] MODE=install prefix=…b4dec08e…/install`、`[t57] plane_thr=0.10`；`params.txt` `global=0.1 private=<unset>`。probe 395/395 行含 `gp` 且字段齐（conv/cnt/no_map/plane_rej/valid/stale/stale_zero/h_*/g_*/bin_*）；`mappingA.log` 行号锚点 `laser_mapping.cc:104/:117/:127/:823` 与 d62fc541 源逐行对应。注：卡片文字写 `near`，实现字段名为 `no_map`（近邻 <3），语义等价且 README §1 已写明（非阻塞） |
| 3 | 逐扫描分解并判定负偏置来源（有效 vs 陈旧 valid_corr 拒绝 vs 平面拒绝），给出下一项修复/验证建议；矩阵 §18 + L1 PASS；S3 挂账、M2 未启动 | **PASS** | 分解表/方位桶独立复算一致（第二节）；判定为匹配层两条独立机制：(A) `valid_corr` 拒绝未清选择、旧残差入选（首秒 −2.060°/52%）、(B) 有效对应几何负偏（−1.705°/43%），平面拒绝"若入选"−75.4° 即门控在排除负贡献；修复 (A) 仅为提案（README §5"须裁定，本卡未实施"），复验口径为 4.85 m 三跑 A④<1% + LIO/GT 一致；矩阵 §18 已入（19 行）；README §4/§6 与矩阵 §18 声明 S3 挂账、M2 未启动。L1 PASS 即本报告 |

## 二、复算表（自 raw `update_probe.jsonl`，onset=25.492）

onset 独立复算：GT 四元数→yaw→unwrap→`np.gradient`，|rate|>0.05 rad/s 连续 2 帧、自 `turn_cmd−2 s` 起 → **25.492**；phase 边界 out/turn/back/post = 15.381/25.415/31.003/40.645（与 `update_analysis.json` 同）。窗：转前 3 s `[22.492,25.492)`、首秒 `[25.492,26.492)`、+1..+3 s `[26.492,28.492)`，n=26/8/16。

| 窗 | n | Σd_yaw(°) | Σgn_all(°) | Σgn_valid(°)※ | Σgn_stale_old(°)※ | Σgn_prej(°)※ | valid | stale | stale 占比 | stale_zero | plane_rej | no_map |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 转前 3 s | 26 | −0.208 | −0.5247 | −0.4421 | **+8.5017** | −109.6287 | 10,059 | 141 | 1.38% | 0 | 360 | 736 |
| 首秒 | 8 | **−3.974** | −1.8663 | **−1.7047** | **−2.0600** | −75.3801 | 2,624 | 593 | **18.43%** | 0 | 142 | 300 |
| +1..+3 s | 16 | −2.3937 | −0.9145 | **+0.2930** | −0.5220 | −1252.7922 | 2,795 | 2,165 | 43.65% | 2 | 451 | 2,274 |

- ※ 逐帧 `−g/h×57.3` 窗内求和（README §3 口径）；`gate_analysis.json` 的窗聚合步长为另一口径（首秒 `gn_step_valid=−0.2463`、`gn_step_stale_old=−0.3066`、`gn_step_prej=−9.3628`，即 `−Σg/Σh×57.3`）。README §3 表 36 个数与上表逐项一致（含 1.4/18.4/43.6% 舍入）；`Σgn_all` 与 `gate_analysis.json` 的 `sum_gn_step`（−0.5247/−1.8663/−0.9145）一致。
- 首秒派生：valid+stale 逐帧和 = −1.7047−2.0600 = **−3.7647°**（README "−3.77 vs −3.97" 成立）；stale 占 effect = 593/3239 = **18.31%**，占 (valid+stale) = 593/3217 = **18.43%**（README 表 18.4% 取后者；§0 括注"（593/3239）"应为 18.3%，见第五节）；H 份额 8079.65/(15662.67+8079.65)=**34.03%**；stale_zero 首秒 0；window effect 3239、valid+stale 3217（差 22 为逐帧效应差的窗和，非单帧值）。
- 方位桶（首秒；x 前 y 左；bin 0/1/2/3=前/左/后/右；`g>0 ⇒ GN 步长为负`）：有效 n `[20,383,1924,297]` g `[+0.666477,+28.286831,+29.066119,+9.315512]`；陈旧 n `[9,135,292,157]` g `[+25.320212,+835.647531,+2009.888374,+1071.872864]`；平面拒绝（假设）n `[0,9,118,15]` g `[0,+63.574572,+271.95917,−0.70787]`。与 README §3 桶表逐项一致；后/前向以外全向为负。
- 可重现性：`python3 scripts/verify/lio_t58_gate_analysis.py --run …/run1 --out /tmp/t58_recheck_gate` → `gate_analysis.json` 除 `run` 路径外**逐值相等**（含 `n_scans_with_gp=395`、`onset=25.492`、三窗全字段、bins、consistency），`gate_scans.csv` 与提交件 `diff` 为空；`python3 scripts/verify/lio_t54_update_analysis.py` 重生成 `update_analysis.json`/`update_turn.csv` 与提交件相等（`run` 路径除外）。probe 内自洽：395 行 `seq` 连续、`gn_step_deg` 与 `−gn_g_yaw/gn_h_yaw×57.3` 最大偏差 2.7e-10、`cnt−(valid+stale+plane_rej+no_map)≡0`、conv 全 1。
- 首异常与基线：`first_post_abnormal` 25.70832（d_yaw −0.42399873°、effect 411、res_abs_mean 0.03344849 m）；`baseline_pre_err_deg` med/mad = 0.42/0.226，README §3 "pre_err 中位 +0.42°" 成立。

## 三、一致性与限制核对（D 组）

- **（A）陈旧入选与（B）有效几何负偏已分开**：README §0 第 2 条（有效对应自身 −1.705°，占 43%）、第 3 条（`valid_corr` 拒绝未清选择 + 旧残差 −2.060°，占 52%，H 34%）与 §5 两条提案（A 清单点、B 鲁棒加权/法向/地图更新）分列；矩阵 §18"判定"行同。
- **无反向表述**：全文仅"平面门控在排除负贡献，方向正确，不是偏置源"（README §0/矩阵 §18），未见"平面门控是偏置源"类说法；且 `prej` 明确标注"若入选假说、反事实、不计入实际"（§1/§3），结论不越出该代理口径。
- **一致性限制如实披露**：README §4 与矩阵 §18 写 `effect−(valid+stale)` 0–13 点/帧（中位 1，源于上游 `point_selected_surf_` 为 `std::vector<bool>` 在 `par_unseq` 按位写竞争）——独立复算 min 0/max 13/中位 1（271/395 帧 >0）；`gn_h` 与 `h_valid+h_stale` 相对差中位 **0.157%**（≈0.16%）、p90 **8.30%**（higher 取法 8.42%，≈8.4%）、最大 **55.12%**（stamp 19.921，转前高杠杆帧）、首秒最大 **20.33%**——README §4/矩阵所写 0.16%/8.4%/55%/20.3% 全部成立；"分组符号不受影响"经首秒 valid/stale 均强负复核成立。
- **修复 (A) 仅为提案**：README §5 标题"须裁定，本卡未实施"，正文"清除 `point_selected_surf_` 选择位"未出现在任何提交 diff；生产行为未变（`update_probe_en_` 默认 false，无配置启用）。
- **第三方行为变更须裁定**：README"修复 (A) 属第三方行为变更，已提交裁定（§5）"、矩阵"第三方行为修复须裁定"均在。
- 上游机制与代码相符：`valid_corr=false` 分支不清选择位（`laser_mapping.cc:637-647`），第二循环以 `if (point_selected_surf_[i])` 收录并写 `corr_pts_[…][3]=residuals_[i]`（`:656-664`）；`residuals_/point_selected_surf_/nearest_points_/plane_coef_` 每扫描仅 `resize(cur_pts, 默认值)`（`:338-341`），旧值跨迭代/扫描可留存——"陈旧残差"语义成立。

## 四、边界（F 组）

- **生产默认 0.10 未动**：`navigation/algorithms/mapping/lite3_slam/config/faster_lio_outdoor.yaml` 仍 `esti_plane_threshold: 0.1`，节点默认 `0.1`（`laser_mapping.cc:73`）；d62fc541 无任何 `.launch/.yaml` 改动（`git diff --name-only | grep -E '\.(launch|yaml|yml)$'` 为空），全程仅 `/tmp` 副本覆盖（console 同时记录源件与 `/tmp` 副本 sha）。
- **vendored 行为不变**：观测默认关；`DumpUpdateProbe` 仅 `update_probe_en=true` 时调用；全仓 `.yaml/.launch` 无 `update_probe_en/update_probe_path` 启用。
- **S3 挂账、M2 未启动**：README §4/§6、矩阵 §18 边界行明示。
- **`run8_diag/scan.log` 未入提交**：d62fc541/71e1284f 均未触及（`git diff 072aa9b1 d62fc541 --name-only | grep run8_diag` 为空）；工作区该文件为卡外既存修改（mtime 2026-12-08 12:07:07，早于 T-58 构建/跑次），与本卡无关。
- `run.rc=1` 系 A③/A④ 预期 FAIL 的判读结果（`M2 SMOKE: FAIL`），非跑挂；`meta.json` reason=shutdown、phases out/turn/back 全 done、duration 147.2 s。

## 五、残余风险与非阻塞观察（不改变 PASS）

1. **lib sha 不可在本机复核**：`/opt/ros1-slam` 在本 host 为空挂载（无 b4dec08e 代际目录），`libfaster_lio.so=a4cb2e11…` 只能做证据内部一致性（`libfaster_lio.sha256`＝`generation_identity.txt`＝README），不能独立重哈希；"与 devel 一致"同受限。旁证：`mappingA.log` 的 `laser_mapping.cc:104/:117/:127/:823` 行号与 d62fc541 源逐行吻合，且 395 行 gp 只能由本例外代码产出。
2. **构建日志尾部截断**：`build_t58_full.log` 末尾停在 `make install -j1` 命令回显，无其输出；rc=0 由 `build_t58.rc` 与 `install.ready.json`（成功路径 `open("x")` 才写）承担，另有 README §2 的重复安装坑说明（`materialized.symlinks.txt` 两项冲突后清障重跑）。建议后续证据把最后一次 install 的尾部输出也纳入日志。
3. **`prej` 为反事实代理**：用阈值外拟合平面法向+当前残差按 `−g/h` 计，不重解 Kalman/不含其 H 的联合影响；"门控排除负贡献"只在该代理口径内成立（README §1 已披露假说性质）。
4. **占比标注微差**：README §0 与矩阵 §18 写"stale 18.4%（593/3239）/effective 3239 中 stale 18.4%"，593/3239=18.31%；18.4% 对应 (valid+stale)=3217 口径（分析器 `stale_share`）。差 0.1 pp，不影响判定，建议下次文档修订顺带统一。
5. **字段命名与卡片文字**：卡片验收写 `near`，实现为 `no_map`（近邻 <3）；语义等价、README §1 已文档化，非缺陷。
6. **单跑、单代际**：`lio_loop=56.370` 与 T-54/T-56 基线（53.556/53.115）同量级，异常类复现；T-57 A 组 13.8–29.8 m 表明仿真跑间波动大，A④ 不作稳定门（README §4 已写）。
7. **d_yaw 双口径**：JSONL `d_yaw_deg`（面板 yaw 差）与 README/分析用的 `Ry(15°)` 复算不同（首秒窗 −3.8421 vs −3.9740）；README 已声明采用复算并"不用 JSONL yaw 字段"，跨跑对比须保持同一口径。
8. **`residuals_` 留存语义**：旧残差可能来自同扫描更早迭代或更早扫描的同索引（索引不是跨帧点身份）；"陈旧残差"措辞已覆盖，量级受已披露的 `vector<bool>` 竞争界限制。

## 六、命令摘录

- `git rev-parse d62fc541` → `d62fc54109e9c601629335302c247ccc48a30b9f`；`git log -3`；`git diff d62fc541^ d62fc541 --stat/--numstat`（44 件、+31087/−0；`.h` 4/0、`.cc` 97/0）
- `git diff d62fc541^ d62fc541 -- navigation/vendored/10_slam/faster_lio/…`（逐块核对 `update_probe_en_` 守卫；`grep '^-'` 确认 0 删除）
- `sha256sum navigation/vendored/10_slam/faster_lio/{include/laser_mapping.h,src/laser_mapping.cc}`（56521e8b…/e665e8de…）；`git show d62fc541^:<path> | sha256sum`（9d39b938…/81ee2566…）
- `cat build_t58.rc identity.json install.ready.json generation_identity.txt libfaster_lio.sha256 run1/params.txt`；`sha256sum identity.json`（d8280a87…）
- `cat run1/console.out`（SMOKE_LIO/A③/A④/SUMMARY/MODE=install/plane_thr）；`cat run1/roslogs/{stageA,exitbase,exitclean.A}.txt`
- `sha256sum -c run1/roslogs/data_sha256.txt` 全 8 项（mappingA/gazeboA/console 等与实物一致）
- Python 复算（heredoc）：onset 精确规则复算=25.492；三窗 Σd_yaw/Σgn_all/逐帧 Σgn_* 求和/计数/bins/stale_share；`effect−(valid+stale)` 0–13 中位 1；`gn_h` 相对差中位 0.157%/p90 8.30%/最大 55.12%/首秒 20.33%；probe `seq`/`gn_step` 自洽与 `cnt` 四分恒等
- `python3 scripts/verify/lio_t58_gate_analysis.py --run …/run1 --out /tmp/t58_recheck_gate`；`diff` 提交件 `gate_scans.csv` 为空、`gate_analysis.json` 仅 `run` 路径差异
- `python3 scripts/verify/lio_t54_update_analysis.py --run …/run1 --out /tmp/t58_recheck_ana`；`update_analysis.json`/`update_turn.csv` 与提交件一致
- `git rev-parse d62fc541:<6 路径>` 对 `code_ref.txt`（run/gate_analyzer/analyzer/diag/vendored_h/vendored_cc 六 blob 全等：479071ec/16ba6f67/c17bf7fc/9585332c/7c2bfc71/c347ccef）
- `git diff d62fc541^ d62fc541 --name-only | grep -E '\.(launch|yaml|yml)$'`（空）；`grep -rn update_probe_en --include=*.yaml/--include=*.launch`（仅默认关代码处）；`sha256sum` 生产 yaml/vendored
- `git diff 072aa9b1 d62fc541 --name-only | grep run8_diag`（空）；`git log -- <scan.log>`（最后触及为卡外 946b7e7a）；`stat` mtime 2026-12-08 12:07:07
- `git show 71e1284f --stat`（仅两份 `code_ref.txt`，+14）；`diff` 两副本（相同）
- 全量 jsonl 解析：odom 395 / gt 2296 / imu 9190 / cmd 1566 / update_probe 395（gp 395）/ tf_static 4 / state 395 / cloud 417 / imu_index 9190 / odom_index 395，坏行 0

## 七、订正清单

不适用（PASS）。第五节 1–8 为非阻塞残余项，建议由后续文档/证据卡酌情吸收（其中第 4 项占比括注口径建议优先顺手订正）。

报告文件：`/home/jack/ysc-code/ros1-slam/note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_gate_probe/L1_独立复核报告.md`