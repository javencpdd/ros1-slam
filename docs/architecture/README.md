# 架构可视化

> 最新更新：2026-12-22 · 代码基线：`06ad7450`

2026-12-30 更新。局部规划已统一为 [SCAN](../../navigation/algorithms/planning/local/3d/scan_planner/plan_manage/README.md)。以下两套架构图保留 2026-12-22 基线，图中的 Local Native 已退出运行入口。

| 视图 | 内容 | 入口 |
| --- | --- | --- |
| **planning-flow** | 规划算法执行逻辑：Support/PCT 全局、Local Native/SCAN 局部、path_goal、track_segment、能力视图 | [planning-flow/planning-flow.html](planning-flow/planning-flow.html) |
| **system-architecture** | 整个系统：主机面/Console、运行时链、源码分层、构建/验证/证据 | [system-architecture/system-architecture.html](system-architecture/system-architecture.html) |

历史状态（2026-12-22）：

- 默认链 `mode_sim_bt.launch` 固定 support + local_native；BT + nav_platform 装配；`navigation_safety` 是唯一 `/cmd_vel` 写者。
- PCT 是 Console `two_floor` 可选实验全局算法；SCAN 通过 `scan_local_graph + scan_local_bridge + scan_planner` 作为可选 local 角色。
- FAR / SCAN-BT / P4 HDL suite 已于 2026-12-22 退役（`b7150bac` + `06ad7450`），不再作为当前入口。
- Console/web/data/console 是 host-only；仿真分仓独立；真机/ARM/M20 仍 NOT_RUN/不支持。
- 机器人能力视图是可选装配；默认未传 profile/view；policy digest 绑定既有视图。

重新生成：

```bash
cd docs/architecture/planning-flow && for f in planning-overview planning-global planning-pct planning-local planning-scan planning-capability; do dot -Tsvg "$f.dot" -o "$f.svg"; done && python3 build_page.py
cd ../system-architecture && for f in system-landscape system-runtime system-layers; do dot -Tsvg "$f.dot" -o "$f.svg"; done && python3 build_page.py
```

说明：

- 本目录不保留旧版本、备份、临时预览或重复导出的架构件；更新时覆盖同一套目录。
- 两套页面都是当前代码/launch 的静态结构解释，不是运行验收、真机许可或性能结论。
