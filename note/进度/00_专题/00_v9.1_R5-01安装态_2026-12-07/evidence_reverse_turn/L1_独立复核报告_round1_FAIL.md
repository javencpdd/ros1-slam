# T-20261209-06（T-60）反向转（-0.6 rad/s）三跑诊断 · L1 独立复核报告

- 复核人：Qoder 独立 session（独立 L1 复核人；未参与 T-60 施工/订正，未认领施工权；本报告为本轮唯一仓内新增文件）
- 时间：2026-12-09
- 被审提交：**`3c7021de`**（完整哈希 `3c7021de269fe38b290d70b14d590c66073d2328`，父 `2db0e907ddb539e33e1331e80fe6b14f106d5902`）；后续 **`205bf9a3`**（完整哈希 `205bf9a314b6ab912636655195ea36960fd3d700`）仅新增 4 份 `code_ref.txt`（5 行/份，绑定 `3c7021de`），无其他改动
- 复核范围：卡片 `.ai/tasks/T-20261209-06.md`；`evidence_reverse_turn/`（README、`R1–R3/`、`driver.out/rc`、`code_ref.txt`）；矩阵 §20；T-59 对照 `evidence_fix_a/{A1,A2,A3}/`（analysis、console、update_probe、params）；工装 `scripts/verify/lio_t60_reverse_{diag,run,ab}.sh`、`lio_t54_update_analysis.py`、`lio_t52_turn_frames.py`
- 方法：只读 `git`/`python3`/`grep`；不重跑仿真、不重建代际、不改代码/证据/README/矩阵；临时件仅 `/tmp/l1_t60_*`（不落仓）
- 口径：`d_yaw` 按 `Ry(15°)` 对齐 pre/post 四元数复算（同分析器，不用 JSONL `d_yaw_deg` 字段）；onset 按 GT yaw 速率 `|rate|>0.05 rad/s` 连续两帧、自 `turn_cmd−2 s` 起；首秒窗 `[onset, onset+1.0]`（10 帧）；`Σgn`=窗内 `gn_step_deg` 求和；`g(F/L/B/R)`=窗内 `gp.bin_acc_g` 四桶求和；`under=−sign(wz)·Σd`；`under_g_inside=sign(wz)·g_inside`；首异常/0.15 m 按 T-52 审计口径（yaw 误差 >0.5° 连续 2 帧；位置误差 >0.15 m 连续 5 帧，`lio_t52_turn_frames.py`）；GT 路径为首个 GT 样本至 onset 的 xy 累积距离；GT 1 s Δyaw 为 onset→+1 s 的 qyaw unwrap 差。

## 结论：FAIL（窄口径，仅验收 2 未闭合）

被审提交的单变量、GT、首秒数字、判定方向与边界总体成立；`Σd/Σgn/effect/g/under/under_inside/lio_loop/A③/A④` 独立复算与 README/矩阵逐值一致，`analysis/update_analysis.json` 可由仓内分析器逐字段复现、`update_turn.csv` 逐字节相等。但卡片验收 2 明确要求的“首异常/0.15 m … 与 T-59 A 对照”在 `evidence_reverse_turn/README.md`、矩阵 §20 与证据目录中**没有呈现**（`analysis` 仅有 T-54 口径 `first_post_abnormal`，无 0.15 m 持续越线；T-59 A 亦未给），故验收 2 未闭合。另 A 组来源/非同轮交替未明文、`6/6` 仅对 Σd 成立（R3 Σgn 反向）、“固定左侧”与“内侧”同为 5/6，需在订正时限定。主结论（负航向随转向方向翻转、内侧非稳定来源）不被推翻；订正为文档/证据补充，无需重跑仿真或重建代际。

## 一、4 条验收逐项

