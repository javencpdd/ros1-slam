# T-20261208-52 独立 L1 复核报告（二轮）

- 复核单元：`T-20261208-52` Stage A 转动后最早持续漂移环节定位与点云补录
- 会话：L1 独立复核会话（二轮）（2026-12-08 21:22–21:55 CST，只读，非施工者）
- 复核者：独立 L1 复核者（Qoder；未参与本卡施工）
- 被审提交：`ede53320c7a8b67f2870d8044292988b029ae47a`（"docs(T-20261208-52): 按 L1 首轮订正 8 项：数值口径、LIO 复现主证、T52 日志去忽略归档与 code_ref"，2026-12-08 21:31:09 +0800）；归档提交 `b543d55d354a2bacc8b5fc53aca9b7e8bdfcf555`（"docs(T-20261208-52): 归档 L1 首轮 FAIL 报告（round1）"，21:31:14 +0800）
- 父提交：`530887b6dff8baaae8816d7543b0d512fa22b3d8`（首轮被审）；基线 `3b81e7f1`
- 仓态：`main` 领先 `origin/main`（`8bd94d2a`）7 个提交，未 push；工作区唯一未暂存改动 `evidence_scan_obs/run8_diag/scan.log`（本卡外）
- 日期：2026-12-08（CST）
- 临时目录：`/tmp/l1_t52_r2/`（六跑重生成件；一轮自写独立复算 `recheck.py`/`cloud_check.py` 的副本，仅把 T52 mapping 日志路径改到 `roslogs/`；读数记录）
- 唯一仓内写入：本文件
- 硬约束遵守：未重跑任何仿真；未 `git add/commit/push`；未改代码/证据/生产文件；除本文件外未落盘仓内；实质命令均以 `timeout` 包裹。

## 总评：**FAIL（窄口径；数据与证据层通过，两处元数据/路径一行订正）**

- **首轮 §9 八条：7 条完整落地并经自产读数复核；⑦ 的 code_ref 分析器 blob 锚点与验收口径（`git rev-parse ede53320^:scripts/…`）不一致（见 §6-1）**，其余 ⑦ 分项（日志入 HEAD 非忽略路径、effect 从 clone 复现、data_sha256）全部通过。
- **数据与证据层可复现**：用提交内 `scripts/verify/lio_t52_turn_frames.py` 对六个 run 重生成，`turn_frames.json`+`turn_frames.csv` **6/6 逐字节一致（12/12 文件）**，CSV 全为 LF（CR=0）；T52 `effect` 列存在且首异常帧 effect=406。
- **关键结论独立复算全部命中**：onset/最后正常/首异常/0.10/0.15 m 六跑、输入-更新分解、cmd→onset 四跑、状态首异常、云契约 462 帧/IMU 覆盖/14 处丢帧/effect 中位、坐标伪差 ψ≈120° 实测 −4.5°，均与 README §0/§2/§3 与矩阵 §12 一致；未见数值回归。
- **新增不一致 1 处**：README §6 把注册重试记在 `runT52_A/probe.log`，实物在 `runT52_A/cloud/probe.log`（见 §6-2）。
- 因上述两处（均为一行订正、不涉数值与证据本体），本轮判 **FAIL（窄口径）**；订正后无需重跑仿真，可直接三审复核两行即收口。核心结论方向不被推翻。

## 1. 改动面、边界与仓态 — **PASS**

