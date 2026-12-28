# 3D 任务台（P3 可视化/操作面）

> v10 A3 起使用仓库根 `apps/sim_console/server.py`。仿真入口与任务库见[按目标交付](../../../deploy/README.md)。旧路径保留兼容与开发测试。

> 最新更新时间：2026-12-29 CST。

> 2026-11-13 从 `web/` 迁出。页面与静态资源在 `apps/sim_console/ui/`，由宿主 agent 在
> `:8780` 独立提供。官网 `web/` 只留文档。基准预览随仿真台发布，本地再生成的采集预览不应发布。

## 查看两层场景的规划进度

固定任务或自由导航勾选「可视化过程」后，打开「③ Gazebo 视图与遥控」。场景上方的「BT 编排树」显示当前目标和活动阶段，展开「节点详情」可核对 XML 节点与原始事件。「⑤ 监控 / 指南」也显示同一阶段。

| 观察项 | 读法 |
| --- | --- |
| 全局规划 | `request_path` / `wait_path` 请求或等待全局路线。全局规划可能在两帧 BT 状态之间完成，面板另保留本次任务最近四条 `/nav/3d/global/status` 结果。路径点数和重规划次数都不能当作到达目标数。 |
| 局部规划与跟踪 | `follow_path` 下发路径，`wait_arrival` 持续等待到点。结合 `/nav/local/status` 看跟踪、停车请求与原因。缺少新鲜反馈或返回了其他目标的序号时，不宣称正在移动。 |
| 到点与终止 | 局部路线走完仍需 BT 确认。区分到点停留、取消、恢复和失败停止。目标序号表示当前执行到哪一项，任务验收查运行报告。 |
| 状态来源 | 可视化导航任务优先使用自己的隔离 ROS master。BT 和局部反馈分别按消息接收时间检查，约 2.5 秒无新消息后撤销相应实时显示。任务结束后停止叠加运行节点。独立 rosbridge 只提供 BT 状态。 |

## 在地图上编排多点巡航

1. 在「② 自由场景测试」选择 `two_floor_nav / open`，把「导航方式」切到「多点巡航」。点「载入上层两轮示例」可载入两点往返任务。
2. 自定义时点「地图选起点」，再点地图设置起点。随后点击支撑图会按顺序添加航点，也可输入目标坐标后点「添加此点」。用 ↑、↓ 排序，逐行修改坐标、停留时间或删除航点。切换场景会清空草稿。
3. 选择执行轮数并点击「下发多点巡航」。每轮至少 2 个点，合计最多 16 个目标。停留时间为 1～30 秒。最后一轮停在末点。需要回到出发位置时，将它设为末点。
4. 巡航自动启用可视化。任务卡和「③ Gazebo 视图与遥控」都显示当前轮次与逐点到达回执。全部到达后仍须等待运行结果。「停止导航任务」可提前结束整份任务。

`POST /api/tasks/dispatch` 的自由导航请求可携带 `patrol` 或 `goal_pose`，二者互斥。每个 `pose` 按 x、y、z、yaw 排列。服务端校验后在本次输出目录生成专用任务与 BT 配置。轮次按顺序展开，每段沿用原 BT 的路径、到达和停车逻辑。发生终止故障时停止队列。最近运行的 `mission_progress.reached_indices` 使用从 1 开始的展开序号。

```json
{
  "flow": "free", "test_type": "navigation", "scene": "two_floor_open",
  "idempotency_key": "example-patrol-001", "visualize": true,
  "initial_pose": [-5.1, 1.1, 1.1, 0],
  "patrol": {
    "laps": 2,
    "waypoints": [
      {"pose": [-7.1, 1.1, 1.1, 0], "dwell_s": 1},
      {"pose": [-5.1, 1.1, 1.1, 0], "dwell_s": 2}
    ]
  }
}
```

浏览器端到端实测覆盖上层同层巡航。查看[四点两轮实测和截图](../../../note/进度/00_专题/00_T-20261227-03_Console多点巡航_2026-12-27/README.md)及[自建图跨层回归](../../../note/进度/00_专题/00_T-20261226-32_第三方路径与自建图导航/README.md)。也可继续用 `scripts/sim/two_floor_nav.py --case upper_detour --app-path <任务应用配置>` 离线检查已生成的有序任务。

