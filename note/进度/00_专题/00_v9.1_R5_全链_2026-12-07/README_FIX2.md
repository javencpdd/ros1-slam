# R5-01D localization 套件路径/依赖修复（2026-12-07）

- 现象：localization 4 套件 FAIL，根因迁移后 catalog 仍指向旧目录或缺 PYTHONPATH。
- 修复（`navigation/verification/verification/catalog.py`）：
  - pose_contract / extrinsics：cwd → `navigation/algorithms/localization/tests`，pythonpath + `navigation/algorithms/localization`。
  - status_contract：pythonpath + `navigation/platform/nav_platform/src`。
  - adapters：pythonpath + `navigation/platform/nav_platform/src`、`navigation/interfaces`。
- 结果：localization quick **5/6 PASS**（pose_contract/extrinsics/status_contract/adapters 中 4 项转 PASS；adapters 仍 FAIL）。
- 残留：`adapters` 的 `test_declarations` 期望 `v8.controller.teb_adapter`，该 2D 组件已随 R3-06F 退役，登记矩阵未同步 → 2 例失败（`E_COMP_UNKNOWN_ID`）。属真实收敛缺口，另片处理，不在本片改测试判据。