- `git diff 530887b6..b543d55d --name-status`：8 项——`R5-01_RESULT_MATRIX.md`（§12 两行）、`README.md`（§0/§1/§2/§3/§4/§5/§6）、`scripts/verify/lio_t52_turn_frames.py`（+1 行注释）、`runT52_A/roslogs/{mappingA.log,gazeboA.log,data_sha256.txt,code_ref.txt}`（新增 4 件）、`L1_独立复核报告_round1_FAIL.md`（首轮报告归档）。`git show --stat ede53320` 8 文件 +1755/−16；`git show --stat b543d55d` 为纯改名（0 增删）。
- `runT52_A/logs/` 已不存在（工作区 `ls` 无此目录；`git ls-tree b543d55d` 亦无 `logs/` 条目）；新 `roslogs/` 未被忽略：`git check-ignore -v` 两日志均无命中（exit 1），`.gitignore` 的 `logs/` 规则不再覆盖。HEAD 中 `roslogs/` 仅数据日志与两个说明 txt，无 launch/smoke/diff 代码副本。
- `evidence_lio_turnwindow/` 在 HEAD 无 `*.launch/*.sh/*.py/smoke/diff` 代码副本（`git ls-tree -r | grep` 零命中）；临时件按 note 纪律只记 sha（`code_ref.txt`）。
- `evidence_scan_obs/run8_diag/scan.log`：自 `946b7e7a` 起为既有跟踪文件，`3b81e7f1..b543d55d` 对其零 diff；工作区改动仍未暂存，未入本卡两个提交。
- `git diff 3b81e7f1..b543d55d --name-status`：全部落在 `note/…/R5-01_…/`（turnwindow 证据、矩阵 §12）与 `scripts/verify/`（T-52 三脚本，首轮已审）；无生产 launch/yaml/URDF/插件/vendored 改动。
- 两处新增 roslogs 日志与首轮记录同源：`sha256(mappingA.log)=bd761909…`、`sha256(gazeboA.log)=17cb168b…`、`sha256(console.out)=60f597d9…`，与 `data_sha256.txt` 三行逐一相等。

## 2. 首轮 §9 八条逐条核验 — **7 条完整落地；⑦ 一项分项不符**

| # | 要求 | 订正后位置 | 自产核验 | 判 |
|---|---|---|---|---|
| 1 | 位置 0.051–0.079 → 0.051–0.094 | README §0 L12；矩阵 §12 | 六跑首异常帧 norm 0.0613/0.0697/0.0556/0.0755/0.0788/0.0938（B1 0.0938） | ✓ |
| 2 | effect 393–416 → 393–408 | README §0 L15、§4 L89；矩阵 | 首异常帧 effect 394/408/393/406；416 为 T52 最后正常帧 | ✓ |
| 3 | 0.15 m 时差：首异常→0.15 m 0.42–1.30 s；最后正常→0.15 m 0.51–1.39 s | README §2 L40；矩阵 | 首异常→0.15 m 0.694/0.704/1.304/0.921/0.497/0.419 → 0.419–1.304；最后正常→0.15 m 0.797/0.800/1.394/1.014/0.601/0.506 → 0.506–1.394 | ✓ |
| 4 | +1..+3 六跑 −1.94..+2.45 | README §2 L62 | LIO−gyro +0.16/−1.42/−0.28/−0.23/+2.45/−1.94 | ✓ |
| 5 | cmd→onset 改“B/T52 四跑” | README §2 L60 | B1 −0.002、B2 +0.060、B3 −0.001、T52 −0.011；两对照无 IMU 样本（null） | ✓ |
| 6 | T52 复现主证 `SMOKE_LIO lio_loop=94.851 gt_loop=0.712 lio_gt_delta=94.139`；A③ drift 标明 GT 回环 | README §3 L78；矩阵 | `console.out` L38 逐字命中（另 samples=248）；L39 `SMOKE drift=0.712 gt_drift=0.712`；L70/L72 `SUMMARY pass=9 fail=2`/`M2 SMOKE: FAIL` | ✓ |
| 7 | T52 日志入 HEAD 非忽略路径；effect 可从 clone 复现；code_ref blob=ede53320^；data_sha256 一致 | `runT52_A/roslogs/` | 日志入 HEAD/非忽略 ✓；T52 audit 从 roslogs 重生成逐字节一致 ✓；data_sha256 3/3 ✓；code_ref：diag 24020744、probe 1f2f2d05 与 `ede53320^` 一致，**analyzer 为 0679b12b（57853066）≠ 98606a0e（ede53320^）** | **✗（analyzer 一行）** |
| 8 | README §6 登记两对照 align_n=1/2 与 ~0.25° 偏移不确定度 | README §6 | 两对照 `yaw_offset_deg=0.1664/−0.0826`（差 0.249°）、`align_n=1/2`；B/T52 `align_n=17/19/18` | ✓ |