| # | 卡片验收 | L1 判定 | 独立证据 |
|---|---|---|---|
| 1 | 转向指令确为反向，GT 核实方向/位置/角速度；其余参数与 T-59 A 一致 | **PASS** | 三跑 `turn_wz.txt`=`turn180_wz=-0.6`，`meta.phase_log` turn wz=−0.6，`cmd.jsonl` turn 段 250 个非零样本全为 −0.6（唯一 0 值在末样本）；GT onset→+1 s Δyaw **−25.65/−25.68/−25.68°**（T-59 A **+25.53/+25.53/+25.26°**，方向相反）；GT 路径 onset **4.900/4.892/4.893 m**（A1–A3 4.897 m）；`params.txt` plane_global=0.1；meta 限幅 1.0/1.0；三跑 `gp.fix_a=0` 全体扫描；console `MODE=install prefix=…a8a8e75b…/install`；mapping 实载 `debug/state_dump_en/update_probe_en=True`、`esti_plane_threshold=0.1`；state/update/cloud probe 与 T-59 A 同链（T-59 A 额外注入 `valid_corr_clear_en=false`，与默认 false 等效） |
| 2 | 三跑 Stage A；首秒 Σd/Σgn、首异常/0.15 m、方位分解（左/右）与 T-59 A 对照 | **FAIL（部分）** | 三跑 Stage A 已完成；首秒 Σd/Σgn、g/under_inside 与 T-59 A 对照均在 README §1/矩阵 §20，且复算一致（见 §二）。但“首异常/0.15 m”未在 README/矩阵/证据中给出（`analysis` 仅 `first_post_abnormal`，无 0.15 m 持续越线；T-59 A 亦无）；L1 按 T-52 口径独立复算得 R1–R3 首异常 **+0.169/+0.264/+1.113 s**、0.15 m **+0.467/+0.977/+0.519 s**（A1–A3 **+0.309/+0.239/+0.212 s**、**+0.914/+0.837/+1.102 s**），R3 首异常晚于 0.15 m；A 的 Σgn/GT Δyaw 未入表（见订正 C1/C2） |
| 3 | 判定负航向是否随内侧翻到右侧：翻→内侧几何/遮挡；不翻→地图/历史；矩阵 §20 + L1 PASS；S3 挂账、M2 未启动 | **PASS（实质；L1 待 C1/C2 后闭合）** | README §0/§2 与矩阵 §20 明确：Σd 符号随转向翻转（6/6 under 正），内侧右转仅 2/3（R3 内侧 −16.2、外侧左 +13.6），“内侧几何/遮挡”5/6、R3 反例，方位归因波动大，不能作稳定机制；判定为方向对称欠转/滞后，支持地图/历史/旋转欠补偿一类机制，未写成已证实；S3 挂账、M2 未启动；A④ 不作稳定门（R2 0.0000 PASS 但 A③ FAIL）。边界文字见订正 C3 |
| 4 | 不改 launch/world/判据/阈值/生产配置/代际；Gazebo 独占；只 commit 不 push | **PASS** | `git show 3c7021de --stat` 仅矩阵 13 行 + 证据 + 3 个新 `scripts/verify` 脚本；`--name-status` 过滤 `launch/world/yaml/install/navigation/vendored` 为空；代际 console 三跑 `a8a8e75b…`；Gazebo 串行（driver 20:29:21→20:36:29，exitbase/exitclean 端口零新增、无派生残留）；`main` 领先 `origin/main` 36、`git branch -r --contains 3c7021de` 为空＝未 push；`run8_diag/scan.log` 不在 `3c7021de`/`205bf9a3`（最后入仓 `946b7e7a`，工作区修改早于本卡） |

## 二、独立复算表（R1–R3 + T-59 A1–A3）

`analysis/update_analysis.json` 用 `lio_t54_update_analysis.py` 重生成后与提交件逐字段相等（去 `run` 路径，R1–R3 与 A1–A3 均验证），`update_turn.csv` 逐字节相等；下表 Σd/Σgn/effect/g/under/inside 均自 `update_probe.jsonl`+`gt.jsonl`+`cmd.jsonl` 独立复算，`lio_loop/A③/A④` 取自 console，“首异常/0.15 m”为 L1 按 T-52 审计口径对原始 `odom/gt/imu/cmd` 的复算（T-60 交付件未收录）。

