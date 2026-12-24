# T-20261224-15 SCAN 边界路线重规划与高度包络修复

> 最新更新时间：2026-12-24 CST。

## 结论

用户截图中的起终点 `1.04,-2.11,0 -> -1.32,3.75,0` 已完整通过。远程任务 `run-20261224-114015-c725c4` 返回 `done`、`rc=0`、`ok=true`，六项应用检查全为真，载体到达 `[-1.2835, 3.7176, 0.0]`。上楼回归 `run-20261224-114214-0e21d5` 同样 `done`、`rc=0`，覆盖高度层 `0..10`。

这次连续复测暴露出三个相邻问题，均已修复。

## 根因与修复

| 问题 | 现象 | 根因 | 修复 |
| --- | --- | --- | --- |
| 位姿边界层错配 | `E_TRAV_LIVE_BLOCKED: route segment 0 has no live-passable cell` | 位姿在 `ground_floor` 与 `step01` 栅格边界时，`reference_route_slice` 用 3D 最近点把位姿标成地面层，但 XY 已进入 `step01` 栅格 | `a14a5794` 传入 view/resolution 后按位姿 XY 栅格选择匹配 route 层 |
| 重规划起点前移 | 机器人沿 x≈2.8 楼梯外缘时，命令预测 `route point 10 body sweep hits blocked/unknown area` | SCAN `REFERENCE_PATH` 重规划从旧轨迹未来点起步，跟踪滞后不断被固化，新 B 样条起点持续在机器人前方 | `0499c8c2` 改为从当前 `odom_pos_/odom_vel_` 起步 |
| 转层前高度提前抬升 | `E_LOCAL_ACTUAL_SUPPORT` | 三次 B 样条在 XY 尚未跨越栅格边界前已把 z 提前平滑到下一级台阶高度，逐点固定层包络误拒 | `19171e09` 改为按活动 route 垂直范围加 body height 校验，单层错误高层仍拒绝 |

此外 `05a1cd30` 为 B 样条、参考切片和预测命令三类门控增加失败路径首尾点日志。

## 远程验收

| 项目 | 用户复测路线 | 上楼回归 |
| --- | --- | --- |
| 运行 | `run-20261224-114015-c725c4` | `run-20261224-114214-0e21d5` |
| 起终点 | `[1.04, -2.11, 0]` 到 `[-1.32, 3.75, 0]` | `[6.57, 3.64, 0]` 到 `[-5.96, 2.8, 1.1]` |
| 状态 | `done`，`rc=0`，`ok=true` | `done`，`rc=0`，`ok=true` |
| 六项检查 | 全真 | 全真 |
| 最终位姿 | `[-1.2835, 3.7176, 0.0]` | `[-5.8178, 2.7176, 1.1]` |
| 局部轨迹 | `reason=arrived` | `reason=arrived` |
| 命令积分 XY 误差 | `0.0300 m` | `0.0263 m` |
| 局部规划最大偏差 | `0.5059 m` | `0.5125 m`，限制 `0.60 m` |
| 覆盖高度层 | `[0, 1]` | `[0..10]` |

## 本地验证与同步

- `test_scan_bridge_contract` 49 项通过。
- `test_planner_integration` 与 `test_map_v1` 55 项通过。
- 本地与远程 `dev.py build` 均返回 0。
- 两台主机仓库代码提交为 `19171e09`，本地与远程安装产物一致。

## 证据文件

- [result.json](result.json) `d1b9205f97a739f1ed6fe84b2209c457fb3d844be9c66132c0c39b25ecb97da7`
- [result.app.json](result.app.json) `67f13710bed475ce589dbd7ff35a812a830538765c1113c65b830c6402ed7365`
- [live.json](live.json) `d9329738da6f903da5d05767a36e68ebf51686d1f27bf2f70f174c69c3adf8ae`
- [regression-result.json](regression-result.json) `d05908058f86df0b4f76388bfa55afe1732f33b5f25396e3694dcb5c71e9be01`
- [regression-result.app.json](regression-result.app.json) `77e2ff2bce52649fedacff00d806193b6c84cd3e7679ef5cde8139a9488293a0`
- [regression-live.json](regression-live.json) `21f859c18df4ecaf801aa615ecc722e4908436013a0f2c6467ccd0978f3363da`

## 提交

- `a14a5794` 位姿边界 route slice 按 view 栅格选层
- `05a1cd30` 门控失败路径日志
- `0499c8c2` 参考路径重规划从当前里程计位姿起步
- `19171e09` 转层平滑高度按活动路线包络校验
