# global_pct · 仓内洁净室多层断层全局规划器

> 位置：`navigation/algorithms/planning/global/spatial/pct/`；纯 CPU Python，无 CUDA/CuPy/GTSAM 依赖，
> 不复用任何外部 GPLv2 源码。本包是项目自研的「多层断层（tomogram）」全局规划实现，
> 借鉴公开 PCT 思路（同一 XY 堆叠多层、按层搜索跨层转移），接口/路径契约沿用本仓 Support 规划体系。

## 接口

- 纯函数：`pct_planner.plan(mapping, start, goal, budget=..., cancel=..., min_clearance_m=...,
  robot_radius_m=..., robot_height_m=..., goal_surface_id=..., start_surface_id=..., transition_cost=...)`
  - 输入：`support_map` v1/v2/v3（经 `navigation_interfaces.validator` 校验；v3 尊重 `cells` 实测掩膜）。
  - 输出：`path`（每点 `x,y,z,surface_id`）、`transitions`（surface 变化与 `step/slope/terrain` 种类）、
    `expansions`、`length`、`tomogram` 统计；失败以 `PlannerError(code, detail)` 给出
    （`E_PLAN_MAP_INVALID` / `E_PLAN_GOAL_INVALID` / `E_PLAN_NO_ROUTE` / `E_PLAN_BUDGET_EXCEEDED` /
    `E_PLAN_CANCELLED` / `E_PLAN_CLEARANCE` / `E_PLAN_OBSTACLE`）。
  - 分层：同 XY 多 surface 形成 tomogram column；支撑面内 8 邻、斜向不切未知角；跨面只走显式 `edges`
    （portal 最近格对；`step/slope` 校验限值；`bidirectional` 决定反向）；`flat` 不换面。
  - 3D 障碍/净空：`obstacles` 按 `robot_radius_m`/`robot_height_m` 膨胀并全程做线段包围盒检查；
    `min_clearance_m` 检查上方支撑面净空（点与线段）。
- 参考路由：`pct_planner.reference_route(result, mapping, identity, revision=1)` /
  `plan_reference(request, identity, ...)` 产出 `v9.route/1`，`backend="pct"`，经过
  `route_contract.validate_route` / `validate_reference_route`；显式身份、地图版本与
  deadline 过期校验沿用 Support 的参考信封语义。
- ROS 节点：`pct_node.py`（`run_pct_node.py` 入口；`launch/pct_stack.launch`）。默认话题与
  `manifest_global_pct.json` 端口逐字一致（可用私有参数覆盖）：输入 `map=/nav_support_map`（String JSON
  support_map 或请求包）、`start=/nav/global/start`、`goal=/nav/global/goal`（PoseStamped），
  另有 `plan_request`/`goal_identity`/`cancel`；输出 `path=/global_path`（nav_msgs/Path）、
  `route=/nav/local/route`（String JSON Route）、`status=/global_path/status`（String JSON）。

## 边界（如实披露）

- 外部 `pct_planner`（GPLv2 + CUDA >= 11.7 + CuPy + GTSAM）不进入本仓；本实现是洁净室 CPU 版本，
  不是上游逐行移植，也不宣称与其轨迹数值一致。
- 本包直接产出 `v9.route/1`（`backend="pct"`），不产出 `WaypointStream`；ROS 节点尚未接入
  现有场景图，端到端 Gazebo 运行未验证（NOT_RUN）；真机/ARM 尚未验证（NOT_RUN）。

## 测试与验证

```bash
python3 -m unittest discover -s navigation/algorithms/planning/global/spatial/pct/tests -v
```

套件登记在 `navigation/verification/verification/catalog.py` 的 `global.pct`。