## 启动

```bash
bash subprojects/console/console/start_agent.sh --start
# 本机：http://127.0.0.1:8780/console.html
# 局域网：http://<host>:8780/console.html（agent 默认 0.0.0.0，信任 LAN）
```

`agent.py` 同时提供 `/api/health`、`/api/tasks/*`、`/api/scenarios/*`、`/api/teleop/*`、`/api/whoami`、`/api/maps/refresh`，
并静态服务 `ui/`；公开的 `/api/stacks*` 启停接口与页面⑤作业栈已移除，内部 `stacks.json` 只供固定/自由任务执行器使用。
（旧 `/api/maps/edit`、`/api/maps/regrid` 已删除。）

2026-12-20 起收敛（T-20261220-01 · Console 仅面向 x86 仿真测试）：
- **删除公开作业栈与真机入口**：页面移除⑤作业栈页签及 stack 列表/日志/启停 UI；后端删除 `/api/stacks*` GET/POST 路由、`public_stack`、`local_only` 黑名单分支与 `goal_authority` 栈守卫；`stacks.json` 为内部 x86 仿真配置（`sim_m1`/`mapping_save`/`mapping_mux`/`mapping_drive`/`stairstudy`/`loc_sim_hdl`/`bag_record`；2026-12-23 移除 `sim_nist_s020x170` 与 `voxel_stream`），`ALLOWED_CONTAINERS` 仅 `ros1-slam-sim-viz`；`scan_real`（真机 L2）、`scan_flat`/`scan_ramp`、`mapping_m1`、`safety_mux`、`bt_console` 从 Console 退出（底层 launch/脚本仍保留，真机走作业单）。
- **能力并入固定任务**：①固定任务新增 `sim_mapping_auto`（m1 走廊自动建图）、`sim_world_test_yard`（stairstudy/test_yard 观察）、`loc_sim_hdl`（HDL 仿真定位观察）；`sim_mapping_auto` 参数 world（仅 m1 两个走廊世界）/`duration_s`（5..300 s）/`record_bag`，执行 `sim_m1 + mapping_save + mapping_drive` 自动前进掉头并归档 PCD；任务到期自动按反序停止并落 `scenario_runs/<run>/result.json` 与日志，不判正式 PASS。
- **自由测试按意图拆分（2026-12-22；2026-12-23 T-20261223-07 手动遥控细化）**：②自由场景拆为「自由导航测试」「自由建图测试」「自由定位测试」三张独立卡片，后端 `flow=free` 强制显式 `test_type=navigation|mapping|localization`，各类型独立字段校验与执行逻辑（`navigation` → `two_floor` BT 场景；`mapping` → 仅手动遥控：后端拒绝 `manual=false` 与 `duration_s`，执行 `sim_m1 + mapping_save + mapping_mux`（不启动 `mapping_drive`），由「③ 仿真机器人遥控」经 Console 后端 HTTP → `/api/teleop/cmd|estop` → rosbridge → 安全 mux app/estop 源驾驶，结束建图时保存 super_lio 原始 PCD 到 `data/gazebo/collections/<世界>/<mapYYYYMMDDNN>/`（`map.pcd` + `info.json`），可勾选 bag；`localization` 暂无适配器，统一拒绝且界面禁用按钮/参数）；`/api/tasks/catalog` 的 `free` 改为 `test_types/navigation/mapping/localization` 分区，旧的 `flow=free + task_type=tool` 载荷被拒绝。自动建图归①固定测试任务 `sim_mapping_auto`。Console 只做 x86 仿真测试与观察；真机/ARM NOT_RUN；旧证据不回改。
- **范围**：Console 只做 x86 仿真测试与观察；真机/ARM NOT_RUN；旧证据不回改；只 commit 不 push。

2026-12-24 起新增（T-20261224-07）：
- **局部规划拒绝快速失败**：场景 watcher 同时检查运行时 ROS 日志与 live `/nav/local/status`。识别到 `E_TRAV_VIEW_BLOCKED` 或已锁存的 `E_LOCAL_COLLISION` 时立即向任务发 SIGINT，写入 `local planner refused: ...` 并释放活跃表，避免等到 180 秒预算耗尽。`live_telemetry.py` 新增 `local_status` 字段，原四通道不变；`latched=false` 的 `E_LOCAL_NOT_READY` 启动瞬态不触发失败。

