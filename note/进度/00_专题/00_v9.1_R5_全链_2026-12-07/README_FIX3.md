# R5-01E TEB 退役后的声明矩阵同步（2026-12-07）

- 现象：`localization.adapters` 的 `test_declarations` 断言 `v8.controller.teb_adapter`，该组件已随 R3-06F 2D 栈退役（manifest 已删），composer 报 `E_COMP_UNKNOWN_ID`。
- 修复：`declarations.py` 移除 teb 的 ADAPTER_LOSSES 与 AXIS_CONTROLLER 条目（组合 4→2：定位 {lite3,hdl} × 单控制器 dwa）；同件重复不再作为“双控”负例（单一控制器下不可构造，注释说明负控由未声明/未知 id 用例承担）；测试断言 4→2、删除不可构造的双控断言。
- 证据：`evidence_fix/localization_after_teb.json` → **localization 6/6 PASS**；`declarations_after_teb.out` → 4/4 OK。
- 边界：正式 R5 仍需安装态全量；其余计划 FAIL 未在本片处理。