| 跑 | 转向 | onset(s) | n | 首秒 Σd(°) | under(°) | Σgn(°) | effect | g(F/L/B/R)(°) | under_inside(°) | GT 1s Δyaw(°) | GT 路径(m) | lio_loop(m) | A③ | A④ | 首异常(s) | 0.15 m(s) |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|---:|---:|
| R1 | 右 | 27.104 | 10 | +1.468 | +1.468 | +0.046 | 426.4 | [0.6,10.4,−12.1,−4.5] | +4.5 | −25.65 | 4.900 | 91.885 | 0.522 F | 0.1202 F | +0.169 | +0.467 |
| R2 | 右 | 25.973 | 10 | +1.939 | +1.939 | +0.906 | 434.8 | [0.5,−27.3,−12.9,−5.7] | +5.7 | −25.68 | 4.892 | 9.170 | 0.682 F | 0.0000 P | +0.264 | +0.977 |
| R3 | 右 | 26.346 | 10 | +0.224 | +0.224 | −0.752 | 414.6 | [−0.1,−13.6,25.1,16.2] | −16.2 | −25.68 | 4.893 | 93.545 | 0.653 F | 0.1211 F | +1.113 | +0.519 |
| A1 | 左 | 25.948 | 10 | −2.019 | +2.019 | −1.269 | 394.1 | [2.4,4.3,−2.2,16.4] | +4.3 | +25.53 | 4.897 | 20.083 | 0.573 F | 0.0036 P | +0.309 | +0.914 |
| A2 | 左 | 25.650 | 10 | −1.357 | +1.357 | −0.466 | 399.1 | [1.2,31.7,−21.1,5.0] | +31.7 | +25.53 | 4.897 | 78.583 | 0.658 F | 0.1143 F | +0.239 | +0.837 |
| A3 | 左 | 26.658 | 10 | −2.105 | +2.105 | −1.308 | 400.0 | [0.4,22.7,0.4,12.8] | +22.7 | +25.26 | 4.897 | 36.301 | 0.812 F | 0.0881 F | +0.212 | +1.102 |

- R 组：Σd **+1.468/+1.939/+0.224**；under **+1.47/+1.94/+0.22**；Σgn **+0.046/+0.906/−0.752**；effect **426.4/434.8/414.6**；g 三行与 README §1 表逐位相同；inside（右）**+4.5/+5.7/−16.2**；`lio_loop` **91.885/9.170/93.545**；A③ **0.522/0.682/0.653 全 FAIL**；A④ **0.1202/0.0000/0.1211**（仅 R2 PASS）。
- A 组（T-59 A 数据）：Σd **−2.019/−1.357/−2.105**；under **+2.02/+1.36/+2.11**；Σgn **−1.269/−0.466/−1.308**；effect **394.1/399.1/400.0**；inside（左）**+4.3/+31.7/+22.7**；`lio_loop` **20.083/78.583/36.301**；A③ **0.573/0.658/0.812 全 FAIL**；A④ **0.0036 P/0.1143 F/0.0881 F**。
- README/矩阵核对：§0 的 GT Δyaw、路径、under、inside、loop、A③/A④ 与上表逐值一致；§1 表 R 组逐值一致；矩阵 §20 的“6/6 正”“5/6”“R3 左 +13.6”与复算一致；提交信息 `3c7021de` 的“under 左 +2.02/+1.36/+2.11、右 +1.47/+1.94/+0.22（6/6 正）”“R3 外侧左 +13.6”“loop 91.9/9.2/93.5、A③ 全 FAIL”均与实物一致。**未发现数字错误**。
- 分析可复现：R1–R3、A1–A3 的 `update_analysis.json` 重生成均 `json_equal=True`（去 `run`），R1–R3 `update_turn.csv` `csv_equal=True`。

## 三、边界与解释

