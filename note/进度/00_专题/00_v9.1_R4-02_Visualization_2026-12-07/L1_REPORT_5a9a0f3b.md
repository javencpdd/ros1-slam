# L1 独立复核报告 · R4-02 切片 G（5a9a0f3b）

- 复核对象：`5a9a0f3b04f2c9c0bb3c50999c8433353c536330`（R4-02G，T-20261207-12）
- 后续卫生提交：`8469949b2e6562fc96d00ac385dae4f5fa7b35dd`（仅 raw→gz、移除 payload、补 `evidence_g/screenshot_manifest.json`；按卫生处理，gz raw 与清单哈希已核一致）
- 方式：只读复核 + 容器 `r4c-run` 全新实测复跑（`--measure`，`timeout 900`，`--out /tmp/l1_g`，复跑后已清理）；本报告为本次唯一写入
- 复核人：Qoder L1（独立 session）；日期：2026-12-07

## 检查项

| 编号 | 项 | 结论 | 复核读数 |
|---|---|---|---|
| C1 | 范围 | **FAIL（仅 README §12）** | joint `--measure`、`tests/phase_sampler.py`、`tests/export_manifest.py`、VIS_T_MATRIX、`evidence_g`、`evidence_g_attempt1` 均在提交内；**README §12 缺失**：本提交未含任何 README 变更，专题 README 止于 §11（切片 F），无切片 G 登记 |
| C2 | 代码审读 | PASS | sampler：CPU 取 `/proc/stat`、RTF 取 `/clock`（Clock 首末差/墙钟）、话题计数用 `rospy.AnyMsg`、nav/observer RSS 由 `/proc` 扫描前缀模式分类求和；joint 相位顺序正确（pre_attach 在网关前、attached 含第二探针+采样、post_close 在关闭后）；manifest 含 image/source/layout sha256、replay_rate、EST/GT/命令三域标注、display_loss、annotations |
| C3 | 全新实测复跑 | PASS | attach_motion `moving=true, moved=0.106 m`；probe_prod `VERDICT PASS`、probe_second_client `VERDICT PASS`；三相位 JSON 齐：pre(pose 4.5, cmd 8.99, GT 22.73, lidar 4.5, RTF 0.447)→attached(4.75/9.24/22.73/4.5, RTF 0.451)，速率在噪声内一致；observer RSS 127.4→185.8 MB（附着 +58.4），post_close 回落 39.8；`result.json` ok=true 七项检查全 true，gt_distance=0.0027≤0.15，last_1s_disp=0.0、gt_v=0、cmd vx=0，runner RC=0；三相位 stdout 无 ImportError |
| C4 | 证据交叉核对 | PASS | 已提交 evidence_g 三相位齐（RSS 127.3→186.2→129.3 MB；RTF 0.453→0.448）；双探针 PASS；result dist 0.0025；attach 0.136 m；`screenshot_manifest.json` 哈希与实物一致：PNG `5e91c17f…`、源 raw.gz `3a822b79…`（R4-01C `evidence_c4/cancel_r1/` 路径）、布局 `9ca36bb6…`；attempt1 保留 ok=true、GT 0.0399，其 phase stdouts 记录 `from std_msgs.msg import AnyMsg` ImportError（正式提交已改为 rospy 导入） |
| C5 | 边界 | 记录性说明 | GPU/大屏重载渲染、视频/GIF 导出、Website 发布未做，属 R4-05/后续，不计缺陷 |

## 异常与发现

- **F1（阻塞，文档）**：README §12 缺失。提交范围与卡片口径不符——切片 A–F 各有编号小节（§7–§11），切片 G 无 §12 登记；需补写（三相位读数、截图清单、attempt1 说明）后复核该项。
- 观察项（不计缺陷）：post_close 速率回落（复跑 pose 0.0、RTF 0.304）与已提交证据（pose 3.25）同为轮次收尾停机所致；复跑 attach 位移 0.106 m 贴近 0.1 m 阈值（已提交 0.136 m），仍满足判据。

## 结论

**FAIL**（仅 F1；功能、复跑、证据、哈希全部 PASS）。补 README §12 后可复核转 PASS。