2026-12-23 起新增（T-20261223-08）：
- **固定/自由任务主动停止**：`POST /api/tasks/runs/<run_id>/stop` 从仅手动自由建图扩展为通用停止入口，支持活跃的 `two_floor` 场景（固定/自由导航）、`mapped_app` 自建地图自由导航、`sim_tool`（固定自动建图/观察与手动自由建图）以及 R5 gate/matrix；未知运行 404、已结束 `done/failed/cancelled` 409、非活跃 409、重复停止 202 `already_requested`，保留同源/Content-Type 校验与 `task_stop` 审计。
- 停止语义：`sim_tool` 置运行级停止事件（定时工具可提前结束并逆序停栈，固定工具状态记 `cancelled`；手动自由建图保持 `done` 并归档 PCD）；场景运行按精确 run_id 在容器内向 `two_floor_nav.py`（two_floor）或 `app_runner.py`（mapped_app）发送 SIGINT，由既有清理链 quiesce/停栈/停 Gazebo，watcher 在 `stop_requested` 时记 `cancelled`（`success=false`、`error='stopped by user'`、`stopped=true`）；R5 对进程组发 SIGTERM 并记 `cancelled`。停止请求先落盘 `stop_requested` 再发信号，信号失败回滚并返回 503。
- 页面：①固定任务卡新增「停止任务」按钮、②自由导航卡新增「停止导航任务」按钮（仅 starting/running 且未 stop_requested 可用）；刷新状态显示「停止中 / 已停止」，自由建图仍用「结束建图并保存」。

