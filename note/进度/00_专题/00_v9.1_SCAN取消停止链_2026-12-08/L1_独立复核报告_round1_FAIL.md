# T-20261208-43 L1 独立复核报告（SCAN 取消停止链定位）

> 复核单元：`qoder-l1-t43`；会话 `l1-t43-20261208`；复核者 `qoder`（非施工者，只读复核）。
> 被审提交：`4790ddf1f239dcbd3895ab2848d979488c599f33`（2026-12-08 12:21:52 +0800）。
> 基线父：`be7b3345f6c4ba236540b029c954932cf2967722`。
> 复核日期：2026-12-08 CST。
> 临时目录：`/tmp/l1_t43/`（recompute.py、wallclock.py、segments.py、mux_follow.py、l1_analysis.py、l1_detail.py、trace_l1.jsonl、raw_l1/ 等）。
> 唯一写入（仓内）：本报告文件。其余全部只读；未 `git add/commit/push`，未改判据/阈值。
> 所有读数由本次复核本人命令产生，未照抄施工日志；与施工结论不一致处逐条订正。

## 总评 —— FAIL

判据：复跑未按预期复现 FAIL（复跑 = **PASS**，环境有效，非 INVALID），按复核规则总评 FAIL/INVALID；
另有三处实质订正（(d) 的 bspline 前提、w2「蠕行」归因、w1 时间线缺段）与两处证据件瑕疵（w1/w2 trace 缺 wz 字段、记录器并发写损坏）。
主因判定 (c)＋放大项 (a)＋mux 无责 (b) 的**方向在本复核中被支持，并在复跑中行为性复现**（取消后仍出非零指令、GT 实际位移 0.277 m）；
但卡片按验收「独立 L1 PASS」不能在接受状态下关闭。

---

## 1. 起始状态与提交范围 —— PASS

- HEAD = `4790ddf1f239dcbd3895ab2848d979488c599f33`；`git rev-parse 4790ddf1^` = `be7b3345f6c4ba236540b029c954932cf2967722`（父子成立）。
- `git show --stat --name-status 4790ddf1`：**70 files changed, 28736 insertions(+)**, 0 deletions。
  逐项核对：1 个 M（`scan_cancel_probe.py`，+36 行）＋ 2 个 A（`scan_cancel_trace.py`、`test_scan_cancel_trace.py`）＋ 67 个证据文件
  （全部位于 `note/进度/00_专题/00_v9.1_SCAN取消停止链_2026-12-08/`）。**无白名单外文件**。
- 工作树仅 1 处与卡无关的未暂存改动（见 §7）。
- `origin/main` = `5b84bc33dd57ec78aa87e98c37bdc0a012b0da71`；本地领先 **10** 个提交；被审提交不在任何远端分支（未 push）。

## 2. 判据件 diff 与门禁 —— PASS（附 1 条环境注）

`git diff be7b3345..4790ddf1 -- .../scan_cancel_probe.py`：**仅新增旁路记录调用**（goal/cancel/ack/verdict 与各回调 trace.record）；
判据常量在 diff 中只以上下文出现：MOVE_MIN=0.25 / STOP_DEADLINE=5.0 / STILL_WINDOW=5.0 / STILL_TOL=0.01 / V_EPS=1e-3 未变；
判定路径 `ok = (stop_at - t_cancel <= STOP_DEADLINE) and max_disp <= STILL_TOL` 未变；话题/Exit 码未变；记录器默认关闭（`from_env` 空返回）。
`scan_cancel_trace.py` 为新增只读订阅记录器；`test_scan_cancel_trace.py` 含 AST 阈值守护。

门禁实测（容器 `ros1-slam-sim`，用户 ros1-slam，容器内 `/opt/ros1-slam/navigation` 与仓同步，三文件 sha256 与仓一致）：
- `python3 -m unittest test_scan_cancel_trace` → **Ran 5 tests … OK**（仅 ResourceWarning）。
- `bash scripts/verify/v_py_static.sh` 三件 → **PY STATIC OK（被检件数=3）**。
  注：容器内 `navigation/` 为只读挂载，`py_compile` 建 `__pycache__` 报 `OSError: [Errno 30] Read-only file system`（环境现象，非代码缺陷）；
  本次以 `PYTHONPYCACHEPREFIX=/tmp/l1_t43_pyc` 重定向后通过。施工者所称 OK 可复现，但复现须绕开该只读挂载。