- **A 组来源**：A1–A3 是 T-59（`fac42b23`）证据，运行时间 2026-12-08 19:32–19:44；R1–R3 为 20:29–20:36；同代际 `a8a8e75b…`、同场景/起点/限幅，但**非同轮交替**，T-60 README 未明文（只在 g 列写“见 T-59”），订正 C2。A 的 Σgn/effect/A③/A④ 取自 T-59 console/README，A 的 g/inside 由 T-59 A `update_probe` 复算，不是 T-59 README 直接给出。
- **6/6 的口径**：`under` 基于 Σd（应用修正），R 组 +1.47/+1.94/+0.22、A 组 +2.02/+1.36/+2.11，6/6 正成立；但 **Σgn 只有 5/6 同向**：R3 Σgn −0.752（指向转向方向/过转），与 R3 Σd +0.224（欠转）异号。即 R3 的欠转不是 GN 几何推动，而是滤波/历史侧；README 的“6/6 方向跟随”应限定为“6/6 按 Σd”，订正 C3。
- **R3 多重反例**：内侧 right −16.2、Σgn −0.752、under +0.224（弱）、T-52 口径首异常 +1.113 s（晚于 0.15 m +0.519 s）；R3 同时是全组 loop 最差（93.545 m）与 inside 唯一负值。结论“方向对称”应带 R3 弱/反向的限定。
- **内侧 vs 固定左侧**：内侧 5/6（R3 负）；左桶 `under_g_left` 也是 5/6（A 3/3 正；R2 `−g_L`=+27.3、R3 +13.6 正；R1 `g_L`=+10.4 → under_left −10.4 为反例）。因此“固定左侧几何不成立”并不比“内侧不成立”更强；README 的“而不是固定左侧”应改为“内侧与固定左侧均非稳定来源（各 5/6）”，订正 C3。R2 的左外侧 +27.3 大于内侧右 +5.7，R1 左外侧 −10.4，“内侧”也不是量级主源。
- **首异常/0.15 m 口径**：T-54 分析器的 `first_post_abnormal`（post_err>0.5°）与 T-52 审计（总 yaw 误差>0.5°、2 帧）不同：R1/R2 两者同刻（+0.169/+0.264），R3 T-54 为 +0.227 s、T-52 为 +1.113 s；0.15 m 只能由 T-52 审计给出。卡片验收 2 的“首异常/0.15 m”应采用 T-52 口径并在证据中写明；L1 上表值属复核侧复算，T-60 责任人应复现/落证（C1）。
- **A③/A④ 语义**：A③ 是 smoke 的 `drift`（GT/仿真回环，≤0.5 m），不是 LIO `lio_loop`；“整段仍发散”依据是 `lio_loop` 91.885/9.170/93.545 与 A④，不是 A③。A④ R2 0.0000 PASS 但 A③ 0.682 FAIL、loop 9.170 m，不能当稳定门；README 已写明，订正时建议把“A③=GT/仿真回环、非 LIO 指标”一句补入 C3，避免读者把 A③ FAIL 当作 LIO 质量结论。
- **Gazebo 独占**：driver 串行 R1→R2→R3；每次 exitbase 四口 TCP/UDP=0，exitclean 仅既有 rosout（PID 107024，18:51 起），无本跑派生残留；结合 T-59 A 的 19:32–19:44 与本轮 20:29–20:36 不重叠，可判独占窗成立。`run.rc=1` 是 M2 SMOKE 的 A③/A④ FAIL，`driver.rc=0` 是驱动脚本成功；二者不矛盾，建议 README 注明（C4）。
- **产品/代际**：commit 无 `.launch/.world/.yaml/install/navigation/vendored`；R 三跑 console `MODE=install` 指向 `a8a8e75b…`；T-59 A 同代际；`/tmp` 仅覆盖限幅 1.0/1.0、state/update probe、plane 0.1，T-59 A 另注入 fix=false（默认等价）；`gp.fix_a=0` 三跑实证。T-60 diag 相对 T-59 diag 只去掉 fix 注入并新增 turn180 wz 替换（其余注入同），运行时单变量成立。
- **证据卫生**：`R1–R3/roslogs/data_sha256.txt` 各 10 项 `sha256sum -c` 全通过；`code_ref.txt` 4 个 blob（diag/run/ab/analyzer）与 `git rev-parse 3c7021de:…`、工作树 `git hash-object` 全部相等；`205bf9a3` 仅 4 份 code_ref；`run8_diag/scan.log` 最后入仓 `946b7e7a`，工作区修改时间 2026-12-08 12:07（早于 20:29 跑次与 12-09 提交），不在两提交中。矩阵 §20 “未动”宜写成“未入提交（工作区既有修改早于本卡）”，T-59 §19 同款表述，非阻断（C4）。

## 四、订正清单（FAIL→PASS 所需）

**C1（必须，验收 2）**：在 `evidence_reverse_turn/README.md` §1/§2 与矩阵 §20 增补 R1–R3 的“首异常（T-52 审计口径：总 yaw 误差 >0.5° 连续 2 帧）”与“0.15 m（位置误差 >0.15 m 连续 5 帧）”时刻，并与 T-59 A1–A3 同口径对照；写明 T-52 与 T-54 `first_post_abnormal` 的口径差异及 R3 首异常 +1.113 s 晚于 0.15 m +0.519 s。可沿用 `scripts/verify/lio_t52_turn_frames.py` 对 R1–R3、A1–A3 原始 `odom/gt/imu/cmd` 离线复算，把摘要（或 `turn_frames.json` 的关键字段）入证据目录；无需重跑仿真。

**C2（必须，验收 2/来源）**：在 README §1 表注明 A1–A3 为 T-59 A 数据（2026-12-08 19:32–19:44，`fac42b23` 绑定），与 R1–R3（20:29–20:36）**非同轮交替**，同代际/场景/起点/限幅；补 A 组逐跑 Σgn（−1.269/−0.466/−1.308）与 GT 1 s Δyaw（+25.53/+25.53/+25.26°）入对照表；注明 A 的 g/inside 由 T-59 A `update_probe` 复算，A③/A④ 取自 T-59 console，均非本轮重跑。

