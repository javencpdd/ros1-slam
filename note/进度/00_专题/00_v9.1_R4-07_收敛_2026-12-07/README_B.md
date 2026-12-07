# R4-07B local_planner 旧引用路径同步（2026-12-07）

- 任务卡 `T-20261207-35`；扩围登记：仅路径同步，无契约/判据语义变化。
- 19 个脚本（13 regression + 6 verify；`same_xy_query_probe`/`multi_layer_probe` 另删冗余 representation 入口）= `ws/src/80_algorithm/v8_algorithm/local_planner` → `navigation/algorithms/planning/local/spatial/local_native`。
- 证据（`evidence_b/`）：changed_files.txt；old_refs_remaining.count=0；compile.out=COMPILE_OK；import.out 显示 local_native/evaluate 从新路径导入；help_smoke.out 为受影响 unittest 脚本 `--help` 正常（需 navigation/interfaces 在 PYTHONPATH，属既有运行前置）。
- 未改：`web/index.html` 与 note 历史引用（历史展示/证据，按纪律不回改）；`r3_02_reference_wiring_probe.py` 的 manifest 引用已同步为新 `ros_node.py` 路径。
