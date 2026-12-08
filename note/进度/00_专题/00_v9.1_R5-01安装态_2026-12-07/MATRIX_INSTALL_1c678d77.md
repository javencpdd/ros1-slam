# R5-01 安装态增量复跑 · 代际 1c678d77（卡 B dump 默认关）

> 2026-12-08。任务 `T-20261208-41`。目的：卡 B 只读 dump（默认关闭）产生新代际后，
> 在 `1c678d77…` 上复跑 12 计划安装态矩阵与 M2 四工况，确认默认关路径无回归。

## 0. 身份与绑定

| 项 | 值 |
| --- | --- |
| 代码提交 | `a004b613`（卡 B：dump 默认关闭；HEAD `c3090b59` 仅文档） |
| 安装代际 | `1c678d772ab7a6472a602e087012fbb2af22d041d66b1b61cd5c14792fe79b7a` |
| identity | `edebd4c12e9561cb9e033d94fd29c2c5c66fe06cf16439fa70bdfaf01cc2d1af` |
| 对照代际 | `f54652f5…`（C16 后，T-35） |
| dump 状态 | **默认关**：本卡所有运行未设 `debug/state_dump_*`，无 `state*.jsonl`、无 `[state-dump]` 日志 |

## 1. 12 计划安装态矩阵（`evidence_matrix_1c678d77/`）

| 计划 | verdict | PASS | FAIL | NOT_RUN | 计划 rc |
| --- | --- | --- | --- | --- | --- |
| mapping | PASS | 9 | 0 | 0 | 0 |
| localization | PASS | 7 | 0 | 0 | 0 |
| global_planning | PASS | 6 | 0 | 0 | 0 |
| local_planning | FAIL | 4 | 2 | 0 | 1 |
| tracking | PASS | 1 | 0 | 0 | 0 |
| perception | PASS | 1 | 0 | 0 | 0 |
| terrain | PASS | 1 | 0 | 0 | 0 |
| traversability | PASS | 1 | 0 | 0 | 0 |
| navigation | PASS | 5 | 0 | 0 | 0 |
| safety | PASS | 15 | 0 | 0 | 0 |
| integration | INVALID | 7 | 0 | 1 | 9 |
| map_views | INVALID | 0 | 0 | 1 | 9 |
| **合计** | — | **57** | **2** | **2** | — |

- 与 `f54652f5`/`23f4d62a` 基线**逐计划一致**（57/2/2，61 套件）；
  `local.execution_known_red` 与 `local.pose_mux` 仍为登记红，`map_views.views` 仍 R3-03 NOT_RUN。
- 59 份 `*.imports.json` 全部 `outside=[]`、`source_business=[]`。

## 2. M2 四工况（`evidence_runtime_1c678d77/`，全 PASS）

| 工况 | 本代际 | f54652f5 对照 |
| --- | --- | --- |
| normal | **PASS**；终点距目标 **0.0023 m** | 0.0037 m |
| obstacle | **PASS**；穿透 **0**；最小中心距 **0.2125 m** | 0 / 0.216 m |
| cancel | **PASS**；ACK **0.049 s**；10 s 窗 **201 采样 / 0 非零** | 0.043 s / 201 / 0 |
| locloss | **PASS**；恢复后 10 s 位移 **0** | 0 |

- 运行身份：`nav_platform`、`nav_maps`、`lite3_local_planning`、`nav_bt`、`navigation_safety`、
  `hdl_localization`、`livox_laser_simulation` 全落该代际 install；`app_runner`、各节点与
  world 从 install 启动（`normal_r1/runtime_identity.txt`）。
- 退净（`teardown_check.txt`）：端口清空；核心进程零残留；四跑各遗留 1 对辅助节点
  （robot_state_publisher/map_to_lio_world），已按日志 ID kill 并记 `auxiliary-clear`。

## 3. dump 默认关的运行时证据

- 四工况与矩阵运行均未传入 `debug/state_dump_en`，证据目录无 `state*.jsonl`，
  M2 日志无 `[state-dump]`；源码默认 `false`（`laser_mapping.h`）、启用才 open。
- 因此本代际的运行结果与 `f54652f5` 同型，属“无 dump 的默认路径”，不是 dump 生效读数。

## 4. 边界

- 仍不改判据、阈值、launch；Stage A 的 FAIL 结论与 LIO 阻塞不变；
  P4/SCAN/多层仍按原阻塞登记；不写正式出口。
- 证据：`evidence_matrix_1c678d77/{plan.out,plan.rc,*.imports.json,matrix_console.out,matrix.rc}`、
  `evidence_runtime_1c678d77/{case}_r1/…`、`runner_console.out`、`teardown_check.txt`。