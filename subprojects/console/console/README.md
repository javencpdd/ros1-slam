# 3D 任务台（P3 可视化/操作面）

> 2026-11-13 从 `web/` 迁出：页面与静态资源在 `subprojects/console/console/ui/`，由宿主 agent 在
> `:8780` 独立提供；官网 `web/` 只留文档。生成物 `ui/assets/data/`、`ui/assets/maps/`
> 不入库，刷新/生成后即生效。

## 启动

```bash
bash subprojects/console/console/start_agent.sh --start
# 本机：http://127.0.0.1:8780/console.html
# 局域网：http://<host>:8780/console.html（agent 默认 0.0.0.0，信任 LAN）
```

`agent.py` 同时提供 `/api/health`、`/api/stacks`、`/api/whoami`、`/api/voxels/*`、`/api/maps/refresh`，
并静态服务 `ui/`；页面每 4 s 重试 `/api/stacks`，agent 重启后通常无需刷新。（旧 `/api/maps/edit`、`/api/maps/regrid` 已删除。）

2026-12-19 起新增（T-20261219-03）：
- **两套完全隔离的入口**：
  - ①「固定测试任务」（主入口）：扁平任务目录（不再先选场景）由 `GET /api/tasks/catalog` 返回，
    直接列 `two_floor / upstairs|downstairs|upper_detour|blocked`、`P4 HDL 四工况`、`FAR + SCAN M1`、
    `R5 门禁`、`R5 12 计划安装矩阵`；选中任务只渲染该任务声明的参数（two_floor 显示全局规划 `support|pct`、
    局部规划 `local_native`、定位方式 `carrier`、初始定位位姿 `x,y,z,yaw`、BT 树与可视化；其他任务只显示真实支持的
    算法/代际参数），算法选项同时显示名称与 ID，后端也接受名称或 ID。`POST /api/tasks/dispatch` 校验并下发；
    `GET /api/tasks/runs/<run_id>` / `GET /api/tasks/runs/<run_id>/live` 返回状态、日志与实时遥测；
    页面「③ Gazebo 视图与遥控」内嵌 BT 树卡片与实时状态叠加。
  - ②「自由场景测试」独立页签：选场景/地图（`two_floor_nav/open|blocked`）、随机或手填初始点/目标点
    （x,y,z,yaw）、按名称或 ID 选建图/定位/全局/局部算法、BT 树与可视化，独立卡片下发；与固定任务不混表单。
- **导航全 BT / 无 direct**：`two_floor` 四例全部使用 `apps/<case>_bt.yaml`（`graphs/navigation_bt.yaml`），
  direct `graphs/navigation.yaml`/direct app/orchestrator 选项与 `scenarios.py` 分支已移除；窗口回执必须含
  `orchestrator=bt`（新增 `T20261219-BT-*` 注册）；`two_floor_nav.py` 支持 `--initial-pose`/`--goal-pose`
  （供固定任务初始定位位姿与自由场景随机目标），BT 图接线 `goal_meta_topic`/`goal_task_topic` 与
  `reference_type=path`，`layer1_fixture_inputs` 使 BT 链在仿真夹具下可运动。
- **过程可视化**：勾选可视化后，`agent.py` 为隔离任务启动 `subprojects/console/console/live_telemetry.py`
  （容器内 ROS master → `data/console/scenario_runs/<run>/live.json`，含 pose/global path/local trajectory/
  `/nav/bt/status`）；页面 3D/Gazebo 视图按 400ms 轮询更新载体/路径与 BT 树节点状态；任务结束清理中继。
- **旧接口兼容**：`/api/scenarios*` 与 `/api/r5/*` 仍保留供旧测试/脚本使用，但 `direct` 一律拒绝、two_floor 只走 BT；
  原 ⑦ R5 页签已合并到固定任务入口（R5 摘要仍可由 `/api/r5/summary` 读取）。

2026-12-19 起清理（T-20261219-06）：
- 删除历史简化树 `navigate_single_goal.xml` 与 `bt_console` 的 `SendGoal` 兼容别名；任务台固定任务/自由场景、
  `/api/scenarios` 目录、`two_floor_nav.py --bt-tree` 与 BT 树只读接口统一只保留 `navigate_with_planner.xml`
  完整 Nav2 风格编排树，旧树名/未知树名均被拒绝。

2026-12-19 起修复（T-20261219-05）：
- live relay 使用 `--pid-file`（容器内 `<run>/live.json.pid`）记录 PID，任务结束由 `_stop_live_relay` 经 `docker exec`
  `TERM`/`KILL` 并清理 pid 文件（不再用 `pkill -f --tag`）；`docker-compose.yml` 的 `sim-viz` 显式挂载 `archive`。

