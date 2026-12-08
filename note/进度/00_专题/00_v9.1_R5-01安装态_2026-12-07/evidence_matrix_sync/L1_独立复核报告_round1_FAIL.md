# T-20261209-03 独立 L1 复核报告（R5-01 出口评估与结果矩阵同步 T-45/T-52～T-58）

- 复核人：独立 L1 复核 session（未参与本卡施工；施工方 `qoder`）
- 时间：2026-12-09
- 被审提交：**79503fe3**（完整哈希 `79503fe38ea10b73c87e1a238ebfdc33d9a79938`）
- 复核对象（docs-only，2 文件）：
  - `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md`
  - `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md`
- 任务卡：`.ai/tasks/T-20261209-03.md`（基线 `072aa9b1`，代次 1）
- **结论：FAIL**。仅 1 类历史代际归属错误（3 处文本，见 §5 订正清单 C1–C3）；新代际 PASS 绑定、T-52～T-58 读数、出口判定与边界均通过。

## 1. 四条验收

| # | 验收标准 | 结果 | 依据 |
| --- | --- | --- | --- |
| 1 | 出口评估 SCAN 取消行为 PASS（§1 成功项与 §2 换代待裁行），绑定 `05f0d710`/`983aa134`/`a4b492b6` 与 GT 前置/归零/停稳读数，与矩阵 §8 T-45 行一致 | **PASS（新代际部分）**；同段旧代际归属错误见 C1 | `R5-01_EXIT_ASSESSMENT.md:18`（§1 成功项）、`:32`（§2 换代待裁行）、`:63`（§4 T-45）与 `R5-01_RESULT_MATRIX.md:153`（§8 T-45 行）逐值一致：代际 `05f0d710…`、identity `983aa134…`、提交 `a4b492b6`；GT 前置 **0.2713/0.2505 m**、归零 **0.101/0.101 s**、停稳 **0.0/0.0 m**；`00_v9.1_SCAN取消修正_2026-12-08/README.md` §0/§4、`generation_identity.txt`（build_key=05f0d710…、identity=983aa134…）、`git log -1 a4b492b6`（feat(T-20261208-45)） |
| 2 | 出口评估 LIO 行与 §4 含 T-52～T-57 关键读数（首异常 0.145–0.232 s 且更新侧、time 清零约 29%、corr 0.941/58%、阈值 0.05 更差），并含 T-58 门控分解 | **PASS** | `R5-01_EXIT_ASSESSMENT.md:29`（§2 LIO 行）、`:63–70`（§4）；`R5-01_RESULT_MATRIX.md:114`（LIO 主行）。逐项读数对账见 §2，全部一致 |
| 3 | 矩阵 SCAN 取消主行（约 118 行）状态 PASS 且与 §8 一致，旧代际 FAIL 仅作历史保留；LIO 主行登记 T-52～T-58 | **FAIL** | 主行 `RESULT_MATRIX.md:118` 状态为 **PASS**、新代际读数与 §8 T-45 行一致；LIO 主行 `:114` 已登记 T-52～T-58。但 118 行把「旧代际 `1c678d77…`」与「warmup 两跑 still_disp 0.5097/0.015 m」绑定，与 §8 T-43 行（`1c678d77…` warmup **三跑** 0.0746/0.1656/0.6605 m）冲突；该两跑原件实为旧一代际 `2d8b2700…`（证据见 §2 末行与 C1）。旧 FAIL 以历史方式保留本身符合复核口径，仅代际归属错误 |
| 4 | 只改两份文档，不改判据/阈值/生产件；docs/lint 无新增红（已知基线 docs `04 段数 548≠537` rc=9、lint rc=5） | **PASS** | `git show 79503fe3 --stat/--numstat`：仅 2 文件、+13/−4（EXIT_ASSESSMENT +11/−2、RESULT_MATRIX +2/−2），无代码/launch/yaml；`compile_notes.py --check` → `[fail] 04 段数 548 ≠ 期望 537`，rc=9（与已知基线一致）；`lint_notes.py` rc=5（既有：断链 39/空件 0）；本卡两文件无断链、无空件；矩阵「戳失真」为卡前既有（见 §4） |

## 2. 数字对账（对照矩阵 §8/§12–§18 与证据目录）