§10 建议 1–5、7、8 的采纳与实物一致：①§2 改“0.145..0.232”；②“六跑该帧均已含 0.05–0.13 s 转动（yaw −0.09..−0.41°）”；③“438/462 帧有对应 `/Odometry`（前 24 帧早于 LIO 启动）、匹配帧最大 5.5 ms”；④矩阵改“t_min/t_max 中位 0.019/0.082 s”；⑤§5 增“必须带 `--mapping-log`…”注释；⑦坐标措辞改“实测…−4.5°（解析简式随姿态而异，不作通式）”；⑧补 `probe.log` 重试说明（路径有误，见 §6-2）。⑥未参数化、仅脚本注释“跨日日志需改这两处”，与本轮 diff 一致。

## 3. 六跑可复现性 — **PASS（6/6，12/12 文件逐字节一致）**

重生成命令（均 `timeout` 包裹；工作树=HEAD b543d55d，仅 scan.log 未暂存）：

```text
python3 scripts/verify/lio_t52_turn_frames.py --run evidence_lio_armB/runB{1,2,3} --out /tmp/l1_t52_r2/B{1,2,3} \
  --mapping-log evidence_lio_turnwindow/B{1,2,3}/mappingA.log \
  --align-json evidence_lio_straight/B_runB{1,2,3}_est_gt_align.json
python3 scripts/verify/lio_t52_turn_frames.py --run evidence_lio_turnwindow/runT52_A --out /tmp/l1_t52_r2/T52 \
  --mapping-log evidence_lio_turnwindow/runT52_A/roslogs/mappingA.log
python3 scripts/verify/lio_t52_turn_frames.py --run evidence_lio_turn/run{1_default,2_slow} --out /tmp/l1_t52_r2/run{1_default,2_slow}
```

| 跑 | JSON | CSV | CSV 行尾 |
|---|---|---|---|
| B1 / B2 / B3 | IDENTICAL | IDENTICAL | CR=0，LF=37/37/36 |
| runT52_A | IDENTICAL | IDENTICAL | CR=0，LF=36 |
| ctrl 0.6 / ctrl 0.3 | IDENTICAL | IDENTICAL | CR=0，LF=30/37 |

- `align_check_vs_t51`：B1–B3 均 `d_yaw=0.0, d_t=[0,0,0]`；T52/两对照 `null`（未传 `--align-json`），符合预期。
- T52 `effect` 列：CSV/JSON 均存在；首异常帧（stamp 27.139119995）effect=**406**、norm 0.0556。全页另有一帧（stamp 29.042110001）无 effect 值（mapping 日志无对应行，CSV 该格为空）；重生成逐字节复现，属数据属性而非复现缺陷。
- 两对照的 CSV 亦有 `effect` 列（全空，`effect_turn=null`），符合“无 mapping 日志”的输入条件。

## 4. 关键结论独立复算（自写实现，不复用施工代码）— **逐值命中**

方法同一轮：GT base→rslidar 取 `tf_static`（t=(0,0,0.34)、pitch 15°），运动前窗 `[out−2.0, out−0.1]` 一次 yaw+平移对齐，LIO 航向先左乘 `Ry(15°)`，onset=GT yaw rate>0.05 连续 2 帧，首异常=锚定 `[onset−0.8, onset−0.3]` 的 |yaw err|>0.5° 连续 2 帧，位置 0.10/0.15 m 用连续 5 帧。

