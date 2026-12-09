# T-20261209-10「有效对应几何桶观测（第八例外默认关闭）」独立 L1 复核报告

- 复核人：独立 L1 复核（独立 session，未参与 T-64 施工；全程只读，未改被审文件）
- 时间：2026-12-09
- 被审提交：`ff662d11c7ade735860c88ec62443b28c2973f47`（`git rev-parse ff662d11` 自算；父提交 `f2219e68c564c7b4118b075278dc463a2041ee60`）
- 后续提交（仅补 code_ref 与 roslogs，范围已逐文件核实）：`a0b74ef6a4d64aa692e72acbb737cf17e49dfdd3`、`b1c7e061c97f51957c70e62821f72558df5b3237`
- 证据目录：`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_geom/`
- 结论：**PASS**（4 条验收全部通过；附 6 条非阻塞补注，不阻塞收口）

## 0. 总判

被审提交为纯观测扩展：仅 `laser_mapping.cc` 在既有 `update_probe_en_` 门控块内新增 range/inc/res 三组 4 桶累计与 JSON 输出（+37/−0），匹配/预测/更新/阈值/launch/world/生产均未动；诊断代际构建 rc=0 且 identity/lib 与 README、install.ready 一致；三跑分桶数与 README/矩阵逐值吻合（本次从 `update_probe.jsonl` 原始逐扫描记录**独立重算**全部窗口全桶 n/h/g/step，完全复现），分桶完整性 0 不符；过程（run1 误写 T-58 目录后移回并恢复、run2/3 runner `set -e` 提前退出及 rc 补 1、roslogs 重归档）均已如实披露且最终态可核。边界表述只写“几何类定位＋修复候选（L2）”，未写已修复；低偏置事实如实。未推送数 53。

## 1. 四条验收

| # | 验收项 | 结果 | 核查依据 |
|---|---|---|---|
| 1 | 仅新增默认关闭观测（gp 增 range/inc/res 三组桶），不改匹配/预测/更新/阈值；note/04 第八例外 | 通过 | `git diff --numstat ff662d11^..ff662d11` 对 vendored 树仅 `src/laser_mapping.cc` 37/0；`.h` 双侧 sha256 均 `0a60ede68c9380…fb8b7` 不变；新增代码全部位于 `if (update_probe_en_ && probe_pre_valid_)` 块内（`probe_pre_valid_` 仅在 `if (update_probe_en_)` 中置真），`debug/update_probe_en` 默认 false；桶界 2/4/8 m、0.2/0.5/0.8、0.02/0.05/0.1 m 与 note/04 第八例外逐字一致；note/04 diff 仅 +1 行 |
| 2 | 新代际构建 rc=0；原 4.85 m 复现异常，gp 含三组桶 | 通过 | `build_t64.rc`=0（build_t64.log 5547 行，含 build_key `d832f00b…` 1886 处，终于 `make install`）；三跑 console 均 `MODE=install prefix=…/d832f00b…/install`；`update_probe.jsonl` 逐帧含 `range_n/inc_n/res_n`（432/430/430 帧）；首秒 Σd_yaw 三轮为负（−1.2953/−1.0644/−1.6995，左转 0.6、est=false，异常方向复现，幅度属低偏置轮） |
| 3 | 逐扫描/首秒分解各桶 GN，判定负航向来源几何类；给下一项修复建议；矩阵 §24+L1；S3/M2 | 通过 | 原始逐扫描 gp 全量在 `update_probe.jsonl`，`geom_analysis.json` 给出 pre3/first1/next13 三窗全桶 n/h/g/step；首秒指定四桶数值逐值复算一致（见 §3）；README §0 判定“几何类已定位到高残差+高入射角+近距”，修复候选 Huber（δ≈0.05–0.1）/入射角-法向门控（默认关、单变量 A/B，L2 本卡不做）；矩阵 §24 已加（+16 行）；S3 挂账、M2 未启动两处均写；本报告即 L1 |
| 4 | 不改 launch/world/判据/阈值/生产/代际；只 commit 不 push | 通过 | 三提交变更面：`.cc`、note/04(+1)、矩阵 §24、evidence_geom、3 个新 verify 脚本，无 `*launch*/*.yaml/*.world` 及判据/阈值/生产文件；`params.txt`/console 显示 plane_thr=0.10 沿用；三提交均不在任何远端分支（`git branch -r --contains ff662d11` 空），`git rev-list --count origin/main..HEAD`=**53** |

## 2. 必核项 A–F

