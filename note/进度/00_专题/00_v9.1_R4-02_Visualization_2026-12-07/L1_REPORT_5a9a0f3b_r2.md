# L1 独立复核（F1 修复 · round 2）— R4-02 切片 G

- 被审功能提交：`5a9a0f3b`（保持不变）
- F1 修复提交：`73757256`（docs，仅补 README §12）
- 复核范围：仅原 FAIL 项 F1（专题 README 缺切片 G 注册章）
- 判定：**PASS**

## 核对项

1. `git show 73757256 --stat`＝仅 README 1 文件 +16 行；diff 内容即新增「## 12. 切片 G…」。
2. README §12 数字与提交证据逐项一致：
   - 三相位 CPU/RTF：pre 17.62/0.453、attached 17.81/0.448、post 18.39/0.446（= phase_*.json 的 cpu_pct/rtf）；
   - 关键话题速率：附着内外同为 4.5 / 8.99 / 22.73 / 4.5，关闭后 3.25 / 8.99 / 22.48 / 4.25（= phase_*.json topic_hz）；
   - RSS：5639.6/127.3、5617.8/186.2、3201.5/129.3 MB（= phase_*.json，逐值吻合）；
   - 到达：`result.json ok=true`，`gt_distance` 0.0025 ≤ 0.15，`stopped_last_1s`/`cmd_zero` true；
   - 挂载：`attach_motion.json moved_m=0.136`；
   - 清单字段：README 列出的图像/源/布局 sha256、回放倍率、EST/GT/命令域与显示损失均见于 `screenshot_manifest.json`；
   - attempt1 已登记：0.0399（`evidence_g_attempt1` 内 6 处读数）+ 采样器导入缺陷，目录保留。
3. `git diff --name-only 5a9a0f3b..HEAD`＝README（73757256）＋ evidence_g / evidence_g_attempt1 的 raw.jsonl(.gz)、payload urdf、screenshot_manifest.json（全部属 8469949b 证据瘦身/补清单）；无其他文件。

## 结论

F1 已闭合，三态通道 **PASS**。适用前提：功能面仍以 `5a9a0f3b` 为准，`8469949b`/`73757256` 仅证据整理与文档补记。