| 跑 | onset(0.05) | 最后正常 dt/yaw°/resid° | 首异常 dt/yaw°/resid°/effect/norm m | 0.10 m | 0.15 m |
|---|---:|---|---|---:|---:|
| B1 | 26.843 | +0.129 / −0.3886 / −0.0798 | +0.232 / −1.0072 / −0.5720 / 394 / 0.0938 | +0.629 | +0.926 |
| B2 | 27.004 | +0.049 / −0.1783 / −0.1134 | +0.145 / −0.5886 / −0.4005 / 408 / 0.0613 | +0.455 | +0.849 |
| B3 | 26.141 | +0.073 / −0.3433 / −0.1911 | +0.163 / −0.7568 / −0.3662 / 393 / 0.0697 | +0.965 | +1.467 |
| T52 | 26.990 | +0.056 / −0.3212 / −0.2171 | +0.149 / −0.6408 / −0.2418 / 406 / 0.0556 | +0.551 | +1.070 |
| ctrl0.6 | 28.227 | +0.121 / −0.4082 / +0.0230 | +0.225 / −0.6890 / −0.1537 / — / 0.0755 | +0.319 | +0.722 |
| ctrl0.3 | 25.013 | +0.088 / −0.0904 / −0.2041 | +0.175 / −0.5403 / −0.3371 / — / 0.0788 | +0.286 | +0.594 |

- 输入 vs 更新（自产）：onset..+1 的 LIO−gyro −1.687/−2.833/−2.307/−3.617/−3.042/−2.690 ⇒ **−1.69..−3.62°**；同窗 gyro−GT 绝对值 ≤0.169（≤0.22 成立）。+1..+3 的 LIO−gyro +0.162/−1.422/−0.279/−0.233/+2.447/−1.944 ⇒ **−1.94..+2.45°**。cmd→onset 仅 B/T52 有值（−0.011..+0.060），两对照 null。与 `input_vs_update_6runs.json` 一致（唯一 0.014° 差见 §7-5）。
- 云契约（自产）：cloud 462 行 / imu 9544 / odom 438；`time` 462/462 非零；t_min 中位 0.0189（0.0002–0.0322）、t_max 中位 0.0818（0.0701–0.0996）；header 间隔中位 0.1010；`end_calc−下一 hdr` 中位 −0.0185（−0.1453..+0.0232）；`end_calc` 与 `/Odometry` 匹配 438/462（前 24 帧 hdr 0.132–2.701 s，早于 LIO 首帧 2.878 s），匹配帧中位 0.0000 s、最大 **5.5 ms**；header 间隔 >0.15 s **14 处**（0.190–0.226，下一 hdr 含 28.848），转向窗内唯一一处 28.657→28.848（0.191 s），晚于首异常 27.139 与 0.15 m 28.060；LIO 侧同窗亦缺 1 帧（28.742→28.932，0.19 s）。
- IMU 覆盖：每扫描 `[hdr, end_calc]` 14–20 样本（中位 17，<14/>20 均 0），扫描内最大间隙 5.0 ms。
- effect（T52）：转前窗 `[turn−4, turn−0.3]` 中位 **400**、转窗 `[onset, onset+3]` 中位 **361**、最小 **228**，首异常帧 406；mapping 日志 438 行。
- 状态 dump：438 行，stamp 与 odom 逐帧相同；首持续异常（6×MAD、3 帧，dt 相对 onset）B1 +0.726/+1.028/—/+5.326/+1.740/+0.834；B2 +5.654/+2.747/—/+5.356/+1.647/+0.849；B3 +4.475/+1.063/—/+3.573/+1.667/+0.777；T52 +0.250/+1.245/—/+5.258/+1.748/+0.849 ⇒ **均不早于对应首异常帧（0.232/0.145/0.163/0.149 s）**。
- 坐标伪差：B1 在 GT yaw 110–127° 段原始 yaw 与修正值差 **+4.36..+4.59°**（原始−GT 约 −4.0..−5.0°），即“ψ≈120° 处 −4.5° 伪差”成立（T52 原始−GT −6.5..−8.4° 含累计漂移，修正幅度同为 4.3–4.7°，不影响该机理表述）。
- 4.85 m：转向指令时刻 GT 位移 4.861/4.862/4.878/4.877 m（B1/B2/B3/T52），“转向点 x≈4.85 m”成立。

