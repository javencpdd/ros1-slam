# T-20261224-07 Console 局部规划拒绝快速失败

> 最新更新时间：2026-12-24 CST。

## 根因

远程自由导航曾因不可行随机路线长时间显示 `running`。运行时 trace 证明全局路径已生成，但局部规划器拒绝后，外层任务一直等待到 180 秒预算耗尽才失败。

- `scan_planner` 在 `scan_local_bridge` 日志中拒绝：`E_TRAV_VIEW_BLOCKED: route point 18 body sweep hits blocked/unknown area`。
- `local_native` 通过 `/nav/local/status` 锁存 `E_LOCAL_COLLISION`，但旧 watcher 只等待子进程退出，没有读取该终态。
- `live_telemetry.py` 原先只采位姿、全局路径、局部轨迹和 BT，未采局部状态。

## 实现

- `subprojects/console/console/agent.py` 新增场景局部失败监视线程。它检查运行时 ROS 日志与 `live.json.local_status`，识别两类终态拒绝并立即向场景发送 SIGINT。任务状态写入 `local planner refused: ...`、`local_failure` 与信号结果，随后正常释放活跃表。
- `E_LOCAL_NOT_READY` 等未锁存启动状态不会触发失败。实时状态要求 `stop=true` 且 `latched=true`，启动瞬态负控已有单测。
- `subprojects/console/console/live_telemetry.py` 订阅 `/nav/local/status`，在 live 快照增加 `local_status`。原有 `received` 四通道保持不变。
- 规划器安全判据和轨迹阈值未修改。不可行路线仍被拒绝，只把失败反馈从超时缩短为快速失败。

## 定向测试

`tests.txt` 记录了 28 项 Console 单测全部通过，其中新增测试覆盖：

- 从 `E_TRAV_VIEW_BLOCKED` 运行日志提取拒绝原因；
- 从 `live.json.local_status` 提取锁存的 `E_LOCAL_COLLISION`；
- `E_LOCAL_NOT_READY` 且 `latched=false` 不误判；
- 监视线程快速终止并写失败状态，watcher 不覆盖具体错误；
- 正常任务、主动停止与 R5/sim_tool 停止回归保持通过。

## 远程复验

| 阶段 | 运行 | 结果 |
| --- | --- | --- |
| 修复前 scan | `run-20261224-085647-e5632a` | 约 195 秒后超时，`rc=6`，全局路径 70 点，无局部轨迹 |
| 修复后 scan | `run-20261224-091751-f86e62` | 约 11 秒快速失败，`E_TRAV_VIEW_BLOCKED: route point 18` |
| 修复后 local_native | `run-20261224-091903-ed912d` | 约 21 秒快速失败，`E_LOCAL_COLLISION` |
| 安全自由路线 | `run-20261224-091843-3efb06` | 约 15 秒完成，`done`、`rc=0`、live 四通道有效 |

修复后两个失败运行的终态均为 `status=failed`、`success=false`，活跃任务表为空，容器与 Gazebo 进程完成清理。任务状态 JSON 原件保存在本目录。

安全自由路线使用起点 `[5.0,1.0,0.0,0.0]`、目标 `[5.8,1.0,0.0,0.0]`、Support + local_native，并通过 `scripts/migration/verify_no_gpu_console.sh`。

## 后续根因修复

截图中的原始起终点后来确认可达，真正问题是 PCT 最短路线贴楼梯边导致机身扫掠越界。全局规划器已增加扫掠避让和重搜，详见 [T-20261224-08](../00_T-20261224-08_全局规划楼梯机身扫掠避让_2026-12-24/README.md)。同一路线使用 `local_native` 已成功到达。

## 边界

- 本次修复解决“拒绝后长时间假运行”。随机起终点若被局部规划器判定碰撞或扫掠不通过，任务仍会失败，但会在数秒到二十秒内给出原因。
- 任意自定义点仍需满足支撑面、净空和局部机身扫掠条件。默认与已登记随机点保持原样。
- 真机/ARM NOT_RUN；不修改冻结安全判据。