- **A 观测-only**：`git diff --numstat` 仅 `.cc` 37/0；`.h` 不变（sha256 `0a60ede6…` 前后相同，与 note/04 一致）。新增代码三处（初始化/累计/输出）全部在 `update_probe_en_ && probe_pre_valid_` 条件块内；累计只发生在 `valid_corr` 分支、只读 `pd2/j`，不改 `corr_pts_/corr_norm_/residuals_`，不影响 IEKF 更新。无阈值/yaml/launch/预测/更新改动。note/04 所记 `.cc` 改前 `340a492f…`、改后 `5b198abb…` 与 `git show ff662d11^:` / `git show ff662d11:` 的 sha256 逐一相符。
- **B 代际**：`build_t64.rc`=0；build_key `d832f00b…`（identity.json/generation_identity.txt/三跑 console 一致）；identity `95b770317a7f…`（identity.json、install.ready.json、generation_identity.txt 一致）；`libfaster_lio.so` `97055b99b952…` 两行（install）一致，与 README 相符。
- **C 分桶/数字**：见 §3 复算表。`bucket_sum_mismatch_frames` 三跑均 0；另核每帧 `Σrange_h/g = h_valid/g_valid`（432/430/430 帧，0 不符）；pre3/first1/next13 三窗 × 三组桶的 n/h/g/step 与发布 `geom_analysis.json` 逐值一致。
- **D 过程披露**：README §2 已披露 run1 误写 `evidence_gate_probe/run1` 后原样移回、从提交恢复 T-58；实核 T-58 证据完好——`evidence_gate_probe/run1/update_probe.jsonl` 的 gp 不含 range_n，且 `git diff f2219e68..HEAD -- …/evidence_gate_probe` 为空。run1 console/mapping 日志内残留 `evidence_gate_probe` 路径（I1209 05:17:13），与披露一致。run2/3 首版 runner `set -e` 在 smoke 返回 1 时提前退出：`driver.out` 记 `run2 rc= lio_loop=93.053`（rc 空）可佐证；提交版 `lio_t64_geom_run.sh` 为 `set -u`＋补写 run.rc；run2/3 `run.rc`=1 与 smoke 实际 A③ FAIL 相符（已披露“按 smoke 实际结果补 1”）。roslogs：run2/3 为真实 I1209 05:20/05:22 运行日志（stageA/exitbase 05:19:50 起）；run1 roslogs 在 ff662d11/a0b74ef6 时点曾为 T-58 旧日志（I1208 17:58、cc:117），**b1c7e061 已替换为真实 run1 日志（I1209 05:17、cc:118）**，最终态无 T-58 旧日志混入。
- **E 判定边界**：README §0 只写“匹配层内的具体几何类已定位到”，修复候选为 Huber/入射角-法向门控且明示“修法属 L2，本卡不做”；全文无“已修复/已解决”。三轮低偏置如实（under 1.295/1.064/1.700，§3 写 1.06–1.70，高偏置 2°+ 未复测已声明）。A④ 明示不作稳定门；S3 挂账、M2 未启动（README §3、矩阵 §24）。
- **F 卫生**：code_ref 6 条 blob（cc `0cd8dc74…`、geom_analyzer `3cb607cd…`、run `791bbaaa…`、ab `be163fef…`、diag `9585332c…`、analyzer `c17bf7fc…`）与 `git rev-parse ff662d11:<path>` 全部一致；三跑 data_sha256 清单 33 项 `sha256sum -c` 全部通过；提交面 90 文件无 `scan.log`/`scan_obs`（其仍为工作区唯一脏文件，未入提交）；三提交均未推送。

## 3. 复算表（首秒窗 −g/h×57.3，°；原始 `update_probe.jsonl` 独立重算）

| 项 | run1 | run2 | run3 | 对照 |
|---|---|---|---|---|
| res>0.1（首秒 step） | **−0.1984** | **−0.1654** | **−0.1719** | README/矩阵 −0.198/−0.165/−0.172 ✓ |
| inc>0.8 | **−0.4845** | **−0.8219** | **−0.3976** | −0.485/−0.822/−0.398 ✓ |
| range<2 | **−0.4377** | **−0.5394** | **−0.3741** | −0.438/−0.539/−0.374 ✓ |
| range 4–8 | **−0.4078** | **−0.3500** | **−0.4016** | −0.408/−0.350/−0.402 ✓ |
| res>0.1 桶 n | 346 | 347 | 335 | n≈335–346 ✓ |
| inc>0.8 桶 n | 695 | 705 | 778 | n≈695–778 ✓ |
| range<2 / 4–8 桶 n | 512 / 1287 | 497 / 1271 | 492 / 1291 | ≈500 / ≈1280 ✓ |
| bucket_sum_mismatch_frames | 0 | 0 | 0 | ✓ |
| 每帧 Σ桶h/g = h_valid/g_valid | 0 不符 | 0 不符 | 0 不符 | 本报告加核 |
| 首秒 under（Σd_yaw） | −1.2953 | −1.0644 | −1.6995 | 1.295/1.064/1.700 ✓ |
| lio_loop | 29.525 | 93.053 | 1.697 | ✓ |
| A③ | 0.820 F | 0.602 F | 0.675 F | 全 FAIL ✓ |
| A④ | 0.0000 P | 0.3717 F | 0.0004 P | 矩阵 1P/1F/1P ✓ |