## 5. 一致性（README §0–§6 ↔ 矩阵 §12 ↔ 证据）— **PASS（除 §6 两处）**

- README §0/§1/§2/§3/§4 与矩阵 §12 的 onset、首异常、effect、0.15 m 时差、IMU-更新分解、T52 补录、丢帧、S3 挂账、M2 未启动全部一致；旧文残留扫描（`0.079`、`393–416`、`0.5–1.3`、`−1.4..+2.5`、`六跑 LIO−gyro`、`runT52_A/logs`）在 README/矩阵零命中（唯一 `roslogs/mappingA.log` 为正确新路径）。
- 两解释 A/B 与最小实验（4.85 m→2.4 m 或反向转）表述清楚；缺失量（更新前状态、innovation/残差、逐点 XYZ）如实登记；S3 0.180 m 挂账、M2 四工况未启动、生产/外参/判据未改、`run8_diag` 未动，均与矩阵 §12 一致。
- deskew 对照仍限定为“天然对照、不同代际”（§6），首秒亏损 −3.04/−2.69° 与自产一致；不随转速成比例成立。
- 未发现其他与证据矛盾的数值。

## 6. 必须订正清单（逐条）

1. **`runT52_A/roslogs/code_ref.txt` 的 analyzer 行锚点改到 LF 修正版**。现为 `analyzer=scripts/verify/lio_t52_turn_frames.py commit=57853066 blob=0679b12bccfe4a097e61107b2f7ca134426cc12c`，但 `git rev-parse ede53320^:scripts/verify/lio_t52_turn_frames.py` = `98606a0edf2052801906a82b5bfb6611a68028d7`（530887b6 的 `lineterminator='\n'` 修正；HEAD 为 `ce9492ce…`，仅多本轮注释）。该版差异正是“CSV 提交版逐字节可复现”：0679b12b 用默认 CRLF，无法复现提交内 LF CSV。建议改为 `commit=530887b6 blob=98606a0edf2052801906a82b5bfb6611a68028d7`（或双记并注明 57853066 版为 CRLF）。diag/probe 两行与 `ede53320^` 一致，无需改。
2. **README §6 的 probe 日志路径订正**：现写“`runT52_A/probe.log` 顶部有启动早于 master 的注册重试（11313）……”，实物该重试在 `runT52_A/cloud/probe.log` 第 1 行；`runT52_A/probe.log` 仅 2 行（`shutdown request…`/`probe done…`）。建议改为 `runT52_A/cloud/probe.log`。

## 7. 非阻断备注（不影响数据层结论）

1. README §5 首行注释仍写“`--mapping-log` 可选”，与下一行新增“必须带…才是提交版（effect 列）”同块相抵；建议把“可选”改为“见下行口径”。
2. §0/矩阵“位置仍只有 0.051–0.094 m”的下界 0.051 实为 T52 最后正常帧的 norm（0.0510）；六跑首异常帧实测 0.0556–0.0938。该文字系首轮 §9① 指定口径，本轮照单落地，非施工新增。
3. “effect 393–408”只覆盖 B1/B2/B3/T52 四跑（两对照无 mapping 日志、该列空），句子未注明“四跑”，与 §2 表的精确列示无冲突。
4. T52 audit 有一帧（stamp 29.042110001）无 effect 键/CSV 空值（mapping 日志无对应行），重生成逐字节一致，不影响首异常帧 406。
5. `input_vs_update_6runs.json` 的 ctrl0.6 cmd→onset `gt=−0.05`，我独立复算 −0.064（差 0.014°）；该窗约 2 ms 且 onset（28.227）早于 turn_cmd（28.229），属插值端点差，不涉任何结论（gyro 项两对照本为 null）。
6. README §4 第 1 条保留取整“onset+0.15..0.23 s”，与 §0 精确值“+0.145..0.232 s”并存，非矛盾。
7. A③“drift 取自 `/sim/odom_gt`”的脚本原件（`/tmp/m2_smoke_t52.sh`）本机已清，二轮无法直接重验；`console.out` L31–32 佐证 `/sim/odom_gt` 为 GT 话题，L38 `SMOKE_LIO` 本行为独立可验，code_ref 已固化源件 sha（`source_m2_smoke_sha256=590427…`）。如需长期可核，可把“A③ 行号”一并写入 code_ref。
8. 首轮报告归档为纯改名（ede53320 新增 173 行，b543d55d 改名 0 增删），内容与本轮所据件一致。

