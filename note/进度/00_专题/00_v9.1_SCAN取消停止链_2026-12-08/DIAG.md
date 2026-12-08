# SCAN 运动取消停止链定位（诊断报告，T-20261208-43）

- 卡：`.ai/tasks/T-20261208-43.md`｜负责人 `qoder`｜代次 1
- 首版提交：`4790ddf1f239dcbd3895ab2848d979488c599f33`（首版全文见 git 历史）；本版按 L1 首轮与二轮 FAIL 订正（见 §10，订正 D1–D14）
- 队列出处：`.ai/NON_LIO_QUEUE_2026-12-08.md` 第 2 项
- 结论性质：**诊断，不改行为、不改判据**；修正留给后继卡。全部读数只属仿真域。

## 0. 一句话结论

取消后位移来自 **SCAN 层（c）**：取消时控制器先跑完旧轨迹，随后执行**悬停重规划产生的新轨迹 `traj_id=2`**（三跑取消后 +0.62~+2.17 s 均收到），目标点是**漂移中的 LIO 位姿**（偏离真值 0.23–0.37 m）→ 真实位移 0.17–0.68 m。
**(a) 探针读数盲点**放大读数并被 L1 复跑证实可**假 PASS**（只看 `vx`、只看平移窗）；**(b) 安全 mux 无责**。
桥的悬停目标会**回清自身取消锁存**（`on_goal` 置 `cancelled=False`，取消后 1.8–3.3 ms），恢复 status/arrived/global_path 的 BT 面转发——**(d) 属取消链设计缺口，但不是运动的直接通路**：SCAN 控制器直接订阅 `/planning/bspline`，执行不经桥。
另：探针「运动前置」用 LIO 位移，静止漂移 0.24–0.26 m/3 s 即可满足；三跑取消时 GT 位移 0–0.02 m，不是严格意义的「运动中取消」（L1 复跑取消时 GT 已有 0.195 m，属真运动，但被 (a) 判成 PASS）。

## 1. 环境与代际

| 项 | 读数 |
|---|---|
| 容器 | `ros1-slam-sim`（用户 `ros1-slam`） |
| 安装代际 | `1c678d772ab7a6472a602e087012fbb2af22d041d66b1b61cd5c14792fe79b7a`（简称 1c678d77） |
| setup | 该代际 **`install/setup.bash`**（见下） |
| mux 源 | `scan_planner` ← `/scan_planner/cmd_vel`；输出 `/cmd_vel` @20 Hz |
| 限速 | `/v8/safety/speed_cap` 恒 **0.5**（cap 话题在，非 blind 0.1） |
| hold | `/lite3/supervisor/hold` 无发布者（本链 60_safety 只起 mux） |

**环境发现**：该代际 **devel 暂存缺 `navigation_safety/velocity_limit.py`**（install 下有），缺省 source devel 时 60_safety 必
`ModuleNotFoundError`（`raw_w1_fail_devel_missing_module/`；旧代际 `2d8b2700…` 同症状，`raw_w1_fail_gen2d8/`）。
本诊断改用**同代际 install setup**，未改任何源码/装配。

## 2. 读数汇总（判据原样：5 s 归零 / 0.01 m 停稳）

| 跑 | 判决 | cancel_to_zero | still_disp | GT@取消 | LIO 位移(前 3 s，MOVE_MIN 触发口径) | 证据 |
|---|---|---|---|---|---|---|
| w1 | FAIL | 3.607 s | 0.0746 m | 0.021 m | 0.263 m | `raw_w1/`、`trace_w1.jsonl` |
| w2 | FAIL | 0.000 s | 0.1656 m | 0.000 m | 0.254 m | `raw_w2/`、`trace_w2.jsonl` |
| w3 | FAIL | 0.001 s | 0.6605 m | 0.000 m | 0.257 m | `raw_w3/`、`trace_w3.jsonl` |
| （附）w1 首跑 | FAIL | 0.001 s | 0.6609 m | — | — | `raw_w1_tracebug/`（记录器 `Twist.header` 缺陷轮） |
| （附）L1 复跑 | **PASS**（假） | 2.004 s | 0.000 m | **0.195 m（真运动）** | — | `l1_rerun/` |
| 原 warmup w1/w2 | FAIL | 0.0 s / 2.504 s | 0.5097 m / 0.015 m | — | — | 旧证据 `evidence_scan_cancel/` |