| 项 | 本卡文本读数 | 证据读数 | 结果 |
| --- | --- | --- | --- |
| T-45 新代际 | 代际 `05f0d710…`/identity `983aa134…`、提交 `a4b492b6`；GT 前置 0.2713/0.2505 m、归零 0.101/0.101 s、停稳 0.0/0.0 m；阈值 5 s/0.01 m 未改 | `00_v9.1_SCAN取消修正_2026-12-08/README.md` §0/§4 同值；`generation_identity.txt`；`git log -1 a4b492b6` | 一致 |
| T-52 首异常 | GT 转起后 **0.145–0.232 s**（六跑 0.145/0.149/0.163/0.175/0.225/0.232）；yaw −0.54..−1.01°、位置 0.051–0.094 m；最早直接证据在扫描-地图更新侧，IMU/deskew/丢帧/饥饿/状态先兆均排除 | `evidence_lio_turnwindow/README.md` §0/§2 表、`input_vs_update_6runs.json` | 一致 |
| T-53 2.4 m | 首秒亏损放大 3.6–5.6×；首异常 +0.085..+0.179 s；地图/历史混杂仅证敏感 | `evidence_lio_turnwindow/shift24/README.md` §0/§3（−6.02/−11.21/−15.73° vs −1.69/−2.83/−2.31°） | 一致 |
| T-54 pre/post | pre 随 IMU（复演 ≤0.22°/扫描）；首秒 Σd_yaw **−2.92°**；effect ~400、残差 ~0.05 m | `evidence_update_probe/README.md` §0/§3（转窗逐扫描 −0.02..−0.22°，Σd −2.92°，effect 均值 400、残差 0.050 m） | 一致 |
| T-55 time 清零 | Σd −2.92→**−2.06°（约 29%）**；lio_loop 54.195 m、A④ 0.3112；整段更差、非修复 | `evidence_lio_turnwindow/t55_snap/README.md` §0/§2（+0.86°≈29%；54.195 m；0.3112） | 一致（矩阵主行「A④ 31%」为 0.3112 的约数） |
| T-56 对应面 GN | corr **0.941**、同号 **23/24**、Σgn 占 **58%（首秒 73%）** | `evidence_lio_turnwindow/t56_4p85/README.md` §0（−2.799/−4.846=58%；首秒 −1.688/−2.325=73%） | 一致 |
| T-57 阈值 0.05 | Σd −3.36 vs −2.23（逐跑 −3.21/−3.80/−3.07 vs −1.42/−2.77/−2.51）；effect −59.8；lio_loop 均值 20.4→80.5；更差、转选项 2 | `evidence_lio_turnwindow/t57_ab/README.md` §0/§2、`ab_summary.json` | 一致 |
| T-58 门控分解 | 首秒 Σd **−3.974°**、valid **−1.705°**、stale **−2.060°**、平面拒绝若入选 **−75.4°**；stale 18.3% of effect / 18.4% of valid+stale | `evidence_gate_probe/README.md` §0/§3 表（−3.974/−1.705/−2.060/−75.4；18.3%/18.4%） | 一致 |
| 旧代际 warmup（新增文本） | 矩阵 118 行：「旧代际 `1c678d77…`：warmup 两跑 ACK 1:cancelled、still_disp 0.5097/0.015 m FAIL」；出口评估 `:18`/`:32`：「旧代际 `1c678d77…` 两跑 FAIL」 | `evidence_scan_cancel/SCAN_CANCEL.md` §4（T-20261208-15，**代际 2d8b2700…**）与 `raw_w1|w2/*.log` 路径 `x86_64/2d8b27008d63…/install` 证明该两跑在 `2d8b2700…`；`T-43 DIAG.md` §2 亦将 0.5097/0.015 列为「原 warmup」旧证据；`1c678d77…` 的 warmup 为 §8 T-43 **三跑** 0.0746/0.1656/0.6605 m | **不一致（代际归属错误）**：数值本身与原件一致，但 `1c678d77…` 的绑定错误 |

## 3. 出口判定与边界

- **出口判定**：两份文档均保留「R5-01 未达正式出口」（`EXIT_ASSESSMENT.md:5/71`、`RESULT_MATRIX.md:108/170/182`），未出现「已解决」；T-58 修复仅为提案、须裁定，T-45 正式换代须另裁，均与卡目标一致。
- **未被顺手改的阻塞**：SCAN 正常（FAIL）、SCAN 障碍（INVALID）、P4 HDL（NOT_RUN/发散）、独立多层（NOT_RUN）等行在 `git show 79503fe3` 中无改动；§1 矩阵 57/2/2 未变。
- **旧 FAIL 原件**：`evidence_scan_cancel/`（含 `SCAN_CANCEL.md`、`raw_w1/w2`、`warmup_w1/w2.out`）与 §8 T-43 行均未被本提交修改，原件保留。
- **只 commit 不 push**：`origin/main`=`efbedacc…`；`git status -sb` 显示 `main...origin/main [领先 24]`；`git branch -r --contains 79503fe3` 为空、无 tag 包含；reflog 末条为本提交。无 push 证据，提交仅本地。
- **工作区**：除复核前既有的 `evidence_scan_obs/run8_diag/scan.log` 修改外，无其他改动（本报告为复核新建的唯一文件，未提交）。