## 3. 三跑读数独立复算 —— PASS（附 4 条订正）

以 trace 的 `wall` 字段（与探针 `time.monotonic()` 同钟）复算；ROS 仿真钟/wall 速率实测 **0.450–0.456**（三跑一致），
故与探针同口径必须用 wall，用 ROS `t` 会得到约 0.45 倍的时长。

| 跑 | cancel(wall) | /cmd_vel 首次零 | cancel_to_zero（复算/probe） | 取消后 /scan_planner 非零 | GT@取消(相对起点) | 复算 still_disp（probe） | LIO@取消 |
|---|---|---|---|---|---|---|---|
| w1 | +5.830 | +9.403 | 3.574 / **3.607** | 5.651–9.309（3.48 s）；另 13.408–14.636 二段 −0.26~−0.30 | 0.0209 m | 0.0835（**0.0746**） | 0.2635 |
| w2 | +5.835 | +5.837（此前 vx=0） | 0.002 / **0.0** | 5.881–7.198（1.32 s）；10.537–11.034 二段 0.25–0.26 | 0.0000 m | 0.1696（**0.1656**） | 0.2544 |
| w3 | +5.903 | +6.012（此前 vx=0,wz=1.0） | 0.109 / **0.001** | 6.062–11.113+（≥5.2 s 连续）vx 0.26→0.30、wz 1.0→~0 | 0.0000 m | 0.6692（**0.6605**） | 0.2569 |

- GT 时序（相对取消点）：w1 +0.5/1/2/3/4/+6 s = 0.066/0.131/0.267/0.387/0.453/0.453 m；w2 = 0.044/0.102/0.160/0.160/0.167/0.176；
  w3 = 0.033/0.105/0.242/0.380/0.512/0.649/0.678 — 与 DIAG 表列及 analysis_timeline*.txt 一致。
- `[M6]`：trace 每跑 1 条（启动 `NONE -> scan_planner`）；mux.log 另有 1 条启动 `INIT -> NONE`；取消后无切换/淘汰/HOLD。
- `speed_cap`：三跑采样 29/22/22 条全部 =0.5；`hold` 消息 0 条。
- mux 逐帧跟随：每条 `/cmd_vel` 均能在 ≤60 ms 内配对到源（中位 2–5 ms；w1 92/132 完全相等、w2 82/99、w3 63/100，其余为 100 Hz 源在 20 Hz 出端的抽样别名差）；无独立运动。

订正/备注：
1. **w1 trace 缺 wz 字段**：`/cmd_vel` 132 行、`/scan_planner/cmd_vel` 662 行**全部无 wz**；w2 同样（99/498 全无）；w3 全部有（100/505）。
   说明 w1/w2 出自记录器的**前一版本**（提交版 cmd_cb 已记 wz）。不影响 vx 判定，但「逐帧证据与提交代码一致」不成立，DIAG 未披露。
2. **trace_w2 有 2 行损坏**（第 735 行碎片 `12853396387816515}`＋第 736 行非 UTF-8 前缀），DIAG 披露 1 行非 UTF-8 属实但不全；
   本次复跑 trace 亦出现 1 行 NUL 前缀损坏 —— 记录器多订阅线程对同一文件句柄直写、无锁，属并发写缺陷（不影响探针判定）。
3. **w1 DIAG 正文时间线漏掉二段指令**：wall 13.408–14.636（取消 +7.6~8.8 s）出现 vx −0.26~−0.30 的二段非零（analysis_timeline.txt 第 18–28 行已列出）；
   w1 的 still_disp=0.0746 正是该二段在停稳窗内造成的（still 窗 9.6–14.6）。DIAG §3 w1 只写到「→0」为止，§4(c) 仅以「FSM 末态 EXEC_TRAJ」间接带过。
