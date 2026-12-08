# L1 独立复核报告：T-20261208-46 矩阵同步 T-43/44/45（docs-only）

> 复核单元：`qoder-l1-t46`；会话：`l1-t46-20261208`；复核者：`qoder`（独立 L1，只读复核，非施工者）。
> 被审提交：`28b710973b8a478c25a4361fc5966eae696c39df`（2026-12-08 13:25:25 +0800，HEAD，main）。
> 基线父：`1195b3ae704ef7c6f13f80d4162942e2ec02ee83`（复核区间 `1195b3ae..28b71097`）。
> 任务卡：`.ai/tasks/T-20261208-46.md`（docs-only：仅同步矩阵 §8 与 §6 行）。
> 复核日期：2026-12-08 CST。
> 临时目录：`/tmp/l1_t46/`（本回复核只读引用仓内证据；未复跑仿真，无额外落盘）。
> 唯一写入（仓内）：本报告 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/L1_REPORT_matrix_sync_t43_45.md`。其余全部只读；未 `git add/commit/push`，未触碰 `evidence_scan_obs/run8_diag/scan.log` 的未暂存追加与未跟踪目录 `00_真机录包LIO转向_2026-12-08/`。

## 0. 总评

**PASS。** 改动面、数据一致性、口径与边界、门禁旁证、提交边界、无判据改动六项全部通过；未发现需要阻碍的实质问题。仅列 3 条非阻碍的字面级观察（§4）。

## 1. 改动面（PASS）

- `git show --name-status 28b71097`：唯一改动
  `M note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md`，无其它仓内文件。
- `git diff 1195b3ae..28b71097 --stat`：`1 file changed, 14 insertions(+), 2 deletions(-)`——两处 §6 表行改写（P4 HDL、SCAN 取消）＋§8 新增 12 行（表头 2＋三行＋空行＋三条结尾 bullet），行数合理，无格式异常；文件行数 145→157，章节编号 `## 8.` 唯一、无重复。
- 工作树 `M .../evidence_scan_obs/run8_diag/scan.log`（+4 行，与 T-43 DIAG §9「被陈旧进程缓冲追加 4 行」一致）为**未暂存**，不在被审提交内；`?? 00_真机录包LIO转向_2026-12-08/` 为外部会话未跟踪目录，均未触碰。

## 2. 数据一致性（PASS，抽查 10 项逐项对齐）

上游三件证据 README 与 §8 逐项核对，并尽量回溯原始 JSON/日志：