## 4. 残余风险

1. `R5-01_RESULT_MATRIX.md` 文内「最新更新时间：2026-12-08」早于其末次提交日 2026-12-09——该戳失真在卡前（71ee161e 已提交矩阵）即存在，非本卡新增；lint 的「戳失真」不参与退出码（rc 仅由断链/空件决定），建议随订正一并更新戳日期。
2. 卡片验收原文「旧 FAIL 措辞不再残留」与主理人复核口径「旧代际 FAIL 仅作历史保留」存在措辞张力；实现按后者保留历史，已在状态列明确 PASS，不把 FAIL 当现状——按复核口径可接受。
3. 被审提交信息（commit message）也含「旧代际 1c678d77… 两跑 FAIL 原件保留」的同款表述；因提交哈希已绑定且不得改写历史，只在前述文档订正中更正即可，不建议 amend。
4. 本次复核为文档/证据对账，未复算原始轨迹数据（引用的 L1 报告与证据目录为其上游凭证）；T-52～T-58 均为单跑/小样本诊断，结论方向一致但样本量小（原卡已登记）。

## 5. 订正清单（FAIL）

- **C1（阻塞）**：`R5-01_RESULT_MATRIX.md:118` 旧代际句拆分代际归属，例如改为：「旧代际：`2d8b2700…` warmup 两跑 ACK `1:cancelled`、still_disp 0.5097/0.015 m FAIL（T-18，`evidence_scan_cancel/SCAN_CANCEL.md`）；`1c678d77…` warmup 三跑 0.0746/0.1656/0.6605 m FAIL（§8 T-43）」。
- **C2（阻塞）**：`R5-01_EXIT_ASSESSMENT.md:18` 将「旧代际 `1c678d77…` 两跑 FAIL 原件保留」改为按 C1 同口径拆分（两跑属 `2d8b2700…`；`1c678d77…` 引 §8 T-43 三跑）。
- **C3（阻塞）**：`R5-01_EXIT_ASSESSMENT.md:32`（§2 SCAN 取消换代行）同 C2 订正。
- **C4（非阻塞）**：`R5-01_EXIT_ASSESSMENT.md:63` 的「旧代际 `1c678d77…` FAIL 原件保留」本身属实（T-43 三跑 FAIL），建议补「三跑」与 §8 引用以消歧；`R5-01_RESULT_MATRIX.md` 戳日期建议随订正更新为 2026-12-09。
- 订正只动上述文本，**不得**改动新代际 PASS 读数、T-52～T-58 读数、出口判定与其余阻塞行。

## 6. 命令摘录

```text
git rev-parse 79503fe3
  → 79503fe38ea10b73c87e1a238ebfdc33d9a79938
git show 79503fe3 --stat / --numstat
  → 2 files changed, 13 insertions(+), 4 deletions(-)
    EXIT_ASSESSMENT.md +11/−2；RESULT_MATRIX.md +2/−2
git show 79503fe3 --name-only
  → 仅 R5-01_EXIT_ASSESSMENT.md、R5-01_RESULT_MATRIX.md
git branch -r --contains 79503fe3   → （空）
git rev-list --count origin/main..HEAD → 24（origin/main=efbedacc）
git status -sb → ## main...origin/main [领先 24]
python3 -B scripts/ops/compile_notes.py --check → [fail] 04 段数 548 ≠ 期望 537；rc=9
python3 -B scripts/ops/lint_notes.py → rc=5（断链 39/孤儿 425/戳失真 23/空件 0/同名 9 组）
grep -ho "x86_64/[0-9a-f]{64}/install" note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_scan_cancel/raw_w1/*.log
  → x86_64/2d8b27008d63…/install（旧 warmup 两跑实为 2d8b2700 代际）
git log -1 --format='%H %ad %s' --date=short 68402a3d → 2026-12-08 cancel warmup 两跑（04:53）
git log -1 --format='%H %ad %s' --date=short 283e9678 → 2026-12-08 1c678d77 安装态矩阵（09:30，晚于 warmup）
git log -1 a4b492b6 / 57853066 / 5255055d / 0fdc3fb1 / c6620317 / 45244abe / 1955bb44 / d62fc541 / 71ee161e
  → 均存在且与本卡所引卡号/用途匹配
```