# L1 独立复核报告 · T-20261215-05（Console 可用化）

- 复核员：`l1-t20261215-05-console-r2`（未参与施工，只读取证）
- 被审提交：`ac1ceb39`（父 `cf21a77d`），分支 `main`，工作树干净（`git status --porcelain` = 0 行）
- 被审卡：`.ai/tasks/T-20261215-05.md`
- 证据目录：`note/进度/00_专题/00_v9.1_CONSOLE_USABLE_2026-12-15/`
- 复核日期：2026-12-15 CST
- 轮次：**round2**（针对 r1 阻断项 F1 的订正提交收口审计）
- 复跑批数：4 次 shell 批（提交面/代码面 diff、README/note04 grep 与 ops pytest、registry `--check` 与工作树洁净、`static_expand.txt` 对照与 agent_contract 套件）

## 一、检查表

| # | 检查项 | 独立复跑读数 | 结果 |
| --- | --- | --- | --- |
| 1 | F1 闭合（计数订正） | `git show --stat ac1ceb39`：3 files changed, 60 insertions(+), 3 deletions(-)。README `:62-63` 现为「ops `test_world_registry` **4 passed**（ops 目录合计 1 failed + 5 passed：scenes 2 项中 1 过 1 基线红）」；`note/04_配置改动diff.md:9682` 现为「world_registry 4 passed（ops 目录 1F+5P 含 scenes 基线红）」。`grep -n -E "test_world_registry\|5 过\|5 passed"` 于两处文档：除上述口径句外无「5 过/5 passed」类误写（neither 存在"test_world_registry 5 过"表述）。独立跑 `PYTHONPATH=subprojects/console/console/ops python3 -m pytest subprojects/console/console/ops/test_world_registry.py -q -p no:cacheprovider` → `4 passed in 0.03s`，与记录一致（r1 实物为 4，r1 F1 的根因「5 passed 为 ops 目录合计」已被明确写入两处解释） | PASS |
| 2 | 订正提交面 / 无代码改动 | `git show --name-only --format= ac1ceb39` 仅 3 件：`note/04_配置改动diff.md`、`note/进度/00_专题/00_v9.1_CONSOLE_USABLE_2026-12-15/README.md`、`note/进度/00_专题/00_v9.1_CONSOLE_USABLE_2026-12-15/L1_独立复核报告_round1_FAIL.md`（r1 报告归档，纯文档）。`git diff cf21a77d ac1ceb39 -- navigation subprojects scripts tooling docker web README.md \| wc -l` = **0**（无任何代码/配置/脚本改动）。README `:10` 新措辞「`static_expand.txt`：flat 默认/`faster_lio`/`super_lio` 三态 + ramp `super_lio`」与 `static_expand.txt` 实际 4 个段头逐字一致（flat 默认 → `/faster_lio_online`；flat `faster_lio` → `/faster_lio_online`；flat `super_lio` → `/velodyne_relay /super_lio_online /super_lio_output`；ramp `super_lio` → `/velodyne_relay /super_lio_online`） | PASS |
| 3 | 不回归抽查 | `PYTHONPATH=subprojects/console/console python3 -m pytest subprojects/console/console/test_agent_contract.py -q -p no:cacheprovider` → `18 passed in 0.07s`（与 r1 读数一致）；`python3 subprojects/console/console/ops/world_registry.py --check` → `PASS  world registry: 17 worlds, 2 maps, 20 stack bindings`（rc=0，与 README `:14` 的「20 bindings」一致）；`git status --porcelain` = 0 行（工作树干净）。因 `ac1ceb39` 除 3 份文档外未触碰任何代码/数据树，r1 已证的 26 件作用域、`data/` 零改动、estimator 透传、双跑 bag 读数、归档 PCD 622,969 B、构建 BUILD_RC=0/544 targets、BT/world_scenes 基线红披露等均原样沿用 | PASS |
| 4 | 红旗检查 | ① 记录与实物相符：两处计数均改为 4 passed 且显式解释 ops 目录 1F+5P，实测 4 passed；② 订正未引入代码改动：代码面 diff = 0，仅 3 份 .md 文档；③ 未发现新红：test_agent_contract 18 passed、world_registry `--check` PASS、工作树干净。r1 非阻断观察 N1—N4 中，N3 的「README ramp 措辞略宽于证据」已由本次 `:10` 措辞收紧（明确指出证据只含 ramp `super_lio`），不再构成宽措辞问题；N1/N2/N4 为记录级/环境注，r1 已判定不阻断 | PASS |

## 二、Findings

### F1（r1 阻断项）——已闭合

- 原问题：README `:62` 与 note/04 `:9682` 将 ops 测试数写为「`test_world_registry` 5 过」，实物为 4 passed。
- 现状：两处均改为 4 passed，并补充「ops 目录合计 1 failed + 5 passed：scenes 2 项中 1 过 1 基线红」（note/04 作「ops 目录 1F+5P 含 scenes 基线红」），与独立复跑 `4 passed in 0.03s` 及 r1 实物读数一致。
- 结论：**闭合**。

### 新发现

- 无阻断项。无记录与实物不符、无订正引入的代码改动、无新红。

## 三、Verdict

**PASS（round2）**。被审 SHA `ac1ceb39`（父 `cf21a77d`）仅改动 3 份文档（README、note/04、r1 归档报告），代码/脚本/配置面 diff = 0；r1 唯一阻断 F1（ops 计数 5 误写）已订正为 4 passed 并如实说明 ops 目录 1F+5P（scenes 基线红），独立复跑 `test_world_registry` = 4 passed 与记录一致；`static_expand` 措辞已与实物四态逐字对齐；不回归抽查 `test_agent_contract` 18 passed、`world_registry --check` PASS（17 worlds / 2 maps / 20 bindings）、工作树干净。r1 结论中除 F1 外的所有 PASS/基线红/非阻断观察保持有效。T-20261215-05 复核收口通过。

---

机读绑定补全（归档注记，不改变 verdict）：被审提交完整 SHA-1 = ac1ceb39b5532077ad7fc9b50cd3d650e1000496（12 位前缀 ac1ceb39b553）；父提交 cf21a77dd34e434ff60bc987d834d5eec6cb2480。
