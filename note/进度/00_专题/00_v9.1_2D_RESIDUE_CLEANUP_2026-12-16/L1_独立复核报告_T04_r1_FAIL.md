# L1 独立复核报告 · T-20261216-04 · round1（FAIL）

- 复核员：独立只读 L1 审计子会话；日期：2026-12-16（CST）
- 被审提交：`b45716c1314c8c4fc3a019db06ee47cdd54bb322`（父 `973841e7`）
- 任务卡：`.ai/tasks/T-20261216-04.md`；证据目录：`note/进度/00_专题/00_v9.1_2D_RESIDUE_CLEANUP_2026-12-16/`
- 仓库状态：`git status --porcelain` 为空；全程只读未改文件

## 1. 检查表

| # | 检查项 | 证据 | 结论 |
|---|---|---|---|
| 1 | 作用域/白名单 | 69 路径全部落入卡白名单；仅 `note/04` 追加 1 节与新证据目录；`note/07`、T-03 HDL 证据、archive/legacy 零改动 | PASS |
| 2 | 删除与引用残留 | 13 个删除/重构件均已不在工作树；`git grep` 命中的仅守卫断言、launch 注释、web 退役说明与 build/install 旧产物（非跟踪） | PASS |
| 3 | 历史边界 | `web/index.html` 仅改现行描述性文案，`2d_mbf` 历史账本/筛选数据未动；T-03 证据未改 | PASS |
| 4 | 注册/provenance | 13 份 manifest 对应 13 条 provenance，无缺无孤儿；3 删 3 增（DWA/GlobalPlanner.apt/map_server.apt → map_file/global3d_topic/local_native）；`test_registry*` 通过 | PASS |
| 5 | 逻辑变更/负控 | `io_match` schema 精确匹配＋外部端口白名单；缺全局规划器仍报 `E_ADAPTER_NO_SOURCE`；composer 锁规范化后仍重算 digest；重复角色/缺角色/供需错配/运动学错配/TF/命令双写者负控均仍断言真实理由码 | PASS |
| 6 | 独立复跑测试 | `test_declarations 4`、`test_io_match 6`、`test_composer 22`、`test_registry 21`、`test_registry_service 4`、`test_manifest_versions 4`、`test_orchestrator 15`、`test_regression 9`、`test_capability_selection 22`、`test_navigation_contract 2`、`test_goal_gate_policy 17`、`test_bt_tree 5`、`test_console_features_api 4`、`test_sim_pose 4`、`test_nav_isolation 39` 全 OK | PASS |
| 7 | 构建/基线 | `target_workspace.py plan --target x86_sim` rc=0，46 packages，仅依赖列表含 `mbf_msgs`；`bash -n` 4 脚本通过；`test_bt_config` 2 项漂移基线；docs lint 断链 41/空件 0 基线红 | PASS（基线如实） |
| 8 | two_floor 不受影响 | 无 two_floor 文件改动；`mode_sim_bt.launch` include 由 `m2_teb.launch` 切到等价 `m2_sim_base.launch` | PASS |
| 9 | 测试是否仅被削弱 | 见发现 B1：`test_regression.py` 与冻结分母解耦并硬编码 2 组合 | **FAIL** |
| 10 | 保留夹具披露 | 见发现 B2：`manifest_map2d.json` 非 test_double，README 表述失真 | **FAIL（披露/边界）** |
| 11 | 文档/记录 | `note/04:9952` 追加在位；`test_declarations` 文档串仍写“4 组合/双控负例”；`code_checks.txt` 孤儿数与 docs_lint 不一致 | 部分（非阻断） |

## 2. 发现

**B1（阻断）冻结分母被静默改小、测试失锚**
- `calibration_data.py:299` 的 `FROZEN.denominators.combos` 仍为 4 组合 `['hdl+dwa','hdl+teb','lite3+dwa','lite3+teb']`，未走 unfreeze 登记、digest 未变。
- `regression/regression.py` 矩阵改为 3D 2 组合（cell 112→56），`test_regression.py:51` 把原来对 `cal.FROZEN['denominators']['combos']['value']` 的绑定断言替换成硬编码集合。
- 须按冻结流程登记 `denominators.combos` 变更/同步 note07 与 04，或恢复锚定断言并显式处理 2D 组合退役；并在证据中如实披露 cell 分母变化。

**B2（阻断披露项）保留 2D 夹具并非全是 test_double**
- `framework/fixtures/manifests/manifest_map2d.json` launch 为 `map_server/map_server`，无 test_double；`manifest_nav2d_mux.json` 为真实 include。
- 需更正 README 表述，或把 `manifest_map2d` 改为 test double / 删除真实包引用。

**非阻断**
- `test_registry_service.py` tag=indoor 过滤覆盖被减弱。
- `test_declarations.py` 头注仍称 4 组合/双控负例。
- 证据计数小漂移（孤儿 589 vs 实际 592/593；compile 567/568）。

## 3. Verdict

**FAIL**（被审提交 `b45716c1`，阻断 B1；B2 需修披露/夹具声明后复核）。
