# L1 独立抽查 · Bridge 坑位预检硬前置（6325f3cb）

- 被审提交：`6325f3cbd52df30747bb979ac450d12199654bdc`（feat(agent): Bridge 坑位预检硬前置）
- 被审任务卡：T-20261207-03；抽查日期：2026-12-07
- 抽查者：qoder 独立上下文子代理（L1 抽查，只读；未改代码/git，未参与该提交）
- 结论：**PASS**（行为与声明一致；附 4 条记录级 caveat，无阻断项）

## 1. 代码核对（与声明一致）

- `scripts/agent/pitfall_preflight.py`：`SENSITIVE_PREFIXES` = navigation/、ws/、subprojects/、docker/、scripts/、tooling/、workspaces/（L35-37）；docs-only 在 `validate_artifact` 提前放行（L309-310 `if not req["required"]: return True, []`）；指南失效靠 `guide_sha256` 比对（L314-315）、候选清单重算（L319-323）。
- `bridge.py` 接线：`new` 写 `pitfall` 字段（L801 `task_policy`）；`claim` 闸门在持有者/残留检查之后（L1176-1183，scope 取 `normalize_scope(t.get("scope"))`，L1166）；`done` 在 `require_holder` 后重核（L1432-1440）；`render/resume/任务卡` 显示「必须/豁免/未登记」三态（L540、589-592、904-915、1700）。

## 2. 测试读数

- 指定命令 `python3 -m pytest test_pitfall_preflight.py test_bridge_gates.py -q` → **3 passed**（0.04s）。但 `--collect-only` 显示仅收集 3 个用例（test_pitfall_preflight.py 3 个函数；test_bridge_gates.py `def test_` 为 0，它是独立脚本，pytest 不执行其 112 条断言）。
- 直跑脚本：`python3 test_pitfall_preflight.py` → 「✔ 12 条全绿」；`python3 test_bridge_gates.py` → 「✔ 112 条全绿」。提交声称的 12/112 属实，但**给定 pytest 命令并未真正跑 gates 套件**（caveat 1）。

## 3. 沙箱独立复现（/tmp/l1pf 浅克隆，一次性，不碰真库）

| 场景 | 观测 |
|---|---|
| docs-only 卡（scope note/foo.md）claim，无预检 | 放行：`claimed T-20261207-02 -> qoder generation=1`；任务卡显示「豁免」 |
| 敏感卡（scope scripts/agent/x.py）claim，无预检 | 拒绝：`坑位预检未通过，拒绝 claim：缺少预检文件 .ai/pitfall/T-20261207-01.json` |
| `pitfall_preflight.py init` + 填 reviewed（含全 false）+ `validate --require-reviewed` | init 生成 20 条候选；`[ok] 坑位预检通过`；随后 claim 放行 generation=1 |
| init 后修改指南再 done（真提交 SHA + 合法证据路径） | 拒绝：`指南已变化（sha256 不符）；重新 init` |
| 重新 init + 填 reviewed 后再 done | 放行：`done T-20261207-01 (1 份证据)` |
| 合成历史卡（删掉 `pitfall` 字段）claim | 放行，无需预检 |

任务卡渲染亦验证：敏感卡「必须（命中代码 / 构建 / 运行 scope）…」，文档卡「豁免（docs-only / 未命中敏感路径）」。

## 4. 历史卡豁免发现（真实卡 T-20261207-03）

- 事实：该卡 `created_at=2026-12-07 02:30:41`，`pitfall` 字段**不存在**；闸门提交 `6325f3cb` 时间 02:39:14；claim 代次 2 成功，`.ai/pitfall/T-20261207-03.json` 不存在。
- 代码豁免条件（claim L1178、done L1433）：`if (t.get("pitfall") or {}).get("required"):` —— 字段缺失 → 空 dict → falsy → 跳过预检。即豁免按「字段缺失」判定。
- 文档 `note/09` §1.1：「2026-12-07 前建的历史卡（无 `pitfall` 字段）不追溯」。
- 判定：**意图一致、行为正确**（闸门实现卡本身必然是前闸门卡，不追溯是鸡生蛋问题的正确解法）。但文档措辞以日期划线，而本卡日期是 2026-12-07（仅早于闸门提交 9 分钟），严格读「2026-12-07 前」并不覆盖它；实际操作条件是「无 `pitfall` 字段」。建议下轮把 §1.1 措辞改为按字段缺失表述（措辞 gap，非行为缺陷）。

## 5. L1 可映射性评估（预检 → 实际改动）

- 预检 JSON 记录：`scope`、候选+`reviewed`、`guide_sha256`、`guide_commit`、`created_at`；done 在 state 记录 `--commit`。L1 可据此 `git show <commit> --stat` 对照 scope、抽 `applicable=true` 条目核对 diff——映射**可做但全靠人工**。
- 结构性缺口（均属文档声明的「只强制留痕」范围）：
  a) `.ai/` 不入 Git（契约 §11），预检文件主机本地、跨主机/异地 L1 看不到；正式 L1 证据须手工复制进 `note/` 才可持久存证。
  b) 预检 JSON 不绑定 commit/diff，`created_at` 为自报；claim 闸门保证「先预检后开工」，但留痕与实际改动无机械关联。
  c) `reviewed` 仅校验 bool+非空理由：沙箱实测 20/20 全 `applicable=false` 也可通过；若全 false，§1.1 要求的「至少抽 1 条 applicable=true」无样本可抽。
  d) done 未见「改动文件 ⊆ scope」闸门（grep 无此类报错路径），scope 对 diff 的约束主要靠 claim 时策略与人工复核。

## 6. 结论

**PASS**：commit 6325f3cb 声称的敏感/豁免/失效三类行为在代码与一次性沙箱中独立复现无偏差；12/112 断言实跑全绿（脚本直跑）。caveat：pytest 命令不覆盖 gates 套件；§1.1 日期措辞 vs 字段缺失判定；`.ai` 不入库限制跨主机 L1；reviewed 可全 false。以上均为记录/流程级修正建议，不要求本提交返工。