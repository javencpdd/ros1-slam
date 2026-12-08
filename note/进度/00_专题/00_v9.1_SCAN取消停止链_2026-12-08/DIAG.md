# SCAN 运动取消停止链定位（诊断报告，T-20261208-43）

- 卡：`.ai/tasks/T-20261208-43.md`｜负责人 `qoder`｜代次 1
- 基线：`be7b3345f6c4ba236540b029c954932cf2967722`（本报告提交前）
- 队列出处：`.ai/NON_LIO_QUEUE_2026-12-08.md` 第 2 项
- 结论性质：**诊断，不改行为、不改判据**；修正留给后继卡。全部读数只属仿真域。

## 0. 一句话结论

取消后位移的来源层是 **(c) SCAN 闭环控制器对取消前轨迹的继续执行**（主因，三跑均有 0.16–0.65 m 实际位移）；
**(a) 探针零速锁存与只看线速度**属读数伪影（放大读数）；**(b) 安全 mux 无责**（逐帧跟随源、无超时/切换/保持）。
另有两条放大因素：取消时桥自发的悬停目标会**回清自己的取消锁存**（自解除），且悬停点取自**漂移中的 LIO 位姿**；
探针的「运动前置」同样被 LIO 静止漂移（3 s ≈ 0.24–0.26 m）误触发——**三跑取消时 GT 位移均为 0**，不是严格意义的「运动中取消」。

## 1. 环境与代际

| 项 | 读数 |
|---|---|
| 容器 | `ros1-slam-sim`（用户 `ros1-slam`） |
| 安装代际 | `1c678d772ab7a6472a602e087012fbb2af22d041d66b1b61cd5c14792fe79b7a`（本文简称 1c678d77） |
| setup | 该代际 **`install/setup.bash`**（见下） |
| mux 源 | `scan_planner` ← `/scan_planner/cmd_vel`；输出 `/cmd_vel` @20 Hz |
| 限速 | `/v8/safety/speed_cap` 恒 **0.5**（cap 话题在，非 blind 0.1） |
| hold | `/lite3/supervisor/hold` 无发布者（本链 60_safety 只起 mux） |

**环境发现（与本卡结论相关的工具面问题）**：该代际 **devel 暂存缺 `navigation_safety/velocity_limit.py`**
（install 下有；`devel/lib/navigation_safety/` 只有 health_monitor/safe_cmd_vel_mux/safety_core_node），
`v_scan_bt.sh` 缺省 source devel 时 60_safety 必 `ModuleNotFoundError` 起不来（`raw_w1_fail_devel_missing_module/`）。
旧代际 `2d8b2700…` 同为该症状（`raw_w1_fail_gen2d8/`）。故本诊断改用**同代际 install setup** 复跑，未改任何源码/装配。

## 2. 三跑读数（判据原样：5 s 归零 / 0.01 m 停稳）

| 跑 | 判决 | cancel_to_zero | still_disp | GT@取消 | LIO 静漂(前 3 s) | 证据 |
|---|---|---|---|---|---|---|
| w1 | FAIL | 3.607 s | 0.0746 m | 0.000 m | 0.261 m | `raw_w1/`、`trace_w1.jsonl` |
| w2 | FAIL | 0.000 s | 0.1656 m | 0.000 m | 0.241 m | `raw_w2/`、`trace_w2.jsonl` |
| w3 | FAIL | 0.001 s | 0.6605 m | 0.000 m | 0.261 m | `raw_w3/`、`trace_w3.jsonl` |
| （附）w1 首跑 | FAIL | 0.001 s | 0.6609 m | — | — | `raw_w1_tracebug/`（记录器有 bug，判据不受影响） |
| 原 warmup w1/w2 | FAIL | 0.0 s / 2.504 s | 0.5097 m / 0.015 m | — | — | 旧证据 `evidence_scan_cancel/` |

三跑 FAIL 同族、量值随「取消落在轨迹哪一段」大幅漂移；原 warmup 两跑也落在此区间内。

## 3. 逐帧时间线（`analysis_timeline.txt`、`analysis_timeline_w3.txt`）

### w1（取消晚于起步 0.18 s）

- `/scan_planner/cmd_vel`：0 至 5.632 s → **0.30 m/s 从 5.651 持续到 9.29**（衰减到 0.24）→ 0。
- `/cmd_vel`（mux 出）：5.665–9.30 同步 0.30→0.24，9.403 起 0。
- cancel 5.830 s（cmd 已为非零）；**取消后仍按 0.3 m/s 执行约 3.46 s**。
- GT：取消时 0；+0.5 s 0.066；+1 s 0.131；+2 s 0.267；+3 s 0.387；+4 s 0.453；+5/6 s 0.453（停稳）。
- cancel 后 5 s |cmd| 积分 1.012 m vs GT 0.453 m（比值 0.45）。

