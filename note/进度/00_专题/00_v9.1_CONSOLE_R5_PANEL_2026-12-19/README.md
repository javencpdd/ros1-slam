# T-20261219-02 · Console R5 门禁与安装矩阵任务面板

> 最新更新时间：2026-12-19；负责人：qoder；边界：x86 仿真/宿主 Console；真机/ARM **NOT_RUN**；只 commit 不 push；不改 `dev.py`/`r5_install_matrix.sh` 判据、阈值、R5 结果矩阵/出口原文。

## 1. 实现

- 新增 `subprojects/console/console/r5_tasks.py`：
  - `summary(root)` 只读解析
    `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md` 与 `R5-01_RESULT_MATRIX.md`
    （出口判定/更新时间/最新 `2b.*` 与 `## N.` 小节、矩阵计划名），并从 `V8_R5_WORKSPACES_ROOT`
    （默认 `/data/ros1-slam/workspaces/navigation/x86_sim/x86_64`）枚举具备 `identity.json` 与
    `install/setup.bash` 的 64 位 hex 安装代际（按 `install.ready.json` 时间倒序，最多 30 个，带 identity SHA 摘要）；
  - `validate_generation` 仅接受 64 位小写 hex 且必须为代际根下的真实目录并具备 `identity.json`、
    `install/setup.bash`；拒绝短/大写/穿越路径/不存在/不完整代际；
  - 固定白名单 builder：`build_gate_plan` → `python3 -B scripts/dev/dev.py gate`；
    `build_matrix_plan` → `bash scripts/verify/r5_install_matrix.sh --generation <代际目录> --evidence <data/console/r5_runs/<run>/matrix>`；
    状态/日志落 `data/console/r5_runs/<run>.json` 与 `<run>.log`。
- `subprojects/console/console/agent.py`：新增
  `GET /api/r5/summary`、`GET /api/r5/runs`、`GET /api/r5/runs/<run_id>`、
  `POST /api/r5/gate`、`POST /api/r5/matrix`；POST 要求同源 + `application/json`，单活跃（冲突 409）、
  审计 `r5_gate`/`r5_matrix`、后台 Popen + watcher 写状态/原始 rc/日志尾；`check_console.sh` 把 `r5_tasks.py`
  纳入 py_compile。
- `subprojects/console/console/ui/console.html`/`console.js`：新增第 7 页签「⑦ R5 门禁/矩阵」与 `r5-card` 面板
  （出口判定、出口/矩阵最新小节、代际下拉、运行门禁/矩阵按钮、状态/meta/日志、最近任务表）；`TAB_NAMES` 与
  hash 导航同步；README 与 UI 静态断言同步。页面只展示原始 rc/日志与文档摘要，不改写 R5 出口结论/不伪造 PASS。

## 2. 验证与证据

- 宿主测试：目标 `test_r5_api` + `test_console_ui_features` **10 tests OK**（`t15_r5_targeted.txt`）；
  宿主可跑 14 模块 **93 tests OK**（含 `test_r5_api`；`test_executor_ros.py` 因宿主无 `rospy` 未纳入，`t15_console_all.txt`）；
  `node --check console.js` rc=0、`node test_mission_events.js` ALL PASS、`bash -n check_console.sh` rc=0、
  `check_console.sh` ALL PASS；改动 4 个 Python 文件经 `scripts/verify/v_py_static.sh` rc=0（`t15_static_changed.txt`）。
- 临时 Console 实例（独立端口/临时 `V8_CONSOLE_DATA`/`V8_CONSOLE_RUN`，不影响生产 8780）实跑：
  - `GET /api/r5/summary`（`r5_summary_live.json`）：`exit_verdict=未达正式出口`、
    `exit_latest_section=2b.27 …`、`matrix_latest_section=51. …`、`matrix_plans=12`、
    `generations=30`（默认 `553e41ce76d1…`，identity `70b89f90cc3c…`）；
  - 负控（`r5_api_live_checks.txt`）：非法代际 → HTTP 400；跨源 → 403；`text/plain` → 415；
  - `POST /api/r5/gate`（`r5_gate_live.json`）：`status=failed rc=1`（门禁串 11 件原始读数：
    SYN/GTC/DC/VAR/PARITY/账构/规矩⑨/PATCHLAND rc=0，ISO rc=1、PYST rc=123、VCC rc=6，原样保留不造绿）；
  - `POST /api/r5/matrix` 用最新 `553e41ce…` 代际（`r5_matrix_live.json`、`r5_matrix_live_plans/`）：
    `status=failed rc=1`；12 计划原始判定 **8 PASS / 3 FAIL / 1 INVALID**——
    mapping/localization/global_planning/tracking/perception/terrain/traversability/safety `rc=0 PASS`；
    local_planning/navigation/integration `rc=1 FAIL`；map_views `rc=9 INVALID`；
  - 以上为面板任务实跑验证，不改 `scripts/dev/dev.py`、`scripts/verify/r5_install_matrix.sh`、R5 判据/阈值，
    不回改 `R5-01_RESULT_MATRIX.md`/`R5-01_EXIT_ASSESSMENT.md`，**R5-01 正式出口仍「未达」**。
- 文档门禁见 `docs_gates.txt`；真机/ARM NOT_RUN；旧证据不回改；只 commit 不 push。
- 证据：`README.md`、`t15_r5_targeted.txt`、`t15_console_all.txt`、`t15_node_check.txt`、`t15_node.txt`、
  `t15_bashn_check_console.txt`、`t15_static_changed.txt`、`t15_check_console.txt`、`r5_summary_live.json`、
  `r5_api_live_checks.txt`、`r5_gate_live.json`、`r5_matrix_live.json`、`r5_matrix_live_plans/`、`docs_gates.txt`、
  L1 报告（后置归档）。
