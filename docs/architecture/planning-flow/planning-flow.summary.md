# 规划算法执行逻辑 · 摘要

> 代码基线 `06ad7450` · 生成 2026-12-22 · 静态追踪，无运行时重跑。

## 一句话

当前默认链是 **Support 支撑图 A\*** + **Local Native 有限时域时空 A\***；PCT 是 Console `two_floor` 可选的实验全局算法，SCAN 是可选局部角色（`scan_local_graph` + `scan_local_bridge` + `scan_planner`）。FAR、SCAN-BT、P4 HDL suite 已于 2026-12-22 退役并从当前架构图移除。

## 关键发现

1. **默认 launch 已收口**：`mode_sim_bt.launch` 不再提供 `global_backend=far`，固定 `support` 全局 + `local_native` 局部；`path_goal` 只把 `/global_path` 的首个未到达点交给局部。
2. **PCT 是当前可选实验全局算法**：独立 `pct_stack.launch`，每 XY 堆多层 tomogram，再按 `transition_cost` 搜索；Console `two_floor` 已注册 `support/pct` 两种全局算法，T-20261221-04 的 8 跑里 `pct` 组合均到达 PASS（`generic_sim`，仅到达实验）。PCT README 的“尚未接入现有场景图”已滞后。
3. **SCAN 已改为平台 local 角色**：当前装配是 `scan_local_graph.launch` + `scan_local_bridge` + `scan_planner`；`scan_local_bridge` 做契约翻译/命令门控，`closed_loop_controller` 跟踪 `/planning/bspline`，最终写 `/nav/local/cmd_vel_3d`。**没有 BT 桥**；`scan_bt_nav`、`scan_far_sim`、`scan_bt_bridge`、`far_scan_bridge` 已退役。
4. **FAR 已退役**：`far`、`far_planner`、`visibility_graph_msg` 及 FAR 专用图/脚本/profiles 由 `b7150bac` + `06ad7450` 清理；当前架构图不再出现 FAR 节点或 FAR 链路。
5. **局部默认不是“沿全局点列逐点跟踪”**：`path_goal` 只下发首个未到达点；Local Native 从当前位姿重新搜有限时域，`track_segment` 按实际反馈、不确定度和停车尾段复核。`reference_type=path` 才启用任务级到达终态。
6. **fail-closed 分布在两层**：规划层拒绝输入/几何/预算/检查器；控制层每 20/50 ms 重查 pose/obstacles/localization 心跳、时钟、地图代次、轨迹有效期与 cancel 锁存。
7. **机器人能力层存在，但不是默认在线输入**：`lite3_robot_v2` 的能力块全部 `declared + prohibited`，`capability.usable()` 会拒绝直接判定；默认 `local_native` 用 `local_native.yaml` 实验值。`lite3_x86_sim_policy` 是仅 x86_sim + simulation 的 scoped exception，`grants_motion=false`、`real_robot=prohibited`。
8. **policy digest 是当前风险点**：`policy_sha256` 绑定既有 `traversability_map/v1`；改 allowlist（如删 `scan_nav`）会改变 digest，既有视图 preflight 报 `E_TRAV_DIGEST`。当前 policy 仍列 `scan_nav`，清理退役场景不要顺手改 policy；要改必须同步重建所有 views/证据。

## 下一步验证

- 若要把本页用于评审：先按 `planning-flow.evidence.md` 逐条核对代码行号；再用 R5-01 出口评估与 T-20261221-04 证据区分离“执行链存在”与“运行验收通过”。
- 复核默认链：从 `mode_sim_bt.launch` 起，确认固定 support + local_native、`path_goal` 话题、safety mux 唯一写者。
- 复核 PCT：用 `pct_stack.launch` 或 Console `two_floor` 的 `pct` 选项，确认 Path/Route/status 与 tomogram/A* 读数；不要把它当成默认链。
- 复核 SCAN：用 `scan_local_graph.launch` + `scan_local_bridge`，确认无 BT 桥、命令门控与实际 bspline 校验；真机 NOT_RUN。
- 复核能力：先看 `lite3_robot_v2.json`/`lite3_x86_sim_policy.json`，再确认装配是否真的传了 `traversability_view_json`/profile；默认 `mode_sim_bt` 没传。
- 代码变动后：重算证据行号，更新 `build_page.py` 的 `FLOWS`，重渲染 DOT→SVG→HTML。

## 维护

- DOT 是源；SVG/HTML 是派生件。
- `build_page.py` 同时保存步骤说明、节点绑定和证据表；改文案优先改这里，避免 DOT 与页面说明漂移。
- 未提交：本目录为本次新增交付物；是否入库由后续任务卡/主理人决定。