### w2（取消与起步同刻，二次起步）

- cmd：0 至 5.837 → 0.16–0.21 m/s 到 7.15 → **0 至 10.45** → **10.55–10.99 再次 0.25–0.26 m/s**。
- GT：+0.5 s 0.044；+1 s 0.102；+2 s 0.160；+3/4 s 0.160；+5 s 0.167；+6 s 0.176（零指令后 3 s 仍蠕行 **+0.016 m**，与原 warmup 0.015 m 同量级）。
- 探针 stop 锁存在**起步前的零**（0.0 s），still 窗内包含整段真实行驶 → 0.1656 m。
- 5 s 积分 0.292 m vs GT 0.167 m（比值 0.57）。

### w3（原地旋转中取消）

- cancel 前 `vx=0.00, wz=1.00`（**原地旋转** 3.68–6.04 s）→ GT 不位移（取消时 GT=0）。
- cancel 5.903 s 后：`vx` 升到 0.26–0.30，`wz` 从 1.00 衰减到 0.10，**持续到 11.1 s 仍未归零**；GT +5 s 0.649 m、+6 s 0.678 m。
- 探针 stop 锁存在 `vx=0`（此时 wz=1.0）→ 0.001 s；still 窗即整段行驶 → 0.6605 m。
- 5 s 积分 1.395 m vs GT 0.649 m（比值 0.46）。

## 4. 三条候选逐条判定

### (a) 探针零速锁存 / 读数伪影 —— **确认（放大项，非位移来源）**

- w2、w3 的 `cancel_to_zero = 0.0/0.001 s` 锁在**起步前 `vx=0`**（w3 此时还在 `wz=1.0` 旋转），不是停车。
- 判据只看 `linear.x`（`|v|<=1e-3`），不盖角速度：w3 的「停」其实是原地 1.0 rad/s 旋转。
- 「取消前确有运动」用 `/LIO/odom_vehicle` 位移 >0.25 m；三跑取消时 GT 位移均为 0，而 LIO 静止漂移 0.24–0.26 m/3 s
  → **前置在真值意义上不成立**（w3 仅原地旋转也满足该条件）。
- 影响：原 warmup 的 0.5097/0.015 与本次 0.0746/0.1656/0.6605 只是同一失败在不同锁存相位下的读数，不能当运动取消的定量结论。

### (b) 安全 mux 源淘汰/切换/保持 —— **排除**

- `/cmd_vel` 与 `/scan_planner/cmd_vel` 逐帧同步（0.3→0 同刻、w2 二次起步同刻跟随）。
- 全程 `[M6]` 只有启动时一条 `NONE -> scan_planner`；无「源超时/淘汰」、无 HOLD；`speed_cap` 恒 0.5；无 hold 消息。
- mux 在取消后忠实转发 SCAN 的非零指令，不是指令来源，也不是停不下来的原因。

### (c) SCAN 取消后跟踪/重规划残留 —— **确认（主因）**

- 三跑取消后均继续出非零指令 1.3–5 s；w1 FSM 末态 `EXEC_TRAJ`（未回 WAIT_TARGET），w2 末尾 `REPLAN_TRAJ → EXEC_TRAJ`（二次起步）。
- 悬停目标（`scan_bt_bridge.on_cancel` 发 `/scan_planner/goal`）取 **LIO 当前位姿**：w1 (-0.286,-0.207)、w2 (0.028,-0.231)、w3 (-0.107,-0.244)——均偏离真值 0.23–0.35 m；SCAN 到点监视（LIO 距离 ≤0.20）在取消后 **0.5 s 即报 arrived**（dist 0.047/0.142/0.078），
  但**控制器仍继续执行旧轨迹数秒**——`arrived` 与「控制输出停止」不同步，悬停重规划（REPLAN_TRAJ 循环约 3 s）期间旧轨迹照跑。
- w2 在取消后 4.7 s 出现 `REPLAN_TRAJ → EXEC_TRAJ` 的**二次执行**（0.25 m/s 持续约 0.5 s，后被收尾截断）。

### (d) 附带确认：桥的「自解除」

`scan_bt_bridge.on_cancel` 把悬停目标发到 `goal_topic`（`/scan_planner/goal`），而桥自己也订阅该话题：
`on_goal` 把 `state['cancelled']=False`。三跑日志均显示取消后 **2 ms** 即 `SCAN goal observed: path status reset to E_PLAN_RUNNING`
（`raw_w*/bt.log` 第 27–28 行）——取消锁存被自己的悬停目标回清，取消后的 bspline/arrived 转发重新开放。
本三跑里取消后无新 bspline（每跑 bspline 计数=1），故它不是本次位移的直接来源，但属取消链的设计缺口，修正卡必须一并处理。