2026-12-19 起新增（T-20261219-03）：
- **两套完全隔离的入口**：
  - ①「固定测试任务」（主入口）：扁平任务目录（不再先选场景）由 `GET /api/tasks/catalog` 返回，
    直接列 `two_floor / upstairs|downstairs|upper_detour`、
    `sim_mapping_auto`、`sim_world_test_yard`、`loc_sim_hdl`、`R5 门禁`、`R5 12 计划安装矩阵`；
    选中任务只渲染该任务声明的参数（two_floor 显示全局规划 `support|pct`、
    局部规划 `local_native|scan_planner`、初始定位位姿 `x,y,z,yaw`、BT 树与可视化；建图/定位在 two_floor 仅接
    `prebuilt_map`/`carrier`，由后端固定并发送默认值，界面不再显示单值假下拉；其他任务只显示真实支持的参数），算法选项同时显示名称与 ID，后端也接受名称或 ID。`POST /api/tasks/dispatch` 校验并下发；
    `GET /api/tasks/runs/<run_id>` / `GET /api/tasks/runs/<run_id>/live` 返回状态、日志与实时遥测；
    页面「③ Gazebo 视图与遥控」内嵌 BT 树卡片与实时状态叠加。
  - ②「自由场景测试」独立页签（拆为三类测试卡片）：
    - 自由导航测试：场景/先验地图（`two_floor_nav/open` 声明支撑图及已转换登记的 `自建 PCD 地图 / selfbuilt_*`）；场景下方先验提示会检查对应 Gazebo world 的 PCD 地图数量，当前世界无 PCD 地图时显式警告“暂无对应 PCD 地图”，已转换自建 PCD 场景会标明来源、初始点/目标点（x,y,z,yaw）、按名称或 ID 选
      全局规划/局部规划算法、BT 树与可视化，下发 `test_type=navigation`；建图 `prebuilt_map` 与定位 `carrier` 是 Gazebo 预置地图/真值位姿绑定，不提供选择也不接入 BT 算法树（后端固定并拒绝其他值）；目标点也可在左侧与场景匹配的
      支撑图上点击回填（`map_pick.js` 转坐标、取 supported 支撑面最高 `z`、保留 yaw；参考预览/不匹配/越界/非支撑面/障碍物膨胀包络/净空不足拒绝，预览叠画障碍物框）。自由/固定 `two_floor` 可用场景默认绑定 traversability view，使全局 route 接到 `local_native`（`route_execution`）；`local_native` 选 waypoint 时跳过 body-sweep 被 view 拒绝或落入静态障碍膨胀包络的点；`app_runner` 对持续 `E_LOCAL_NO_ROUTE`/`E_TRAV_VIEW_BLOCKED` 等拒绝在 2s 后提前失败，不再空等 app timeout。
    - 自由建图测试：建图配置（仅 `mapping_save`）、仿真世界、bag；无定时/自动行驶、无初始点/目标点/算法/BT，下发
      `test_type=mapping`（`manual=true` 强制），执行 `sim_m1 + mapping_save + mapping_mux`（不启动 `mapping_drive`），开始后由「③ Gazebo 视图与遥控 → 仿真机器人遥控」手动驾驶（后端经 rosbridge 发布到安全 mux app/estop 源），点击「结束建图并保存」调用 `POST /api/tasks/runs/<run_id>/stop` 触发停止并自动保存到 `data/gazebo/collections/<世界>/mapYYYYMMDDNN/`，含 `map.pcd` 与 `info.json`（如 2026-12-01 第 1 张为 `collections/m1_world/map2026121101`）。
      自动建图在①固定测试任务 `sim_mapping_auto`（仅 m1 走廊世界，`mapping_drive` 自动前进 2.5 m 后掉头返回，定时停止）。
      页面独立「PCD 地图」卡片提供「PCD 地图 → 转为导航地图」：`POST /api/maps/convert` 读取所选 `<世界>/<mapYYYYMMDDNN>` 的 `info.json`/`map.pcd`，调用 `map_from_pcd.py` 离线转成 support_map、登记 `data/gazebo/registry.json`、生成 `_bt_app.yaml` 并刷新地图库；转换后的 `selfbuilt_*` 场景出现在自由导航测试中，
      走 `kind=mapped_app`，由 `app_runner.py` 按所选 Support / PCT 与 local_native / SCAN 组合执行 BT 导航。两层世界保留上下层实测支撑面。自建地图在本机登记。
      自建图运行到达后返回 `status=done`、`execution_ok=true`、`acceptance_status=not_evaluated`、`success=null`。页面显示「已到达，未独立验收」。历史记录只凭退出码结束时显示「运行已结束，未独立验收」。
    - 自由定位测试：当前无通用适配器（`loc_sim_hdl` 仅为固定观察栈且 R5-01 发散阻塞在册），界面按钮/参数禁用，
      后端对 `test_type=localization` 明确拒绝；待适配器与判据确认后启用，可在①固定测试任务运行 `loc_sim_hdl` 观察。
- **导航全 BT / 无 direct**：`two_floor` 四例全部使用 `apps/<case>_bt.yaml`（`graphs/navigation_bt.yaml`），
  direct `graphs/navigation.yaml`/direct app/orchestrator 选项与 `scenarios.py` 分支已移除；窗口回执必须含
  `orchestrator=bt`（新增 `T20261219-BT-*` 注册）；`two_floor_nav.py` 支持 `--initial-pose`/`--goal-pose`
  （供固定任务初始定位位姿与自由场景随机目标），BT 图接线 `goal_meta_topic`/`goal_task_topic` 与
  `reference_type=path`，`layer1_fixture_inputs` 使 BT 链在仿真夹具下可运动。
- **过程可视化**：勾选可视化后，`agent.py` 为隔离任务启动 `subprojects/console/console/live_telemetry.py`
  （容器内 ROS master → `data/gazebo/runs/<run>/live.json`，含 pose/global path/local trajectory/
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
  - `two_floor`（旧 `/api/scenarios/dispatch` 遗留接口）：只保留 BT 编排（三个固定用例均有 `_bt` app），
    `plan` 离线配置+全局规划预检（host，`--algorithm support|pct`，`--bt-tree navigate_with_planner.xml`）；
    `execute` 需已注册 BT `window_id` 与 `port`，经 sim-viz 容器运行 `scripts/sim/two_floor_nav.py --execute`
    （预检由原脚本把关；direct 编排已删除，旧 UI 场景卡片已移除）。
  - `p4_hdl`：`execute`，`nav|obstacle|loc|cancel` 用例；算法固定 `support`，使用
    `graph_3d_m1_hdl_bt.yaml`（经 `GRAPH` 环境变量），需外部 Gazebo+HDL 链；未就绪会失败并落日志。
  - 边界：Console 只做白名单编排与状态记录；不代批正式作业窗，真机/ARM 不涉及（NOT_RUN）。

