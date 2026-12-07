# R5-01G safety 套件路径修复（2026-12-07）

- 现象：safety 三套件 FAIL（velocity_limit cwd 指向包根、test 在 tests/；framework/gates 缺 nav_platform/src 等路径）。
- 修复（catalog）：velocity_limit cwd → `navigation/platform/navigation_safety/tests` 且 pythonpath 含包根；framework pythonpath + nav_platform/src、interfaces、trajectory_validation、geometry；gates pythonpath + nav_platform/src、interfaces（保留已有 robots/gait）。
- 结果：`verify safety --quick` → **PASS 15/15**（`evidence_fix/safety_after_fix.json`）。
- 边界：仅路径/依赖声明；正式 R5 仍安装态全量。
