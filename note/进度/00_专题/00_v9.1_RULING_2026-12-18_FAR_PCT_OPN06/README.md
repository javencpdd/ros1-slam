# T-20261218-04 · FAR/PCT 纳入验收与 OPN-06 开放黑名单裁定

> 最新更新时间：2026-12-18；负责人：qoder；基线：`a69028f3309f28ef8905bd463589f190e80bca67`。
> 边界：仅本地 x86 仿真/文档；真机 / ARM **NOT_RUN**；只 commit 不 push；旧失败证据不回改。

## 1. 主理人裁定落册（2026-12-18）

### 1.1 FAR / PCT 纳入验收

- **裁定**：FAR 与 PCT 均纳入 R5-01 全局规划验收。FAR 保持原生滚动 `WaypointStream`/航点语义，
  不将两点滚动段伪装为 CAP-05 完整 `Route`；PCT 按 `global_pct` 洁净室多层断层/Route 语义核验。
  原 `T-20261215-14`（结果矩阵 §43）的“FAR 实验后端、不参与 Support 主线验收”验收排除口径由本裁定覆盖；
  CAP-05 完整 Route 门禁、Safety/OPN-03 边界与真机/ARM `NOT_RUN` 不变。
- **同步面**：`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md` 新增 §46；
  `R5-01_EXIT_ASSESSMENT.md` 新增 §2b.22；`note/计划书v9.1/施工计划.md` R3-01 验收格、
  `note/计划书v9.1/README.md`、设计页 `top`/`02`/`03`/`08`/`09`/`13` 同步（08/09 同时记录 OPN-06
  补充裁定）；`版本映射.json` 对应 7 页（含 plan）`content_sha256` 同步，`scripts/ops/verify_design_baseline.py` rc=0（`verify_design_baseline.txt`）。
- **在册状态（不因裁定洗白）**：
  - PCT：`T-20261217-01` 已收口（`global.pct` 套件、15 项测试、独立 L1 PASS）；
    `T-20261217-03` PCT+MCL 组合实跑 PASS。
  - FAR：`T-20261216-05` 已收口（`global.far` 套件、79 项测试、独立 L1 PASS）；
    `T-20261217-03` FAR 官方案例因地图单格空洞 FAIL、补充直线任务 PASS，仍未闭合。
  - R5-01 正式出口仍 **「未达」**；两算法须纳入最终代际全矩阵与 R5-01 复评，不宣称通过。

### 1.2 OPN-06 补充裁定

- 同步至 `note/进度/00_专题/00_v9.1_OPN-06_裁定_2026-12-07.md` §6；`R4-02_EXIT_ASSESSMENT.md` §6、
  `R4-03_EXIT_ASSESSMENT.md` §6 加补充说明，旧签发记录不回改。
- **D3.2（覆盖 2026-12-07 暂缓状态）**：远程观察网关认证与 Console 远程认证**暂不实施**；
  开放权限＋黑名单模式（未列入黑名单默认开放）：
  - 观察网关：无认证/TLS，默认监听 `0.0.0.0`；订阅默认开放，默认话题黑名单 `/cmd_vel`，
    `--deny <regex>` 可扩展；写操作、非 rosapi `call_service`、参数读写删、未知 op 仍拒；
    `/rosapi/topics|topic_type|services` 只读查询开放。
  - Console：不实施远程 token/RBAC；`/api/tasks`、`/api/scenarios/dispatch`、`/api/capability/trials|bench`
    默认对远程开放；显式黑名单保留 `local_only` 栈（`scan_real` 远程 403）、浏览器直写 ROS/遥操作/急停禁用
    （D3.1/OPN-02）、跨源与 Content-Type 校验；`/api/whoami` 的本机/远程判别仅作展示与审计。
  - 风险：远程写无认证，仅限可信实验网络；不扩大 Safety/真机授权。
- **D5（按推荐）**：维持“目标环境复测后入册”前置；150 MB/150 KB/s/5%/双观察者 1.6× 仍为暂定建议值，
  不作验收判据；超限优先丢显示帧并记录告警；R4-06 复测后正式签发。
- **R4-02**：Foxglove 实导与跨机兼容矩阵认证阻塞解除，但仍为 `NOT_RUN`，待后续切片执行留证，不宣称 PASS。

## 2. 代码与文档改动

- `subprojects/visualization/connections/readonly_gateway.py`：`DEFAULT_ALLOW` 白名单改为
  `DEFAULT_DENY = '^/cmd_vel$'` 黑名单；`--deny` 替换 `--allow`；默认 `--address 0.0.0.0`；
  `gateway_listening` 输出 `deny`；写操作/参数/非 rosapi 服务/未知 op 拒绝逻辑保留。
- `subprojects/visualization/connections/ws_write_attempt.py`：订阅负控改用黑名单语义（`subscribe-blacklisted`）。
- `subprojects/visualization/launchers/visualization.py`：新增 `--gateway-address` 默认 `0.0.0.0` 并传给网关。
- `subprojects/console/console/agent.py`：移除 `/api/scenarios/dispatch`、`/api/capability/*` 写接口、
  `/api/tasks*` 的远程 IP 403 拦截；`local_only` 栈黑名单检查、跨源/Content-Type、浏览器直写禁用保留，
  `local_only` 拒绝补审计。
- 文档：`subprojects/console/README.md`、`subprojects/console/console/README.md`、
  `subprojects/visualization/README.md` 同步开放黑名单说明；`note/04` 追加本卡段。
- 测试更新：`test_tasks_api.py` 的远程拦截旧用例改为“分类仅展示/审计 + 显式 local_only 黑名单”检查。

## 3. 验证读数

- Console 目标套件：`test_tasks_api` 10 OK、`test_scenarios_api` 4 OK、`test_console_features_api` 4 OK、
  `test_console_ui_features` 4 OK、`test_agent_contract` 19 OK、`test_maps_guard` 2 OK、`test_runs_api` 4 OK、
  `test_bt_tree` 5 OK、`test_capability` 7 OK、`test_capability_runner` 6 OK、`test_route_planner` 6 OK
  （共 71 项 OK，见 `console_tests.txt`）。`test_bt_config.py` 既有 2 FAIL（nav_bt demo profile 键集，
  非本卡改动；文件未触碰）。
- 观察网关：容器内导入自检 `gateway_policy.txt`（`DENY_RE` 命中 `/cmd_vel`、放行 `/nav/local/pose`，
  `WRITE_OPS` 8 项在位）；活体负控 `gateway_negctl.txt`：`advertise/publish/call_service/set_param/
  advertise_service/subscribe-blacklisted` 全 `REFUSED`、无泄漏、`VERDICT PASS`、rc=0。
- 设计/文档基线：`scripts/ops/verify_design_baseline.py` rc=0；`dev.py docs --check` rc=0；
  `dev.py lint` rc=0（范围 764 份 md、断链 0、空件 0；孤儿 608/戳失真/同名为存量提示项）。
- 边界：真机/ARM `NOT_RUN`；只 commit 不 push；旧失败证据（FAR 官方案例等）保留不回改。

## 4. 证据清单

`README.md`、`console_tests.txt`、`gateway_policy.txt`、`gateway_negctl.txt`、
`verify_design_baseline.txt`、`docs_lint.txt`。
