# T-20261223-05 独立 L1 复核报告（FAIL）

> 被审提交：`263fc3d41c0d5d581e925c00e2767c49316f0a76`（下称 `263fc3d41c0d`，当前 `HEAD`）。
> 复核日期：2026-12-23。结论：**FAIL**（存在阻断性语义等价/依赖失效缺陷，且任务卡要求的乱序、包络边缘测试与真实耗时证据缺失）。

## 1. 复核范围与独立性

- 身份：独立 L1 复核子代理，未用 codex，未参与施工；未修改源码、测试、已提交证据、任务卡或 Bridge，仅写入本报告。
- 实际读取：`git show --stat 263fc3d4`、`git show 263fc3d41c0d`（`live.py`、`test_live_incremental.py`、专题 `README.md`、`evidence/tests/traversability.txt`）；`live.py` 全量 `evaluate_live` / `_fresh` / `_observation_cells` / `_static_result` 与新增 `IncrementalLiveEvaluator`；`test_live_incremental.py` 全文、`test_map_v1.py` 与 `test_planner_integration.py` 相关既有用例；任务卡 `.ai/tasks/T-20261223-05.md`。
- 只读重跑（宿主直接以 Python 跑 traversability 测试模块，未改文件）：
  - `test_live_incremental.py`：**Ran 3 tests in 0.406s, OK**；打印 `incremental_cells calls_full=400 calls_incremental=9 full_rebuilds=1 incremental_updates=20`，与归档证据一致。
- 另用只读 Python 探针构造“过期 hold → 顺序新版本恢复”“依赖邻域失效后下一帧远端变动”“版本回退乱序”三类序列，对照 `live.evaluate_live`；未写入任何仓库文件。
- 未跑容器整套 101 tests（任务允许只读重跑，非必须）；已核对提交中证据文本与 README 记录。

## 2. 逐项核验