4. **w2「零指令后 3 s 仍蠕行 +0.016 m」归因错误**：GT 在 wall 9.54–10.54（整 1 s 零指令段）严格静止于 (−0.092,0.131)；
   +0.016 m（0.1599→0.1761）发生在 wall 10.575–11.032，恰为**二段被指令执行**（0.25–0.26 m/s）期间，不是零指令蠕行。
   另：「5 s |cmd| 积分 vs GT 比值 0.45/0.57/0.46」是用 wall 积分对比仿真位移，比值≈实测时钟速率 0.450–0.456，不能当跟踪效率读数。

## 4. (a)/(b)/(c)/(d) 判定复核

### (a) 探针零速锁存/只看 vx —— PASS（读数伪影确认；沿用 §3 订正 4）
w2/w3 的 cancel_to_zero=0.0/0.001 s 锁存于**取消前缓存的 vx=0**：w3 取消前最后一条 `/cmd_vel` 为 vx=0.0、**wz=1.0000**（原地旋转中）；
判据只读 `linear.x`，不盖角速度。运动前置用 LIO 位移 >0.25：三跑取消时 LIO 位移 0.2635/0.2544/0.2569，GT@取消 0.0209/0/0 m
（w1 非严格 0，DIAG「均为 0」略绝对）——前置在真值意义上全部由 LIO 静止漂移满足（漂移 0.241–0.261 m/3 wall s 与 DIAG 一致）。

### (b) 安全 mux 无责 —— PASS
逐帧跟随（见 §3）；`[M6]` 仅启动；无源超时/淘汰/HOLD；`speed_cap` 恒 0.5；hold 无消息。mux 忠实转发 SCAN 的非零指令，不是来源。

### (c) SCAN 取消后跟踪/重规划残留 —— PASS（主因成立；另见 (d) 订正）
三跑取消后 `/scan_planner/cmd_vel` 持续非零 1.3–5.2 s（w1 3.48 s＋二段、w2 1.32 s＋二段 0.5 s、w3 ≥5.2 s），mux 同步，GT 随动（w1 +0.45 m、w2 +0.17 m、w3 +0.68 m）；
悬停目标取漂移 LIO：w1 (−0.286,−0.207)、w2 (0.028,−0.231)、w3 (−0.107,−0.244)（scan.log「goal received at」逐条核对一致），偏离 GT 0.23–0.37 m；
到点监视取消后 0.51/0.52/0.56 s 即报 arrived（dist 0.047/0.142/0.078，scan.log 原文），而控制输出未停 —— 「arrived ≠ 停指令」成立；
w1/w2/w3 fsm_transitions.log 末态均见 `REPLAN_TRAJ -> EXEC_TRAJ`（w1 末态 EXEC_TRAJ），w2 二段 0.25 m/s 约 0.5 s 与 DIAG 一致。

### (d) 桥「自解除」—— 机制 PASS，结论句 **FAIL（前提错误）**
- 机制成立：`scan_bt_bridge.on_goal` 置 `cancelled=False`（源码 L158–163），`on_cancel` 把悬停目标发回同一 `goal_topic`（L184–198）；
  三跑 bt.log 第 27→28 行「SCAN cancel observed」→「SCAN goal observed」时间差 1.8/2.0/3.3 ms；且取消后第 30 行「SCAN arrival=True」
  被重新转发（若 `cancelled` 仍为 True，`on_arrived` 会拦截）——自解除对转发门的作用被实证。