三跑 FAIL 同族、量值随「取消落在轨迹哪一段」大幅漂移。**L1 复跑的 PASS 不能当取消行为成立**：取消后 GT 仍走 0.277 m，
且锁存发生在 `wz=1.0` 的原地旋转上——见 §10。

## 3. 逐帧时间线（`analysis_timeline.txt`、`analysis_timeline_w3.txt`）

### w1（取消晚于起步 0.18 s；**两段**非零指令）

- `/scan_planner/cmd_vel`：0 至 5.632 s → **0.30 m/s 从 5.651 持续到 9.29**（衰减到 0.24）→ 9.309–13.389 为零 →
  **13.408–14.636 第二段负向指令**（−0.29/−0.30 与 0 交替）→ 收尾。
- `/cmd_vel`（mux 出）：逐帧同步（5.665–9.30 为 0.30→0.24；13.4 起同负向段）。
- cancel 5.830 s；第一段在取消后仍执行 3.46 s；第二段落在 still 窗内。
- GT：取消时 0.021 m；+1 s 0.131；+2 s 0.267；+3 s 0.387；+4 s 0.453；13.4 s 起再次移动，14.6 s 0.489；
  **still 窗（9.64–14.64）内最大位移 0.0835 m → 判决 0.0746 m 的真正来源是第二段**（订正 D1）。

### w2（取消与起步同刻，二次执行）

- cmd：0 至 5.837 → 0.16–0.21 m/s 到 7.15 → **0 至 10.45** → **10.55–11.03 第二段 0.25–0.26 m/s**。
- GT：+0.5 s 0.044；+1 s 0.102；+2 s 0.160；+3/4 s 0.160（**零指令段 GT 严格静止**）；+5 s 0.167；+6 s 0.176
  ——0.016 m 的增量发生在**第二段执行期**（10.54–11.03），不是零指令后的自行蠕行（订正 D2）。
- 探针 stop 锁存在**起步前的零**（0.0 s），still 窗包含第一段行驶、静止段与第二段起步 → 0.1656 m。

### w3（原地旋转中取消，`wz` 有记录）

- cancel 前 `vx=0.00, wz=1.00`（**原地旋转** 3.68–6.04 s）→ GT 不位移。
- cancel 5.903 s 后：`vx` 升到 0.26–0.30，`wz` 从 1.00 衰减到约 0.10，**持续到 11.1 s 仍未归零**；GT +5 s 0.649 m、+6 s 0.678 m。
- 探针 stop 锁存在 `vx=0`（此时 wz=1.0）→ 0.001 s；still 窗即整段行驶 → 0.6605 m。

### 指令积分与仿真钟（订正 D3）

首版「积分 vs GT 比值 0.45/0.57/0.46」是**钟混用伪影**（本沙箱仿真钟/wall 速率约 0.45）。
按仿真钟折算：w1 1.012×0.45≈0.46 vs GT 0.453；w3 1.395×0.45≈0.63 vs GT 0.649——基本跟随；
w2 0.292×0.45≈0.13 vs 0.167（两段零指令与旋转占比不同）。该比值**不作跟踪效率判据**。

## 4. 候选逐条判定

### (a) 探针零速锁存 / 只看 vx —— **确认（放大项，且可致假 PASS）**