- 附带复算：run1 首秒 res 0.05–0.1 = −0.1123、<0.02 = −0.0048；run2 = −0.0805/−0.0153；run3 = −0.0727/+0.0038，与 README/矩阵 −0.112/−0.081/−0.073 及“低残差≈0”一致；inc<0.2 = −0.1412/−0.1083/−0.0089，0.2–0.5 = +0.0289/+0.1267/−0.0667（“多为正”仅 2/3，属近似表述）；>8 m = +0.027/+0.0449/+0.0664（正、抵消）均一致。

## 4. 边界

- 纯仿真、单代际（d832f00b）、单场景（Stage A 4.85 m，左转 0.6，est=false）；GT 仅评估；未改 launch/world/判据/阈值/生产；生产默认 `update_probe_en=false`，行为不变。
- 三轮均低偏置（under 1.06–1.70°），高偏置 2°+ 轮未复测；结论限于“几何类定位＋修复候选”，不构成修复效果证据；A④ 不作稳定门，S3 挂账、M2 未启动。

## 5. 残余风险与非阻塞补注

1. README §0 “h 大（每桶 5.4–5.6k）”与实际首秒 res>0.1 桶 h（5613/5318/6414，5.3–6.4k）略有出入；建议改为区间或删具体数（step/n 表与 JSON 均无误，不影响结论）。
2. “与 >0.1 合计约 26% 点”“inc>0.8 约 21% 点”为 run1 单跑口径（run2/3 分别 31.2%/29.3%、21.9%/23.9%）；建议标注单跑或给区间。
3. “入射角>0.8 三轮最强”为近似：run3 中 4–8 m 桶 −0.4016 与 inc>0.8 −0.3976 基本并列。
4. README §0 称“分桶 h/g 与 valid 总量对账一致（见 geom_analysis.json）”，该 JSON 无 h_valid/g_valid 字段；本次从 raw 逐帧已复核一致（见 §3），建议 analyzer 增补对账字段，便于日后自证。
5. run1 非 `lio_t64_geom_run.sh` 直出（T-58 gate 脚本路径产出后搬移），console/日志保留 `evidence_gate_probe` 路径；ff662d11/a0b74ef6 时点 run1/roslogs 曾为 T-58 旧日志，b1c7e061 已替换为真实 T-64 日志——最终态正确，但中间提交快照不自洽。
6. A④ console 文案“飞点 0.3717 ≥1%”单位易误读（历史 harness 既有行为，非本卡引入）；本报告按 console 原样引用，A④ 不作稳定门。

## 6. 命令摘录（要点）

```bash
git rev-parse ff662d11        # ff662d11c7ade735860c88ec62443b28c2973f47
git diff --numstat ff662d11^..ff662d11 -- navigation/vendored/10_slam/faster_lio/   # 37 0
git show ff662d11^:…/src/laser_mapping.cc | sha256sum   # 340a492f…（=note/04 改前）
git show ff662d11:…/src/laser_mapping.cc  | sha256sum   # 5b198abb…（=note/04 改后）
git show ff662d11^:…/include/laser_mapping.h | sha256sum  # 0a60ede6…（双侧同）
for p in <6 code_ref 路径>; do git rev-parse ff662d11:$p; done   # 6/6 与 code_ref.txt 一致
git diff --name-only f2219e68..HEAD | grep -v '^note/'          # 仅 .cc + 3 个 verify 脚本
git diff f2219e68..HEAD -- …/evidence_gate_probe                # 空（T-58 已恢复）
git branch -r --contains ff662d11; git rev-list --count origin/main..HEAD   # 空；53
(cd run{1,2,3} && sha256sum -c roslogs/data_sha256.txt)         # 33/33 通过
python3 - <<'EOF'  # 从 update_probe.jsonl 逐帧重算 preview windows 全桶 n/h/g/step
…  # 三跑 pre3/first1/next13 × range/inc/res 与 geom_analysis.json 逐值一致；mismatch=0
EOF
```