- **但**「本三跑里取消后无新 bspline（每跑 bspline 计数=1），故它不是本次位移的直接来源」**不成立**：
  `raw_w*/scan.log` 均有 `[closed_loop_controller] received bspline traj_id=2`，分别在 ROS 18.346 / 18.824 / 20.352
  （取消 17.510 / 18.201 / 18.180，即取消后 +0.84 / +0.62 / +2.17 s），时长 2.310 / 1.009 / 2.231 s——悬停重规划轨迹确实生成并被控制器执行；
  bt.log 只有一条「bspline -> /global_path」是桥用 `loginfo_throttle(5.0)` 压制了第二条日志（墙钟间隔 4.3–6.1 s 处于节流窗），**不是没有转发**。
  因此 (d) 不是纯设计缺口：悬停重规划轨迹（traj2）与旧轨迹续跑共同构成取消后位移；「自解除」改变的是桥侧到达/路径转发门，不是 FSM 重规划本身（重规划由悬停 goal 触发，与桥锁存无涉）——修正卡须把「取消→悬停重规划→新轨迹执行」整链纳入，而不是只修锁存。

## 5. 独立复跑（安装代际 1c678d77 install） —— 结果 PASS（与预期 FAIL 不符 → 总评 FAIL）

- 起前核对：11313/11345 监听均 0；无陈旧进程；无 `/tmp/lite3_scan_bt.lock`。代际取 `ls -dt` 最新 = `1c678d77…`，setup 用其 **install/setup.bash**（bt.log 的 tree 路径实证）。
- 判决：`{"verdict": "PASS", "cancel_to_zero_s": 2.004, "still_disp_m": 0.0, "cancel_ack": "1:cancelled", "bt_outcome": "cancelled"}`。
- 本跑时间线（自产 trace `/tmp/l1_t43/trace_l1.jsonl`，1372 行）：
  - goal wall+3.254（t=16.409）→ 指令起步 wall+3.485（wz=1.0 旋转起步）→ vx 升至 0.30；
  - cancel wall+8.861（t=18.955），取消时 **vx=0.300, wz=0.170**，GT=(−0.031,0.192)（距起点 **0.195 m**，为真运动取消）；
  - 取消后 SCAN 继续执行 vx=0.30 至 wall≈10.86（**2.0 s 残留**），GT 由 0.195 推进到 (−0.079,0.465)（**取消后 +0.277 m**）；
  - wall 10.86 控制器转入 vx=0、**wz=1.0 原地旋转**；探针在此锁存「零速」（只看 vx）→ cancel_to_zero=2.004 s；
  - 其后 5 s 停稳窗 GT 恒定 0.4716→0.4716（**0.0 m**）→ PASS。悬停 goal (−0.124,0.254)@18.958、arrived dist=0.113@19.525、traj2(1.728 s)@19.851、FSM 末态 EXEC_TRAJ。
- teardown 净：残留进程空、11313/11345 已释放、锁已删。
- 结论：本跑环境有效（非 INVALID），判决 PASS。**行为面仍复现 (c)**（取消后非零指令 2.0 s、GT 实际位移 0.275 m），且 PASS 恰由 (a) 的盲点造成
  （vx=0 锁存在 wz=1.0 旋转上、停稳窗只看平移）。按复核规则「复跑出现 PASS 或 INVALID ⇒ 总评 FAIL/INVALID」，总评不能 PASS；
  该 PASS 同时反证判据语义缺陷（原 warmup 的 0.5097/0.015 亦可能落在不同相位/二段），修正卡与判据裁定须以此为输入。

## 6. 失败原件与边界 —— PASS

- `raw_w1_fail_gen2d8/`、`raw_w1_fail_devel_missing_module/`：两跑均 INVALID（`/cmd_vel 未就绪`，60_safety 起不来），原件保留、未混入判定；
  环境事实复核属实：1c678d77 的 `devel/lib/navigation_safety/` 只有 health_monitor/safe_cmd_vel_mux/safety_core_node，缺 `velocity_limit.py`；
  同代际 `install/lib/navigation_safety/` 有 `velocity_limit.py`——故用 install setup 复跑不改任何源码/装配，合规。
- `raw_w1_tracebug/`＋`trace_w1_tracebug.jsonl`：FAIL 0.001/0.6609；probe.err 原文 `AttributeError: 'Twist' object has no attribute 'header'` 等记录器缺陷，
  与提交版记录器行为不同；DIAG 以「记录器 bug 轮」单列，未混入三跑读数（表格列为「附」），处理合规。
