# A5 身份假状态修复后的现场复现（2026-11-29）

## 结论
`E_LOCAL_NO_TASK_IDENTITY` 的假状态已消除。修复前 local 的 `reason` 恒为该值，
但同一帧 `detail` 写的是 `E_LOCAL_NO_ROUTE`、`contract.mission=null`、goal_task 无新消息；
修复后 `reason` 显示真实阻断 `E_LOCAL_COLLISION`。
**本次修复不是放行运动，而是让真实失败原因可见**：身份校验本身未放宽，
下发目标仍只认 `/v8/local/goal_task` 的 `mission_id`。

## 现场读数

| 指标 | 修复前（a5_first_motion_0353 现场） | 修复后（本目录） |
|---|---|---|
| local reason | `E_LOCAL_NO_TASK_IDENTITY` | `E_LOCAL_COLLISION` |
| local detail | `E_LOCAL_NO_ROUTE`（obs=16） | `E_LOCAL_NO_ROUTE`（obs=15） |
| `/v8/bt/goal_task` | — | 1 帧 |
| `/v8/3d/global/path_task` | — | 3 帧 |
| `/v8/local/goal_task` | 无新消息 | 3 帧 |
| `/cmd_vel` 非零帧 | 10（12s 窗口） | 32（25s 窗口） |
| 最大线速度 | 0.504 m/s | 0.600 m/s |
| GT 位移 | 0.042 m | 0.122 m |

## 判据说明
- 探针 `VERDICT BREAK_AT_far_goal_task` 是 **Support 图上套 FAR 链的口径误判**：
  Support 图本来就不发布 `/far/goal_task`，不能据此判身份链断。
  身份链以 `local_goal_task msgs=3` 与 `cmd_vel nonzero=32` 为准。
  该口径问题另债登记，不在本切片放宽或绕过。
- `readiness VERDICT PASS nodes=10 topics=5`：装配用新代码渲染（`graph.launch`），
  10 个实例身份/存活/关键活数据均通过。
- 容器与宿主机 `ros_node.py` sha256 一致（`f8f9b4899368...`），确认跑到的是新代码。

## 复现
```
SKIP_PROBE=1 NO_GOAL=1 EXPECT_NODES=10 \
  GRAPH=fixtures/graphs/graph_3d_m2_lio_bt.yaml \
  bash scripts/verify/p4_nav_hdl.sh
python3 scripts/verify/chain_trace_probe.py --x 6.5 --y 2.6 --window 25 \
  --out "$EV/chain_after_fix.json" &
python3 scripts/verify/bt_goal_once.py --x 6.5 --y 2.6
```
注意 `GRAPH` 必须是 `fixtures/graphs/` 下的相对路径，裸文件名会报 `E_CFG_MISSING`。

## 未决（下一刀，不放宽安全判据）
真实阻断 `E_LOCAL_COLLISION` / `E_LOCAL_NO_ROUTE`：obs=15 时无碰撞自由且受支撑的可行进展。
需要归因感知框是真障碍还是点云噪声（图内已有 `min_points=16`/`min_fill=0.45` 的抗噪声整定记录），
在**不放宽碰撞、净空、制动、到达判据**的前提下处理；随后继续 A5 四例全判据取证。
