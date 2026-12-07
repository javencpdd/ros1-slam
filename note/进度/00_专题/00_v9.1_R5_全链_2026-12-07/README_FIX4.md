# R5-01F global.support_planner 依赖声明修复（2026-12-07）

- 现象：`global.support_planner` FAIL；套件内 `global_obstacles` → `trajectory_checker` 需 `trajectory_validation`，而套件 pythonpath 仅 `navigation/interfaces`。
- 修复：catalog 该套件 pythonpath 增加 `navigation/platform/nav_platform/src`、`navigation/algorithms/common/trajectory_validation`、`navigation/algorithms/common/geometry`（保留 interfaces）。
- 证据：套件直跑 36 项 OK；`verification verify global_planning --quick` → **PASS 6/6**（`evidence_fix/global_after_fix.json`）。
- 边界：仅依赖声明；正式 R5 仍安装态全量。
