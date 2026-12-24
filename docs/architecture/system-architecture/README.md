# ROS1-SLAM 系统架构

> 生成：2026-12-22 · 代码基线：`06ad7450` · 只读静态追踪（代码 / launch / README / package 清单），未运行仿真。

这页回答：**整个 ROS1-SLAM 系统由哪些边界、运行时环节、源码域、构建与证据面组成，它们之间怎么连。**

## 当前状态（2026-12-22）

- **默认运行链**：`mode_sim_bt.launch` 固定 `support` 全局 + `local_native` 局部；BT 拥有任务顺序/取消/恢复；`navigation_safety` 是唯一 `/cmd_vel` 写者。
- **主源码根**：`navigation/`（interfaces、platform、algorithms、maps、robots、verification）；主仓旧 `ws/src` 已清退。
- **仿真分仓**：`subprojects/simulation` 独立 catkin 工作区（world/carrier/asset/Mid360 插件）。
- **Console**：`subprojects/console` 是 host-only agent/UI/scenario，只读订阅 ROS + 白名单启停，不进机器人 target/镜像。
- **全局备选**：PCT 多层 tomogram 是 Console `two_floor` 可选实验；FAR 已退役。
- **局部备选**：SCAN 通过 `scan_local_graph.launch` + `scan_local_bridge` + `scan_planner` 作为可选 local 角色；无 BT 桥。
- **已退役**：FAR/far_planner/visibility_graph_msg、scan_bt_nav/scan_far_sim/scan_bt_bridge/far_scan_bridge、P4 HDL suite；由 `b7150bac` + `06ad7450` 于 2026-12-22 清理。
- **机器人能力**：可选 `lite3_robot_v2` + `lite3_x86_sim_policy` → `traversability_map/v1`；默认未接；profile 能力块为 declared+prohibited；policy digest 绑定视图。

## 视图

1. **系统全景**：操作者/Console 主机面、ROS1-SLAM 运行系统（编排、感知/建图/定位、规划/跟踪、安全/执行、契约/地图）、仿真、构建/验证/证据、外部依赖。
2. **运行时链**：Mid360/IMU → Super-LIO（默认）/Faster-LIO → localization → 全局（Support/PCT）→ path_goal → 局部（Local Native/SCAN）→ tracking → navigation_safety → carrier/Gazebo/Lite3；含 Console/验证/失败/退役边界。
3. **源码分层**：navigation/interfaces + maps/data → common 算法底座 → 算法域 → 平台域 → 机器人域 → 仿真/Console → 构建/验证/证据。

## 打开方式

直接打开 [system-architecture.html](system-architecture.html)（单文件、内联 3 张 SVG、无外部依赖）。

- 顶部切换：系统全景 / 运行时链 / 源码分层 / 证据与边界。
- 点击步骤卡或图中节点：高亮对应节点并展开证据行号。
- 工具栏可缩放；“适应宽度”按当前面板宽度缩放。

## 文件

| 文件 | 用途 |
| --- | --- |
| `system-landscape.dot` / `.svg` | 系统全景（主机面/运行系统/仿真/构建/外部） |
| `system-runtime.dot` / `.svg` | 运行时数据/命令链 |
| `system-layers.dot` / `.svg` | 源码分层与依赖 |
| `system-architecture.html` | 交互页（3 视图 + 证据页） |
| `system-model.evidence.md` | 节点/边证据与边界 |
| `system-model.summary.md` | 架构要点、分组关系、验证缺口 |
| `build_page.py` | 由 DOT/SVG 与步骤元数据重建交互页 |

## 重新生成

```bash
cd <repo>/docs/architecture/system-architecture
for f in system-landscape system-runtime system-layers; do
  dot -Tsvg "$f.dot" -o "$f.svg"
done
python3 build_page.py
```

DOT 是可维护源；SVG/HTML 是派生件。改步骤说明或节点绑定时，改 `build_page.py` 的 `FLOWS`。

## 边界

- 本页是**当前态结构模型**，不是部署拓扑、风险评审或迁移计划；不重跑仿真，不构成验收、真机许可或性能结论。
- `navigation_safety` 是唯一最终运动授权/速度仲裁；Console 只读/白名单启停，不写 ROS。
- 仿真结果不能当真实定位、四足动力学或真机能力；M20/ARM/真机按现有记录仍 NOT_RUN/不支持。
- 机器人能力视图是可选装配；默认 `mode_sim_bt.launch` 未传 profile/view。
- 行号以 `06ad7450` 为准；代码变动后需重算并重生成。