- w2、w3 的 `cancel_to_zero=0.0/0.001 s` 锁在**起步前 `vx=0`**（w3 此时 `wz=1.0000` 旋转），不是停车。
- 判据只看 `linear.x`（`|v|<=1e-3`），不盖角速度；L1 复跑里锁存时 `cmd=(0.0,1.0)`，仍然判「归零」。
- 「取消前确有运动」用 `/LIO/odom_vehicle` 位移 >0.25 m；三跑取消时 **GT 0–0.02 m**，LIO 静漂 0.25–0.26 m 即可满足。
- **L1 复跑（GT 真运动 0.195 m）以 PASS 收场**：取消后 GT 再走 0.277 m，但锁存后转原地旋转、still 窗只看平移 ⇒ 假 PASS。
  这说明**现行判据语义本身不健全**，属需裁事项（§6-3）。

### (b) 安全 mux 源淘汰/切换/保持 —— **排除**

- `/cmd_vel` 与 `/scan_planner/cmd_vel` 逐帧同步（配对中位 2–5 ms，上限 ≈60 ms）；`[M6]` 每跑仅启动一条 `NONE -> scan_planner`；
  无「源超时/淘汰」、无 HOLD；`speed_cap` 恒 0.5；无 hold 消息。
- mux 在取消后忠实转发 SCAN 的非零指令，不是指令来源，也不是停不下来的原因。

### (c) SCAN 取消后执行残留 —— **确认（主因）**

- 三跑取消后非零指令持续 1.3–5.2 s；w1 FSM 末态 `EXEC_TRAJ`；w2 末尾 `REPLAN_TRAJ → EXEC_TRAJ`。
- **取消后三跑均收到新轨迹**：`closed_loop_controller received bspline traj_id=2`
  （w1 ROS 18.346、duration 2.310 s；w2 18.824、1.009 s；w3 20.352、2.231 s；分别晚于取消 0.84/0.62/2.17 s）。
  即悬停重规划真的生成并下发了一条新轨迹（目标＝漂移 LIO 位姿），控制器照常执行。
- 悬停目标（`scan_bt_bridge.on_cancel` 发 `/scan_planner/goal`）取 LIO 当前位姿：w1 (-0.286,-0.207)、w2 (0.028,-0.231)、
  w3 (-0.107,-0.244)，偏离真值 0.23–0.37 m；SCAN 到点监视（LIO 距离 ≤0.20）在取消后 **0.5 s 即报 arrived**
  （dist 0.047/0.142/0.078），但**控制器继续执行**——`arrived` 与「控制输出停止」不同步。
- w2 在取消后 4.7 s 的 `EXEC_TRAJ` 即第二段（0.25 m/s，约 0.5 s，后被收尾截断）。

### (d) 桥的「自解除」—— **确认，取消链设计缺口（订正 D4；不构成运动直接通路）**

`scan_bt_bridge.on_cancel` 把悬停目标发到 `goal_topic`（`/scan_planner/goal`），而桥自己也订阅该话题：
`on_goal` 把 `state['cancelled']=False`。三跑日志均显示取消后 **1.8/2.0/3.3 ms** 即 `SCAN goal observed: path status reset to E_PLAN_RUNNING`
（`raw_w*/bt.log` 第 27–28 行）。
首版称「取消后无新 bspline（计数=1）」是**错的**：`bt.log` 只有 1 条是 `loginfo_throttle(5.0)` 压制所致；
`scan.log` 实证三跑均有 `traj_id=2`（见上）。**执行面不经过桥**：`closed_loop_controller` 直接订阅 `/planning/bspline`；
桥自解除影响的只是 BT 面转发（`/global_path`、`/global_path/status`、`/v8/bt/arrived`，取消后 `arrived=True` 重新转发）。
故 (d) 是取消链的设计缺口与 BT 面失真，不是本次位移的直接通路。

## 5. 归因结论