## 5. 归因结论

1. **位移来源层＝SCAN 规划/跟踪（c）**：取消只改了桥的转发与监视，没有撤销 SCAN 控制器正在执行的轨迹输出；mux 如实转发。
2. **读数放大＝(a)**：零速锁存与「运动前置」都被 LIO 漂移/只看 vx 误导；w3 甚至把原地旋转判成「停」。
3. **mux（b）无责**。
4. 取消的悬停点取自漂移 LIO，且桥自解除，使「取消后转去悬停」本身也会产生真实位移。

## 6. 修正卡建议（单变量；涉判据者须先裁）

1. **停止链（行为）**：取消时**立即撤销 SCAN 控制输出**。可选实现（需架构/授权裁定其一）：
   a. 经 Safety 撤权（mux 的 hold/estop 路径；hold 唯一发布者是 SUP，改动属授权边界）；
   b. 桥对取消期直接发布零速覆盖（会与控制器争写 `/scan_planner/cmd_vel`，需确认接口归属）；
   c. 用 SCAN 自身的停止接口（若有）——先查 `scan_planner` 是否提供 stop/cancel 服务。
2. **桥自解除（行为/小改）**：`on_cancel` 发悬停目标不得回清自己的 `cancelled` 锁存（如 `on_goal` 增加来源判别或改用独立话题）。
3. **判据语义（须主理人裁，属判据载体变更）**：
   - 「取消前确有运动」改用 GT 位移（或 LIO 稳定后再测）；
   - 「归零」判据纳入 `|wz|`（否则原地旋转被当停）。
   **未裁前不得改动 `scan_cancel_probe.py` 的判据常量与逻辑**（本卡只加旁路记录，默认关闭）。
4. **复跑**：修正后在真实运动前置（GT）下按原 **5 s / 0.01 m** 判据复跑，失败原件保留。

## 7. 本卡改动与自证

| 文件 | 改动 |
|---|---|
| `navigation/.../scan/verify/scan_cancel_trace.py` | 新增只读旁路记录器（JSONL；`SCAN_CANCEL_TRACE` 环境变量启用，默认关闭；ASCII 转义） |
| `navigation/.../scan/verify/scan_cancel_probe.py` | 只加旁路记录调用（goal/cancel/ack/verdict 与各回调）；**判据常量与判定路径未动** |
| `navigation/.../scan/verify/test_scan_cancel_trace.py` | 5 例：JSONL 行格式、close 后 no-op、from_env 开关、判据阈值 AST 守护 |

自证读数：
- `python3 -m unittest test_scan_cancel_trace` → **5 tests OK**；
- `v_py_static.sh` 三件 → `PY STATIC OK（被检件数=3）`；
- 旁路默认关闭时探针行为与旧版一致（仅多一次 `from_env` 空返回）。

## 8. 证据清单

- `w1_console.out`、`w2_console.out`、`w3_console.out`：harness 全量控制台（含 probe.json 行）。
- `raw_w1/`、`raw_w2/`、`raw_w3/`：每跑 gazebo/mapping/mux/bt/scan/roscore 日志 + `probe.json` + `probe.err`（空）+ `fsm_transitions.log`。
- `trace_w1.jsonl`、`trace_w2.jsonl`、`trace_w3.jsonl`：逐帧（/cmd_vel、/scan_planner/cmd_vel、/LIO/odom_vehicle、/sim/odom_gt、/v8/bt/status、speed_cap、hold、/rosout 关键行、cancel/ack/verdict）。
- `analysis_timeline.txt`（w1+w2）、`analysis_timeline_w3.txt`：逐帧压缩与 GT 对齐。
- `raw_w1_fail_gen2d8/`、`raw_w1_fail_devel_missing_module/`：两次环境失败原件（代际/暂存问题，判 INVALID 不并入读数）。
- `raw_w1_tracebug/`、`trace_w1_tracebug.jsonl`：记录器 `Twist.header` 缺陷轮原件（判据不受影响）。
- 注：`trace_w2.jsonl` 有 1 行含非 UTF-8 字节（rosout 消息原样字节）；读取时请 `errors='replace'`。此后记录器已改为 ASCII 转义（`ensure_ascii=True`）。

## 9. 边界

- 只属仿真域；LIO 发散未动、未调参；未改任何判据/阈值/门禁件；失败原件全部保留。
- 环境观察（非本卡改动）：诊断期间 `r4c-run` 容器内仍有 3 个陈旧 `roslaunch`（旧会话遗留），旧证据 `evidence_scan_obs/run8_diag/scan.log` 被其缓冲输出追加 4 行；本卡未动、未暂存该文件，也未杀那些进程（属他卡现场）。
- 本报告不构成运动取消 PASS 或正式出口；取消行为仍为 **FAIL**。