2026-12-19 起新增（T-20261219-02）：
- **R5 门禁 / 安装矩阵（旧 ⑦ 页签已合并到固定任务入口）**：`GET /api/r5/summary` 只读解析
  `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_EXIT_ASSESSMENT.md` 与 `R5-01_RESULT_MATRIX.md`
  （出口判定/最新小节）并检查固定工作区 `R5_WORKSPACE`（默认 `/data/ros1-slam/ws`）的
  `.profiles/x86_sim/identity.json`、`install.ready.json` 与 `install/setup.bash`；`POST /api/r5/gate` 后台运行固定
  `python3 -B scripts/dev/dev.py gate`，`POST /api/r5/matrix` 后台运行
  `scripts/verify/r5_install_matrix.sh --workspace <固定工作区> --evidence data/gazebo/r5_runs/<run>/matrix`；
  `GET /api/r5/runs` / `GET /api/r5/runs/<run_id>` 返回状态、原始 rc 与日志尾。同一时间只允许一个 R5 任务，
  不展示/选择安装代际；只展示原始读数，不改判据阈值、不伪造 PASS、不自动改写出口判定；真机/ARM NOT_RUN。

2026-12-16 起新增（T-20261216-01）：
- BT 树只读：`GET /api/bt/trees`、`GET /api/bt/tree?name=<file>`（安全树名、结构化节点，不返回 XML 原文）。
- 能力表：`GET /api/capability/summary|trials|assets|runs|<run_id>`；
  `POST /api/capability/trials`（JSON，默认开放，单条/批量）；
  `POST /api/capability/bench`（JSON，默认开放，无头 MuJoCo 批次，单活跃批次）。
- 路网规划：`POST /api/route/plan`（读取现有能力表，保守成功率 `max(0, mean-std)`、
  `risk=-ln(p)`、`cost=time+λ*risk`、每段多速度平行候选、Dijkstra，缺能力无路 fail-closed）。

## 内部 x86 仿真工具与权限

- `stacks.json` 仅保留 7 个内部 x86 仿真配置，不再提供公开启停 API/UI；只能由固定/自由任务执行器按白名单启动：
  `start_stack`/`stop_stack` 仍校验容器、命令、依赖 world、`pid_match` 身份与就绪话题；停止按信号梯度执行并归档
  `mapping_save` 原始 PCD。任务运行由 `sim_tools.py` 统一执行，到期自动逆序停止，输出状态/日志/`result.json`。
- `agent.py` 启动时执行 `validate_stacks()`：容器必须为 `ros1-slam-sim-viz`，命令禁止 shell 元字符；
  agent 不挂 Docker socket。公开 `/api/stacks*` 路由返回 404。
- `/api/whoami` 按来源 IP 判定本机/远程：回环、宿主自身 IP、`CONSOLE_LOCAL_CIDRS`（默认仅
  `127.0.0.0/8,::1/128`）为本地，其余为远程；该判别用于界面标识与本机桌面卡片灰化，不拦截
  任务/场景/能力 API。按 OPN-06 2026-12-18 主理人裁定：远程认证暂不实施，采用开放权限＋黑名单模式；
  浏览器直写 ROS 禁用（D3.1/OPN-02），遥控/急停经 Console 后端 HTTP 校验活跃手动自由建图会话后由后端发布；跨源/Content-Type 校验保留。无额外鉴权，只应在可信网络使用。
- 若只要本机访问：`CONSOLE_AGENT_BIND=127.0.0.1 bash subprojects/console/console/start_agent.sh --start`。

## 内部 x86 仿真配置清单

