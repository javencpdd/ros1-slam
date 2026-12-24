# T-20261224-05 Super-LIO 自动采图、转换与四目标运行验收

日期：2026-12-24 CST<br>
结论：PASS，限 `two_floor_nav` Gazebo 运动学载体与已声明能力包络，不代表四足步态或真机验证。

## 运行入口

最终证据由同一命令一次生成，采图和导航均使用修正后的 install 叠加层。

```bash
cd /opt/ros1-slam
python3 -B scripts/sim/two_floor_mapping.py \
  --out data/console/scenario_runs/superlio_two_floor_t05_accept_20261224 \
  --window-id T20261224-SUPERLIO-MAP \
  --mission-window-id T20261224-SUPERLIO-MULTI \
  --failure-window-id T20261224-SUPERLIO-FAILFAST \
  --port 11911 --mission-port 11931
```

命令返回码为 0。`pipeline.json` 记录 `ok=true`。

## 采集与地图身份链

| 项目 | 结果 |
| --- | --- |
| 算法 | `super_lio`，`truth_used_by_estimator=false` |
| 观测计数 | IMU 35911，输入点云 1717，原始里程计 1670，registered 1669 |
| PCD | 316471 点，5063726 bytes，SHA-256 `dac7cd50e16b508e9b54fb1397b09fab4c19bd87018b14bf9ae660975f6ee55f` |
| 高度带 | 低层 77178 点，上层 80902 点，map 系 z 范围 -0.007803 到 3.495624 m |
| 坐标声明 | `camera_init -> map`，`T=5,1,0.45,0,15deg`，SHA-256 `e1289e74db054d4e04ba7ebb1d53f4f6c190212e0c04631fc2d2b53be872bd83` |
| 转换参数 | 固定写入 `two_floor_mapping.py`，`conversion.json` 保留完整参数 |
| 支撑面地图 | 18 个支撑面，158 个障碍，SHA-256 `9b0d45f1140ae0ff9f23139454719dc1d681eb19f7f4896b711b31d94f21738b` |
| 地图覆盖 | 低层支撑 3，上层支撑 9，高度跨度 1.100528 m |
| 真值依赖门控 | Super-LIO 估计器节点未订阅 `/gazebo/*states`、`/ground_truth`、`/quad_0/*_pose`，rig 未发布 `/quad_0/*_pose` |

原始 `map.pcd`、trace 与运行日志保留在容器路径 `/opt/ros1-slam/data/console/scenario_runs/superlio_two_floor_t05_accept_20261224`，对应宿主路径 `/home/jack/ysc-code/ros1-slam/data/console/scenario_runs/superlio_two_floor_t05_accept_20261224`。`artifact_manifest.json` 记录 PCD、地图、任务、应用、图、trace 与日志的大小和 SHA-256。

## 四目标正控

任务从 `(-5.1, 1.1, 1.100705)` 出发，依次到达以下四个上层目标。

1. `(-7.1, 1.1)`
2. `(-7.1, -3.9)`
3. `(-4.7, -3.9)`
4. `(-4.7, 1.1)`

验收结果如下。

- 四个目标按顺序全部到达，`mission_reached=[1,2,3,4]`。
- 全局路线共 4 条，每条起点与发布时位姿的最大差小于 0.4 m，逐段起终点门控通过。
- 局部规划记录 37 份，命令积分最大 XY 误差 0.0658 m，Z 误差 0.0 m。
- 最大全局路线偏差 0.1124 m，最大局部规划偏差 0.0774 m。
- 采样检查值包括 pose 1698、command 1681、Gazebo model 1616，最大模型间隔 0.0859 s。
- 运行后命令为零速，载体状态和标记均有效。

## 失败即停负控

负控任务在第二段设置 `path_timeout_s=0.001`，静态规划和四目标下发仍然成立，运行态由 BT 路径等待触发终态失败。

- BT 事件为 `recovered_skip`，失败目标序号为 2。
- `terminal_stop_latch=true`，`terminal_stop_recoverable=true`，`queue_depth=0`，`leg_active=false`。
- 已到达序号只有 `[1]`，后续目标未执行。
- runner 返回码为 6，错误为 `BT mission failed: recovered_skip`。
- 停止命令后的 39 个模型观测位移为 0.0 m，末条命令线速度和角速度均为 0。
- `validate_failure_evidence()` 通过，`pipeline.json` 最终返回 `ok=true`。

## 构建与回归

- 容器内完整 48 包目标闭包执行 `bash docker/build.sh`，返回码 0，并同步到 `/opt/ros1-slam/ws/install`。
- `scripts/verify/check_bt.sh` 返回码 0，包含 BT XML 15 节点加载。
- `test_scene.py` 25 项通过。
- Python 定向套件 47 项通过，覆盖 mission、app runner、mapping、topic_node 与 BT route start。
- 独立 C++ 测试 `test_arrival_geometry.cpp` 与 `test_terminal_failure.cpp` 通过。
- `independent_check.json` 的 11 项独立证据断言全部为 true。

## 边界

- 本次四目标都位于上层支撑面，因此验证了四目标连续执行和失败即停，不构成跨层可通行证明。地图门控只确认两层支撑存在及边连接可达，明确标记 `cross_floor_traversability=NOT_VERIFIED_BY_MAP_GATE`。
- 失败注入采用受控路线等待超时，覆盖 BT 终态恢复、队列清空和运动停止。它不替代“第二目标空间不可达”的 Gazebo 负控。
- 该证据使用运动学 Gazebo 载体，四足物理步态为 `NOT_TESTED`。

## 独立 L1 复核

独立审查子代理 `/root/l1_t05_acceptance` 对被审提交 `be421e2e239fbcee9cc960fc8e77dd76076fe5c0` 复核结论为 PASS，限 `T-20261224-05` 实现子包。完整报告见同目录 `L1_独立复核报告.md`。父任务 `T-20261224-04` 的生成地图独立约束与剩余跨层边界仍按报告中的范围单独验收。