| # | §8 矩阵表述 | 上游证据原文 | 原始件复核 |
|---|---|---|---|
| 1 | T-43 三跑 FAIL：3.607 s/0.0746 m、0.0 s/0.1656 m、0.001 s/0.6605 m | DIAG.md §2 表同值（w1/w2/w3） | `raw_w1/w2/w3/probe.json`：`FAIL, cancel_to_zero_s=3.607/0.0/0.001, still_disp_m=0.0746/0.1656/0.6605` 逐项一致 |
| 2 | T-43 `traj_id=2`（+0.62~2.17 s） | DIAG.md §4(c)：晚于取消 **0.84/0.62/2.17 s** | `raw_w*/scan.log` 三条 `received bspline traj_id=2`（ROS 18.346/18.824/20.352，duration 2.310/1.009/2.231）在位；区间 0.62–2.17 s 与 DIAG 一致 |
| 3 | T-43 取消后 SCAN 仍出 0.16–0.30 m/s、1.3–5.2 s | DIAG.md §4(c)「非零指令持续 1.3–5.2 s」；§3 各跑速度 0.16–0.30 | 一致 |
| 4 | T-43 mux 无责、探针 vx-only 锁存、LIO 漂移 0.25–0.26 m/3 s、桥回清 `cancelled` | DIAG.md §4(a)(b)(d)：三跑 LIO 位移 0.263/0.254/0.257 m、mux 逐帧配对、自解除 1.8/2.0/3.3 ms | 一致 |
| 5 | T-44 合成源：起 10 Hz/切 0 帧且源推进 50/恢复 10 Hz，PASS | README §0/§2：30 帧/2.9 s=10 Hz；切 5 s 窗 0 帧、源推进 50 帧、gate 不在节点表；恢复 10 Hz | `gate_diag.json` plumbing：start 30/2.899 s hz 10.0、cut count 0 + src_advance 50 + gate_listed false、recover 30/2.9 hz 10.0，verdict PASS |
| 6 | T-44 真实链：`/hdl_odom` 9.97 Hz（sim 钟）、attach 三态 PASS | README §0/§3：9.97 Hz（rostopic hz window 33）；起 9 帧/2.7 s、切 0 帧源推进 16、恢复 12 帧/2.5 s | `gate_diag_real.json`：start 9/2.74 s（wall hz 2.92）、cut 0/16、recover 12/2.53 s（4.35）；数值相容（见 §4-O2） |
| 7 | T-44 locloss **INVALID**（无 BT/mux、`/cmd_vel` 无消息、无 `localization_ok`、`/sim/odom_gt` 50 Hz 在） | README §4 同断 | `locloss_blockers.txt`：`/cmd_vel` no new messages；`/v8/local/localization_ok` 无发布者；`/sim/odom_gt` 50.000 Hz——逐项一致 |
| 8 | T-45 GT 前置 0.2713/0.2505 m、归零 0.101/0.101 s、停稳 0.0/0.0 m、双口径 PASS | README §4 表同值 | `raw_w1/probe.json`：gt 0.2713/lio 0.3313、0.101 s、0.0 m、legacy+new PASS；`raw_w2/probe.json`：gt 0.2505/lio 0.3171、0.101 s、0.0 m、双 PASS——逐项一致 |
| 9 | T-45 mux 八源（cancel priority 2，`/lite3/safety/cancel_cmd_vel`） | README §1：新增 cancel→`/lite3/safety/cancel_cmd_vel`（priority 2），原六源顺延 3..8 | `git show a4b492b6:navigation/platform/navigation_safety/config/cmd_vel_mux.yaml`：estop 1、**cancel 2**、…、scan_planner 8；`generation_identity.txt`：build_key `05f0d710…`、identity `983aa134…` 与 §8 一致 |
| 10 | T-45 `/scan_planner/cmd_vel` 仍 0.3 m/s 约 1–3.3 s；旧判件报红、新判件 9 项全过；legacy 假 PASS 登记 | README §0/§4（原文「约 2 s」）、§2（rc=5 对 M2/M3/M7；新 9 PASS/0 FAIL）、§5 | `mux_verifier_new.out`：M1–M8＋M3b 均 PASS、八源 1..8；1–3.3 s 系采纳 T-45 L1 O1 自产逐帧（w1 分段至 +3.29 s、w2 1.02 s），比 README「约 2 s」更精确，机制结论一致 |

另核：§8 三条记录的 L1 结论与绑定提交均属实——T-43「L1 三轮 PASS」（`L1_独立复核报告.md` 三轮结论「本轮 PASS」，被审 `b45a2f58…` 在位）；T-44「L1 PASS」（同目录 `L1_独立复核报告.md` §9 总评 PASS，被审 `637b8347…` 在位）；T-45「L1 PASS」（`L1_独立复核报告.md` §9 总评 PASS，`a4b492b6…` 在位、其复核提交 `1195b3ae` 即本提交父）。三件引用路径 `../00_v9.1_SCAN取消停止链_2026-12-08/DIAG.md`、`../00_v9.1_hdl_gate隔离_2026-12-08/README.md`、`../00_v9.1_SCAN取消修正_2026-12-08/README.md` 均实存。

## 3. 口径与边界（PASS）

- **§6 P4 HDL 行**：diff 仅替换退出条件片段——原「退出：HDL 定位稳定且 gate 可注入后跑四工况」→「退出：HDL 定位稳定后跑四工况（`hdl_gate` 已由 T-44 验证可起/切/恢复，gate 缺失项关闭：`../00_v9.1_hdl_gate隔离_2026-12-08/README.md`，locloss 读数仍 INVALID 见 §8）」。**只关 gate 缺失**（gate 可注入前置已满足），**保留 HDL 仿真定位发散**阻塞（原「阻塞为 HDL 仿真定位发散 + gate 缺失」历史叙述与退出句互补），且明确 locloss 仍 INVALID、四工况仍未跑。
- **§6 SCAN 取消行**：1c678d77 FAIL 事实原样保留（warmup 两跑 still_disp **0.5097/0.015 m**、判据 0.01、cancel1 静止仅证接线、cancel2/3 INVALID、原证据指针），仅追加「修正后新代际 `05f0d710…` 双口径 **PASS**（T-43/T-45，§8）；本行 1c678d77 事实不变，换代需另裁」——只加指针，不翻转本行判定。
- **§8 结尾**：三条 bullet 完整覆盖要求——①「本表不改变 §1 的 57/2/2=61；`05f0d710…` 不是本矩阵的在册代际，正式换代须另裁」；②「阻塞收窄为 HDL 仿真定位发散（gate 项已关）；HDL 四工况仍未跑」；③「SCAN 障碍、Stage A/LIO 维持原登记；本表不新增 PASS」。§1/§7 的 57/2/2 引用行（第 14、145 行）与基线逐字一致。
- 三态纪律：T-44 locloss 记 INVALID 未混入 PASS；T-43 判决保留 FAIL；T-45 的 PASS 限定于「warmup 双口径、新代际」，未扩写为正式出口。