| 内部配置 | 对应任务 | 说明 |
| --- | --- | --- |
| `sim_m1` | ②手动自由建图 `mapping_save` / ①固定 `sim_mapping_auto` | m1_world + lidar/carrier，建图任务的前置 world |
| `mapping_save` | ②手动自由建图 / ①固定 `sim_mapping_auto` | super_lio 默认，就绪判据含 `/cloud_registered` 实际消息；停机由适配层导出并由任务归档到 `data/gazebo/collections/<世界>/mapYYYYMMDDNN/`（`map.pcd` + `info.json`） |
| `mapping_mux` | ②手动自由建图 `mapping_save` | `console_demo_mux.launch` 安全 mux：app/estop 源优先级、0.5 s 超时、20 Hz 限速（v≤1.0 m/s、ω≤1.0 rad/s）输出 `/cmd_vel`；固定自动建图不启动 |
| `mapping_drive` | ①固定自动建图 `sim_mapping_auto`（仅 `m1_world`/`m1_world_v2`） | `/sim/odom_gt` 闭环前进 2.5 m 后掉头返回；停止时发零速，于 LIO 前停止；自由手动模式不启动 |
| `stairstudy` | ①`sim_world_test_yard` | 统一测试场 `test_yard`（8 件单资产同场），可观察/录包（雷达话题 `/livox/lidar`） |
| `loc_sim_hdl` | ①`loc_sim_hdl` | HDL 仿真定位观察（R5-01 发散阻塞在册，不代表定位通过），可录包 |
| `bag_record` | 工具任务勾选 `record_bag` | 录到 `data/gazebo/bags/`（lz4、分卷）；停机 agent 发 SIGINT 收尾写索引 |

`scan_real`（真机装配 L2）、`scan_flat`/`scan_ramp`、`mapping_m1`、`safety_mux`、`bt_console` 不在 Console 中；
真机 launch 与作业单保留在仓库 CLI 面，真机/ARM NOT_RUN。

## 页面能力

- **地图/参考预览与任务**：读取 `ui/assets/data/maps.json`（覆盖全部 8 个展示 world，每 world 一条；另含本地 registry 的 `selfbuilt_*` 自建支撑图）：
  - `support_map`（`two_floor_nav`→open、本地转换的 `selfbuilt_*`）：可供预览；自由导航目标点可点击匹配支撑图回填，参考预览不可；
  - `reference_preview`（其余 4 世界：`m1_world`/`m1_world_v2`/`demo_two_floor`/`test_yard`，由 `worlds/<id>.json` 场景几何渲染）：**只读参考预览，非规划底图**；
  - 支撑图可用于编排巡航起点和航点。地图卡仅编辑草稿，沿用任务台统一下发。旧版手动发点控件保持停用。
  页面不再显示网页点云（实时点云订阅、浏览器抽稀、服务端体素及点云样本均已清除），点云/建图快照由 Foxglove 查看；测试执行统一走①固定测试任务与②自由场景测试（自由导航/自由建图；自由定位暂未开放）。
  旧 2D MBF 后端与旧地图编辑/重栅格/隐藏/恢复已删除。
- **3D 实体场景**：加载 `ui/assets/data/worlds/*.json` 的实体 box/DAE 三角网格并显示机器人位姿/路径，支持拖拽旋转/滚轮缩放；实体来自 SDF 精确几何，未解析的 mesh/模型库 include 在生成统计里列出，不在前端猜测。网页不显示点云/体素快照，也不做抽稀。
- **World registry**：[`world_registry.json`](world_registry.json) 是 world 文件、SHA256、场景
  标签、地图绑定和可启动栈绑定的唯一主源，分三类：`worlds` 8（Console 展示面）、
  `fixture_worlds` 9（`stair_lab_*` 单变量/blank 离线预检夹具，不展示、不绑栈/图）、
  `legacy_worlds` 4（遗留不展示：`m1_open_5m.world`、`ramp_nav/worlds/ramp.world`、
  `ramp_scan.world`、原始 `nist_stairs_120.world`）。`apps/sim_console/ops/build_world_scenes.py`、
  `apps/sim_console/ops/build_world_scenes.py` + `build_maps_index.py` 从 `worlds` 生成 `worlds.json` 与 `maps.json` 的 `world_id`（`build_maps_index.py` 另从 `data/gazebo/registry.json` 收录本地 `selfbuilt_*` 支撑图），
  `apps/sim_console/ops/test_world_registry.py` 校验三面一致与全部 17 个 `.world` 分类无遗漏。
