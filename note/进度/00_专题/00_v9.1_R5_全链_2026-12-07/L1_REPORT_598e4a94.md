# L1 独立复核 · R5-01F · 598e4a94

- 结论：**PASS**
- 复核时间：2026-12-07（只读复核，未改被测代码；任务 T-20261207-46）
- 提交：598e4a9437fa96b0db857e1211010dbe0cdb124f

## 核验项

1. **Diff 边界**：改动仅 4 文件（+117/−1）。`navigation/verification/verification/catalog.py` 仅 `global.support_planner` 套件的 pythonpath 元组由 `('navigation/interfaces',)` 扩为 `('navigation/platform/nav_platform/src', 'navigation/algorithms/common/trajectory_validation', 'navigation/algorithms/common/geometry', 'navigation/interfaces')`（共 4 路径，interfaces 保留）；无任何测试断言改动。其余为 R5 专题证据：`README_FIX4.md`、`evidence_fix/global_after_fix.json`、`evidence_fix/support_units_after_fix.out`。
2. **独立复跑**：`PYTHONPATH=navigation/verification python3 -B -m verification verify global_planning --quick` → **verdict PASS**，counts：expected 6 / actual 6 / PASS 6 / FAIL 0 / INVALID 0 / NOT_RUN 0，六套件（route_contract、capability_firewall、support_planner、offline_capability、far、scene_map）全列。套件直跑（catalog 4 路径 + 4 测试模块）→ `Ran 36 tests … OK`，与 `support_units_after_fix.out` 一致。
3. **依赖实物存在**：`navigation/platform/nav_platform/src`、`navigation/algorithms/common/trajectory_validation`、`navigation/algorithms/common/geometry` 三目录在树内实存，路径声明与实物相符。
4. **诚实性**：README_FIX4 边界段明示「仅依赖声明；正式 R5 仍安装态全量」，未夸大；证据 JSON 与本次复跑读数一致（套件级 duration 略差属正常抖动）。

## 备注（不影响结论）

- 修复本质是套件通道的 PYTHONPATH 依赖声明补全（`global_obstacles → trajectory_checker → trajectory_validation`），非测试逻辑变更；生产/安装态依赖是否闭合不在本片证明范围，README_FIX4 已如实标注。

提交全 SHA：598e4a9437fa96b0db857e1211010dbe0cdb124f