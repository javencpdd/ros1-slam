# L1 报告 · d6bb316a（R5-01B 全链 quick 预演，任务 T-20261207-42）

- 验证方：独立 L1（只读核验，未改源码/运行态）
- 提交全 SHA：`d6bb316a4409dd4187c0373279b1ebb162a3748d`
- 核验时间：2026-12-07（宿主）
- 结论：**PASS（附 2 项一致性注记，不影响表中读数）**

## 1. 提交面（PASS）

`git show --stat d6bb316a`：14 文件、+1135 行，全部位于
`note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/`，即 README_PREVIEW.md 一份、
evidence_preview/ 下 12 个计划 JSON + quick_rc.txt。纯文档提交，无代码/运行态改动。

## 2. JSON ↔ README 表（PASS）

逐份解析 12 JSON，与 README_PREVIEW 表格逐行比对，全部一致：

| 计划 | JSON verdict | counts(P/F/预期) | failures | 与表一致 |
| --- | --- | --- | --- | --- |
| mapping | PASS | 9/0/9 | — | 是 |
| local_planning | PASS | 4/0/4 | — | 是 |
| perception | PASS | 1/0/1 | — | 是 |
| terrain | PASS | 1/0/1 | — | 是 |
| traversability | PASS | 1/0/1 | — | 是 |
| localization | FAIL | 2/4/6 | pose_contract, extrinsics, status_contract, adapters | 是 |
| global_planning | FAIL | 5/1/6 | support_planner | 是 |
| tracking | FAIL | 0/1/1 | monitor | 是 |
| safety | FAIL | 12/3/15 | velocity_limit, framework, gates | 是 |
| navigation | FAIL | 2/3/5 | app, bt_assembly, bt_swap | 是 |
| integration | FAIL | 5/2/7 | build_entrypoints, framework | 是 |
| map_views | INVALID | 0/0/0 | quick 选择为空（reasons=["empty selection"]） | 是 |

合计 5 PASS / 6 FAIL / 1 INVALID。quick_rc.txt 各 rc 值与对应 JSON 吻合
（FAIL=1、PASS=0、map_views=9）。

## 3. 边界与非正式声明（PASS）

README_PREVIEW 明示：非正式预演、基线 `9a61c184`、「对象为最终源码树（HEAD），**不是**
44cfd73e 安装态」、「`--quick` 子集，非全分母」、「**本预演不构成 R5-01 通过**」；
残余段完整保留五项硬前置（R4-07 债 O 签字、BLD 负控、44cfd73e 唯一运行身份、
0.15m/SCAN/Safety、Lab NOT_RUN）。未出现任何 R5 PASS 声称。

## 4. 复现抽跑（未执行）

受 6 次工具调用预算与只读约束限制，未抽跑 `local_planning --quick`；
结论仅基于 12 份入证 JSON 与文档互证，不带运行态复现声明。

## 注记（不影响 PASS）

- N1：`quick_rc.txt` 仅 11 行，缺 `mapping`；与 12 行表相比不完整。
- N2：`mapping.json` 为 `quick=false`、scenario `host_full`、selection `full`（9/9 全量），
  而 README 标题与第 2 条称「12 计划 quick」「非全分母」；mapping 实为全量宿主跑。
  表中 mapping 行读数本身与 JSON 一致，故不构成误报，仅为口径不一致，建议后续更正措辞或补注。