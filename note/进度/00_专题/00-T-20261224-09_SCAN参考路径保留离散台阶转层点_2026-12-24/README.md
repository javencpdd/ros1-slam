# T-20261224-09 SCAN 连续 B 样条与楼梯转层门户适配

> 最新更新时间：2026-12-24 CST。

## 结论

SCAN 的支撑层安全门现已按活动 route 的 `surface_id` 判定，不再用 B 样条连续插值 `z` 反推离散台阶层。`PCT + scan_planner` 在远程主机用原始起终点完成两层楼导航，任务 `run-20261224-102718-dc8a9f` 返回 `done`、`rc=0`、`ok=true`，六个应用检查项全部为真，live 四通道齐全。

本地主机与远程主机已同步到同一代码提交，并各自完成构建。远程安装产物与源码 `scan_local_bridge.py` 的 SHA-256 均为 `595a22447c66caa52048f0a41d616ceb0ad8489ce1ed9380af157a138b519b0c`。

## 根因与修复

| 层次 | 根因 | 修复 |
| --- | --- | --- |
| SCAN 参考路径 | `pathCallback()` 按 0.5 m 抽稀会丢掉 0.2 m 间距的楼梯转层门户两侧路点 | `d48afdf8` 保留高度变化两侧路点 |
| B 样条支撑层 | 连续插值 `z` 被 `point_candidates()` 当成真实离散台阶层，产生不存在的跨层边 | `64c8c95e` 按活动 route 的 XY 单调投影绑定支撑面，保留原始 XY 做扫掠、障碍和未知格检查 |
| B 样条高度 | SCAN 轨迹从载体当前表面 `z` 平滑抬升到 `waypoint z + body_height`，固定双窗口会误拒中间高度 | `64c8c95e` 改为支撑面 `z` 到 `z + body_height` 的垂直包络，容差 0.10 m，低于单级台阶 0.11 m |
| 转层边界 | route 点位于栅格中心，投影比例在边界处可能把点分到当前 XY 栅格不存在的层 | `b2224a0e` 使用静态 view 栅格校正 `surface_id`，只在当前层无栅格时切换 |
| 已发布轨迹落后于位姿 | 载体前进后，当前 horizon 的前几个 B 样条点会落在当前位姿后方，按位姿切片会误判成下一层 | `c7591759` 按 B 样条起点与位姿局部窗口锚定 route slice |
| 命令预测 | 二点直线预测在楼梯入口切过非门户边 | `64c8c95e` 按 0.1 倍分辨率加密预测命令后再投影验证 |
| 缓存 | 空 `frozenset` 的 `id()` 会变化，导致命令与 live 缓存偶发失效 | `64c8c95e` 直接使用 `exempt` 值，并把 `route_revision`、投影摘要加入缓存键 |

## 远程验收

| 项目 | 结果 |
| --- | --- |
| 任务 | `run-20261224-102718-dc8a9f` |
| 场景与算法 | `two_floor_open`，`pct` 全局，`scan_planner` 局部 |
| 起终点 | `[6.57, 3.64, 0.0, 0.0]` 到 `[-5.96, 2.8, 1.1, 0.0]` |
| 任务状态 | `status=done`，`returncode=0`，`error=""` |
| 应用结果 | `ok=true`，`assembly_ready`、`map_configured`、`global_path`、`local_arrived`、`carrier_at_local_goal`、`markers_published` 全真 |
| 路径与轨迹 | 全局路径 63 点，局部轨迹 `reason=arrived`，载体最终位姿 `[-5.9097, 2.7356, 1.1]` |
| 运动验证 | 命令积分最大 XY 误差 `0.0472 m`，全局路线最大偏差 `0.1620 m`，局部规划最大偏差 `0.5094 m`，限制 `0.60 m` |
| 高度覆盖 | `visited_height_levels` 含 `0` 到 `10` 全部 11 层 |
| live 遥测 | `pose`、`global_path`、`local_trajectory`、`bt_status` 四通道全为真，局部状态 `arrived` |

远程迭代证据形成了完整闭环。`run-20261224-095428-93f8a6` 复现原始 `route transition 0 crosses non-passable edge`。`run-20261224-101902-01418a` 暴露转层栅格边界同格换层 `ground_floor(19, 9) -> step01(19, 9)`。`run-20261224-102318-790f05` 暴露载体前进后旧 B 样条起点落在当前位姿后方，live 侧报 `route segment 0 has no live-passable cell`。最终提交逐一消除这三个问题后通过。

## 本地验证

本地与远程源码哈希一致，`python3 scripts/dev/dev.py build` 返回 0。

| 测试 | 结果 |
| --- | --- |
| `test_scan_bridge_contract` | 47 项通过 |
| `test_planner_integration` 与 `test_map_v1` | 55 项通过 |
| 本地 Gazebo 运行 | `run-20261224-183051-fd3b5a` 与 `run-20261224-183205-f590bf` 均进入 `track`，随后在宿主 load 约 4.8 时触发既有 `E_LOCAL_TRACKING_DEVIATION`，未出现 SCAN 支撑层或转层拒绝，已主动停止 |

本地 Gazebo 的跟踪偏差发生在轨迹跟踪时序检查，与本次 SCAN 支撑层适配无关。本机桌面进程及长期 `fibo` 进程持续占用 CPU，完整到达验收在低负载远程主机完成。

## 回归覆盖

- 离散台阶连续高度 B 样条正控，验证 `track`。
- 单层错误高抬升 B 样条负控，仍返回 `E_LOCAL_ACTUAL_SUPPORT`。
- 多层面 XY 切角与楼梯外缘负控，仍返回 `E_TRAV_VIEW_BLOCKED`。
- 斜向进入合法楼梯门户的命令预测正控。
- 真实 `two_floor_nav` route 的转层栅格边界正控。
- 载体前进后旧 B 样条起点位于当前位姿后方的 route slice 正控。
- 路线 revision 变化后 B 样条缓存失效正控。

## 证据文件

- [result.json](result.json) `ffdf4e48f6c35e59b7b27151593f5bd04ac3553d100a62549ccc08a7f65868c5`
- [result.app.json](result.app.json) `1e55d9dbc79ac591cf9776442a779ad8306dd908de322ab9664e737428dffd7c`
- [live.json](live.json) `5a2cb28d825d54f8bb46802d348f99f894818cf76210d0bfa5527c2e12dedc3f`
- [scan_local_bridge.log](scan_local_bridge.log) `33c658b7ddcee1cab46c70321a2190aad2c002c0b75dc9b010c2407dc7007a2c`

## 提交

- `d48afdf8` 保留 SCAN 楼梯转层两侧参考路点
- `64c8c95e` 按 route 支撑层投影 B 样条与预测命令
- `b2224a0e` 按 view 栅格校正转层门户归属
- `c7591759` 按 B 样条起点锚定活动 route 切片
