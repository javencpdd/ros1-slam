# L1 独立复核报告 · R4-04A（a0eb1f53）

- 任务卡：T-20261207-25　被审提交：a0eb1f53　复核日期：2026-12-07　结论：**PASS**

## 1. 提交范围
`git show --stat a0eb1f53`：仅 6 文件，`subprojects/locomotion_lab/`（README、lab_matrix.py、test_lab_matrix.py）+ R4-04 专题（README、evidence_a/ledger_empty.json、evidence_a/test_lab_matrix.out），893 insertions，无越界。

## 2. 代码核查（lab_matrix.py / test_lab_matrix.py）
- 50 格：2 策略（dreamwaq270/input_dim=270、stop45/input_dim=45，独立列不合并）× 5 地形（flat/step_006/step_010/step_015/ramp）× seeds 0–4；cell_id 唯一，判据按地形分派（judge_step/judge_ramp/pose_trace）。
- 确定性 digest：build_cells 经 sort_keys+紧凑分隔符 JSON → sha256；validate_matrix 检重复/缺失/多余。
- NOT_RUN 语义：未提供资产→asset_not_provided；缺字段→asset_field_missing:<key>（xml/xml_sha256/policy/policy_sha256）；文件缺失→asset_missing；sha256 不符→asset_hash_mismatch；均保留分母 50 且带原因；单策略资产仅使该策略列 25 RUNNABLE。
- 无执行、无资产内嵌：纯 Python，标准库，资产仅外部路径+hash 校验，符合 OPN-05。

## 3. 复跑读数（容器 r4c-run，/opt/ros1-slam）
- `python3 subprojects/locomotion_lab/test_lab_matrix.py` → Ran 4 tests，OK（4/4）。
- `python3 subprojects/locomotion_lab/lab_matrix.py` → counts={"NOT_RUN":50}，cells=50，denominator=50，reasons=[asset_not_provided]。
- digest = 75f789bc086e92231f859b600d9dc58c0ba9bbc03cef4370557813560380c23a，与 evidence_a/ledger_empty.json 的 spec.matrix_digest 及 counts 逐项一致。
- 容器内两文件 sha256 与仓库提交一致（lab_matrix.py 1b474766…，test_lab_matrix.py 880c7ef3…）。

## 4. 边界确认
note README 明载：runners 迁移（dynamics→locomotion_lab）与实跑矩阵仍待外部 Lite3 MJCF/ONNX + MuJoCo 环境（OPN-05 禁止内嵌），属 R4-04 后续切片/Lab 目标环境，本切片未宣称完成。边界陈述与实际一致。

残余观察（非阻断）：test_lab_matrix.py 用 open().write 未闭文件，仅产生 ResourceWarning，不影响读数。

- 被审提交（全）：`a0eb1f53aea5ffdb82a6be1ef5885a2b6c65096d`（qoder 补记，供 Bridge 绑定核验）
