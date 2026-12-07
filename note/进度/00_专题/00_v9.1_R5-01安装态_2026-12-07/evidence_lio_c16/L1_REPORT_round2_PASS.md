# T-20261208-33 · L1 第二轮独立复核报告

- 复核者：独立 L1（新 session，只读仓库，未改仓库、未跑仿真）
- 绑定提交：实现 `eae1b172`（fix R5-01/LIO C16Handler 消费逐点 time）+ 订正 `f0a8c8a6`（docs note/04 前后 sha 与时区口径）
- 复核时间：2026-12-08；HEAD = f0a8c8a6；工作树 clean（`git status --porcelain` 0 行）

## 总评

**PASS**（B1、B2 均已闭合；首轮已通过项经抽查未被订正破坏；结论边界无过度声称）。
本报告为 L1 复核结论，不代表签 done；done 由主理人裁定。

## B1 — note/04 第二例外登记源码前后 sha（首轮阻断项 1）

闭合 **PASS**。

| 要求 | 实物 | 结论 |
| --- | --- | --- |
| 改前 sha `32b3160a…` | note/04 第 3 行含 `32b3160a672649…cb0f4507`（标注 HEAD 6ab26bc6 blob） | 在 |
| 改后 sha `e1b7279b…` | 同处含 `e1b7279baca671…0297bd50` | 在 |
| 代际 `f54652f5…` | 同处含 `f54652f5…`；evidence `generation_final.txt` 第 1 行 = f54652f571dd004d…ace1717 | 在且一致 |
| identity `797c0b1a…` | 同处含 `797c0b1a…`；`install_identity_final.txt` identity_sha256 = 797c0b1a652aae45…8d7dbc9e | 在且一致 |
| 仅新增 35 行 0 删除 | note/04 与 READING 均注明；`git show eae1b172 -- …pointcloud_preprocess.cc` 单 hunk `@@ -194,6 +194,41 @@`，实增 35 行 0 删 | 一致 |

## B2 — READING 时区与措辞（首轮阻断项 2）

闭合 **PASS**。

- 时间：现文为「最终三跑 23:31–23:44 **UTC**（容器时区，= 12-08 07:31–07:44 CST）」，符合要求；订正前 `eae1b172` 版原文为「23:31–23:44 CST」（误标已消除）。时差换算正确（UTC 23:31 → CST 07:31 次日）。
- `curvature` 非零：§3 已明确加粗「**系上述代码路径的逻辑推断，不是运行时逐点直接读数**」。
- `time_scale_`：已改为「与当前 yaml `time_scale: 0.001` 的毫秒口径一致，**C16 分支不读 `time_scale_`**」，纠正了原“同口径”表述。
- 附：`LIO_CAUSE.md` 补「按 +15° 锚点校正口径」，属口径澄清，无数据变化。

## 复算与三元一致

| 项 | 期望 | 实测 | 结论 |
| --- | --- | --- | --- |
| 工作树源码 sha256 | `e1b7279b…` | `e1b7279baca671…0297bd50`（navigation/vendored/10_slam/faster_lio/src/pointcloud_preprocess.cc） | 一致 |
| `git show 6ab26bc6:…pointcloud_preprocess.cc` sha256 | `32b3160a…` | `32b3160a672649…cb0f4507` | 一致 |
| evidence sha256sums.txt 覆盖数 | 116 | 116 行、116 条目；`LC_ALL=C sha256sum -c` rc=0、116 全 OK | 一致 |
| 抽查（≥5，含 READING.md） | 与实物一致 | READING.md（f904f63d…）、generation_final.txt、install_identity_final.txt、final1/2/3_console.out 共 6 项全 OK；READING.md 实物 sha=f904f63d837457…a70aaee7a5 与清单一致 | 一致 |

## 回归抽查（首轮已通过项未被订正破坏）

