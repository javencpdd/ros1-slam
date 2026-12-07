# R4-04 MuJoCo Lab 出口评估（2026-12-07）

- 依据：`note/计划书v9.1/10_MuJoCo独立运动能力实验架构.md` §11（LAB-T01–10）、`施工计划.md` 第 10 包。
- 前置：OPN-05/07 已签发（`3a49d6a0`，模型许可与 45/270 矩阵口径）；R3-06 阶段收口 `84fd1106`。
- 切片与提交：
  - R4-04A 预登记矩阵与 NOT_RUN 台账：`a0eb1f53`（L1 PASS，报告 `L1_REPORT_a0eb1f53.md`，提交 `8d2f564a`）。
  - R4-04B dynamics runners 整目录迁入：`5bcd1998`（23 个 R100 改名；CMake 停止安装；ops/回归/活文档同步；L1 PASS，报告 `L1_REPORT_5bcd1998.md`，提交 `3ab9c584`）。
- 环境事实：r4c-run 容器内无 MuJoCo/onnxruntime；外部 Lite3 MJCF/ONNX 未提供；OPN-05 禁止内嵌资产。全部实跑格保持 NOT_RUN（原因 `asset_not_provided`），分母 50 不缩。

## 1. LAB-T01–10 逐项状态

| ID | 状态 | 读数/证据 | 缺口 |
| --- | --- | --- | --- |
| LAB-T01 独立运行 | NOT_RUN | `lab_matrix.py` 纯标准库、无 ROS 依赖；`test_lab_matrix.py` 4/4（`evidence_a/`） | 无引擎/资产，未做安装、模型预检与 headless rollout |
| LAB-T02 模型资产 | 部分（结构） | 矩阵校验 xml/policy 必填、缺失、sha256 不符 → NOT_RUN（L1 复跑）；R100 迁移保内容不变 | 递归 hash、joint/foot/actuator/单位校验、许可拒绝运行时化未落地（无资产可验） |
| LAB-T03 策略控制 | NOT_RUN | 270/45 双策略列独立登记（不合并）；runner（`dynamics/*`）已迁新址并可编译 | 无权重/引擎，维度、历史顺序、关节映射、dt/decimation、限矩未实跑 |
| LAB-T04 地形与接触 | NOT_RUN | 五种地形（flat/step .06/.10/.15/ramp）预登记 | 无实际编译几何与接触 rollout |
| LAB-T05 实验矩阵 | 结构 PASS | 50 格唯一、seed 0–4、确定性 digest `75f789bc…`、`validate_matrix` 检重复/缺失/多余、ledger 保留全分母 | 实跑尝试为 0；独立 reset 与重跑复现在 runner 层未执行 |
| LAB-T06 评价统计 | NOT_RUN | 迁移后 `test_step_criteria.py` 6/6、`judge_step` 读数与 `evidence_b/compile_test.out` 一致 | 无原始 trace，摔倒/超时/NaN/碰撞反控与统计重算未验证 |
| LAB-T07 能力交付 | NOT_RUN | — | E2 证据包 schema/hash/version/bundle 生成与伪造拒绝未实现 |
| LAB-T08 离线消费者 | NOT_RUN | — | 依赖 E2 包；Support/FAR 语义差异与局部制动/净空候选未接 |
| LAB-T09 可选集成 | NOT_RUN | — | ROS 桥与核心隔离留 R4-06 可选联验 |
| LAB-T10 资源及回放 | 部分 | `mujoco_replay_gif.py`/`mujoco_snapshot.py` 默认已指向新址；编译/测试证据入库 | 原始 trace、固定配置复现、viewer 关闭无影响均需实跑后验证 |

## 2. 结论建议

按既有口径建议认定 **“本地出口（结构层）+ 显式 NOT_RUN（实跑层）”**：

- 已闭环：矩阵/台账/资产门控结构（A）、runner 整目录迁移与引用同步（B），均绑定提交＋证据＋独立 L1。
- 显式 NOT_RUN：T01–T04、T06–T09 全部实跑类；T05/T10 仅结构部分。真实 Lab 矩阵在外部 Lite3 MJCF/ONNX 与 MuJoCo/onnxruntime 按 OPN-05/07 入册前不得宣称任何策略可用。
- 边界：R4-04B 的 CMake 安装项变更须在下次 x86 代际重建生效并复验安装集不含 `lite3_gazebo_sim/dynamics/`；当前安装代际仍含旧文件（不影响运行，登记为构建债）。

## 3. 残余与后继

1. 下一次 x86 代际构建后复验：install 集无旧 dynamics、`locomotion_lab` 消费者路径正确。
2. 外部资产/引擎入册后：启 T01/T02 预检片 → T03/T04 单格 rollout → T05/T06 全矩阵与统计 → T07/T08 E2 包与离线消费；T09 留 R4-06。
3. R4-05 Website 需先起草 OPN-08 裁定材料（发布范围/受限资产/视频证据），签发前只做本地静态构建。