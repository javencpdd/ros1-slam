# R5-01B 全链预演（2026-12-07，非正式；mapping 全量 + 其余 quick）

- 任务卡 `T-20261207-42`；基线 `9a61c184`；对象为最终源码树（HEAD），**不是** 44cfd73e 安装态；使用 `--quick` 子集，非全分母。
- 命令：mapping 为**全量**（9/9，hst 宿主全分母）；其余 11 计划 `--quick`。原始 JSON `evidence_preview/`，`quick_rc.txt` 含 12 行 rc。
- **本预演不构成 R5-01 通过**；仅暴露当前源码树下各计划的初步状态与失败面。mapping 全量 PASS 属宿主源码树，不等于安装态正式回归。

## 结果（12 计划）

| 计划 | rc | verdict | counts（PASS/FAIL/预期） | 失败套件 |
| --- | --- | --- | --- | --- |
| mapping | 0 | PASS | 9/0/9 | — |
| local_planning | 0 | PASS | — | — |
| perception | 0 | PASS | — | — |
| terrain | 0 | PASS | — | — |
| traversability | 0 | PASS | — | — |
| localization | 1 | FAIL | 2/4/6 | pose_contract, extrinsics, status_contract, adapters |
| global_planning | 1 | FAIL | 5/1/6 | support_planner |
| tracking | 1 | FAIL | 0/1/1 | monitor |
| safety | 1 | FAIL | 12/3/15 | velocity_limit, framework, gates |
| navigation | 1 | FAIL | 2/3/5 | app, bt_assembly, bt_swap |
| integration | 1 | FAIL | 5/2/7 | build_entrypoints, framework |
| map_views | 9 | INVALID | 0/0/0 | empty selection（quick 下无套件） |

## 判读

1. **5 PASS / 6 FAIL / 1 INVALID**。FAIL 集中在定位契约/外参、安全速度限制与门禁、导航 BT 装配、跟踪 monitor、集成入口与框架；这些是 R5-01 正式回归的真实缺口，不是本预演引入。
2. `map_views` INVALID 是 `--quick` 选择为空（非失败），正式须非 quick 全量。
3. 所有失败原始输出已保留；不在本片修复，转 R5-01 正式执行与对应切片。

## 残余

- 正式 R5-01 仍受五项硬前置阻断（R4-07 债 O 签字、BLD 负控、44cfd73e 唯一运行身份、0.15m/SCAN/Safety、Lab NOT_RUN）。
- 本预演运行于源码树 Python 3.10 宿主；正式须在目标容器/安装态绑定真实运行身份。

## 附：rc 口径

`quick_rc.txt` 记录的是 **CLI 退出码**（`verification verify` 对 FAIL 返回非零、INVALID 返回 9）；JSON 结果本身**没有** `rc` 字段。复跑 `tracking --quick` 得 `verdict=FAIL, CLI rc=1`，与本清单一致。

## 修复后复跑终值（2026-12-07，R5-01C～I 后）

| 计划 | 预演初值 | 修复后 | 说明 |
| --- | --- | --- | --- |
| tracking | FAIL | PASS | enforcement 回退深度（`cc27eaa9`） |
| localization | FAIL 2/4 | **PASS 6/6** | catalog cwd/paths + TEB 退役（`8875d996`/`274e7b75`） |
| global_planning | FAIL 5/1 | **PASS 6/6** | support_planner 依赖（`598e4a94`） |
| safety | FAIL 12/3 | **PASS 15/15** | 路径/cwd（`d479ece0`） |
| navigation | FAIL 2/3 | **PASS 5/5** | 套件路径+安全包索引（`d923f055`） |
| integration | FAIL 5/2 | **PASS 7/7** | runtime_env/转发壳/退役计数同步（`77e625a3`） |
| map_views | INVALID | INVALID | 全量 1 套件声明 NOT_RUN「suite is R3-03 scope」；三态不入串 |
| 其余 5 项 | PASS | PASS | 不变 |

结论：**11/12 计划 PASS，map_views 1 项声明 NOT_RUN**。仍未正式 R5：需安装态 44cfd73e 全量、R4-07 债 O 签字与 r4-07 终验。