2026-12-17 起新增（T-20261217-02）：
- **场景测试任务下发**：`GET /api/scenarios`（场景/用例/算法/BT 树/模式目录 + 已注册窗口 + 最近运行）、
  `POST /api/scenarios/dispatch`（默认开放、application/json、幂等键、审计）、
  `GET /api/scenarios/runs` / `GET /api/scenarios/runs/<run_id>`（状态与日志尾）。
  白名单目录 `scenarios.json` 由 `scenarios.py` 校验，只能传场景/用例/算法/BT 树/模式等枚举值，
  不接收命令行；命令由白名单模板生成。
  - `two_floor`（旧 `/api/scenarios/dispatch` 遗留接口）：只保留 BT 编排（四例均有 `_bt` app），
    `plan` 离线配置+全局规划预检（host，`--algorithm support|pct`，`--bt-tree navigate_with_planner.xml`）；
    `execute` 需已注册 BT `window_id` 与 `port`，经 sim-viz 容器运行 `scripts/sim/two_floor_nav.py --execute`
    （预检由原脚本把关；direct 编排已删除，旧 UI 场景卡片已移除）。
  - `p4_hdl`：`execute`，`nav|obstacle|loc|cancel` 用例；算法选择 `support` 或 `far` 对应
    `graph_3d_m1_hdl_bt*.yaml`（经 `GRAPH` 环境变量），需外部 Gazebo+HDL 链；未就绪会失败并落日志。
  - `p4_hdl_suite`：`execute`，`suite` 用例；经 `ros1-slam-sim-viz` 容器运行 `scripts/verify/p4_hdl_suite.sh`，
    自动启动隔离 ROS 11313 / Gazebo 11355 的 Gazebo+HDL 对齐夹具链（arrival005），逐项跑 nav/obstacle/loc/cancel，
    汇总原 `p4_judge.py` 到 `p4_suite/suite_summary.json` 并清理链；失败原件保留、不改阈值。安装代际由 Console 进程环境
    `V8_P4_HDL_INSTALL_PREFIX`（容器内 install 路径）选择，未设时用容器默认；页面新增「P4 HDL 四工况一键」卡片。
  - `far_scan`：`execute`，`m1_official` 用例（FAR 全局 + SCAN 局部 `navi_mode=3`）；经
    `ros1-slam-sim` 容器运行 `navigation/algorithms/planning/local/spatial/scan/verify/v_scan_far.sh`，
    隔离 ROS 11323 / Gazebo 11355，不启动 `local_native`/`support_map`；输出 `far_scan/probe.json`。
    容器默认 `NAV_INSTALL_PREFIX` 或 Console 进程环境 `V8_FAR_SCAN_INSTALL_PREFIX`（容器内路径）选择安装代际；
    运行状态字段 `install_prefix` 与页面场景日志头部 `install=...` 回显所选代际（未设环境变量时显示 `container-default`）；
    `v_scan_far.sh` 对非空但缺少 `setup.bash` 的安装前缀直接 FATAL 退出（rc=2）。
  - 页面 ① 测试任务下发右栏新增「场景测试任务下发」卡片（场景/用例/编排/建图/定位/全局规划/局部规划/BT 树/模式/窗口/端口/超时/下发/日志）。
    `scenarios.json` 每个场景含 `roles`（`mapping`/`localization`/`global`/`local`）白名单与默认项；请求可带 `roles`
    对象（`global` 必须与 `algorithm` 一致，未带时兼容旧请求取默认/算法），非法角色/选项/冲突拒绝；
    `far_scan` 的 mapping 选择经 `FAR_SCAN_ESTIMATOR=super_lio|faster_lio` 透传到 `v_scan_far.sh`；
    场景卡片下方新增独立「P4 HDL 四工况一键」面板（`p4-suite-card`：一键准备链+运行+汇总 judge+日志/状态）。
  - 边界：Console 只做白名单编排与状态记录；不代批正式作业窗，真机/ARM 不涉及（NOT_RUN）。

