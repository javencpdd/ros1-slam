# L1 独立复核报告 · R4-01C-C4 运动中取消增量（T-20261207-05）

- 被审提交：`0f48166aa8d4caca8c7bff0d24edd540003399c7`（2026-12-07 03:10:08 +0800，main 顶端，工作树对受审路径干净）
- 复核方：独立 L1（qoder session，只读代码/产物，不改动）
- 环境：容器 `r4c-run`（宿主仓库挂载 /opt/ros1-slam，LIBGL_ALWAYS_SOFTWARE=1），产物同 build key `eb60a068…`
- 结论：**PASS（含一次规程内重试；两轮均入档）**

## 1. 判决器收紧核验（scripts/verify/m2_loop_case.py case_cancel）

逐项实现核验（对照 diff 全文）：
- 局部 ACK＝`/v8/local/status` JSON `reason=="E_LOCAL_CANCELLED"`（不再子串匹配），`ack_latency=cancel→ACK ≤2 s`；BT `cancelled` 仅佐证。
- ACK 后 ≤1 s GT 速度归零：取 [ack−0.05, ack+10] 内最后一帧 v>1e-3 的时刻 stop，要求 stop≤ack+1.0。
- 停稳 5 s：gmoved(gt, stop, stop+5) ≤0.01。
- ACK 起完整 10 s：`/cmd_vel` 窗口 [ack, ack+10] 非零数==0 **且** 采样 ≥50，并要求记录覆盖到 cancel+10.5 s（`window_10s`），缺窗判负。
- 重放：事件落在 (cancel, cancel+10]，`stamp ≥ cancel`（新时间戳，trigger 已输出 `goal.header.stamp.to_sec()`），重放期位移 ≤1e-6。
- 合法新任务：goal_task `mission_id≥9` 且 t_new ≥ cancel+10；gmoved(t_new, t_new+40) >0.15。
- 失败闭合（用首轮 raw 做突变实测）：删重放事件→`replay_event_in_window=false`；删全部 ACK 行→`cancel_ack/ack_le_2s/…=false`；截断至 cancel+8 s→`zero_cmd_10s_after_ack=false`、`new_task_after_window=false`。均判负，符合要求。

## 2. 全新复跑（正式安装产物 + 正式运行器，容器内 /tmp/l1_c4_fresh{,2}）

### 第 1 轮（attempt 1，判 FAIL，11/13）
- 读数：cancel=15.250，ACK=15.327，时延 0.077 s；stop=15.387（ACK+0.06 s）；GT 1 s 内归零、5 s 停稳均通过。
- 失败项：`zero_cmd_10s_after_ack=false`（10 s 窗 200 采样中 **1** 个非零：sim 15.367、vx=0.4685，即 ACK 前最后一帧运动命令的 ZOH 尾样，ACK+0.040 s）；`new_task_accepted=false`（新任务 26.647 后 40 s 仅 0.1464 m；watch `E_NEW_TASK_NO_MOTION`）。
- 根因特征：Safety 全程看门狗性 HOLD 抖动（11.2/12.5/13.4/15.8 s），新任务后 27.467 s 终态 `HOLD|hold:E_SAFETY_PERMIT_EXPIRED`→`E_SAFETY_NO_PERMIT` 持续至记录末，许可未再授予→载体仅挪 0.1464 m。属已登记的「起步期 Safety output 看门狗瞬态」类，按规程执行 1 次重试。
- 注：该轮亦暴露收紧判据的边界严格性——ACK 边界的单帧在途 `/cmd_vel` 即判负，口径严格且非漏判。

### 第 2 轮（attempt 2，判 PASS，13/13）
- 事件：cancel_sent 14.952；old_goal_replayed 16.352（mission 2，stamp=16.352）。
- 本人从 raw.jsonl 独立复算（与 result.json 逐项一致）：ACK(E_LOCAL_CANCELLED) 15.015，时延 **0.063 s ≤2 s**；GT 最后运动帧 15.015（ACK 同帧，Δ=0.0 s ≤1 s）；停稳 5 s 位移 0.0 ≤1 cm；[ACK,ACK+10] `/cmd_vel` **201 采样 / 0 非零**；记录覆盖至 sim 30.595 ≥ cancel+10.5；重放于窗内 1.4 s、新时间戳 16.352≥14.952、重放期位移 0.0；新任务 t=26.795（=cancel+11.843 ≥+10 s）后 40 s 起步 **0.3774 m >0.15**（watch 0.209 m 先行佐证）；末 `/cmd_vel` 0，非零命令仅在 Safety ACTIVE（outside_active=0）；Safety stop 证据在；GT 末态 (4.5224, 2.4965)。

## 3. 既有记录保留

- 原 R4-01C 四工况证据在案：`evidence_runs/{normal_r1,obstacle_r1,locloss_r1,cancel_r1,repeatability}/` 均 git 跟踪（HEAD 树实查）；README §3 结果表、§3.1 失败尝试（GZ 落稳超时、目录复用崩溃、取消窗重叠、看门狗瞬态），§4 原始记录持久位、§4.1 C4 增量描述完整保留；原 L1 报告 `L1_REPORT_02f68569.md` 在案。
- 本次提交仅在 README 追加 §4.1（+6 行），未改写历史结论。

## 4. 提交范围核验（git show --stat）

22 个文件，全部在授权面内：`scripts/verify/m2_loop_case.py`(+113/−26)、`scripts/verify/m2_cancel_trigger.py`(+1/−1，补 stamp)、`scripts/verify/m2_loop_runner.sh`(+2/−1，sleep 24 墙钟≈12 s 仿真满窗)、note 证据目录 `evidence_c4/cancel_r1/*`（含 raw.jsonl.gz 537 KB）与 README。无越界。

## 5. 异常与备注

1. 首轮 FAIL 系看门狗瞬态＋ACK 边界单帧在途命令叠加；二轮 PASS 为规程限次重试内结果，两轮读数均如实入档（本轮复跑产物在容器 /tmp，未落仓）。
2. 收紧判据对 ACK 边界极严格（单帧 ZOH 尾样即判负）——判负方向正确；若后续希望容忍 ≤1 帧 ZOH 尾样需另立口径裁定，不属本次 L1 可改。
3. 交付证据链建议开发侧将二轮产物按既有 gz 规程补入 evidence_c4（L1 不代写）。