| 抽查项 | 期望 | 实测 | 结论 |
| --- | --- | --- | --- |
| `git show eae1b172 -- …pointcloud_preprocess.cc` | 仅 C16Handler +35/−0 | 单 hunk `+35`、0 删除，限于 C16Handler（含 time 分支、C16SelfMaskHit 保留） | PASS |
| final1/2/3 A④ | 0.1515/0.1398/0.1182 | 0.1515/0.1398/0.1182（`≥1%` FAIL 标注） | PASS |
| final1/2/3 `lio_loop` | 199.657/148.731/113.173 m | 199.657/148.731/113.173 m | PASS |
| final1/2/3 rc | 1/1/1 | final1.rc=1、final2.rc=1、final3.rc=1；三跑 `SUMMARY marks pass=10 fail=1` | PASS |
| final*/cloud_time.jsonl 逐帧 time 非零 | 297/290/294 | 297/297、290/290、294/294 帧 time 跨度非零 | PASS |
| mappingA.log 运行时 C16 路径 | lidar_type 4 / Using C16 / C13 盒回执 / In num≈2734 | 三跑均 `lidar_type 4`、`Using C16 Lidar`、`[C13-乙] 盒生效回执`、In num 2734/2742/2734 | PASS |
| 退净 | PASS | console 末段：`[PASS] 退净/端口身份面…`、`[PASS] 退净/进程面…`；exitclean.A.txt 落件 | PASS |
| 作用域外文件 | 本卡两提交未动 | `R5-01_RESULT_MATRIX.md`、`R5-01_EXIT_ASSESSMENT.md` 均不在 eae1b172 / f0a8c8a6 改动清单（两件 last-touch 仍为 8a4d3320） | PASS |
| 订正提交范围 | 仅 4 文件 | f0a8c8a6 只改 note/04、READING.md、sha256sums.txt（仅 READING 条目行）、LIO_CAUSE.md；未动代码与实跑数据 | PASS |

## 结论边界核验

- READING.md 抬头明确：「本卡不写“LIO 已修复”，不写 PASS/FAIL 的 LIO 解；R5-01 出口维持未达」；§7 明确「A 方案已落地实跑，但不足以解决转向后发散」「不回写判据、不调阈值」「下一步属新授权族，须主理人另裁，本卡不自行开工」。
- LIO_CAUSE.md 结论仍为「**A 不足以解决发散**；“time 未消费”假设关闭」。
- 未发现过度声称（未宣称 time 消费已修复 LIO、未宣称 PASS、未写正式出口）。

## 非阻断观察（不影响本轮 PASS）

1. `evidence_lio_c16/source_sha_before.txt` 注释写「HEAD 3df45407 blob」，与 note/04 引用的基线提交 6ab26bc6 不一致；哈希值本身（32b3160a…）与 6ab26bc6 blob 实测一致，仅注释中的提交号陈旧，建议后续顺手订正。
2. READING.md 的 UTC 时间未显式带 UTC 日期（12-07），可由 mappingA.log `I1207 23:31` 及 CST 换算推出，不影响判读。
3. `source_sha_after.txt`（ea95c0b1…）对应早期含死行删除的候选源码，与最终 e1b7279b 不同属预期（READING §1 已说明 d26be9c5→f54652f5 重建），不构成矛盾。

## 绑定

eae1b172（实现，35 行 0 删）＋ f0a8c8a6（docs 订正，4 文件 9+/6−）。两轮复核后无阻断项。

L1 复核结论：**PASS**（不代签 done）。
## 复核绑定（归档补记，2026-12-08）

- 实现提交：`eae1b1723ddbc68f6fd7d3499c7287e6a197ff93`
- 订正提交：`f0a8c8a60094f88a3c6bfd2419d2383b02be1804`
- 报告归档提交：`02a1dc5a802c54acc9042aa0fb124fd5e1919de0`

本补记不改变上文 PASS 结论，仅补全 SHA 供 Bridge 绑定。