| 项 | 结论 | 要点 |
| --- | --- | --- |
| 0 提交与范围 | PASS | 仅 4 文件：`navigation_traversability/live.py`、`tests/test_live_incremental.py`、专题 `README.md`、`evidence/tests/traversability.txt`，均在作用域内；`git status` 仅原有 `M navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `?? docs/architecture/`；未 push。 |
| 1 仅重算变化格/关联边 | PARTIAL | `update` 只对 `changed` 中的静态度格调用 `_cell_result`，只对端点落入 `changed` 的边调用 `_edge_result`；测试计数 9 vs 400 可复现。但每次增量仍全量扫描 `self.view_edges`（`live.py:1126`）并重建 `transitions`/`summary`（`live.py:1135` 起），未维护 README 所称“关联边表/邻域索引”的 O(1) 反查。 |
| 2 丢失/删除/unknown/几何变化失效 | PASS（仅常规连续帧） | `changed` 通过 `prev_rows.get(key) != new_rows.get(key)` 覆盖格删除/丢失、`unknown` 翻转、几何/clearance 变化；单测逐帧与全量相等。 |
| 3 邻域与扫掠依赖失效 | FAIL | 邻域 3×3 扩展逻辑存在，但 `dependency_valid` 只对“上一帧 `last_changed`”做交集判断（`live.py:999-1014, 1115`），依赖失效不持久：邻域格改动后返回 `False`，下一帧只要改动在远端即恢复 `True`，而先前改变的格在评价结果中仍非可通行。 |
| 4 版本断档/依赖不明全量重建 | FAIL | 正向断档（4→6）与首次更新调用全量重建并清空依赖，符合 README；但 `full` 判定仅看 `evaluation is None / not fresh / gap`（`live.py:1101`），未看 `evaluation.status == 'hold'`，过期 hold 后的顺序新鲜帧走增量路径；且版本回退（如 v3→v2）同样仅“全量重建”并接受旧观测、把 `self.version` 回退为 2，未拒用旧版本乱序观测。 |
| 5 输出与全量 `evaluate_live` 完全同语义 | FAIL | 常规路径 cells/edges/summary/transitions/limits/status 与全量逐项相等（测试与探针确认）；但过期 hold 恢复场景不等价：未观测静态度格保留上次 `hold_stale/observation_expired` unknown，边保留 `hold_stale` unknown，而全量返回 `live_missing` 格与 `live_endpoint_not_passable` blocked 边，且 `status` 被置为 `ready`。 |
| 6 测试场景覆盖（单格/远端/乱序/多层台阶/包络边缘/随机） | FAIL | 覆盖单格变化、丢失/删除/unknown、2 层台阶单边、依赖邻域、4→6 版本断档、随机 20 步逐帧等价；缺少显式“乱序”（版本回退/旧观测重放）负控、缺少“包络边缘”（`covered=False`/覆盖边界/缺失孔洞边界）增量用例、缺少多级台阶链（现有 `two_layer_map` 仅 low/high 各 1 格 2 条对向边）用例；README 所列“多层台阶”覆盖有限。 |
| 7 耗时证据 | FAIL/PARTIAL | 只有 `evaluate_cell` 调用计数，无实际 wall-clock 耗时；且 `calls_full=400` 只统计循环外 1 次全量评价（20×20 格），循环内 20 次全量对照未挂计数，属于“1 次全量 vs 20 次增量”的不同口径，不能直接作为同序列全量耗时基线。 |
| 8 README 与实物一致 | FAIL | “新鲜度失败时拒绝沿用增量结果并调用全量 evaluate_live 重建”在过期恢复帧不成立；“输出字段/通行语义与全量逐项一致”在过期恢复场景不成立；“维护关联边表”与实际每次全扫边表不符；README 未记录乱序/包络边缘缺失。 |
| 9 通行语义不变 | PARTIAL | 所有分支最终 `passable` 仍 fail-closed，未发现把 blocked/unknown 判为可通行；但过期恢复后残留 `hold_stale` 元数据与错误原因码与全量不同，影响依赖该 reason/transition 的消费判定与等价性断言。 |
| 10 边界 | PASS | README 明确仅 x86 受控测试、真机/ARM NOT_RUN、不 push；未新增 Gazebo。 |

## 3. 阻断缺陷（可复现）

### B1. 过期 hold 后的顺序新鲜更新未全量重建，输出与全量不等价

- 位置：`live.py:1099-1110`。过期帧 `fresh=False` 时走全量 `evaluate_live` 得到 `status=hold`，同时把 `prev_rows` 重置为 `{}`；下一帧新鲜且 `version == prev+1` 时 `full` 为假，进入增量分支。
- 复现（只读探针，`two_layer_map`）：v1 新鲜 ready → v2 过期观测（`stamp=800.0, now=1000.5, max_age_s=100`，`status=hold`，与全量相等）→ v3 新鲜、`version=3`、观测 `cells=[]`（或仅 `low` 一格）。
  - 增量结果：`status=ready`，`full_rebuilds` 仍为 2，`incremental_updates=1`；`low/high` 仍为 `hold_stale/observation_expired`，双向边仍为 `hold_stale/observation_expired`。
  - 全量 `evaluate_live` 同输入：两格均为 `live_missing/live_missing`，两向边均为 `live_endpoint_not_passable`。
  - `assertEqual(inc_result, full)` 为 `False`。
- 影响：违反“新鲜度失败拒用旧结果并全量重建”和“输出与全量逐项一致”；修复方向：`full` 判定纳入 `self.evaluation.get('status') != 'ready'`，或 hold 后置强制全量标志并在恢复帧清空所有缓存结果/依赖。

### B2. `dependency_valid` 失效不持久，缺失/unknown 依赖下一帧可错误恢复有效

- 位置：`live.py:999-1014` 与 `live.py:1115`。`dependency_valid` 只检查当前 `last_changed`（上一帧变化集）与依赖格的 3×3 邻域交集，不记录依赖注册后的累计变化或显式失效状态。
- 复现：v1 注册 `route-a`（扫掠 `(0.25,0.25)`、`(0.75,0.25)`，res=0.1）→ v2 邻域格 `(4,3)` 置 `unknown`，`dependency_valid('route-a') == False`（正确）→ v3 仅远端 `(19,19)` 置 `unknown`，`dependency_valid('route-a') == True`（错误）；此时 v2 改变的路径邻域格在评价结果中仍保持 `unknown`，但依赖被判定有效。
- 影响：违反“丢失/格删除/unknown 触发失效”“依赖不明拒用旧结果”；若消费端不是每帧都即时检查并重建依赖，可在后续帧复用已失效路径结果。修复方向：为每个依赖记录失效标志/注册版本或基准 epoch，命中邻域变化即永久失效直至重新注册或全量重建。

### B3. 版本回退/乱序旧观测被接受并回退当前版本状态（且无乱序测试）

- 位置：`live.py:1099-1107`。仅判断 `version != self.version + 1`，对 `version <= self.version` 也走全量重建，随后 `self.version = version`，用旧版本观测覆盖当前评价并返回 `status=ready`。
- 复现：v1 正常 → v3 新鲜更新 → 收到更旧的 v2 观测（stamp 仍新鲜）时 `update(..., version=2)` 被接受，`inc.version == 2`、`status=ready`、对应旧几何重新可通行。
- 影响：乱序旧版本未拒用，版本/地形状态可回退，不符合 fail-closed 版本纪律；任务卡验收要求“乱序”等价性/负控证据，但测试文件无任何乱序或版本回退断言。修复方向：显式检测 `version <= self.version`（或 stamp 回退）并拒用/标记 stale，仅对连续过期/向前断档按策略重建。

### B4. 验收要求的覆盖与证据不齐（阻断验收第 2 条）

- 缺“乱序”增量负控（见 B3）；缺“包络边缘”增量对照（现有用例所有格 `covered=True`，无 `covered=False` 覆盖边界/缺失孔洞边界）；缺多级台阶链（仅 2 层 1 对格）；无真实耗时读数，且计数基线口径错位（`full_calls` 只计 1 次全量 400 格，未对循环中 20 次全量对照计数）。

## 4. 非阻断残余

1. `IncrementalLiveEvaluator` 未接入任何生产消费端（`LiveObservationFeed` / `scan_local_bridge` / `local_native` / `route_execution` 均未引用），当前仅为孤立 API + 单测；与 D 卡“增量地形评价”作为独立能力可接受，但尚未产生系统收益。
2. 依赖扫掠仅按 XY 格及 3×3 邻域记录，忽略 `surface_id`（跨面同 XY 过失效、保守安全）与 z/时间维度；`register_dependency` 无参数/点格式校验，空点集依赖恒返回 True。
3. 增量更新每次仍全扫 `view_edges` 并重建所有 `transitions`/`summary`，大图下复杂度仍 O(N+E)（仅格/边评价函数调用省下），README 的“边表/索引”表述强于实现。
4. `reset()` 不清零 `last_changed`/计数器；`version=None` 时 `self.version` 不复位且版本连续性检查被跳过。
5. 测试 `test_random_sequences_equal_full_and_incremental_cheaper` 内留有未使用函数 `counting`；随机序列只做单次编辑且版本严格递增，未覆盖多格同帧、`covered` 翻转、乱序与过期恢复。
6. `computed` 指标不在测试/证据中使用；`recomputed_cells` 只统计增量帧，口径未在 README 说明。

## 5. 最终判定

**FAIL**。提交 `263fc3d41c0d5d581e925c00e2767c49316f0a76` 实现了基本的变化格/关联边增量重算，常规连续帧与随机序列可复现与全量等价，101 tests 证据中新增 3 条用例通过；但 B1（过期 hold 恢复后输出与全量不等价且残留 hold 元数据）、B2（依赖失效不持久）、B3（乱序旧版本被接受并回退状态）为阻断性语义缺陷，B4 任务卡要求的乱序/包络边缘/真实耗时证据缺失，README 的“逐项一致/全量重建”表述与实物不符。需修复并补测后重提复核。
