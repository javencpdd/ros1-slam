# T-20261224-12 SCAN 固定航向横移限速匹配

> 最新更新时间：2026-12-24 CST。

## 结论

用户复测的地面路线 `6.57,3.64,0,0 -> -0.16,-1.98,0,0` 已完整通过，任务 `run-20261224-110713-5fced2` 返回 `done`、`rc=0`、六项应用检查全为真。上一轮上楼路线回归 `run-20261224-110842-3a330d` 同样 `done`、`rc=0`，覆盖高度层 `0` 到 `10`。

本轮连续定位并修复了两个问题。`e2b9240e` 修复 SCAN 投影过度粘住 route 层，导致楼梯外缘合法 `ground_floor -> step01` 门户被 live 误判。`986c7914` 修复固定航向载体横移限速 `0.20` 小于 SCAN 规划速度 `0.40`，导致竖直路段轨迹跟踪持续滞后。

## 根因

| 阶段 | 现象 | 根因 | 修复 |
| --- | --- | --- | --- |
| 地面路线楼梯外缘 | `E_TRAV_LIVE_BLOCKED: route segment 5 has no live-passable cell` | 预测命令进入 `step01` 栅格时，route 投影仍保留 `ground_floor`，静态扫掠允许身体包络跨邻面，live 选格要求主层栅格存在 | `e2b9240e` 当前层无格时回退到 view 声明的相邻面，继续校验有向门户边和 live 边 |
| 修复后实跑 | `E_LOCAL_TRACKING_DEVIATION`，机器人在 `(4.03, 1.35)` 附近滞后 | 固定航向载体仅 `max_vy=0.20`，SCAN 规划按 `max_vel=0.40` 生成轨迹，竖直路段 B 样条 y 向速度约 `0.32 m/s`，误差累积超过 `0.35 m` | `986c7914` 将 console SCAN 装配的 `max_vy` 改为 `$(arg max_vel)`，与规划速度一致 |

固定航向载体不允许下角速度，所有世界 y 位移都走 `max_vy`。原装配只把 `max_vx` 绑定到 `max_vel`，两个方向限速不一致。修改后速度仍由 view 制动余量和桥接预测路径门控限制。

## 远程验收

| 项目 | 地面路线 | 上楼路线回归 |
| --- | --- | --- |
| 运行 | `run-20261224-110713-5fced2` | `run-20261224-110842-3a330d` |
| 起终点 | `[6.57, 3.64, 0]` 到 `[-0.16, -1.98, 0]` | `[6.57, 3.64, 0]` 到 `[-5.96, 2.8, 1.1]` |
| 状态 | `done`，`rc=0`，`ok=true` | `done`，`rc=0`，`ok=true` |
| 六项检查 | 全真 | 全真 |
| 最终位姿 | `[-0.1201, -1.9233, 0.0]` | `[-5.9095, 2.7895, 1.1]` |
| 局部轨迹 | `reason=arrived` | `reason=arrived` |
| 命令积分 XY 误差 | `0.0133 m` | `0.0439 m` |
| 局部规划最大偏差 | `0.4772 m` | `0.5093 m`，限制 `0.60 m` |
| 覆盖高度层 | `[0]` | `[0..10]` |

## 本地验证与同步

- `test_scan_bridge_contract` 48 项通过。
- `test_planner_integration` 与 `test_map_v1` 55 项通过。
- 本地与远程 `dev.py build` 均返回 0。
- 本地与远程安装后的 `scan_local_graph.launch` 均已确认 `max_vx` 和 `max_vy` 都绑定 `$(arg max_vel)`。
- 两台主机仓库 HEAD 为 `986c7914`。

## 证据文件

- [result.json](result.json) `bd578e09bc297aa87acbbd55b56037af861bd050d5b693b001142f1440afaf41`
- [result.app.json](result.app.json) `12815b2520589e44991bc235eedb39c895a88d0e1a250196876291d1f4cf902b`
- [live.json](live.json) `6ec9e5ef7132670d00bb129460d09b302c1051b8ae0a7e5472cfdbfe8b16faf7`
- [regression-result.json](regression-result.json) `665bb71ced3e2a84b3fe8b66b894f2f9e74c4c9a47a615bf5a7139a809ce2df0`
- [regression-result.app.json](regression-result.app.json) `aae5c17d2087e0191bc836225571bc49ceddce7a94aab7a72df7ea03e63a2a90`
- [regression-live.json](regression-live.json) `2553e85bd9d93e2a3efce42e59e435ff633a40cba826ebcf70d175aed57e4bab`

## 提交

- `e2b9240e` SCAN 投影支持 view 相邻面门户回退
- `986c7914` SCAN 固定航向横移限速与规划速度一致