- DIAG §9 明确「本报告不构成运动取消 PASS 或正式出口；取消行为仍为 FAIL」——在位。
- 提交未 push、origin/main 未推进（见 §1）。

## 7. 干扰项（未暂存 scan.log） —— 处理建议

`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_scan_obs/run8_diag/scan.log` 工作树未暂存追加 **4 行**：
`git show 4790ddf1 --name-only | grep run8_diag` = 0（**不在被审提交内**）；`git diff` 显示 4 行 append，内容为 arrival monitor 启动/goal received，
时间戳 1796678619–1796678634 全部**早于**文件既有末行 1796678717——与「陈旧 roslaunch 缓冲晚刷」一致（施工者说法属实）。
建议：本卡不处理、不暂存、不提交；由 R5-01 run8_diag 的属主卡自行决定（`git restore` 或补登记），避免把他人证据面改动混入本卡。

## 8. 订正与整改清单（给施工者/后继修正卡）

1. DIAG §4(d)：删改「取消后无新 bspline / 每跑 bspline 计数=1 / 不是直接来源」；改为「traj_id=2 悬停重规划轨迹在取消后被生成并执行（+0.62~+2.17 s），bt.log 单条是 5 s 日志节流所致」；位移链包含旧轨迹续跑＋悬停轨迹执行。
2. DIAG w2「零指令后 3 s 仍蠕行 +0.016 m」改为「第二段被指令执行期位移」。
3. DIAG §3 w1 补二段（wall 13.4–14.6，vx −0.26~−0.30），说明 still_disp 的来源；「积分 vs GT」比值注明时钟混用，不可作跟踪效率。
4. 记录器加写锁/单线程写；重新生成或声明 w1/w2 trace 出自旧版（无 wz）、w2 损坏 2 行；复跑 trace 亦出现 1 行 NUL 损坏。
5. 判据语义（须主理人裁）：vx-only 归零盲区与「停稳窗在锁存后才开始」使 PASS 可被原地旋转/相位遮挡——本次复跑即为实例；建议沿用 DIAG §6 第 3 条方向（|wz| 纳入归零、运动前置改 GT）。
6. 修正卡复跑要求：≥2 跑且覆盖不同取消相位（含真运动取消）；本复跑取消时 GT 0.195 m、残留 2.0 s/0.275 m，是比原三跑更接近「运动取消」的样态。

## 9. 本次实际运行命令清单（摘要）

```
git show --stat --name-status 4790ddf1 ; git diff be7b3345..4790ddf1 -- .../scan_cancel_probe.py
git rev-parse HEAD/4790ddf1^/origin/main ; git rev-list --count origin/main..main ; git branch -r --contains 4790ddf1
docker exec ros1-slam-sim: sha256sum 三件比对；python3 -m unittest test_scan_cancel_trace -v   → 5 tests OK
docker exec ros1-slam-sim: PYTHONPYCACHEPREFIX=/tmp/l1_t43_pyc bash scripts/verify/v_py_static.sh 三件 → PY STATIC OK(3)
python3 /tmp/l1_t43/{recompute,wallclock,segments,mux_follow,rosout_check,badlines,l1_analysis,l1_detail}.py（trace 逐帧复算）
docker exec ros1-slam-sim（复跑，起前 ss 确认 11313/11345=0）:
  GEN=$(ls -dt .../x86_sim/x86_64/*/|head -1); SCAN_WS_SETUP=${GEN}install/setup.bash
  SCAN_BT_PROBE=.../scan_cancel_probe.py SCAN_GOAL_WARMUP=3 SCAN_CANCEL_TRACE=/tmp/l1_t43/trace_l1.jsonl SCAN_BT_RUN=/tmp/l1_t43/raw_l1
  cd /opt/ros1-slam && timeout 300 bash .../v_scan_bt.sh     → PASS 2.004 / 0.0
docker exec ros1-slam-sim: 复跑后 ss 11313/11345=0、pgrep 空、锁已删（teardown 净）
```

---

边界：本报告只属本次只读复核；复跑只属仿真域；未改任何判据/阈值/门禁件，未改任何仓内文件（除本报告）。