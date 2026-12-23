# T-20261223-12：本地官网验收报告页 404 修复

> 边界：仅本地静态官网服务 `web/serve.py` 与测试/文档；不连接 ROS、不发布公网、未触碰既有无关改动 `navigation/platform/nav_bt/trees/navigate_with_planner.xml` 与 `docs/architecture/`。

## 1. 现象与根因

- 用户访问 `http://127.0.0.1/web/reports/` 返回 `404 Not Found`（首页导航“验收报告”链接）。
- 根因：本地 `ros1-slam-web` 容器以仓库根为根目录运行 `web/serve.py`（`docker-compose.yml` 挂载仓库根到 `/srv`）。`web/reports/index.html` 仅由 `web/build.py` 在构建时生成到 `web/dist`，且 `.gitignore` 的 `web/*` 规则使源码树不含该文件；`serve.py` 的普通静态路径不存在，于是 404。`web/index.html` 的 `href="reports/"` 与源码树服务口径不一致。

## 2. 实现

- `web/serve.py`
  - 导入同目录 `build`（仅标准库，用于复用 `load_reports`/`render_reports`）。
  - 新增 `_serve_generated_reports(head=False)`：对经 `allowed()` 校验的 `/web/reports/`、`/web/reports`、`/web/reports/index.html`，当源码树 `web/reports/index.html` 不存在且 `web/reports.json` 存在时，按 `web/reports.json` + `build.render_reports()` 即时生成 HTML，返回 200、`Content-Type: text/html; charset=utf-8`、`Cache-Control: no-cache`，支持 GET/HEAD；诊断异常返回 500。
  - `--root web/dist` 或静态报告页已存在时直接返回 False，沿用原 `_gate()`/静态文件服务；非报告路径完全沿用原白名单/穿越/符号链接/目录列表规则。
  - 报告页生成沿用 `build.load_reports()` 的 `l1_ref`/commit/formal 校验与 `render_reports` 的确定性 HTML；不在仓库新增生成物，保持 `.gitignore` 边界。
- `web/tests/test_serve.py`
  - `status()` 返回响应体；新增 `test_generated_reports_page` 断言 `/web/reports/` 200、`text/html; charset=utf-8`、内容含“验收报告/LOCAL_EXIT/NOT_RUN”，并覆盖 `/web/reports`、`/web/reports/index.html` 与 HEAD。
  - `test_traversal_404` 增加 `/web/reports/../index.html` 负控。
- `web/README.md`：补充本地源码树发布 `serve.py` 即时生成 `/web/reports/`（`--root web/dist` 仍读构建产物静态页）说明。

## 3. 自动化验证

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| `python3 web/tests/test_serve.py` | **7 tests OK**, rc=0 | `evidence/tests/serve.txt` |
| `python3 web/tests/test_build.py` | **15 tests, 14 通过 + 1 error**：仅既有 `test_design_gate_failure_blocks` 因既有 `verify_design_baseline.py` 报 `Git 正文漂移 note/计划书v9.1/总体系统架构设计基线.md`（T-10 基线红，本轮未引入；`test_serve_built_dist` 等通过） | `evidence/tests/build.txt` |
| 构建产物 `--root web/dist` 抽查（临时构建） | `web/reports/` 200、`web/reports/index.html` 200、`web/reports` 301 重定向（静态目录行为）；`/web/` 200 | 本轮临时构建输出（未入库） |

## 4. 本地服务验证

- 重启本地 `ros1-slam-web` 容器加载 `serve.py` 新代码后（`docker restart ros1-slam-web`）：
  - `curl` 实测：`/web/reports/` **200**（4377 bytes，sha256 与 `web/reports.json` 经 `build.render_reports()` 渲染结果一致）、`/web/reports/index.html` 200、`/web/reports` 200、`/web/` 200；`/web/../note/README.md` 与 `/note/README.md` 仍 404。
  - 报告页正文含“验收报告”、`LOCAL_EXIT`、`NOT_RUN` 标记（`evidence/serve/curl_check.txt`）。
- 未发布公网；未改 `docker-compose.yml` 或容器挂载。

## 5. 残余与边界

- 既有设计基线正文漂移导致默认 `web/build.py` 门禁与 `test_build.py::test_design_gate_failure_blocks` 基线红（需另卡按 P8 同步）；本轮未改该基线。
- 本地源码树 `serve.py` 按 `web/reports.json` 即时生成报告页；若仓库同时存在本地构建产物目录 `web/dist`，本路由仍优先直接服务静态页（`--root web/dist` 口径未变）。
- 未修改 `web/index.html`、`web/reports.json` 其他条目；未连接 ROS；不 push。
- 文档门禁基线（新 note 与 L1 报告暂存后重跑，日志见 `evidence/tests/docs_check.txt`、`docs_lint.txt`）：`docs --check` rc=5，仅既有 `note/索引/计划书代际对照.md` 过期；`lint` rc=5，断链 51（既有）/ 孤儿 83（既有 81 + 本专题 README 与 L1 报告 2 份未建入口）/ 戳失真 33（既有）/ 空件 0 / 同名 5 组（既有；`L1_独立复核报告.md` 组 18）；未修改既有基线。

## 6. 独立 L1 复核

- Round1（`L1_独立复核报告.md`，复核对象提交 `be5c7ff0`；复核单元 `independent-l1-subagent-T-20261223-12-r1`，会话 `review-T-20261223-12-r1`）：**PASS**（无阻断项）。独立核对提交作用域/ACL/无 note 可执行件、`_serve_generated_reports` 白名单与穿越边界、`--root web/dist` 回退静态路径、GET/HEAD 响应、测试与本地 curl（`/web/reports/`、`/web/reports`、`/web/reports/index.html` 均 200 且正文 4377 bytes / sha256 与 `render_reports(load_reports(ROOT))` 一致；`/web/../note/README.md` 与 `/note/README.md` 404）；确认 `test_serve.py` 7 OK、`test_build.py` 15 项 14 通过 + 既有设计基线漂移 1 error、`py_compile` rc=0、docs 基线与证据一致；未修改 compose/挂载、未发布公网、未 push、既有无关改动未入库。
- 非阻断观察（详见报告）：`web/README.md` 旧句仍写 `test_serve.py` 为 6 项/6 条穿越（本轮测试已 7 项）；`/web/reports/index.html` 因通用 `end_headers` 加 `Cache-Control: no-cache` 与显式头重复；`except BaseException` 捕获面偏宽；既有 `web/*.py` 白名单暴露属原有行为。
- 残余保持：既有设计基线正文漂移仍使默认 `web/build.py` 门禁与 `test_build.py::test_design_gate_failure_blocks` 基线红（需另卡按 P8 同步）；本轮未改既有基线。
