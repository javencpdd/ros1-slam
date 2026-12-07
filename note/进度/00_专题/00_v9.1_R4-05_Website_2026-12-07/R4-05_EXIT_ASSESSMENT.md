# R4-05 Website 出口评估（2026-12-07）

- 依据：专项 11 WEB-T01–10；`施工计划.md` 第 R4-05 行；OPN-08（站点白名单/发布环境）待签。
- 切片与提交：
  - R4-05A 静态服务加固：`28fc4663`（路径规约/符号链接拒绝/目录列表关闭；6/6；L1 PASS `L1_REPORT_28fc4663.md`）。
  - R4-05B 离线构建与原子发布：`aaf32bc5`（白名单+sha256 manifest+`.prev`+verify；8/8；L1 PASS `L1_REPORT_aaf32bc5.md`）。
  - R4-05C 发布门禁与验收报告页：`aebd80bb`（设计基线漂移拒发；reports.json L1/分母/NOT_RUN 校验；112 条产物；12/12；L1 PASS `L1_REPORT_aebd80bb.md`）。
  - R4-05D 门禁 fail-closed：本切片（verifier 缺失即拒绝构建；L1 报告见 `L1_REPORT_fd5cc2cd.md`）。
- 浏览器实测（headless Chrome，`evidence_c/shots/`，提交 `e8b0f072`）：桌面 1280×900、移动 390×844 首页与 `/web/reports/` 均正常渲染；导航含“验收报告”入口；报告页显示 PASS/LOCAL_EXIT 与 NOT_RUN。

## 1. WEB-T01–10 状态

| ID | 状态 | 读数/证据 | 缺口 |
| --- | --- | --- | --- |
| WEB-T01 独立构建/运行 | PASS（本地） | `env -i` 构建 112 条；`serve --root web/dist` 离线浏览；无 ROS/Docker 依赖 | 未在无 Python 环境验证（不需要） |
| WEB-T02 设计同步 | 部分 | 构建期 `verify_design_baseline.py` 通过才发布（漂移拒发） | Notion 全量快照复算未随构建执行；同步协议签名属 OPN-08 |
| WEB-T03 文档与算法库 | 部分 | `docs/`、README、ws/仿真文档进入 manifest；算法库页未重建 | 真实 manifest/schema 引用与许可证页未生成 |
| WEB-T04 报告完整性 | PASS（本地） | `reports.json` 强制 l1_ref/commit/分母；报告页 7 处 NOT_RUN；伪造 formal 与缺 NOT_RUN 均拒 | 仅含 5 条已复核切片；R5 全量报告后续补 |
| WEB-T05 证据口径 | 部分 | 分母与 scope/commit 显式；C4 13/13、Lab 50 NOT_RUN 展示 | E0–E3 标签、EST/GT 口径未入数据集 schema |
| WEB-T06 白名单与隔离 | PASS | include/exclude/deny；`/web/../note`、`%2e%2e`、符号链接、`.git`、源码均 404；无 Agent/ROS 请求 | 白名单正式批准待 OPN-08 |
| WEB-T07 构建可复现 | PASS | 同输入两次 manifest sha256 一致（112 条）；`--verify` 全量；`source_dirty` 记录 | 依赖仅标准库，无第三方锁 |
| WEB-T08 站点可用性 | 部分 | 真浏览器桌面/移动/报告页渲染；UTF-8；离线可读 | 键盘可达性/对比度审计、旧锚点全检未做 |
| WEB-T09 发布与回滚 | 部分 | 原子切换 + `.prev` 保留 + 切换失败回滚 + 切换后 verify | 实机发布/健康检查/真实回滚演练需在 OPN-08 后执行 |
| WEB-T10 文档治理 | 部分 | 生成页与人写文件分离；人写件不被覆盖 | `compile_notes --check` 与 lint 未纳入发布门禁；双事实源未全查 |

## 2. 结论建议

建议按 **“本地出口 + 显式 NOT_RUN/待签”** 认定 R4-05：A/B/C 三切片提交+证据+独立 L1 闭合；T01/T04/T06/T07 本地 PASS；T02/T03/T05/T08/T09/T10 为部分或待 OPN-08/后续包。正式对外发布、远程绑定、真实回滚与 Notion 全量同步在 OPN-08 签发前**不执行、不宣称**。

## 3. 残余与后继

1. OPN-08 签发后：192/196 宿主发布、健康检查与回滚演练（WEB-T09）；Notion 全量快照复算（WEB-T02）。
2. 站点内容：算法库/许可证页（T03）、E0–E3 与 EST/GT 口径（T05）、键盘与对比度审计（T08）、lint/compile_notes 门禁（T10）。
3. R4-06 将在六系统候选安装/发布中使用本包 `web/build.py` 作为独立构建候选，并做 BLD-T 判据。
