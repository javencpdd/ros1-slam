# T-20261217-02 · Console 任务台场景测试下发：two_floor / P4 HDL + BT 树/算法配置

> 任务卡：`.ai/tasks/T-20261217-02.md`；基线 `0694cb683b69dd0f65432c840a2f15a7b169002e`。
> 目标：在 Console 任务台新增场景测试任务下发，可选择 two_floor / P4 HDL 及用例、模式、
> BT 编排树与全局算法；白名单校验、仅本机写、审计/幂等、实际调用既有 CLI 并展示日志状态。
> 真机/ARM 保持 NOT_RUN；只 commit 不 push。

## 0. 结论

- **场景目录与 API**：新增 `subprojects/console/console/scenarios.json`（白名单）与 `scenarios.py`
  （目录校验、请求枚举校验、命令构建，无 shell 拼接）。`agent.py` 新增：
  - `GET /api/scenarios`（目录 + 已注册窗口 + 最近运行）；
  - `GET /api/scenarios/runs`、`GET /api/scenarios/runs/<run_id>`（状态 + 日志尾）；
  - `POST /api/scenarios/dispatch`（仅本机、application/json、同源、幂等键、单活跃场景运行、
    审计 JSONL、状态/日志落 `data/console/scenario_runs/`）。
- **场景能力**：
  - `two_floor`：`upstairs/downstairs/upper_detour/blocked`；算法 `support|pct`；BT 树
    `navigate_with_planner.xml|navigate_single_goal.xml`；模式 `plan`（host 离线预检）或
    `execute`（需已注册 `window_id`/`port`，经 `ros1-slam-sim-viz` 容器调用
    `scripts/sim/two_floor_nav.py --execute`）。`bt` 编排按实际 `_bt` app 仅开放 `upstairs`，
    其余用例只开放 `direct`。
  - `p4_hdl`：`nav/obstacle/loc/cancel`；算法 `support|far` 对应
    `graph_3d_m1_hdl_bt.yaml` / `graph_3d_m1_hdl_bt_far.yaml`（经 `GRAPH` 环境变量）；bt 树
    `navigate_with_planner.xml`；模式仅 `execute`；需外部 Gazebo+HDL 链，未就绪会失败并记录日志。
- **BT 树/算法实际生效**：`app_runner_prepare.py` 新增 `apply_graph_overrides`（BT 树白名单
  覆盖 `bt_console.tree_file`；`algorithm=pct` 切换 `global` 到 `nav.fw.global_pct`、include 去
  namespace、过滤并补 PCT 参数）；`app_runner_execute.py` 增 `--bt-tree/--algorithm`；
  `scripts/sim/two_floor_nav.py` 增 `--algorithm`/`--bt-tree`，`plan_case` 按算法调用 Support/PCT
  规划，`execute` 透传 app_runner。`manifest_global_pct.json` map 输入 schema 对齐
  `support_map/v1`，使 two_floor 图装配可切换 PCT。
- **页面**：`console.html` ① 测试任务下发右栏新增「场景测试任务下发」卡片；`console.js`
  加载目录、用例-编排联动、下发与 2 s 状态轮询；已在真实内置浏览器完成 plan 下发（见 `ui_browser.txt`）。
- **独立 L1**：PASS（`L1_独立复核报告_T02.md`，被审提交 `5c4cc8d495a89c86f8e4e8326a030b97266c1133`；4 条非阻塞项如实记录，无阻塞）。
- **边界**：`two_floor execute` 需已注册窗口/preflight；P4 HDL 需外部 Gazebo+HDL 链；
  二者真实运行未在本机触发（NOT_RUN）；真机/ARM NOT_RUN。

## 1. 主要改动

| 文件/目录 | 改动 |
| --- | --- |
| `subprojects/console/console/scenarios.json`、`scenarios.py` | 场景/用例/算法/BT 树/模式白名单与命令构建 |
| `subprojects/console/console/agent.py` | 场景目录/运行/下发 API 与运行器（幂等、单活跃、审计、状态/日志） |
| `subprojects/console/console/ui/console.html`、`assets/console/console.js` | 场景下发卡片与前端交互 |
| `subprojects/console/console/test_scenarios_api.py`、`test_console_ui_features.py`、`check_console.sh` | 4 项 API 测试、UI 静态断言、语法检查 |
| `navigation/platform/nav_platform/framework/nodes/app_runner_prepare.py`、`app_runner_execute.py` | `--bt-tree`/`--algorithm` 图覆盖 |
| `navigation/platform/nav_platform/framework/fixtures/manifests/manifest_global_pct.json` | map 端口 schema 对齐 v1（graph check） |
| `scripts/sim/two_floor_nav.py` | `--algorithm`、`--bt-tree` 与 PCT 离线规划 |
| `subprojects/console/console/README.md`、`subprojects/console/README.md` | 场景下发 API/UI 与边界说明 |

## 2. 验证（`tests.txt`）

- Console 套件（bt_tree/capability/capability_runner/route_planner/features_api/UI_features/tasks_api/
  agent_contract/scenarios_api）：65 项 OK；`test_scenarios_api.py` 4 项 OK；
  `console.js` 语法 OK。
- 框架/契约：framework 31 OK；app carrier mode 16 OK；manifest v3 9 OK；PCT
  packaging/planner 15 OK；two_floor scene 16 OK。
- `two_floor` plan 矩阵：support/pct × 4 用例 direct 全 rc=0（blocked 预期
  `E_PLAN_NO_ROUTE`）；upstairs bt × support/pct rc=0（pct 路由 56 点，树覆盖
  `navigate_single_goal.xml`）。
- 浏览器：见 `ui_browser.txt`（临时 18881 agent；目录选项/DOM/网络 202/done rc=0 日志）。
- 文档基线：`compile_notes --check` `04 段数 571 ≠ 537` rc=9；`lint_notes` 断链 41/空件 0 rc=5。

## 3. 构建与安装代际

- 最终代际 `build_key=301713f20b5c3b9fde9932766ff653f4ad9d05ec769e4702d991c307c6140c95`
  （`identity_sha256=7d55f6100c2faa5c2a78a84e86e4dd4fec90b6a0513e8580c28b422b474e6ca3`，
  `profiles_sha256=be56a6127b6925775574d7ccef56107f2ea17608b179610af5dcce2c0ab75965`，
  `package_sources_sha256=46bd2669454f6c5b7048ea1cbd1da05d098346348da61eef16cb55ca2d9ed71a`，
  `environment_sha256=09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`）。
- 构建命令：`ros1-slam:noetic-sim-builder` 容器内 `JOBS=16 bash docker/build.sh --workspaces-root
  /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 09e90299…`；`build_rc=0`，
  `install.ready.json`（`setup_sha256=42e35f97…`、`python_inventory_sha256=e4be182b…`），
  `verify_install.py` rc=0（stdout 空）。
- 源/install 同哈希：`app_runner_prepare.py` `da6976c2…`、`app_runner_execute.py` `7164c749…`、
  `manifest_global_pct.json` `84938c7e…`；安装态 `global_pct` 可在容器内 `rospack find` 且
  `roslaunch --nodes` 列出 `/pct_planner`，安装态 `app_runner_prepare.apply_graph_overrides`
  可导入；`build/` 归档 `identity.json`、`install.ready.json`、`build_key.txt`、`build_rc.txt`、
  `build_log.txt.gz`、`verify_install.txt`、`verify_install_rc.txt`。

## 4. 证据清单

`README.md`、`tests.txt`、`ui_browser.txt`、`code_checks.txt`、`docs_lint.txt`、`build/*`、
`L1_独立复核报告_T02_r*.md`（后置归档）。
