# T-20261208-36 · HEAD gate_chain / dev.py gate 复跑（C16 例外后）

- 时间：宿主首跑 00:28 UTC（08:28 CST，失败原件）；容器终跑 01:02–01:09 UTC（09:02–09:09 CST）。
- HEAD：`5b84bc33dd57ec78aa87e98c37bdc0a012b0da71`；运行账户 `ros1-slam`，容器 `ros1-slam-dev`。
- 目的：C16 vendored 第二例外与卡 B 第三例外登记后，复核 11 件门禁串与 `dev.py gate`，
  确认只保留在册非零项、无新增红；不改判据/门禁/存量表。

## 1. 运行方式与两次环境失败（原件保留）

1. 宿主直跑 `python3 scripts/dev/dev.py gate` → 触发 compose `sim-viz` 缺失，
   未解析到 rc 行，`rc=9`（`dev_gate.out`，失败原件）。
2. dev 容器内直跑未设 pycache 前缀 → `PYST rc=123`，因 `.pyc` 不可写（坑 P-203）；
   其余 10 件与终跑一致（`dev_gate_retry.out`，失败原件）。
3. 终跑：`PYTHONPYCACHEPREFIX=/tmp/pycache_gate`，容器内 `dev.py gate`，
   11 件全部执行（`dev_gate_pyprefix.out`）。

## 2. 终跑读数（`dev_gate_pyprefix.out`）

| 件 | rc | 判读 |
| --- | --- | --- |
| SYN | 0 | 语法 OK（88 件，内嵌段 39） |
| GTC | 0 | 代际表 43 版载体一致 |
| ISO | 1 | **在册**：`ws_src_files=0`；四包 `<未解析>`（faster_lio/hdl_localization/lite3_bringup/navigation_safety），与 T-70 同态 |
| DC | 0 | — |
| PYST | 0 | 69 件全过（加 pycache 前缀后） |
| VAR | 0 | — |
| PARITY | 0 | 已知 7、新增 0 |
| 账构 | 0 | 仅存量 |
| VCC | 6 | **在册**：有 RED，见 §3 |
| 规矩⑨ | 0 | 只报不拦 |
| PATCHLAND | 0 | 双向差集空 |

- `dev.py gate` 汇总：**11 件，非零 2 件 → ISO(rc=1)、VCC(rc=6)**，整体 rc=1；
  与 T-70 在 `23f4d62a…` 的汇总同型（当时亦 ISO/VCC 两件）。

## 3. VCC 无新增红（`vcc.out`、`vcc_note04_ab.out`）

- VCC rc=6；`[计数] 文档=68 单点引用=798 OK=539 RED=42 AMBER=57`。
  默认打印上限 `VCC_MAX=20` 会截断明细；全量复跑 `VCC_MAX=200`（`vcc_full.out`）为
  **42 条 RED 行 / 30 个唯一（文档⇒目标）对 / 22 个纯目标**，全部落在既有文档
  （`04_配置改动diff.md`、`00_裁定请求单_2026-10-09.md`、`fd_双写者与前馈源裁定.md`、
  `l_fasterlio_轴向丢点候选环节.md`、`o1_到达信号与联锁设计.md`、`q_C13三案改动清单与回退方案.md`），
  **新证据/新文档 0 条**。
- note/04 A/B（同工作树，改前 `7b47e0f3` 版本 vs HEAD）：
  两版均 **7 条 RED 行、5 个唯一目标**，目标集合完全相同（`vcc_note04_ab.out`）；
  说明第二/第三例外两行（无 `path:line` 单点引用）未引入新红。
- 结论：VCC rc=6 为在册基线，本批无新增 RED。

## 4. 边界

- 本卡只跑门禁与记录，不改任何判据、门禁成员、存量表、代码；工作树无新增改动
  （pycache 重定向到 `/tmp`）。
- ISO rc=1 与 VCC rc=6 均为在册非零，不构成“门禁全绿”，也不改变 R5-01 未达正式出口结论。
- 证据：`evidence_gate_c16/{dev_gate.out,dev_gate_retry.out,dev_gate_pyprefix.out,iso.out,vcc.out,vcc_full.out,vcc_note04_ab.out}`。