## 8. 结论

- **总评 FAIL（窄口径）**。首轮 §9 的 8 条中 7 条完整落地，⑦ 的“日志入 HEAD/e带 effect 复现/data_sha256”三分项通过，仅 code_ref 的 analyzer blob 锚点与 `ede53320^` 不一致（订正 1）；另有 README §6 probe 日志路径一处新增不一致（订正 2）。两者均为一行文字订正，不改变任何数值、证据或结论，订正后可直接三审（只需核对两行；六跑重生成命令已在本报告 §3 给出）。
- **数据与证据层结论**：核心结论——“最早有直接证据的异常在扫描更新侧（IEKF measurement update），IMU 预测输入、deskew、丢帧、匹配饥饿、状态先兆均可排除或更晚；A/B 两解释待最小实验”——未超出证据，方向与量级成立；本卡结论不因上述两处订正而变。
- **本卡暂不可作为 L1 收口**（待 §6 两条订正）；S3 0.180 m 挂账、M2 未启动、生产参数/外参/判据未改、`run8_diag/scan.log` 未入提交，均保持。

## 9. 命令摘要（全部只读；实质命令均 `timeout` 包裹）

- `git diff 530887b6..b543d55d --name-status`；`git diff 3b81e7f1..b543d55d --name-status`；`git show --stat ede53320 b543d55d`；`git rev-parse <commit>:scripts/verify/lio_t52_*.{sh,py}`（57853066/530887b6/ede53320/b543d55d 四档）；`git ls-tree -r b543d55d --name-only -- <evidence_dir>`；`git check-ignore -v runT52_A/roslogs/{mappingA,gazeboA}.log`；`git ls-files | grep run8_diag`；`git log --oneline -- runT52_A/{probe.log,cloud/probe.log}`；`git status -sb`。
- 复现：`python3 scripts/verify/lio_t52_turn_frames.py` ×6（B1–B3 带 evidence mapping + T51 align；T52 带 `roslogs/mappingA.log`；两对照不带）；`cmp` 12 文件 6/6 IDENTICAL；`sha256sum` 核 `data_sha256.txt` 3/3。
- 独立复算：`python3 /tmp/l1_t52_r2/recheck.py`（六跑逐帧、窗口积分、effect、state）；`python3 /tmp/l1_t52_r2/cloud_check.py`（462 帧云契约、IMU 覆盖、丢帧、end_calc/odom、effect 窗口）；内联 python（坐标 120° 样例、0.15 m 逐跑差、438/462 匹配帧最大 5.5 ms、4.85 m、CSV 行尾/effect 行）。
- 读取：`evidence_lio_turnwindow/{README.md,B1|B2|B3/*,runT52_A/**,ctrl_*/*,input_vs_update_6runs.json,L1_独立复核报告_round1_FAIL.md}`、`R5-01_RESULT_MATRIX.md` §12、`scripts/verify/lio_t52_turn_frames.py`、`runT52_A/console.out`、`roslogs/{mappingA.log,gazeboA.log,data_sha256.txt,code_ref.txt}`。

## 备注（不影响总评）

- 本报告只核验提交 `ede53320`（含归档 `b543d55d`，父 `530887b6`、基线 `3b81e7f1`）的改动面、可复现性、自产读数与文档/证据一致性；未重跑仿真、未启动 M2、未触碰容器与生产参数。
- 本轮独立复算复用一轮自写脚本（副本仅改 T52 mapping 日志路径），未复用施工方 `lio_t52_turn_frames.py` 生成核心结论读数；该脚本仅用于任务指定的逐字节复现腿。