# T-20261208-36 · 独立 L1 复核报告

- 被审对象：提交 `0a088cfc`（"test(R5-01): HEAD gate_chain 11 件复跑（ISO/VCC 在册非零，无新增红）"，父 `5b84bc33`）
- 复核方式：只读仓库（未改仓、未跑仿真、未跑门禁件）；仅本文件落盘 `/tmp`
- 复核时间：2026-12-08
- 总评：**PASS**（0 阻断；非阻断观察 5 条）
- 声明：本报告仅为 L1 复核意见，不得据此代签 `done`

## 一、逐项核验

| # | 核验项 | 结论 | 证据与复算 |
|---|--------|------|-----------|
| 1 | 提交面 | PASS | `git show --stat 0a088cfc`：8 件、+225/−0，全部在 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/` 下（GATE_HEAD_C16.md ＋ evidence_gate_c16/ 7 件）；无 `.py/.sh/.launch`、无判据/门禁/存量表、无 `__pycache__`/`.pyc` 入库 |
| 2 | 终跑 11 件 rc | PASS | `dev_gate_pyprefix.out` 逐件 rc 实测＝SYN0/GTC0/ISO1/DC0/PYST0/VAR0/PARITY0/账构0/VCC6/规矩⑨0/PATCHLAND0（`grep -cE` 计 11 行）；汇总行"11 件，非零 2 件 → ISO(rc=1), VCC(rc=6)"，整体 `rc=1`；与卡面一致（仅顿号/逗号版式差） |
| 3 | 两次环境失败原件 | PASS | `dev_gate.out`：`service "sim-viz" is not running`＋"0 件"＋FATAL 未解析到 rc 行＋`rc=9`（宿主 compose 失败）；`dev_gate_retry.out`：PYST `rc=123`，其余 10 件 rc 与终跑逐行同（diff 忽略 ISO 时间戳后空）＝P-203 pycache 前缀问题 |
| 4 | ISO / VCC 在册态 | PASS | `iso.out`：`ws_src_files=0`、四包（faster_lio/hdl_localization/lite3_bringup/navigation_safety）逐条 `<未解析>`、`ISO_RC=1`；ISO rc=1 即 `gate_chain.txt` 第 3 件"在册已知态"。`vcc.out`：`VCC rc=6`、`[计数] 文档=68 单点引用=798 OK=539 RED=42 AMBER=57`；`[RED]` 明细 20 条（见 O1 截断），按（文档⇒目标）去重＝**17**，全部落在六件既有文档（04 / 00_裁定请求单_2026-10-09 / fd_双写者与前馈源裁定 / l_fasterlio_轴向丢点候选环节 / o1_到达信号与联锁设计 / q_C13三案改动清单与回退方案，分别首录于 2026-10-09、2026-10-22）；新卡 GATE_HEAD_C16.md 不在 `claim_face.txt`（grep 0 命中），本提交未增删面内文档，新证据/新文档 0 条成立 |
| 5 | note/04 A/B 复算 | PASS | `vcc_note04_ab.out`：两版各 **7** 条 `[RED]` 行、各 **5** 个唯一目标，`diff` 集合比较为空（自算，grep/sed）。旁证：`7b47e0f3` 在本仓可达；`7b47e0f3..HEAD` 对 note/04 仅 +1 行（第三例外卡 B 行，无 `path:line`），第二例外行两版皆有且同样无单点引用；该区间内 `claim_face.txt` 71 面中仅 note/04 一件被改（comm 交集＝1 件），故 A/B 足以支撑"本批无新增红" |
| 6 | 卡面数字一致性 | PASS | GATE_HEAD_C16.md 全部数字与原件一致：SYN 88/内嵌 39、GTC 43、ISO ws_src_files=0＋四包、PYST 69、PARITY 已知 7/新增 0、VCC 68/798/539/42/57、汇总 11 件非零 2 件 rc=1、dev_gate.out rc=9、retry PYST rc=123；§4 明写"不构成门禁全绿，也不改变 R5-01 未达正式出口结论" |
| 7 | 校验和与工作树 | PASS | `sha256sum -c sha256sums.txt` 6/6 全成功（超过抽查 3 个的要求）；`git status --porcelain` 0 行（工作树 clean，无未跟踪残留） |

## 二、阻断项（B）

- 无。

## 三、非阻断观察（O）

- **O1（VCC 明细截断）**：VCC 件 `VCC_MAX` 缺省＝20，`[RED]` 实列 20 条而计数 RED=42（AMBER 同为 20/57）。“17 个 RED 目标”是这 20 条明细的去重结果，其余 22 条 RED 未展开。结论仍成立（面内唯一变动文档 note/04 已 A/B；新卡不在面内），但建议后续复跑设 `VCC_MAX≥42` 留全量明细，或在卡面注明"按前 20 条明细去重"。
- **O2（17 的计数口径）**：17＝按（文档⇒目标）对去重；若只按目标字符串去重为 **15**。卡面"17 个 RED 目标"应注明口径，避免复算分歧。
- **O3（时间窗）**：卡头"01:02–01:09 UTC（09:02–09:09 CST）"不覆盖宿主首跑失败件 `dev_gate.out`（mtime 08:28 CST＝00:28 UTC，与任务卡创建 08:28:46 一致）。读数不受影响，建议卡面时间窗补上首跑时段。
- **O4（A/B 基线件留底）**：`vcc_note04_ab.out` 的基线件为临时副本（basename `04_配置改动diff_base.md`），未留原件哈希，"基线=7b47e0f3 版本"仅卡面自述。旁证充分（见第 5 项），但建议今后 A/B 附 `git rev-parse 7b47e0f3:note/04…` 的 blob sha。
- **O5（T-70 基线引用）**：T-70 的 `23f4d62a` 为**安装代际标识**而非本仓提交（`git cat-file` 不识别）；"与 T-70 同型"可由 `.ai/tasks/T-20261207-70.md:51`（"dev.py gate 11 件仅 ISO/VCC 在册非零"）与仓内 `evidence_gate_head/`（`0d61f617`，非零亦仅 ISO/VCC 两件）旁证，不影响本卡读数。

## 四、复算命令摘要（只读）

- `git show --stat 0a088cfc`；`git status --porcelain`
- `grep -cE '^(SYN|GTC|ISO|DC|PYST|VAR|PARITY|账构|VCC|规矩⑨|PATCHLAND) ' dev_gate_pyprefix.out` → 11
- `diff`（retry vs pyprefix，剔 PYST 与时间戳）→ 空
- `grep '^\[RED\]' vcc.out | sed -E 's/^\[RED\] ([^⇒]+) ⇒ ([^（]+).*/\1|\2/' | sort -u | wc -l` → 17；纯目标字符串去重 → 15
- `grep -c` note/04 A/B 两版 RED 行 → 7/7；唯一目标 → 5/5；`diff` 集合 → 空
- `sha256sum -c sha256sums.txt` → 6/6 成功
- `git diff --name-only 7b47e0f3..HEAD -- note/` ∩ claim_face → 仅 note/04

（本报告不代签 done；建议由真人/主理人据本意见走归档。）
## 复核绑定（归档补记，2026-12-08）

- 被审提交：`0a088cfc`（完整 SHA 见下）
- 复核后订正：`22b67e3e`（VCC 全量明细 VCC_MAX=200、时间窗、口径），不改变 PASS 结论
0a088cfc19d92a73e8c61ef0e82310535ea24aa2
