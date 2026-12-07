# SCAN 取消接线与三跑（2026-12-08）

- 任务：`T-20261208-15`；安装代际 `2d8b2700…`（identity `483169f2…`）。
- 变更：`scan_bt_bridge.py` 订阅 `/v8/bt/cancel`，发布 `/v8/local/cancel_ack`
  `seq:cancelled`，向 SCAN 发当前位姿悬停目标，并抑制取消后的 bspline/arrived；
  单测覆盖 seq 解析，默认无 cancel 时行为不变。

## 1. 三跑读数

| 跑 | 结果 | ack | 归零 | 停后位移 | 说明 |
| --- | --- | --- | --- | --- | --- |
| cancel1 | **PASS** | `1:cancelled` | 0.0 s | 0.0 m | BT `cancelled`；链路正常 |
| cancel2 | INVALID | — | — | — | `SCAN never moved before cancel`（取消前未运动） |
| cancel3 | INVALID | — | — | — | 同上 |

- cancel1 只证明 ACK/悬停**接线**生效：取消前 planner 未消费 goal，0.0 s/0.0 m 是静止读数，**不能证明运动取消/停稳**；cancel2/3 未进入取消判定（goal 未驱动），
  不记为取消失败，也不并入 PASS 串。分别保留 `raw1/2/3` 与 console。
- 说明：三跑之间做了清理，但 goal 未被消费/未起步；属复跑环境/时序问题，
  需按可重复性协议继续定位（不掩盖）。

## 2. 边界

- 未改判据/阈值；失败轮原件保留。
- cancel1 的 PASS 只证明本链路该轮接线；**运动取消行为仍未证**，不构成正式出口或真机许可。
- 后续复跑应在新目录，不删旧证据。

## 3. 文件

- `cancel{1,2,3}_console.out`、`raw1/2/3/`（probe.json、harness/gazebo/scan/bt 日志）。
## 4. warmup 诊断（T-18）

- 以 `SCAN_GOAL_WARMUP=3` 重跑两轮：goal 消费/运动成立，取消 ACK 均 `1:cancelled`。
- w1：`cancel_to_zero=0.0s`、**still_disp=0.5097m** → FAIL；
- w2：`cancel_to_zero=2.504s`、**still_disp=0.015m** → FAIL（>0.01m）。
- 判读：ACK/悬停接线成立，但 SCAN 停止链在取消后仍有 0.51/0.015 m 位移；
  取消行为仍 FAIL，不能以接线 PASS 代替。原件 `warmup_w1/w2.out`、`raw_w1/w2`。
- 修正方向（下一片，不本卡）：让 cancel 直接撤 SCAN 规划/跟踪输出或经 Safety 撤权，
  再按原 5s/0.01m 判据复跑；改判据须先裁。
