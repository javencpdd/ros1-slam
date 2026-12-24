# T-20261224-04 Super-LIO 自动采图与多目标导航验收

日期：2026-12-24 CST<br>
结论：PASS，限 `two_floor_nav` Gazebo 运动学载体、已声明能力包络和生成地图独立约束。实现使用 T-20261224-05 提交 `be421e2e`，本卡另补生成地图支撑/障碍/未知格独立检查和局部轨迹 `route_id` 绑定。

## 地图来源

完整自动采图和转换证据位于 `../T05_accept_20261224/`，对应一次真实 Gazebo Super-LIO 运行。

| 项目 | 结果 |
| --- | --- |
| PCD | 316471 点，5063726 bytes，SHA-256 `dac7cd50e16b508e9b54fb1397b09fab4c19bd87018b14bf9ae660975f6ee55f` |
| 坐标声明 | SHA-256 `e1289e74db054d4e04ba7ebb1d53f4f6c190212e0c04631fc2d2b53be872bd83` |
| 生成地图 | 18 支撑面、158 障碍，SHA-256 `9b0d45f1140ae0ff9f23139454719dc1d681eb19f7f4896b711b31d94f21738b` |
| 两层覆盖 | 低层支撑 3、上层支撑 9、高度跨度 1.100528 m |
| 静态地图保护 | `maps/open.json` 与提交前逐字节相同 |
| 真值独立性 | 估计器未订阅禁用真值话题，rig 未发布 `/quad_0/*_pose`，`truth_used_by_estimator=false` |

地图来源与哈希链见 `../T05_accept_20261224/acquisition.json`、`conversion.json`、`map_registry.json` 和 `artifact_manifest.json`。

## 多目标连续导航

本卡在生成地图上重新运行四目标运输并开启更严格校验，结果位于 `mission_detour_a/`。

```bash
cd /opt/ros1-slam
python3 -B scripts/sim/two_floor_nav.py \
  --case upper_detour --execute \
  --out data/console/scenario_runs/superlio_two_floor_t05_accept_20261224/mission_detour_a/run_route_identity.json \
  --window-id T20261224-SUPERLIO-MULTI \
  --app-path data/console/scenario_runs/superlio_two_floor_t05_accept_20261224/mission_detour_a/app.yaml \
  --timeout-s 360 --port 11991
```

四个上层目标依次为 `(-7.1,1.1)`、`(-7.1,-3.9)`、`(-4.7,-3.9)`、`(-4.7,1.1)`。执行结果如下。

- 四个目标依次到达，最终 BT 状态 `goal_index=4`、`queue_depth=0`、`leg_active=false`。
- 四条全局路线逐段与发布时位姿和对应目标绑定。
- 37 份局部规划全部绑定到相应全局路线，最大路线偏差 0.0796 m。
- 实际执行最大全局路线偏差 0.1123 m，命令积分最大 XY 误差 0.0472 m、Z 误差 0.0 m。
- 校验器独立检查生成地图的 3467 个支撑/未知格样本和 3424 个障碍扫掠段，全部通过。
- pose 1681、command 1664、Gazebo model 1592，最大模型采样间隔 0.0919 s。

## 失败即停

T-20261224-05 的受控负控记录引用并复核于本目录 `failure_faststop/` 与 `independent_check.json`。

- 第二目标设置 `path_timeout_s=0.001`，运行态触发 `recovered_skip`。
- `reached_indices=[1]`，`queue_depth=0`，`terminal_stop_latch=true`，后续目标未执行。
- runner 返回码 6，错误为 `BT mission failed: recovered_skip`。
- 停止后 39 个模型观测位移为 0.0 m，末条六轴命令为零。

## 测试与构建

- T-20261224-05 提交完成 48 包构建与 install，返回码 0，记录见 `../T05_accept_20261224/build.log.gz`。
- T-20261224-04 收尾再次完成 48 包构建与 install，返回码 0，`app_runner_execute.py` 源码与安装态 SHA-256 一致，记录见本目录 `build.log.gz`。
- 本卡 `test_scene.py` 26 项通过，新增生成地图支撑/未知格负控、障碍扫掠负控、缺失路线身份负控与局部路线错配负控。
- app runner 与 mapping Python 套件 28 项通过。
- `independent_check.json` 的 10 项父任务验收断言全部为 true。

## 边界

- 四个导航目标均位于生成地图上层 `m19`。本卡确认地图包含低层和上层支撑及边连接，未把地图门控结果表述为跨层可通行证明。
- 跨层路线在 `m19 -> m0` 方向受生成障碍包络影响尚未形成可用路线，后续若需要跨层运输须另开任务修复地图或能力包络。
- 失败负控采用受控路径等待超时，不代表空间不可达目标或动态障碍故障矩阵已经覆盖。
- Gazebo 载体为运动学模型，四足物理步态和真机能力均为 `NOT_TESTED`。