- **视图口径**：主画布是所选地图或参考预览的只读俯视预览；自由导航测试在左侧匹配支撑图上点击可回填目标点（`map_pick.js`，参考预览不可点击）；3D 实体世界用
  “打开 3D 场景”查看。参考预览不冒充可导航底图；统一测试场 `test_yard` 也以只读预览展示。
- **页签**：页面按功能拆为 6 个板块：① 固定测试任务（two_floor / x86 观察任务 / R5）、
  ② 自由场景测试（自由导航 + 自由建图 mapping_save/bag + 自由定位禁用占位）、③ Gazebo 视图与遥控（3D 实体世界、BT 树与
  `/nav/bt/status` 状态叠加）、④ MuJoCo / ONNX 策略（地形能力表：批量实测/手工录入/Beta 汇总）、
  ⑤ 监控 / 指南、⑥ 路网风险规划（示例 `ui/assets/console/route_sample.json` 仅拓扑，
  成功率来自当前能力表，不内嵌伪造概率）。
- **监控**：rosbridge/rosapi 状态、`/cmd_vel`、`/nav/3d/global/path`、`/nav/local/trajectory`、
  `/nav/local/pose`、`/tf` 频率与 TF 对、节点/话题列表、BT 阶段条（`/nav/bt/status`）。
- **遥控（T-20261223-07）**：浏览器不直写 ROS；「③ 仿真机器人遥控」调用 Console 后端 `POST /api/teleop/cmd`（`run_id/linear/angular/seq`）、`POST /api/teleop/estop`（`run_id/on`），`GET /api/teleop/status` 只读状态。后端 `teleop.py` 仅在活跃手动自由建图（`free_mapping` + `manual=true`）时接受命令，校验数值/限幅（v≤1.0 m/s、ω≤1.0 rad/s）与序号，通过最小 stdlib WebSocket 客户端经 rosbridge 发布到安全 mux 的 `/robot/teleop/app_cmd_vel`（app 源）与 `/robot/safety/estop_cmd_vel`（急停源）；后端 deadman 0.5 s 与急停锁存/续发零速，停止/结束运行自动复位并发零速。固定自动建图不启动 mux，由 `mapping_drive` 直接写 `/cmd_vel`，本遥控链路不适用。
- **可视化双模**：页面“可视后端”可切“网页内建（3D 实体）/ Foxglove 指引”；网页端只渲染实体世界/机器人位姿/路径，点云由 Foxglove 经 rosbridge `:9090` 查看（Rosbridge ROS1，不是 Foxglove WebSocket），布局模板见 [`docker/foxglove/`](../../../docker/foxglove/)。服务端体素/浏览器抽稀/实时点云订阅与 `/api/voxels/*` 已清除。
- **地图生成/存图归属**：地图库由 `ops/build_world_scenes.py` + `ops/build_maps_index.py` 从
  `world_registry.json` 与 `data/gazebo/registry.json` 的 `selfbuilt_*` 条目重新生成（页面“刷新地图库”调 agent `/api/maps/refresh` 重跑索引）。
  「② 自由场景测试」的自由建图测试 `mapping_save`（super_lio 默认）停机时由 `super_lio_adapter`
  导出原始 PCD 到 `data/gazebo/saved_maps/mapping_save.pcd` 暂存，任务结束时由 Console 移到
  `data/gazebo/collections/<世界>/mapYYYYMMDDNN/`（`map.pcd` + `info.json`；不依赖上游 save_map、不自动登记规划 registry；不再有常驻 `mapping_save` 栈）。
