# L1 终末增量报告 · R5-01B · 20b815df

- 提交：`20b815df16d2cad1f185c39e0e35c4848abbbc1b`（fix(R5-01B): 恢复 localization rc 行，rc 清单 12 行）
- 基线：`34175586`（quick_rc 11 行，缺 localization；其 L1 报告判 FAIL 并要求仅补此一行）
- 结论：**PASS**

## 1. quick_rc.txt ↔ 12 JSON

- `git show 20b815df:.../evidence_preview/quick_rc.txt | wc -l` = 12 行；`mapping rc=0`、`localization rc=1` 均在位。
- rc 语义：quick_rc 记的是**计划级** rc；JSON 无计划级 rc 字段（顶层仅有 verdict/counts/records，records 内 rc 为各 suite 子进程 rc，全为 0）。按 verdict 推导计划级 rc：PASS→0、FAIL→1、INVALID→9。
- 12/12 对应无失配：

| module | quick_rc | verdict | 对应 |
|---|---|---|---|
| mapping | 0 | PASS（quick=false，9/9 全量） | ✓ |
| localization | 1 | FAIL | ✓ |
| global_planning | 1 | FAIL | ✓ |
| local_planning | 0 | PASS | ✓ |
| navigation | 1 | FAIL | ✓ |
| safety | 1 | FAIL | ✓ |
| integration | 1 | FAIL | ✓ |
| perception | 0 | PASS | ✓ |
| terrain | 0 | PASS | ✓ |
| tracking | 1 | FAIL | ✓ |
| traversability | 0 | PASS | ✓ |
| map_views | 9 | INVALID（empty selection） | ✓ |

- 判定分布 5 PASS / 6 FAIL / 1 INVALID，INVALID 不入串（仅以 rc=9 留痕）。

## 2. README 口径

- 本提交未改动 `README_PREVIEW.md`（`git show --stat` 仅 quick_rc.txt）。
- 原文证据：`1. **5 PASS / 6 FAIL / 1 INVALID**`；`mapping 为**全量**（9/9，hst 宿主全分母）`；`**本预演不构成 R5-01 通过**`；`quick_rc.txt 含 12 行 rc`（本提交后与实物一致）。无 R5 全链 PASS 表述。

## 3. 提交范围

- `git show --stat 20b815df`：1 file changed，1 insertion(+)，0 deletion — 仅 `note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/evidence_preview/quick_rc.txt`；未动 README/JSON/代码。

三态结论：**PASS** · 全 SHA `20b815df16d2cad1f185c39e0e35c4848abbbc1b`