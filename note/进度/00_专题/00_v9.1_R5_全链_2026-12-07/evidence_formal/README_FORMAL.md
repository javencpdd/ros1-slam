# R5-01 正式矩阵证据 · 12 计划 full 容器实跑（2026-12-07）

- 任务卡：`T-20261207-61`；前置：`T-20261207-60`（R5-01M 容器场景，572b32e9 L1 PASS）。
- 运行身份：代际 `44cfd73e28b8b89722f2537055eab10d2755c812ae738ef2a3277acdade0544b`
  （`install.ready.json` → identity_sha256 `314a3fec700acfd80ca70494d0d21206cb1b12a2a5bc6fe9aa9ba83be627b4d3`）。
- 运行环境：镜像 `ros1-slam:noetic-sim-builder`
  `sha256:09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`（Python 3.8.10 / ROS Noetic）。
- 入口：`V8_VERIFY_CONTAINER=1`；场景 `container_full`；仓库只读挂载 `/opt/ros1-slam`。
- 命令模板：

  ```bash
  docker run --rm -v /home/jack/ysc-code/ros1-slam:/opt/ros1-slam:ro -w /opt/ros1-slam \
    -e PYTHONPATH=/opt/ros1-slam/navigation/verification -e V8_VERIFY_CONTAINER=1 \
    --entrypoint bash ros1-slam:noetic-sim-builder -lc \
    'for p in mapping localization global_planning local_planning tracking perception terrain \
      traversability navigation safety integration map_views; do \
      python3 -B -m verification verify $p; done'
  ```

## 1. 矩阵结果（原始：`formal_full_container.out`）

| 计划 | 期望套件 | PASS | FAIL | NOT_RUN | 计划 rc | spec_id | 计划判决 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| mapping | 9 | 9 | 0 | 0 | 0 | `mapping:container_full:58d65eb4ab56` | PASS |
| localization | 7 | 7 | 0 | 0 | 0 | `localization:container_full:72021454e875` | PASS |
| global_planning | 6 | 6 | 0 | 0 | 0 | `global_planning:container_full:9cb7a5d3d460` | PASS |
| local_planning | 6 | 4 | 2 | 0 | 1 | `local_planning:container_full:5879faed6e0c` | FAIL |
| tracking | 1 | 1 | 0 | 0 | 0 | `tracking:container_full:f1da07eb4a7f` | PASS |
| perception | 1 | 1 | 0 | 0 | 0 | `perception:container_full:f328e6094dcd` | PASS |
| terrain | 1 | 1 | 0 | 0 | 0 | `terrain:container_full:5c29ec8aeee8` | PASS |
| traversability | 1 | 1 | 0 | 0 | 0 | `traversability:container_full:d6ab34089f40` | PASS |
| navigation | 5 | 5 | 0 | 0 | 0 | `navigation:container_full:83fb362af15e` | PASS |
| safety | 15 | 15 | 0 | 0 | 0 | `safety:container_full:105461f95be1` | PASS |
| integration | 8 | 8 | 0 | 0 | 0 | `integration:container_full:e1a594f73267` | PASS |
| map_views | 1 | 0 | 0 | 1 | 9 | `map_views:container_full:5467b5e13b4b` | INVALID |

合计：61 套件 = 58 PASS + 2 FAIL（均为登记 known_red）+ 1 NOT_RUN（既有声明）。
计划判决：10 PASS / 1 FAIL / 1 INVALID；INVALID 不入 PASS 串。

## 2. local_planning 两个 FAIL 的红基线成分核对

两套件均为 `expected_rc=1, known_red=True` 的登记红；本轮**不把 FAIL 改写为 PASS**，只留读数。

1. `local.execution_known_red`（`test_execution`，27 tests）
   - 登记口径：6 FAIL / 3 ERROR，R0 基线 `b04bb072`。
   - 本轮实跑（`local_execution_full.out`）：`Ran 27 tests`，`FAIL: 0`、`ERROR: 3`，
     `FAILED (errors=3)`，rc=1 与 expected 相符。3 个 ERROR 均为
     `E_LOCAL_SUPPORT: start requires a matching z support`
     （`local_native/planner_core.py` resolve）。
   - 结论：红未消失但**成分偏移**（6 FAIL 未复现，3 ERROR 保留），待裁定是否重登记。
2. `local.pose_mux`（`test_pose_mux` 等 6 模块）
   - 登记口径：80 tests，79 pass + 第 7 个 234 基线红 `test_mid_step_catchup`，R0 `b04bb072`。
   - 本轮实跑（`local_pose_mux_full.out`）：`Ran 82 tests ... OK`，rc=0，expected=1。
   - 结论：登记红**未复现**，且用例数 80→82。判决器按 expected 不一致仍记 FAIL，属保守保留。
- 追踪件 `local_planning_known_red_verbose.out` 为容器内未带开关的 explicit 抽取
  （`scenario_id=explicit`）；读数主证据是上述两份 `*_full.out`（container_full）。

处置：两条移交 R5-02 技术债终审逐笔裁定（重登记 expected/known_red、修复、或保留并说明）；
本卡不自行改登记、不代签“红已修”。

## 3. map_views NOT_RUN

`map_views.views` 为既有声明 `not_run_reason="map views suite is R3-03 scope"`，本轮未变更声明。
计划判决 INVALID，不构成 R5 通过。

## 4. 安装态边界（不声称的部分）

- 本矩阵是**源码树套件在目标容器运行时中的功能回归**，不是 dist-packages 安装态全量矩阵。
- 安装态证据另行存在：代际 44cfd73e 的 `install.ready.json`（identity 314a3fec…）、
  R4-06 代际构建与 `verify_install` 读数、R3-03C `map_service.__file__` dist-packages 探针。
- “安装态全量矩阵 / 最终门禁链（`dev.py`、`gate_chain`、`p4_judge`）”仍未执行，R5-01 不予声称完成。

## 5. 未覆盖 / 后续义务（原样保留）

0.15 m 正式到达与停稳；SCAN 停稳裁决；FAR 跨层记录；Safety 最终授权；
OPN-03 在线 CAP（未签前 NOT_RUN）；Lab 实跑（资产/引擎）NOT_RUN；R5-02、R5-03。

## 6. 证据文件（sha256）

```text
1ae85b8edcf30745d0700920b10c39a6501c78188545b84682836124de969064  formal_full_container.json
8ea4ea5ad979fbb302a6b62cd6afe2e9a3cf917d2d5e165c2943045077e937e6  formal_full_container.out
609f06486e948cdabea9aa12f239fb0575254644b5028a90633e8b4d46f357c0  local_execution_full.out
35bc09b3d568d209f5be53bffd31160ce803ff3cbd2e84a7d4ddd9bd169fa8c2  local_planning_known_red_verbose.out
11a5777bb53c8bd83988117cf5543e46426ae6f355116ba33c79e594b85cb13f  local_pose_mux_full.out
```