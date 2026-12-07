# R4-04A Lab 矩阵与 NOT_RUN 台账（2026-12-07）

> 任务卡 `T-20261207-25`；OPN-05/07 已签发（`3a49d6a0`）。本切片只建矩阵/台账，不执行策略、不内嵌资产。

- `subprojects/locomotion_lab/lab_matrix.py`：50 格（270/45 分列 × 平/台6/10/15/坡 × seeds 0–4）、确定性 digest、缺资产/缺字段/hash 不符 → 对应策略列 `NOT_RUN`（保留分母与原因）。
- 单测 `test_lab_matrix.py` 4/4（形状/唯一性/digest、全缺→50 NOT_RUN、单策略资产→25 RUNNABLE+25 NOT_RUN、坏 hash、重复/缺失检测）。
- 台账（空资产）：`evidence_a/ledger_empty.json`（counts NOT_RUN=50；reason asset_not_provided）；测试输出 `evidence_a/test_lab_matrix.out`。
- 未做：runners 迁移（dynamics→locomotion_lab）、实跑矩阵（需外部 Lite3 MJCF/ONNX 与 MuJoCo 环境；OPN-05 不允许内嵌）——R4-04 后续切片/Lab 目标环境。
