# T-20261221-04 运行时失败尝试与修复链（摘要）

> 失败尝试的完整 trace 体积较大，本目录保留每次失败的 summary、result.json 与 stdout.log；最终通过证据见 `../runtime/final_gen_4f7a/`。

| 代际/尝试 | 失败现象 | 根因 | 修复提交 |
| --- | --- | --- | --- |
| d391 `two_floor` 矩阵 r1 pct 两跑 rc=6 | local status 长期 `E_LOCAL_NOT_READY`（goal=None），PCT 有 path 无 route | route 发布未锁存，且后续发现 PCT 规划限频窗口会丢弃后到的身份更新 | `de65b6a2` route `latch=True` |
| 3b0b 复用端口 11657 连续矩阵 | pct_local_native/scan 间歇 goal=None / 无 path | 同容器同端口复用与 BT 一次性 planner_goal 竞争；且 scan_local 分支未绑定 BT 身份/goal_task | `ec2803d7` 对 scan_local 同样绑定 BT 身份与 `goal_task_topic`；矩阵改用独立端口+间隔 |
| 3b0b 独立端口矩阵 | r1 pct_scan_planner rc=6，BT path timeout | 同上 scan_local 的 goal_task 未接到带 reference_identity 的 BT 任务 | `ec2803d7` |
| 3ba0 独立端口矩阵 | r2 pct_local_native rc=6：PCT 有 path 无 route，local 等 route | legacy goal 先规划后，带 reference_identity 的 goal_task 在 0.5s `plan_period` 内到达时被 PCT `trigger()` 限频直接丢弃 | `555aae79` 目标/身份变化不受限频丢弃 |
| d253 代际 | local_native 四跑全部 rc=6，卡在台阶前 E_LOCAL_NO_ROUTE/E_LOCAL_SUPPORT | 自审补视图有向边检查后，精确 cell 对查询无法覆盖 local 0.4m 粗步长跨越 0.2m 视图网格边界的合法过渡 | `08d9371c` 粗步长按扫过单元包围盒校验视图边（跨面门控保留） |
| 75d2 最终代际 | 8/8 PASS（四组合×2 轮，独立端口 11661–11668） | — | 最终证据 `../runtime/final_gen_75d2/` |