**C3（建议，结论边界）**：(1) “6/6 方向跟随”限定为“6/6 按 Σd；Σgn 5/6（R3 −0.752 反向），R3 欠转非 GN 几何推动”；(2) “固定左侧几何不成立”改为“内侧与固定左侧均非稳定来源（各 5/6；R3 内侧负、R1 左侧 −10.4）”，避免把“固定左侧”写得比“内侧”更被否证；(3) 补一句“A③=GT/仿真回环判据，非 LIO 指标；仍发散依据为 lio_loop 与 A④”；(4) R3 “主要由外侧左推动”宜写为“左 +13.6 与右 −16.2 近抵消，净 +0.22”。

**C4（可选，卫生表述）**：矩阵 §20“`run8_diag/scan.log` 未动”改为“未入提交（工作区既有修改早于本卡）”；README 注明 `run.rc=1` 为 M2 SMOKE A③/A④ FAIL、`driver.rc=0` 为驱动成功。

C1/C2（及 C3 文字）完成后由同一责任人做**文档/证据订正 commit**（不改代码、不重跑、不重建代际），L1 复核该订正即可闭合；当前主结论与全部数字不需要改动。

## 五、残余风险

1. **验收 2 未闭合是本轮唯一阻断项**；主结论（方向翻转、内侧 5/6、R3 反例）不被推翻，但卡片不能以现状收口。
2. A 组为跨卡（T-59）非同轮数据，n=3；虽同代际/场景/当日，环境/热漂/时段差异未随机化；A 组只用 A 三跑，不用 B。
3. R3 在 Σgn、inside、首异常、loop 上均异常；“6/6”是符号口径，R3 的 +0.22 很弱，方向对称结论的强度受限于 5 强 + 1 弱。
4. 内侧与固定左侧各 5/6，n=3 不足以区分二者；“地图/历史滞后或旋转欠补偿”仍是假设，速率标定（0.6 vs 0.3）或几何桶观测须另行裁定。
5. 首异常/0.15 m 依赖 T-52 审计的固定预运动对齐与阈值（0.5°/2 帧、0.15 m/5 帧）；R3 的 T-54/T-52 口径差异大，订正时必须写明口径；L1 上表值为复核侧复算，责任人应复现并落证。
6. A③ 是 smoke 的 GT/仿真回环判据，不是 LIO `lio_loop`；A④ 不作稳定门；二者不可互换。
7. `run.rc=1`（M2 SMOKE FAIL）与 `driver.rc=0` 并存的表述风险；非基础设施失败。
8. L1 未重跑仿真/未重建代际，数值结论来自已提交原始数据的离线复算；目标环境证据即三跑原件本身。

## 六、命令摘录

```bash
git rev-parse 3c7021de 3c7021de^ 205bf9a3 2db0e907          # 3c7021de…269 父 2db0e907… / 205bf9a3… / 2db0e907…
git show 3c7021de --stat --numstat                           # 97 files, +80930；matrix 13 行＋证据＋3 脚本
git show 3c7021de --name-status | grep -Ei 'launch|world|yaml|install|navigation|vendored'   # 空
git show 205bf9a3 --name-status                              # 仅 4 份 code_ref.txt
git rev-parse 3c7021de:scripts/verify/lio_t60_reverse_diag.sh …   # 0a0f6448…/a496e56d…/312ca64c…/c17bf7fc…
git hash-object scripts/verify/lio_t60_reverse_{diag,run,ab}.sh scripts/verify/lio_t54_update_analysis.py
git branch -r --contains 3c7021de; git rev-list --count origin/main..HEAD   # 空；36
git log -1 --format='%h %ad %s' -- note/…/evidence_scan_obs/run8_diag/scan.log   # 946b7e7a，2026-12-08 05:26
(cd note/…/evidence_reverse_turn/Rn && sha256sum -c roslogs/data_sha256.txt)      # R1–R3 各 10/10 通过
python3 scripts/verify/lio_t54_update_analysis.py --run …/Rn --out /tmp/l1_t60_ana/Rn   # R1–R3 json/csv 与提交件相等
python3 scripts/verify/lio_t52_turn_frames.py --run …/Rn --out /tmp/l1_t60_audit/Rn     # 首异常/0.15 m（T-52 口径）
python3 - <<'PY'  # Ry(15°) 复算 onset/Σd/Σgn/effect/bin_acc_g、GT Δyaw/路径、under/inside
PY
grep -h 'SMOKE_LIO\|SMOKE drift\|A③\|A④' Rn/console.out       # loop/fly 与 A③/A④ 原文
```

本报告为本轮唯一仓内新增文件；除本文件外未改任何文件，未 `git add/commit/push`。