2026-12-19 起新增（T-20261219-02）：
- **R5 门禁 / 安装矩阵（旧 ⑦ 页签已合并到固定任务入口）**：`GET /api/r5/summary` 只读解析
  `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md` 与 `R5-01_RESULT_MATRIX.md`
  （出口判定/最新小节）并列出 `V8_R5_WORKSPACES_ROOT`（默认 `/data/ros1-slam/workspaces/navigation/x86_sim/x86_64`）
  下具备 `identity.json` 与 `install/setup.bash` 的 64 位 hex 安装代际；`POST /api/r5/gate` 后台运行固定
  `python3 -B scripts/dev/dev.py gate`，`POST /api/r5/matrix` 仅接受目录内有效 64 位 hex 代际并后台运行
  `scripts/verify/r5_install_matrix.sh --generation <代际目录> --evidence data/console/r5_runs/<run>/matrix`；
  `GET /api/r5/runs` / `GET /api/r5/runs/<run_id>` 返回状态、原始 rc 与日志尾。同一时间只允许一个 R5 任务，
  页面新增「⑦ R5 门禁/矩阵」页签（摘要/代际下拉/门禁/矩阵/状态/日志/最近任务表）；只展示原始读数，不改判据阈值、
  不伪造 PASS、不自动改写出口判定；真机/ARM NOT_RUN。

2026-12-16 起新增（T-20261216-01）：
- BT 树只读：`GET /api/bt/trees`、`GET /api/bt/tree?name=<file>`（安全树名、结构化节点，不返回 XML 原文）。
- 能力表：`GET /api/capability/summary|trials|assets|runs|<run_id>`；
  `POST /api/capability/trials`（JSON，默认开放，单条/批量）；
  `POST /api/capability/bench`（JSON，默认开放，无头 MuJoCo 批次，单活跃批次）。
- 路网规划：`POST /api/route/plan`（读取现有能力表，保守成功率 `max(0, mean-std)`、
  `risk=-ln(p)`、`cost=time+λ*risk`、每段多速度平行候选、Dijkstra，缺能力无路 fail-closed）。

## 栈与权限

- 作业栈按 [`stacks.json`](stacks.json) 白名单启停（13 栈）；停 world 栈按依赖逆序级联停止，
  `stack_state` 同时校验 pid 组与 `pid_match` 命令身份，避免 PID 复用误报。
  启动前探针校验 stack `master` 可达（非法/不可达拒绝）；启动后按可选 `ready_topics` 校验话题就绪
  （超时判失败并清理）；停止前对 accepted/running 任务写 `.cancel` 标记撤权取消，再执行级联/信号。
- `agent.py` 启动时执行 `validate_stacks()`：容器名必须属于允许集合，命令禁止 shell 元字符；
  启停动作写 `/tmp/v8-console/audit.log`。agent 不挂 Docker socket。
- `/api/whoami` 按来源 IP 判定本机/远程：回环、宿主自身 IP、`LITE3_LOCAL_CIDRS`（默认仅
  `127.0.0.0/8,::1/128`）为本地，其余为远程；该判别仅用于界面标识与本机桌面卡片灰化，不再拦截
  任务/场景/能力 API。按 OPN-06 2026-12-18 主理人裁定：远程认证暂不实施，采用开放权限＋黑名单模式
  （未列入黑名单默认开放）；显式黑名单保留 `local_only` 栈（如 `scan_real` 远程 403）、浏览器直写
  ROS/遥操作禁用（D3.1/OPN-02）与跨源/Content-Type 校验。无额外鉴权，只应在可信网络使用。
- 若只要本机访问：`LITE3_AGENT_BIND=127.0.0.1 bash subprojects/console/console/start_agent.sh --start`。

## 栈清单（T-20261215-09 起统一 super_lio 主栈）

| 分组 | 栈 | 说明 |
| --- | --- | --- |
| 场景 | `sim_m1`（4 world 可选）/ `stairstudy`（统一测试场 `test_yard`，8 件单资产同场）/ `sim_nist_s020x170`（唯一 NIST 缩放件） | 同一时间只起一个 Gazebo world；NIST 为纯世界（无机器人/点云）；9 个 `stair_lab_*` 单变量世界只作离线预检夹具，不在页面选项 |
| 建图 | `mapping_m1`（super_lio 默认）/ `mapping_save`（super_lio 默认，适配层停机导出并保存原始 PCD） | 需先起提供 lidar 的 world；默认 estimator 统一 super_lio；faster_lio 仅显式对比入口（无 Console 栈）；mapping_save 由 super_lio_adapter 导出，不走上游 save_map |
| 定位 | `loc_sim_hdl` | 仿真定位**测试**栈：m2_gazebo(m1_world)+imu_relay+HDL+hdl_gate（`/hdl_odom`→`/hdl_odom_gated`），底图取 `data/maps/collections/m1_world_20261211_175756/scan_fasterlio.pcd` 采集证据（非规划底图、不改 registry）。**R5-01 已知 HDL 仿真发散阻塞未解除，本栈只供启停与观测，不代表定位 PASS** |
| 导航 | `scan_flat` / `scan_ramp`（super_lio 默认）/ `scan_real`（L2 真机 local_only） | `estimator` 由 `scan_nav_sim.launch` 透传给 `m2_mapping.launch`（默认 super_lio，显式 faster_lio 可对比）；SCAN 全链自带 bt_console（3D 写入权），同一时间只一个 |
| 录包 | `bag_record` | 话题：`/rslidar_points` `/livox/imu` `/tf` `/tf_static` `/Odometry` `/hdl_odom` `/hdl_odom_gated` `/LIO/odom_vehicle` `/nav/local/pose` `/planning/bspline` `/global_path` `/scan_planner/goal` `/scan_planner/cmd_vel` `/cmd_vel` `/nav/bt/status`；`/cloud_registered` 为派生大云默认不录；停机由 agent SIGINT 收尾写索引 |
| 工具 | `safety_mux` / `bt_console` / `voxel_stream` | `voxel_stream` 现行路径 `/opt/ros1-slam/subprojects/console/console/voxel_stream.py` |