1. **位移来源层＝SCAN（c）**：取消时旧轨迹继续执行，悬停重规划又生成 `traj_id=2` 驶向漂移的 LIO 位姿；两段相加 0.17–0.68 m。
2. **（d）是设计缺口（非运动通路）**：桥自解除恢复 BT 面 status/arrived 转发、造成 BT 面失真；执行面直订 bspline。修正仍须处理「取消后不得回清锁存」。
3. **（a）是读数盲点**：零速锁存只看 `vx`、停稳只看平移；能放大 FAIL 读数，也能把真实失败判成 PASS（L1 复跑）。
4. **（b）mux 无责**。

## 6. 修正卡建议（单变量；涉判据者须先裁）

1. **停止链（行为）**：取消时**立即撤销 SCAN 控制输出**。可选实现（需架构/授权裁定其一）：
   a. 经 Safety 撤权（mux 的 hold/estop 路径；hold 唯一发布者是 SUP，属授权边界）；
   b. 桥对取消期直接发布零速覆盖（会与控制器争写 `/scan_planner/cmd_vel`，需确认接口归属）；
   c. 用 SCAN 自身的停止接口（若有）——先查 `scan_planner` 是否提供 stop/cancel 服务。
2. **桥自解除（行为/小改）**：`on_cancel` 发悬停目标不得回清自己的 `cancelled` 锁存（`on_goal` 增加来源判别或改用独立话题）。
3. **判据语义（须主理人裁，属判据载体变更）**：
   - 「取消前确有运动」改用 GT 位移（或 LIO 稳定后再测）；
   - 「归零」判据纳入 `|wz|`；
   - 停稳窗起点应取「平移与旋转同时归零」的时刻，且窗内同时看平移。
   现行判据已实证可**假 PASS**（`l1_rerun/`）；未裁前不改 `scan_cancel_probe.py` 判据。
4. **复跑**：修正后在真实运动前置（GT）下按原 **5 s / 0.01 m** 判据复跑，失败原件保留。

## 7. 本卡改动与自证

| 文件 | 改动 |
|---|---|
| `navigation/.../scan/verify/scan_cancel_trace.py` | 新增只读旁路记录器（JSONL；`SCAN_CANCEL_TRACE` 启用，默认关闭；ASCII 转义） |
| `navigation/.../scan/verify/scan_cancel_probe.py` | 只加旁路记录调用（goal/cancel/ack/verdict 与各回调）；**判据常量与判定路径未动** |
| `navigation/.../scan/verify/test_scan_cancel_trace.py` | 5 例：JSONL 行格式、close 后 no-op、from_env 开关、判据阈值 AST 守护 |

自证：`python3 -m unittest test_scan_cancel_trace` → **5 tests OK**；`v_py_static.sh` 三件 → **OK**（容器 `navigation` 只读挂载需 `PYTHONPYCACHEPREFIX=/tmp` 绕 EROFS，属环境现象）。

## 8. 证据清单

- `w1_console.out`、`w2_console.out`、`w3_console.out`：harness 全量控制台（含 probe.json 行）。
- `raw_w1/`、`raw_w2/`、`raw_w3/`：每跑 gazebo/mapping/mux/bt/scan/roscore 日志 + `probe.json` + `probe.err`（空）+ `fsm_transitions.log`。
- `trace_w1.jsonl`、`trace_w2.jsonl`、`trace_w3.jsonl`：逐帧（/cmd_vel、/scan_planner/cmd_vel、/LIO/odom_vehicle、/sim/odom_gt、/v8/bt/status、speed_cap、hold、/rosout 关键行、cancel/ack/verdict）。
  - **订正 D5**：`wz` 字段自 w3 起才有；w1/w2 的 trace 出自旧版记录器，无 `wz`。
  - **订正 D6**：`trace_w2.jsonl` 有 **2 行损坏**（1 行非 UTF-8 + 1 行碎片），读取用 `errors='replace'`；此后记录器已 `ensure_ascii=True`。
