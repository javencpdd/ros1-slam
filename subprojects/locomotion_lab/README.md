# Locomotion Lab（R4-04，MuJoCo）

只读确认实验包：预登记矩阵与 NOT_RUN 台账（OPN-07），不执行策略、不内嵌第三方资产（OPN-05：外部路径+sha256）。
`lab_matrix.py` 输出 50 格（270/45 策略分列 × 平/台6/10/15/坡 × seeds 0–4）与确定性 digest；
资产缺失/缺字段/hash 不符 → 对应策略列 NOT_RUN，保留分母与原因。Runners 仍在 dynamics 现址引用，
迁移与实跑（需外部 Lite3 MJCF/ONNX 与 MuJoCo 环境）见后续切片；Lab 结果只产 E2 证据，不替代 06 判据。