## 页面能力

- **地图/参考预览与任务**：读取 `ui/assets/data/maps.json`（覆盖全部 8 个展示 world，每 world 一条）：
  - `support_map`（`two_floor_nav`→open、`nist_stairs`→nist_stairs_120_s020x170）：可点选目标，
    保留“地图与运行 world 一致”人工 guard；
  - `reference_preview`（其余 6 世界：`m1_world`/`m1_world_v2`/`demo_two_floor`/`blocked`/`ramp_scan10`/`test_yard`，由 `worlds/<id>.json` 场景几何渲染）：**只读参考预览，非规划底图**，
    加目标/设起点/发送/交给行为树/guard 控件全部禁用，页面明确标注只读原因。
  页面可订阅实时 `/cloud_registered` 或 `/rslidar_points`，叠加路径/TF 位姿；多目标状态机按 BT
  `/nav/bt/status` 回执推进并记录逐目标耗时/路径/终点误差；**目标接口只保留 3D：`/nav/bt/goal`**
  （BT→goal_gate→`/nav/3d/global/goal`），起点发 `/nav/3d/global/start`；3D 无独立 cancel（用急停/作业单）。
  旧 2D MBF 后端与旧地图编辑/重栅格/隐藏/恢复已删除。
- **3D 场景**：加载 `ui/assets/data/worlds/*.json` 的实体 box（可含 DAE 三角网格），在同一
  canvas 切换“点云/实体/叠加”；实体来自 SDF 精确几何，未解析的 mesh/模型库 include 在生成
  统计里列出，不在前端猜测。
- **World registry**：[`world_registry.json`](world_registry.json) 是 world 文件、SHA256、场景
  标签、地图绑定和可启动栈绑定的唯一主源，分三类：`worlds` 8（Console 展示面）、
  `fixture_worlds` 9（`stair_lab_*` 单变量/blank 离线预检夹具，不展示、不绑栈/图）、
  `legacy_worlds` 4（遗留不展示：`m1_open_5m.world`、`ramp_nav/worlds/ramp.world`、
  `ramp_scan.world`、原始 `nist_stairs_120.world`）。`subprojects/console/console/ops/build_world_scenes.py`、
  `subprojects/console/console/ops/build_maps_index.py` 只从 `worlds` 生成 `worlds.json` 与 `maps.json` 的 `world_id`，
  `subprojects/console/console/ops/test_world_registry.py` 校验三面一致与全部 21 个 `.world` 分类无遗漏。
- **视图口径**：主画布是所选地图或只读参考预览的俯视预览（支撑图可点选目标）；点云/实体世界用
  “打开 3D 场景”查看。参考预览不冒充可导航底图；统一测试场 `test_yard` 也以只读预览展示。
- **页签**：页面按功能拆为 7 个板块：① 固定测试任务（扁平任务列表 + 条件参数 + 日志/状态）、
  ② 自由场景测试（场景/地图 + 初始点/目标点 + 算法 + 可视化）、③ Gazebo 视图与遥控（3D/实体世界、BT 树与
  `/nav/bt/status` 状态叠加）、④ MuJoCo / ONNX 策略（地形能力表：批量实测/手工录入/Beta 汇总）、
  ⑤ 作业栈、⑥ 监控 / 指南、⑦ 路网风险规划（示例 `ui/assets/console/route_sample.json` 仅拓扑，
  成功率来自当前能力表，不内嵌伪造概率）。
