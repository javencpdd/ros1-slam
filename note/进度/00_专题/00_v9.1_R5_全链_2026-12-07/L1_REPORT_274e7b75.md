# L1 独立复核 · R5-01E · 274e7b75

- 结论：**PASS**
- 复核时间：2026-12-07（只读复核，未改被测代码）

## 核验项

1. **Diff 与声明矩阵**：`declarations.py` 删除 `v8.controller.teb_adapter` 的 `ADAPTER_LOSSES` 条目；`AXIS_CONTROLLER` 由 (dwa, teb) 收为 (dwa)，组合 4→2；负例改为 `BASE + AXIS_CONTROLLER[0]`（同件重复），注释「双控制器（同件重复）＝天然负例」。`test_declarations.py` 计数断言 4→2（combos/digests/ok_count），不可构造的双控断言删除并附 2026-12-07 注释说明负控由未声明/未知 id 用例承担。R5 证据 `README_FIX3.md` 已随提交落盘（现象/修复/证据/边界四段齐）。
2. **注册表/清单**：`registry/data/manifests/` 12 份活动 manifest 中无 teb（grep 无命中）；teb 仅存于 `registry/data/provenance_core.json`（历史溯源，允许保留）。退役有据：R4-07 C-10（`mode_sim_teb.launch` 不存在，旧址迁出＋R3-06F 退役）与 README_FIX2 残留记录互证。
3. **复跑**：`PYTHONPATH=navigation/verification python3 -B -m verification verify localization --quick` → **verdict PASS**，6 套件（tf_negctl/pose_contract/extrinsics/status_contract/adapters/recovery）全列（6/6 PASS）；`evidence_fix/declarations_after_teb.out` 记 4 tests OK，与 adapters 套件复跑 PASS 一致；`evidence_fix/localization_after_teb.json` 与复跑读数一致。
4. **诚实性**：README_FIX3 明示「正式 R5 仍需安装态全量；其余计划 FAIL 未在本片处理」，无夸大。负控未削弱：`test_undeclared_rejected`（E_ADAPTER_UNDECLARED）原样保留。

## 备注（不影响结论）

- 直接以 `python3 adapters/tests/test_declarations.py` 单跑时因环境缺 `navigation_interfaces`（PYTHONPATH 未含装配依赖）无法独立执行；经套件通道（localization.adapters）复跑为 PASS，证据文件亦为 4/4 OK。属本地命令环境差异，非测试缺陷。
- composer/registry/regression 层仍有 teb 测试夹具与历史备注（fixtures、test_composer、regression COMBOS 等），属测试夹具/历史口径，非活动注册；不在本片作用域，未计为缺口但建议后续单片清理时登记。

提交全 SHA：274e7b751315735627ad4766d4ba6164c4c7e911