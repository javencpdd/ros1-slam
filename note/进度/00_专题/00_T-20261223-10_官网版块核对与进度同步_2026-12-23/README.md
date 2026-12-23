# T-20261223-10：官网版块核对与 2026-12-23 进度同步

> 边界：仅静态官网 `web/`（纯文档面）与本地验证；不连接 ROS、不发布公网、未触碰既有 `navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `docs/architecture/`。真机/ARM/M20 与 formal 保持 NOT_RUN，R5-01 出口仍未达。

## 1. 逐版块核对与更新

| 版块 | 核对发现 | 更新 |
| --- | --- | --- |
| `#home` / `#about` | 日期停在 2026-12-22，仅 T-04 8/8，未含 12-23 切片 | 更新 12-23 首页摘要（T-01～09 快照心跳/Console/local pending，x86 scoped）；保留 R5 未达与 NOT_RUN |
| `#capability` | 未体现快照心跳/缓存增量、local pending、Console 手动建图/遥控/停止、Console 场景清理 | 地图实时评价、局部规划 pending、安全/停止/后端遥控安全 mux、仿真与 Console 固定/自由建图/清退边界同步 |
| `#architecture` / `#framework` | 旁挂件/已实现表缺 12-23 内容 | 增加快照心跳、Console 后端遥控与安全 mux、任务停止/取消审计；已实现表补 T-01～05/T-06～09、T-07/T-08 |
| `#milestones` / `#status` | 阶段表停在 T-04/12-22，现状标题未含稳定性切片；`upper_detour` 残余未写 | 新增 12-23 稳定性/Console 时间线与交付行；现状新增“12-23 实时评价/local pending”与“12-23 Console 任务台”行；关键内容/残余卡改为 12-23 收口与 `upper_detour` E_LOCAL_NO_ROUTE fail-fast、隐藏浏览器 tick 未验、mapped_app/R5 未全实跑 |
| `#sim` 01～08 | 02 交互协议日期 12-22；离线自检仍列 `--case blocked` 与“四用例”；03 仍写 blocked 四用例；04 入口表无 12-23 Console 功能；08 边界缺 12-23 | 02 更新 12-23，删除 blocked 命令并注明当前 CASES=upstairs/downstairs/upper_detour；补充 T-09 upstairs 26.791 s 与 upper_detour 安全拒收；03 改三用例与 NIST 离线夹具/Console 展示面清退；04 Console 行补手动建图/固定自动建图/停止按钮/后端安全 mux；08 新增 12-23 行；09 历史账本保持 2026-11-23 不动 |
| `#nav3d` | 未含 T-06/T-09 pending/就绪门/失败提示与 upper_detour 边界 | 新增“2026-12-23 首帧 pending 与就绪门”卡；更新运行残留（upper_detour 未到达但 20 s 内 fail-fast 退出/2 s 宽限，未放宽安全门槛/未切规划器）；T-04 8/8 保持；全局/局部消费卡保留 |
| `#extend` / `#docs` | 日期 12-22；局部规划/任务台说明缺 pending 与停止接口 | 更新日期；局部规划补 T-09 有界暂存/拒绝撤销旧 seq；任务台文档描述补手动建图、遥控、停止接口 |
| Footer | 12-22 / 当前切片 T-04 | 12-23；当前切片 T-20261223-06～09 / T-20261221-04；真机/ARM/M20 NOT_RUN |
| `web/README.md` | 顶部 12-22；OPN-08 仍写待签；测试计数旧 8/12 | 顶部新增 12-23 进度同步说明；OPN-08 记为 2026-12-07 已签（限本地交付）；更新测试计数 15 项与设计基线漂移基线红说明 |
| `web/reports.json` | R4-05 Website 仍 `IN_PROGRESS`、12-07 旧 summary/分母 | 更新为 `LOCAL_EXIT`：本地 A–E 闭环 + OPN-08 限本地交付；not_run 保留 Notion/公网/响应式全矩阵；分母 tests_serve 6 / tests_build 15；其它历史报告条目未改 |

- 同步事实来源：`note/进度/00_专题/00_T-20261223-06_*`、`00_T-20261223-07_*`、`00_T-20261223-08_*`、`00_T-20261223-09_*`、`00_T-20261223-01～05_*`、`subprojects/console/console/README.md`、`subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/scene.py`/README。
- 未使用未复核结论；不把 `upper_detour` 写成到达，不把夹具心跳写成传感器证据，不改 R5-01 出口判定。

