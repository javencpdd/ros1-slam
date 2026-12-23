# T-20261224-01：官网移除验收报告/文档入口、#docs 版块与 reports 生成路由

> 边界：仅修改 `web/` 与专题文档/证据；未触碰既有无关改动（`navigation/platform/nav_bt/trees/navigate_with_planner.xml`、`docs/architecture/`）；未发布公网，不 push。代码提交 `94978adf`。

## 1. 背景与用户裁定

- 用户反馈 `/web/reports/`（验收报告汇总页）与 `/web/#docs`（仓库文档索引版块）对官网访客无实际作用；经确认按“入口 + `#docs` + reports 生成/路由全部移除”执行，验收材料继续保留在仓库 `note/`。
- 已有无关 `web/build.py` 设计基线漂移（`note/计划书v9.1/总体系统架构设计基线.md` 正文漂移）为既有基线红，本卡未修改设计基线或门禁。

## 2. 实现

- `web/index.html`：删除顶部导航「验收报告」（`reports/`）与「文档」（`#docs`）入口；删除整个 `<!-- DOCS --> <section id="docs">…</section>` 文档索引版块（含 11 个仓库文档链接）。
- `web/build.py`：删除 `REPORTS`/`A11Y_PAGES`/`REPORT_STATUS`/`REPORT_SCOPE` 常量、`load_reports`/`render_reports` 函数、`build()` 的 `reports_path` 参数与 `web/reports/index.html` 生成/manifest 计入；仅保留白名单收集、index 可访问性检查与既有 manifest/原子切换逻辑。
- `web/serve.py`：删除 `import build`、报告路由常量与 `_serve_generated_reports`，GET/HEAD 不再提供 `/web/reports/` 即时生成页；旧路径按普通静态白名单规则直接 404。
- 删除 `web/reports.json`（不再作为官网数据集；如后续需要内部报告索引直接读 `note/`）。
- `web/tests/test_build.py`：移除 reports 生成/伪造 formal/缺 NOT_RUN 三测；新增 `test_reports_and_docs_removed_from_website`（导航/版块/数据集/构建产物均不存在 reports），`test_serve_built_dist` 增加 `/web/reports/` 404；A11y 只校验官网 index（当前 13 tests，1 个既有设计基线 error）。
- `web/tests/test_serve.py`：`test_generated_reports_page` 改为 `test_reports_route_removed`，断言 `/web/reports`、`/web/reports/`、`/web/reports/index.html` GET/HEAD 均 404 且不含验收报告正文（7 tests OK）。
- `web/README.md`：顶部加 2026-12-24 移除说明；发布门禁小节改记 reports 页已移除，回归项数更新（build 13 / serve 7）。

## 3. 验证结果

| 项 | 结果 | 证据 |
| --- | --- | --- |
| `python3 web/tests/test_build.py` | **13 tests，12 通过 + 1 error**：仅既有 `test_design_gate_failure_blocks`（设计基线正文漂移，与改动前同类基线红）；新增 reports/#docs 移除与 serve 404 断言通过 | `evidence/tests/web_build.txt` |
| `python3 web/tests/test_serve.py` | **7 tests OK**，含 `/web/reports/` 移除 404 正控 | `evidence/tests/web_serve.txt` |
| 离线构建（`--no-design-check` 仅本地调试） | 两次构建 rc=0，`manifest.json` `cmp` 逐字节相同，`--verify` ok，count=84；manifest 无 reports 路径、输出无 `web/reports` 目录 | `evidence/local/build_a.txt`、`build_b.txt`、`manifest_cmp.txt`、`verify.txt` |
| 本地源码树 `serve.py` 临时端口 | `/web/` 200 且正文无 `href="reports/"`/`href="#docs"`/`id="docs"`；`/web/reports/`、`/web/reports`、`/web/reports/index.html` 均 404 | `evidence/local/serve_check.txt` |
| 本机 `ros1-slam-web` 容器重启后实测 | `docker restart ros1-slam-web` rc=0；`http://127.0.0.1/web/` 200 无 reports/docs 入口；`/web/reports/` 等均 404 | `evidence/local/restart.txt`、`live_check.txt` |

- 文档门禁基线（专题 README 与 L1 报告暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`python3 scripts/ops/compile_notes.py --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`python3 scripts/ops/lint_notes.py` rc=5，断链 51（既有）/ 孤儿 91（既有 89 + 本专题 README 与 L1 报告 2 份）/ 戳失真 33（既有）/ 空件 0 / 同名 5 组（既有）；未修改既有基线。

## 4. 残余与边界

- `web/tests/test_build.py` 的既有设计基线漂移 error 与 `web/build.py` 默认设计门禁失败保持原状（需另卡按 P8 同步设计基线）；本卡离线构建验证使用了 `--no-design-check` 仅调试。
- `/web/reports/` 旧直链现按预期返回 404；如需查看验收报告请直接阅读仓库 `note/进度/00_专题` 与各 L1 报告。
- 未修改 `web/serve.py` 文档白名单本身（`web/`、`docker/`、`tooling/`、README 与仿真分仓 `*.md` 仍按既有边界服务）；仅移除导航入口与 `#docs` 展示版块。
- 未发布公网、不 push；真机/ARM 不涉及。

## 5. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，复核对象提交 `94978adf`；复核单元 `independent-l1-subagent-T-20261224-01-r1`，会话 `review-T-20261224-01-r1`）：**PASS**（无阻断项）。独立核对作用域/ACL/无 note 可执行件、无 reports/#docs live 残留、reports.json 删除、build/serve 生成与路由移除、测试 13（仅既有设计基线 1 error）/7 OK、两次离线构建 manifest 逐字节一致且 count=84 无 reports 产物、临时与 live 站点 `/web/` 200 且 reports 三路径 404、docs 基线与 README 披露一致、未 push。
- 非阻断观察（详见报告）：`web/index.html` 残留未使用的 `.docs` CSS 选择器（不影响功能，留后续清理）；证据 `build_a/b` 的 `source_commit` 为父提交且 dirty（独立重跑同为 count=84 与相同白名单哈希，确定性可复现）；本报告与 README 回填后孤儿计数按预期更新；docs 命令已在 README 写明完整脚本路径；`web/README.md` 以“限本地交付、不对外公网”表述本地边界。
