# L1 REPORT · R5-01B final delta @ 318227fc

- 审查对象：commit `318227fcc36be1cd0c6d9292aa40272cf1cbbb25`（`318227fc`）
- 审查方式：只读核验 + 独立复跑；工作区除本报告外未改动
- 日期：2026-12-07

## 结论：PASS

四项待验事实全部成立：

1. **JSON 无 `rc` 键**：`evidence_preview/tracking.json` 顶层键为 `counts, duplicates, extra, failures, invalid, known_red, missing, not_run, plan_id, quick, reasons, records, run_spec, title, verdict`，`has_rc=False`。`evidence_preview/quick_rc.txt` 共 12 行（mapping 0 / localization 1 / global_planning 1 / local_planning 0 / navigation 1 / safety 1 / integration 1 / perception 0 / terrain 0 / tracking 1 / traversability 0 / map_views 9），确为 CLI 退出码，FAIL→1、INVALID→9、PASS→0，mapping rc=0 与 localization rc=1 均在列。
2. **独立复跑**：`PYTHONPATH=navigation/verification python3 -B -m verification verify tracking --quick` → verdict `FAIL`，CLI rc=1，与 `quick_rc.txt` 中 tracking rc=1 一致。（复跑可能重写产物，已比对 md5，事后还原原始 JSON。）
3. **README_PREVIEW**：含新增「附：rc 口径」节，明确 quick_rc.txt 为 CLI 退出码、JSON 无 rc 字段；结果表为 **5 PASS / 6 FAIL / 1 INVALID**（12 计划）；mapping 注明全量 9/9（9/0/9，hst 宿主分母）；文中明写「本预演不构成 R5-01 通过」，无 R5 PASS 主张。
4. **提交面**：`318227fc` 仅改 `note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/README_PREVIEW.md`（1 file changed, 4 insertions），无越界。

## 说明

前序 delta 将 JSON 误读为含 `rc` 字段的口径已在本次核实并纠正：rc 只存在于 CLI 退出码清单，JSON 只承载 `verdict`/`counts` 等。