## 2. 自动化与本地服务验证

| 项 | 结果 | 证据 |
| --- | --- | --- |
| `python3 web/tests/test_build.py` | **15 tests，14 通过 + 1 error**：`test_design_gate_failure_blocks` 因既有 `verify_design_baseline.py` 报 `Git 正文漂移 note/计划书v9.1/总体系统架构设计基线.md`（本轮前已存在，非本卡引入；嵌套构建/报告/A11y/同步守卫等 14 项通过） | `evidence/tests/web_build.txt`、`evidence/build/design_baseline.txt` |
| `python3 web/tests/test_serve.py` | **6 tests OK**（正控/note 源码 404/穿越/符号链接/目录列表/HEAD） | `evidence/tests/web_serve.txt` |
| 离线构建（`--no-design-check` 仅本地调试） | 两次构建 rc=0，`manifest.json` 逐字节相同（cmp 0），`--verify` ok，count=85；报告页含 Website `LOCAL_EXIT` | `evidence/build/build_a.txt`、`build_b.txt`、`manifest_compare.txt`、`verify.txt`、`manifest.json`、`reports_index.html` |
| 本地 `web/serve.py` 抽查 | `/web/` 200（命中 32 处 2026-12-23）、`/web/README.md` 200、`/note/README.md` 404、`/web/../note/README.md` 404 | `evidence/serve/serve_check.txt` |
| 版块/锚点/链接核对 | 11 个主板块 ID 齐全；16 处 nav/anchor 目标无缺失；`--case blocked` 与“四用例”零命中；12-23 关键片段全命中；本地 href 除构建期生成的 `reports/` 与 JS 表达式外实存 | `evidence/serve/section_check.txt` |

- 新增 `web/tests/test_build.py::test_index_progress_sync` 守卫：断言 12-23/关键功能/安全拒收片段存在，`--case blocked` 与“四用例”零命中。
- 文档门禁基线（新 note 暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有）/ 孤儿 79（既有 76 + 本专题 README 与两轮 L1 报告 3 份未建入口）/ 戳失真 33（既有）/ 空件 0 / 同名 5 组（既有）；未修改既有基线。

## 3. 残余与边界

- **既有设计基线漂移**：`verify_design_baseline.py` 报 `Git 正文漂移 note/计划书v9.1/总体系统架构设计基线.md`，导致 `web/build.py` 默认设计门禁与 `test_design_gate_failure_blocks` 基线红；本卡范围仅 `web/` 与专题证据，未改设计计划/基线（需另卡按 P8 同步）。
- `web/reports.json` 的 R4-05 L1 引用仍为仓库中现存的历史 `L1_REPORT_aaf32bc5.md`（R4-05B 记录）；状态更新依据 R4-05A–E 本地闭环与 OPN-08 已签（历史任务 T-20261207-31/T-20261207-36），未新建已删的历史出口评估文件。
- 未更新 `web/assets/data/3d_runs.json`（09 历史 3D 盘面按定义保留 2026-11-23 历史账本，不是当前进度）；未发布公网，未重启 `ros1-slam-web`（若容器只读挂载工作树则刷新可见，本卡只做本地文件与本地 serve 验证）。
- 官网仅同步 x86 仿真与本地受控进度；formal、真机、ARM、M20 保持 NOT_RUN，R5-01 出口仍未达。

## 4. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，提交 `9710e2d7`）：**PASS**；逐条版块/事实/证据/构建与服务核对通过；提出 6 项非阻断文案/口径观察（`two_floor` 用例与 world 混写、fail-fast 宽限说明、Markdown 反引号、手动建图停止语义、NIST 称呼、README 卡描述）。
- Round2（`L1_独立复核报告_r2.md`，提交 `78c623f4`）：**PASS**；确认上述 6 项已修且事实仍不夸大（upper_detour 未到达、R5 未达、真机/ARM/M20 NOT_RUN），只读重跑 web build 15 项仅既有设计基线 1 error、serve 6 OK、离线构建两次 count=85 manifest 相同/verify ok、设计基线既有漂移、docs/lint 基线一致。
- 残余：既有设计基线正文漂移导致默认构建门禁与 `test_design_gate_failure_blocks` 基线红（需另卡按 P8 同步）；`upper_detour` 既有安全几何拒收未到达；`reports.json` R4-05 `l1_ref` 仍为现存历史 R4-05B 报告（状态更新依据专题 §3 的 A–E/OPN-08 史实，未新建已删出口评估）；未发布公网。
