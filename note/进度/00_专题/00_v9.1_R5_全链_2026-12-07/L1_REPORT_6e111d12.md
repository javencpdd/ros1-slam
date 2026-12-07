# L1 独立复核 · 6e111d12 + 0a36a9b8（2026-12-07）

- 代码修复：`6e111d12a70d4b9dd72c642d7d1b8af322aa81a9`（bt_policy 去 ast.unparse）
- 证据落盘：`0a36a9b8645e50efe20451bd35cb106722ca66fb`（目标解释器 12 计划矩阵）
- 关联任务：T-20261207-53 / T-20261207-54；复核人 qoder（只读，未改被审对象）

## 结论

**PASS**（3 处口径注记，均不改变判定）

## 分项

1. **代码修复（6e111d12）PASS**。navigation 代码改动仅 `navigation/platform/nav_bt/scripts/test_goal_gate_policy.py`（+14/−1）：新增模块级 `_call_name(node)`（while 解 Attribute、Name 取 id、其余回退 `type(node).__name__`）；WiringTests 内 `ast.unparse(n.func)` → `_call_name(n.func)`，排序比较 `sorted((n.lineno, ...))` 与断言原样未动，无弱化。注记 A：`ast.unparse` 字面量仍存 6 处，全部为说明性文本——本测试 docstring「ast.unparse 仅 3.9+」及 R2-01 历史 note/证据原文留档；可执行调用点为 0。
2. **双解释器 PASS**。宿主 Python 3.10.12：`python3 -B -m unittest test_goal_gate_policy test_navigation_executor` → Ran 88 tests OK。容器 `ros1-slam:noetic-sim-builder`（Python 3.8.10，仓库 `/repo:ro` 只读挂载）同命令 → Ran 88 tests OK。
3. **证据（0a36a9b8）PASS**。`evidence_targetpy/`：12 个计划 JSON + `target_rc.txt`（navigation rc=1，修复前）+ `navigation_after_fix.json`（entrypoint banner 前缀，PASS 5/5）+ `.parsed`（首字符即 `{`，navigation.contract/bt_policy 等 5 条 PASS 记录）+ README 明示 12 计划 = 11 PASS + map_views 声明 NOT_RUN，且「仍非正式 R5（源码树、非安装态、R4-07 签字未完成）」。注记 B：12 计划与修复后证据实随 6e111d12 一同入仓，0a36a9b8 仅补 README 5 行 + `.parsed`；内容与矩阵口径一致，属提交切分差异。注记 C：target_rc.txt 中 map_views rc=9，与「声明 NOT_RUN」相符，未混入 INVALID。
4. **诚实性 PASS**。README 将 navigation 首轮失败归因 `ast.unparse`（Python 3.9+，3.8 无此属性）并登记修复与复跑；通篇无「正式 R5」「安装态通过」类表述，明确源码树 + R4-07 待签。

## 读数净值

| 项 | 读数 |
| --- | --- |
| 宿主 88 项 | OK（3.10.12） |
| 容器 88 项 | OK（3.8.10，ro 挂载） |
| navigation --quick 修复后 | PASS 5/5 |
| 12 计划终值 | 11 PASS + map_views NOT_RUN |
| 正式 R5 | 未主张（正确） |