- `analysis_timeline.txt`（w1+w2）、`analysis_timeline_w3.txt`：逐帧压缩与 GT 对齐（首版分析，w1/w2 未含第二段结论，以 §3 订正为准）。
- `l1_rerun/`：L1 首轮独立复跑原件（`trace_l1.jsonl`、`raw_l1/`），判决 PASS 2.004/0.0（假），GT 取消后 0.277 m。
- `raw_w1_fail_gen2d8/`、`raw_w1_fail_devel_missing_module/`：两次环境失败原件（判 INVALID 不并入读数）。
- `raw_w1_tracebug/`、`trace_w1_tracebug.jsonl`：记录器 `Twist.header` 缺陷轮原件（判据不受影响）。

## 9. 边界

- 只属仿真域；LIO 发散未动、未调参；未改任何判据/阈值/门禁件；失败原件全部保留。
- 环境观察（非本卡改动）：诊断期间 `r4c-run` 容器内仍有 3 个陈旧 `roslaunch`（旧会话遗留），旧证据 `evidence_scan_obs/run8_diag/scan.log` 被其缓冲输出追加 4 行；本卡未动、未暂存该文件，也未杀那些进程（属他卡现场）。
- 本报告不构成运动取消 PASS 或正式出口；取消行为仍为 **FAIL**。

## 10. L1 首轮复核（2026-12-08）—— FAIL 及订正采纳

- L1 报告：`L1_独立复核报告_round1_FAIL.md`（原样保留）。总评 FAIL，理由：独立复跑判决 **PASS**，未按预期复现 FAIL；
  另有 3 处实质订正、2 处证据件瑕疵。报告同时确认诊断方向（c 主因 / a 放大 / b 无责）成立。
- 复跑（`l1_rerun/`）：取消时 GT 已真实运动 **0.195 m**，取消后 GT 再走 **0.277 m**（cmd 0.3 m/s 持续 2.0 s），
  随后 `cmd=(0.0,1.0)` 原地旋转、探针按 `vx` 锁零、still 窗平移 0  **PASS**。
  这**不推翻**本卡结论，反而证实（a）判据可假 PASS：**行为面仍是取消失败**。
- 订正采纳（D1–D9）：
  - D1 w1 时间线补第二段负向指令（still_disp 的真正来源）；
  - D2 w2 的 0.016 m 归因改为第二段执行期（零指令段 GT 严格静止）；
  - D3 删除「积分/GT 比值」作效率结论（仿真钟/wall≈0.45 的钟混用）；
  - D4 （d）改为直接通路：取消后确有 `traj_id=2` 新轨迹（bt.log 计数=1 是 throttle 压制）；
  - D5 wz 仅 w3 起有记录；D6 trace_w2 损坏行数为 2；D7 GT@取消改为 0–0.02 m（w1 0.021）；
  - D8 本 §10 与 `l1_rerun/` 入证据；D9 §0/§2 增补「判据可假 PASS」与复跑行。
- 后续：修正后（先裁判据语义）按原 5 s/0.01 m 在真实运动前置下复跑；本卡仅诊断，不改判据与行为。

### 二轮复核（本版）—— FAIL 及订正采纳 D10–D14

L1 二轮（`L1_独立复核报告.md`）确认 D1–D9 九条实质落地、结论面全部成立，但因一处新数字错误记 FAIL，并给 4 条精度项：

- **D10** `traj_id=2` 距取消：w1 **0.84 s**（原写 0.62，错；w2 0.62、w3 2.17 正确）；
- **D11** 悬停点偏离真值改 **0.23–0.37 m**（w1 含 GT 偏移 0.371）；
- **D12** 表头「LIO 静漂」改「LIO 位移（前 3 s，MOVE_MIN 触发口径）」；
- **D13** 自解除时延改 **1.8/2.0/3.3 ms**（原写 2 ms）；
- **D14** (d) 措辞：控制器**直接订阅 `/planning/bspline`**，执行不经桥；桥自解除只影响 BT 面转发（status/arrived/global_path），
  故 (d) 是取消链设计缺口，**不是运动的直接通路**（§0/§4(d)/§5 已改）。