## 4. 非阻碍观察（留给后继文档微调，不改变 PASS）

- **O1**：§6 P4 HDL 行前半仍含历史短语「+ `hdl_gate` 缺失（`evidence_p4_install/P4_INSTALL_ATTEMPT.md`）」，与同句尾「gate 缺失项关闭」并读略有张力；语义由退出句与 §8 bullet ②收紧，可辨。后继可加「（T-44 后已关）」半句。
- **O2**：§8「9.97 Hz sim 钟」为矩阵对 T-44 证据的精确化标注（T-44 L1 O1：9.97 Hz 无随证终端原件，按 RTF≈0.37 归一 sim 口径，wall≈2.9–4.4 Hz 与 `gate_diag_real.json` 相容）。本次提交沿用审慎标注，不构成新错。
- **O3**：§6 SCAN 取消行「（T-43/T-45，§8）」将新代际 PASS 记为 T-43/T-45 链引用；PASS 本体属 T-45，§8 中 T-43 行明示 FAIL，单独引用该括号不会误读，可选收紧为「（T-45，§8；诊断见 T-43）」。

## 5. 门禁旁证（PASS）

- `timeout 300 python3 scripts/ops/lint_notes.py` → **断链: 39**（与基线同；本次为纯追加、无 Markdown 链接，未新增断链）。
- `timeout 300 python3 scripts/ops/compile_notes.py --check` → `[fail] 04 段数 548 ≠ 期望 537`（既有红，读数与期望一致，未因本提交变化）。

## 6. 提交边界（PASS）

- `origin/main` = `5b84bc33dd57ec78aa87e98c37bdc0a012b0da71`（`git ls-remote origin main` 同值，未推进）；`git rev-list --count origin/main..HEAD` = 18；`git branch -r --contains 28b71097` 空 ⇒ **未 push**。
- 未暂存 `scan.log`（+4 行）与未跟踪 `00_真机录包LIO转向_2026-12-08/` 均在提交之外，本复核未触碰。

## 7. 无判据改动（PASS）

- `git show --name-only 28b71097` 仅 `R5-01_RESULT_MATRIX.md`：无脚本、无配置、无阈值、无 launch/判件；57/2/2 口径、5 s/0.01 m 阈值文本原样。

## 8. 命令摘要（全部只读；超时 300 s）

```
git log/status/show --name-status/show --name-only/show -s（28b71097、b45a2f58、637b8347、a4b492b6、1195b3ae）
git diff 1195b3ae..28b71097 --stat / git show 28b71097 -- <matrix>
git show a4b492b6:navigation/platform/navigation_safety/config/cmd_vel_mux.yaml（cancel priority 2、八源）
git rev-parse origin/main / git ls-remote origin main / git rev-list --count origin/main..HEAD / git branch -r --contains
git diff --numstat -- evidence_scan_obs/run8_diag/scan.log（4/0，未暂存）
python3 inline：raw_w{1,2,3}/probe.json（T-43）、gate_diag*.json plumbing、locloss_blockers.txt、
  raw_w{1,2}/probe.json（T-45 双口径与 GT 前置）、generation_identity.txt
grep：raw_w*/scan.log（traj_id=2）、README/DIAG/L1 报告尾部结论、L1 报告头（三元绑定）
timeout 300 python3 scripts/ops/lint_notes.py            # 断链 39
timeout 300 python3 scripts/ops/compile_notes.py --check # [fail] 04 段数 548 ≠ 期望 537
```

边界：本报告只属本次只读复核；未复跑仿真；未改任何判据/阈值/门禁件；除本报告外未写任何仓内文件；读数均为复核者自产或对原始件的直接重读。