# R5-01C enforcement 回退路径修复（2026-12-07）

- 现象：`tracking.monitor` rc=1；根因 `enforcement.py` 源码树回退 `_ROOT = parents[4] / 'navigation'`（迁移后错误），导致 `robots_capability`/`trajectory_validation` 不可导入。
- 修复：`_ROOT = parents[6]`（= 仓库 `navigation/`），回退插入 `robots/capability` 与 `algorithms/common/trajectory_validation`；安装态 try 分支不变。
- 证据（`evidence_fix/`）：单测 4/4 OK；`verification verify tracking --quick` → **PASS**（1/1）。
- 说明：本修复仅纠正源码树回退深度，不改判据/预期；正式 R5 仍需安装态全量。
