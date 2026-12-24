# 规划算法执行逻辑可视化

> 生成：2026-12-22 · 代码基线：`06ad7450`（2026-12-22）· 只读静态追踪，未运行仿真。

整个系统的边界、运行时链、源码分层与构建/证据见 [system-architecture](../system-architecture/system-architecture.html)。

这套图回答一个问题：**当前仓库里，全局规划与局部规划从输入到命令实际按什么顺序执行，哪些是默认链、哪些是实验/退役状态。**

## 当前状态（2026-12-22）

- **默认链**：`mode_sim_bt.launch` 已固定为 `support` 全局 + `local_native` 局部；不再有 `global_backend` 二选一。
- **PCT 实验**：独立 `pct_stack.launch`；Console `two_floor` 已把 `pct` 注册为可选全局算法（`support/pct × local_native/scan_planner`）。T-20261221-04 最终代际 `b56d5222` 的 8 跑里 `pct` 组合均到达 PASS（`generic_sim` 载体，仅到达实验）。
- **SCAN 局部**：保留 `scan`/`scan_planner`，当前装配为 `scan_local_graph.launch` + `scan_local_bridge`；无 BT 桥。
- **已退役**：`far`、`far_planner`、`visibility_graph_msg`、`scan_bt_nav`、`scan_far_sim`、`scan_bt_bridge`、`far_scan_bridge`；由 `b7150bac` + `06ad7450` 于 2026-12-22 清理，不再作为当前备选链。
- **机器人能力层**：可选 `lite3_robot_v2` + `lite3_x86_sim_policy` → `traversability_map/v1`；默认 `mode_sim_bt.launch` 不传 `robot_profile_json`/`traversability_view_json`。
- **仍有效风险**：`policy_sha256` 绑定既有视图；改 `lite3_x86_sim_policy` 的 allowlist（例如删 `scan_nav`）会改变 digest，导致既有视图 preflight 报 `E_TRAV_DIGEST`，必须同步重建 views/证据。当前 policy 仍列 `scan_nav`，清理场景不要顺手改 policy。

## 打开方式

直接打开 [planning-flow.html](planning-flow.html)（单文件、无外部依赖、无需服务器）。

- 顶部切换：总览 / 全局规划 / PCT 实验 / 局部规划 / SCAN 备选 / 机器人能力 / 证据与边界。
- 点击右侧步骤卡：高亮图中对应节点并展开说明与证据行号。
- 点击图中节点：自动选中它所属的步骤。
- 工具栏可缩放；“适应宽度”按当前面板宽度缩放。

## 推荐阅读顺序

1. **总览**：默认链、PCT 实验、SCAN 局部、能力视图的相对位置；FAR 已不在图中。
2. **全局规划**：Support 的输入闸门、端点关联、格集/跨面桥、A*、Path 发布。
3. **PCT 实验**：多层 tomogram 构建、跨层 A*、Path/Route/status，以及 Console `two_floor` 当前用法与 README 文档滞后。
4. **局部规划**：path_goal、共享状态、fork worker、时空 A*、checker、控制/跟踪、零速锁存。
5. **SCAN 备选**：`scan_local_graph`/`scan_local_bridge`、FSM、reboundReplan、bspline→controller→命令门控；无 BT 桥。
6. **机器人能力**：Lite3 profile/policy、traversability view 编译、四个消费点、declared+prohibited 与 policy digest 边界。
7. **证据与边界**：逐条核对代码/launch 行号与置信度。

## 文件

| 文件 | 用途 |
| --- | --- |
| `planning-overview.dot` / `.svg` | 规划栈总览（默认 + PCT 实验 + SCAN 局部 + 能力视图） |
| `planning-global.dot` / `.svg` | Support A* 全局规划（当前默认） |
| `planning-pct.dot` / `.svg` | PCT 多层 tomogram 实验全局后端 |
| `planning-local.dot` / `.svg` | Local Native 时空 A* 局部规划 |
| `planning-scan.dot` / `.svg` | SCAN 局部：scan_local_bridge + scan_planner |
| `planning-capability.dot` / `.svg` | 机器人能力 / 通行视图（profile + policy → view → 消费点） |
| `planning-flow.html` | 交互页（内联 6 张 SVG，步骤/节点联动） |
| `planning-flow.evidence.md` | 逐步证据索引与代码/launch 行号 |
| `planning-flow.summary.md` | 要点总结、边界、维护动作 |
| `build_page.py` | 由 DOT/SVG 与步骤元数据重建交互页 |

## 重新生成

```bash
cd <repo>/docs/architecture/planning-flow
for f in planning-overview planning-global planning-pct planning-local planning-scan planning-capability; do
  dot -Tsvg "$f.dot" -o "$f.svg"
done
python3 build_page.py
```

DOT 是可维护源；SVG 与 HTML 是派生件。修改步骤说明或节点绑定时，改 `build_page.py` 中的 `FLOWS`，再重跑。

## 关键结论

- **全局默认**：地图契约 → start/goal 支撑关联 → 每面格集/显式跨面桥 → A* → 回溯 Path + status。预算、取消、无路是三种不同的拒绝，不能混为“无路”。
- **PCT 是当前可选实验全局算法**：每个 XY 先堆叠多层 tomogram，再按 `transition_cost` 搜索；Console `two_floor` 已可选 `pct`，但不在 `mode_sim_bt.launch` 默认链；PCT README 的“尚未接入现有场景图”已滞后。
- **SCAN 是当前可选局部角色**：`scan_local_graph.launch` + `scan_local_bridge` + `scan_planner`；没有 BT 桥，也不再消费 `scan_far_bridge`。
- **局部默认**：`path_goal` 只发“首个未到达点”；Local Native 从当前状态重新搜有限时域，`track_segment` 按反馈执行。`goal_task` 的 `reference_type=path` 决定是否启用任务级到达终态。
- **fail-closed**：pose/obstacles/localization 心跳、时钟、地图代次、轨迹有效期任一不满足，控制周期都会输出零速并锁存；到达还要通过支撑复核。
- **机器人能力不是默认在线输入**：`lite3_robot_v2` 的能力块全部 `declared + prohibited`，`capability.usable()` 会拒绝直接用于判定；默认 `local_native` 用 `local_native.yaml` 实验值。`lite3_x86_sim_policy` 是仅 x86_sim + simulation 的 scoped exception，`grants_motion=false`、`real_robot=prohibited`。

## 边界

- 本页只做**静态执行链**解释，不重跑仿真，不构成验收、真机许可或性能结论。
- FAR/SCAN-BT 已退役：本页不再画它们，也不把已删除文件当现行入口。
- PCT README 与 Console 场景注册存在文档滞后；当前以 `scenarios.json`、T-20261221-04 证据与代码为准。
- SCAN 上游五包只做执行链摘要，未逐行审计参数与数值行为；真机执行 NOT_RUN。
- 能力视图的 8 跑 view 绑定到达实验使用 `generic_sim` 载体，`scan_nav` 新视图 NOT_RUN，真机/ARM NOT_RUN；不能写成现场能力或完整停止链验收。
- ROS 话题是异步 pub/sub；虚线表示实验/可选/异步/反馈，不是同步 RPC。
- 行号以 `06ad7450` 工作树为准；代码变动后需重算证据行号并重生成 SVG/HTML。
