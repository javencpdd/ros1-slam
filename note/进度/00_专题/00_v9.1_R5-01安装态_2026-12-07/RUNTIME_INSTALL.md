# R5-01 安装态运行级证据（2026-12-07）

> 最新更新时间：2026-12-08。**新代际增量**：`f54652f5…` 的 M2 四工况复跑见
> `MATRIX_INSTALL_f54652f5.md` §3（normal 0.0037 m、obstacle 0 穿透、cancel ACK 0.043 s、
> locloss 恢复 0；退净无残留）。

- 任务：`T-20261207-71`；安装代际 `23f4d62a…`（identity `cb0afd77…`）。
- 运行器：`scripts/verify/m2_loop_runner.sh`，`--product <install>`；本轮补 `runtime_identity.txt`
  与安装树 `app_runner/lite3_bringup` 选择。
- 夹具（允许）：graph/app/task/LIO 配置仍读仓库；业务节点、插件、运行资源从 install 加载。

## 1. M2 四工况（`evidence_runtime2/`，全 PASS）

| 工况 | 判定 | 关键读数 |
| --- | --- | --- |
| normal | **PASS** | 终点距目标 **0.0061 m**（tol 0.15）；BT reached/arrived；最后 1 s 位移 0；gt_v=0；命令 0；`outside_active=0` |
| obstacle | **PASS** | 真实障碍输入（81 帧）；触发时在动；停/绕成功；**穿透采样 0**；最小中心距 0.208 m；清障后 0 位移 |
| cancel | **PASS** | ACK **0.061 s**；ACK 后 1 s 归零；持续 5 s 零速；10 s 窗 **200 采样 / 0 非零**；旧戳重放 0 位移；新任务 0.4418 m 受理 |
| locloss | **PASS** | kill/restart 事件成立；1 s 归零；5 s 持续零；恢复后 10 s 位移 **0**；末命令 0 |

- 节点路径（`runtime_identity.txt`）：`rospack` 全部 7 包落 install；
  `run_local_ros_node`、`run_global_far`、`run_cmd3d_mux`、`run_mapping_online`、`sim_adapter`、
  `run_gate_relay`、`run_localization_source`、Gazebo world 均从 install 路径启动。
- 首轮（runtime2）`app_runner.py` 与 sensor launch 仍来自仓库；已在运行器中补安装优先，
  安装态复跑见 §2。

## 2. 安装树派生的复跑（`evidence_runtime3b/`、`runtime3c/`）

- 运行器改为 `$PRODUCT/share/nav_platform/framework/nodes/app_runner.py` 与
  `$PRODUCT/share/lite3_bringup/launch/m2_mapping_sim.launch`；LIO 配置仍作 repo 夹具。
- **normal PASS**（runtime3b）：终点距目标 **0.0192 m**；`runtime_identity.txt` 显示
  app_runner 与各节点均从 install 路径启动。
- **cancel PASS**（runtime3c）：ACK **0.061 s**；10 s 窗 **202 采样 / 0 非零**；
  旧戳重放 0 位移；新任务 0.3431 m 受理。
- 中间一次 cancel 复跑（runtime3b）在上一轮进程残留后出现 ACK 缺失/0 采样，
  已按“不掩盖”记录并清理后以 runtime3c 重跑通过；不将失败次计入通过串。

## 3. P4 / Stage A / TF / 多层

- `p4_judge` 已在历史完整根 `regression_20261125_175136` 实跑（1 PASS / 3 未通过，rc=1），
  证明判定器入口；**安装态 P4 未跑**。
- 阻塞（安装态 P4/Stage A）：
  - `p4_regression.sh` 固定 `$REPO/ws` 组装根与常驻 Gazebo/HDL 组合，未接安装代际；
  - `docker/sim.sh smoke stageA` 走 compose `sim` 服务与旧 devel 面；
  - 出口条件：运行级运行器切到 `--product install`、有可复现 Gazebo/HDL 组合，
    并保留四项 JSON 与退净记录。责任：R5-01 运行门禁后继片。
- TF：`v_tf_edge_conflict.sh` 与 `v_tf_extrinsic_gate` 已在 I-4/T-68 复验；安装态由
  12 计划 `localization.tf_negctl`/`extrinsics` PASS 覆盖。
- A5：`local.dynamic` 安装态 PASS（矩阵 §1），运行级 A5 动态场景未单跑。
- 多层：`graph_3d_m2_lio_est_far_r401c` 的 `is_multi_layer=true` 已在 M2 工况中启动；
  独立多层场景（two_floor）运行级未跑。

## 4. 诚实边界

- G5 已另卡 PASS：代际 `ee805c11…`、提交 `ac554282`、L1 PASS（`evidence_g5/`）。
- 仿真结果不构成真机许可；M2 为 LIO 估计位姿组合，P4 HDL 组合与 Stage A 未在本轮实跑。
- 不把 `p4_judge` 历史根结果记作安装态 P4 验收。