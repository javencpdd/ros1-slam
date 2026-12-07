# L1 独立复核报告 · R5-01C · cc27eaa9

- 任务：T-20261207-43
- 提交：cc27eaa9481e24929d1639844f6779079a11d501（fix(R5-01C): enforcement 源码回退 parents 深度；tracking.monitor FAIL→PASS）
- 结论：**PASS**（复核时工作树 clean，HEAD 即该提交）

## 1. 改动范围核验（PASS）

`git diff --stat cc27eaa9^ cc27eaa9` 共 4 文件、+60/−1：

- `navigation/platform/nav_platform/src/nav_platform/runtime/validation/enforcement.py`（1 行）
- `note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/README_FIX.md`
- `note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/evidence_fix/tracking_after_fix.out`
- `note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/evidence_fix/tracking_plan_after_fix.json`

代码改动仅 `except ModuleNotFoundError` 分支：`_ROOT = parents[4] / 'navigation'` → `_ROOT = parents[6]`；随后的两条 `sys.path.insert` 与二次导入原样保留。安装态 `try:` 分支（`from robots_capability import ...`）diff 无任何改动。

## 2. 深度正确性（PASS）

对 `.../runtime/validation/enforcement.py` 计算：

- `parents[4]` = `navigation/platform/nav_platform`（旧值拼 `'navigation'` 指向不存在的 `nav_platform/navigation`，属迁移后失效路径）
- `parents[6]` = `/home/jack/ysc-code/ros1-slam/navigation`（仓库 `navigation/` 根，正确）

回退目标实测：

- `navigation/robots/capability/robots_capability/__init__.py` 存在
- `navigation/algorithms/common/trajectory_validation/trajectory_validation/__init__.py` 存在
- 按回退分支相同的 `sys.path.insert` 条目导入 `robots_capability`、`trajectory_validation` 均 import OK

## 3. 运行时（PASS）

- `cd navigation/platform/nav_platform/adapters/tests && python3 -B -m unittest -v test_tracking_monitor`：Ran 4 tests，**OK**，rc=0
- `PYTHONPATH=navigation/verification python3 -B -m verification verify tracking --quick`：verdict **PASS**，counts PASS=1/actual=1/expected=1，FAIL=0，records `tracking.monitor PASS rc=0`（duration 0.092s），CLI rc=0
- 与 `evidence_fix/` 对照一致：`tracking_after_fix.out` 为 4/4 OK；`tracking_plan_after_fix.json` verdict PASS、PASS 1/1、`tracking.monitor` PASS rc=0

## 4. 诚实性（PASS）

`README_FIX.md` 明确写明：本修复仅纠正源码树回退深度、不改判据/预期，正式 R5 仍需安装态全量运行。未宣称安装态通过。

## 备注

- 首次存在性探针误拼 `navigation/navigation/...`；已用正确路径（`parents[6]/robots/capability` 等）复测并以此为准。
- 结论依据：diff 范围、parents 计算、回退导入实测、单测与 quick 验证复跑、证据文件比对五者一致。

复核人：qoder（L1 独立复核）
时间：2026-12-07