- **监控**：rosbridge/rosapi 状态、`/cmd_vel`、`/nav/3d/global/path`、`/nav/local/trajectory`、
  `/nav/local/pose`、`/tf` 频率与 TF 对、节点/话题列表、BT 阶段条（`/nav/bt/status`）。
- **遥控**：只向安全 mux 的 `/robot/teleop/app_cmd_vel` 发 Twist（deadman 0.5 s）；需先启
  `safety_mux` 栈，mux 以 20 Hz 仲裁到 `/cmd_vel`。急停持续向 `/robot/safety/estop_cmd_vel`
  发零速；**不直接写 `/cmd_vel`**。
- **服务端体素**：`voxel_stream` 栈订阅 `/cloud_registered`（优先）与 `/rslidar_points`，
  `leaf=0.10 m` 下采样，原子写 `data/console/voxels/latest.bin` + `meta.json`；浏览器按二进制
  拉取（16 B/点，含 RGBA）。
- **可视化双模**：页面可切“服务端体素/本页 Foxglove 指引”；Foxglove 经 rosbridge `:9090`
  连接（Rosbridge ROS1，不是 Foxglove WebSocket），布局模板见 [`docker/foxglove/`](../../../docker/foxglove/)。
- **地图生成/存图归属**：地图库由 `ops/build_world_scenes.py` + `ops/build_maps_index.py` 从
  `world_registry.json` 重新生成（页面“刷新地图库”调 agent `/api/maps/refresh` 重跑索引）。
  `mapping_save`（super_lio 默认）停机时由 `super_lio_adapter` 导出原始 PCD 到 `data/console/saved_maps/`
  并归档到 `archive/map_<时间>.pcd`（Console 自有目录；不依赖上游 save_map；不写 `data/maps` 受管面、不自动进规划地图库）。
  旧 `data/maps/imported/`、`data/maps/console/` 重栅格产物与 2D 栅格/根 PCD 生成规则已删除；
  `scripts/ops/regrid_map.py` 仍保留为既有离线 CLI（非页面/agent 消费者，README 此处说明）。
- **Gazebo world 覆盖**：`world_registry.json` 分三类登记全部 21 个 `.world`：
  - `worlds` 8（展示面）：`sim_m1` 可选 `m1_world`/`m1_world_v2`/`demo_two_floor`/`open`；
    `stairstudy`=`test_yard.world`（统一测试场：8 件单资产同场 2×4）；`sim_nist_s020x170`=
    `nist_stairs_120_s020x170`（唯一 NIST 缩放夹具）；`scan_flat`=m1_world；`scan_ramp`=ramp_scan10；
    `loc_sim_hdl`=m1_world。
  - `fixture_worlds` 9：9 个 `stair_lab_*` 单变量/blank 世界（离线预检/回归夹具，不展示、不绑栈/图；
    仍可手动 `stairstudy.launch world_file:=...`）。
  - `legacy_worlds` 4（遗留不展示）：`worlds/m1_open_5m.world`（flypoint 对照开放房）、
    `scenarios/ramp_nav/worlds/ramp.world`（ramp_nav 场景研究产物）、`worlds/ramp_scan.world`
    （SCAN P4 v1 旧坡；现行栈用 ramp_scan10）、`worlds/nist_stairs_120.world`（NIST 原始 0.339m 标准件，
    仅按需 `nist_stairs_120.launch` 对照，Console 只保留缩放件）。
  同一时间只起一个 Gazebo world，换 world 先停当前栈。
  `demo_two_floor.world` 不是 `two_floor_nav` 的 `open/blocked` 已知地图导航 app；后者入口是
  `scripts/sim/two_floor_nav.py --execute`，不在网页白名单。

## 验证

```bash
bash subprojects/console/console/check_console.sh
PYTHONPATH=subprojects/console/console python3 -m pytest subprojects/console/console/test_agent_contract.py subprojects/console/console/test_maps_guard.py -q
node subprojects/console/console/test_mission_events.js
PYTHONPATH=subprojects/console/console/ops python3 -m pytest subprojects/console/console/ops -q
(cd subprojects/console/console && python3 -m unittest test_bt_tree test_capability \
  test_capability_runner test_route_planner test_console_features_api test_console_ui_features \
  test_scenarios_api test_r5_api test_tasks_api test_console_tasks_api test_voxel_stream)
```

控制台只启停白名单 demo 栈，不启停 formal/EVT/真机，也不代批作业窗；Gazebo/导航正式启动
仍走 `docker/` 作业单与 `runtime_lab.py`。