- **自建地图转换与导航（2026-12-22）**：`GET /api/maps/pcds` 列出 `data/gazebo/collections/<世界>/mapYYYYMMDDNN/` 中的 PCD 地图（名校验 `mapYYYYMMDDNN`，每日每世界两位序号）；
  `POST /api/maps/convert` 核对 `info.json` 中的世界、文件尺寸、PCD SHA-256 和坐标变换，再用临时目录调用容器内 `map_from_pcd.py`。两层世界使用 1.60 m 的支撑面上限和实测格，M1 继续使用平地提取参数。
  转换结果与 PCD 及坐标声明的哈希一致后，发布支撑图、任务和 BT 应用，再更新 registry。场景和运行记录会显示采集算法与来源。
  自由导航可组合 Support / PCT 与 local_native / SCAN。装配沿用 Gazebo 载体位姿。无通行性视图时，SCAN 使用全局路径和实时深度点云。需要在同一张图上验证 LIO 或重定位时，须使用有 LiDAR、IMU 和已核对坐标系的独立传感器装配。
  `GET /api/maps/pcd-catalog` 按对应 Gazebo 地图分组列出 `data/gazebo/collections/<世界>/mapYYYYMMDDNN/map.pcd`（含本地绝对路径、目录、点数/字节/来源/`info.json`）；空目录返回 `worlds: []`。页面「PCD 地图」卡片的「PCD 目录」展示各组本地路径/目录与复制按钮，本地 Foxglove 桌面版可直接 Open file 打开这些 PCD，Foxglove 指引同步说明。
  边界：只验证 x86 仿真（m1 走廊实测建图→转换→导航到达），真机/ARM NOT_RUN；转换参数为当前默认值，其他世界/几何需现场复核；自建产物在本地 `data/gazebo/generated`（Git 忽略），不自动提交。
  旧 `data/maps/imported/`、`data/maps/console/` 重栅格产物与 2D 栅格/根 PCD 生成规则已删除；
  `scripts/ops/regrid_map.py` 仍保留为既有离线 CLI（非页面/agent 消费者，README 此处说明）。
- **自建场景楼梯高度**：`two_floor_nav`（`open`）与 `demo_two_floor` 的楼梯单级高统一为 0.11 m（10 级，上层顶面 1.1 m）；统一测试场 `test_yard`、`stair_lab_*` 离线夹具和 NIST 离线回归夹具保持原级高。2026-12-23 按用户指令从 Console/Gazebo 清除 `blocked`、`ramp_scan10`、NIST 缩放/原始世界与相关任务/栈；离线 NIST model/support 文件保留供 framework 回归。
- **Gazebo world 覆盖**：`world_registry.json` 分三类登记全部 21 个 `.world`：
  - `worlds` 5（展示面）：`sim_m1` 可选 `m1_world`/`m1_world_v2`/`demo_two_floor`/`open`；
    `stairstudy`=`test_yard.world`（统一测试场：8 件单资产同场 2×4）；`loc_sim_hdl`=m1_world。
    其余登记 world 仅作只读参考预览；`blocked`、`ramp_scan10`、NIST 已于 2026-12-23 清除出 Console/Gazebo 展示面。
  - `fixture_worlds` 9：9 个 `stair_lab_*` 单变量/blank 世界（离线预检/回归夹具，不展示、不绑栈/图；
    仍可手动 `stairstudy.launch world_file:=...`）。
  - `legacy_worlds` 3（遗留不展示）：`worlds/m1_open_5m.world`（flypoint 对照开放房）、
    `scenarios/ramp_nav/worlds/ramp.world`（ramp_nav 场景研究产物）、`worlds/ramp_scan.world`
    （SCAN P4 v1 旧坡）。
  同一时间只起一个 Gazebo world（由任务执行器内部保证）；不再提供手工启停栈。
  `demo_two_floor.world` 不是 `two_floor_nav` 的 `open` 已知地图导航 app；后者入口是
  `scripts/sim/two_floor_nav.py --execute`，不在网页白名单。

## 验证

```bash
bash subprojects/console/console/check_console.sh
PYTHONPATH=subprojects/console/console python3 -m pytest subprojects/console/console/test_agent_contract.py subprojects/console/console/test_maps_guard.py -q
node subprojects/console/console/test_mission_events.js
PYTHONPATH=subprojects/console/console/ops python3 -m pytest subprojects/console/console/ops -q
(cd subprojects/console/console && python3 -m unittest test_bt_tree test_capability \
  test_capability_runner test_route_planner test_console_features_api test_console_ui_features \
  test_scenarios_api test_r5_api test_tasks_api test_console_tasks_api test_sim_tools test_selfbuilt_maps)
```

控制台只执行固定/自由 x86 仿真测试任务及受管内部仿真工具，不启停 formal/EVT/真机，也不代批作业窗；Gazebo/导航正式启动
仍走 `docker/` 作业单与 `runtime_lab.py`。
