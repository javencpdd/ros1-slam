# R5-01 安装态增量复跑 · 代际 f54652f5（C16 后）

> 2026-12-08。任务 `T-20261208-35`。目的：C16Handler 消费逐点 time（`eae1b172`+`f0a8c8a6`）
> 改变 faster_lio 二进制后，在新正式代际复跑 12 计划安装态矩阵与 M2 四工况，
> 使 R5-01 结果继续绑定当前源码，而不是只停留在 `23f4d62a…`。

## 0. 身份与绑定

| 项 | 值 |
| --- | --- |
| 源码提交 | `eae1b1723ddbc68f6fd7d3499c7287e6a197ff93`（C16）＋`f0a8c8a60094f88a3c6bfd2419d2383b02be1804`（L1 订正）；构建后 HEAD `7b47e0f3` 仅文档 |
| 安装代际 | `f54652f571dd004da4b9bdbcee1d775102594e4f71fb9a8283c5a03aa0ce1717` |
| identity | `797c0b1a652aae459126e5f97eca92e5d3a71f1a4fe11d5bcd3a977c8d7dbc9e` |
| 对照代际 | `23f4d62a…`（identity `cb0afd77…`，T-70/T-71 基线） |
| LIO 二进制 | `libfaster_lio.so` `5e4ec9bf…`；旧代际 `8d76dcfa…`（C16 未消费 time） |
| 运行环境 | 镜像 `ros1-slam:noetic-sim-builder`；`V8_VERIFY_CONTAINER=1`；业务包只从该代际 install 解析 |

## 1. 12 计划安装态矩阵（`evidence_matrix_f54652f5/`）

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

- 与 `23f4d62a…` 基线**逐计划一致**（57/2/2，61 套件）；`integration.build_entrypoints`
  为 source build-entrypoint 用例，安装场景 NOT_RUN；`map_views.views` 仍为 R3-03 scope NOT_RUN。
- 59 份 `*.imports.json`（57 PASS + 2 known-red）全部 `outside=[]`、`source_business=[]`；
  例如 `mapping.map_service` 的 `map_service` 解析到
  `<install>/lib/python3/dist-packages/map_service.py`。
- 口径：测试用例文件本身按允许范围从仓库 `/opt/harness` 读取（夹具），
  **被测业务模块、节点与运行资源只从安装树解析**；import 守卫以
  `outside=[]/source_business=[]` 区分二者。
- 每计划原始文件：`<plan>.out`、`<plan>.rc`；汇总 `matrix_summary.json`。

## 2. 三项登记红复核（`red_local_execution_known_red.out`、`red_local_pose_mux.out`）

| 套件 | 实跑 | 判定 |
| --- | --- | --- |
| `local.execution_known_red` | `Ran 27 tests`，**3 ERROR / 0 FAIL**，rc=1（期望 1） | 3 ERROR 均为 `E_LOCAL_SUPPORT: start requires a matching z support`；traceback 显示 `planner_core.py` 从该代际 `<install>/lib/lite3_local_planning/` 加载。登记原文“6 FAIL/3 ERROR”发生成分漂移，与 `23f4d62a`/源容器读数一致，**不销红** |
| `local.pose_mux` | `Ran 82 tests ... OK`，rc=0（期望 1） | 全过但登记红保留（R0 234 项第 7 失败未复现），**不自行改写 expected** |
| `map_views.views` | 未跑 | `map views suite is R3-03 scope`，NOT_RUN |

## 3. M2 四工况（`evidence_runtime_f54652f5/`）

`scripts/verify/m2_loop_runner.sh --case all --product <f54652f5>/install`；四例 `result.json` 全 `ok=true`。

| 工况 | 本代际读数 | 23f4d62a 基线 |
| --- | --- | --- |
| normal | **PASS**；终点距目标 **0.0037 m**（tol 0.15）；最后 1 s 位移 0；`outside_active=0` | 0.0061 m |
| obstacle | **PASS**；真实障碍 81 帧；穿透采样 **0**；最小中心距 **0.216 m**；清障后 0 位移 | 81 帧、0、0.208 m |
| cancel | **PASS**；ACK **0.043 s**；10 s 窗 **201 采样 / 0 非零**；旧戳重放 0 位移；新任务 **0.2634 m** 受理 | ACK 0.061 s；200/0；0.4418 m |
| locloss | **PASS**；1 s 归零；恢复后 10 s 位移 **0**；`bt_failed_record=false`；末命令 0 | 同型，恢复 0 |

- 运行身份（`normal_r1/runtime_identity.txt`）：`nav_platform`、`nav_maps`、`lite3_local_planning`、
  `nav_bt`、`navigation_safety`、`hdl_localization`、`livox_laser_simulation` 全落该代际 install；
  `app_runner.py`、`run_gate_relay.py`、`run_localization_source.py`、`run_local_ros_node.py`、
  `run_cmd3d_mux.py`、`run_global_far.py`、`run_mapping_online`、`sim_adapter.py`、Gazebo world
  均从 install 启动；LIO 配置按允许范围读仓库夹具。
- 退净（`teardown_check.txt`，2026-12-08T00:14:02Z 起）：11537/11345 无监听；
  无残留 gzserver/rosmaster/roslaunch/app_runner/run_mapping_online 进程。
  L1 观察补记：四跑各留下 1 对辅助节点（robot_state_publisher / map_to_lio_world），
  属运行器清理范围外；已按日志 ID 定位 8 个 PID 全部 kill，post-kill `auxiliary-clear`，
  记录见同文件 `--- auxiliary cleanup` 段（不掩盖、不并入通过串）。

## 4. 未声称 / 阻塞

- 仿真结果不构成真机许可；ARM 实载 NOT_RUN。
- **Stage A 在本代际已单跑并 FAIL**：C16 消费 time 后 A④ 0.1182/0.1398/0.1515，
  `lio_loop` 113.2/148.7/199.7 m（`evidence_lio_c16/READING.md`）；A④ 不是 LIO 健康门。
- P4 HDL、G5、独立多层 two_floor 未跑：P4 仍卡 HDL 仿真定位发散 + `hdl_gate` 缺失，
  多层 two_floor 仍卡路径/执行后端；SCAN 障碍仍受 LIO 转向发散影响。
- 本卡不改判据、阈值、生产件；FAIL 原件保留；不写正式出口。

## 5. 证据清单（sha256 见 `manifest.sha256`）

- `matrix_console.out`、`matrix_summary.json`、12 × `plan.out/.rc`、59 × `*.imports.json`
- `red_local_execution_known_red.out/.rc`、`red_local_pose_mux.out/.rc`
- `evidence_runtime_f54652f5/{normal,obstacle,cancel,locloss}_r1/{result.json,runtime_identity.txt,runner.log,summary.json,...}`
- `evidence_runtime_f54652f5/runner_console.out`、`teardown_check.txt`