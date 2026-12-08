# SCAN 取消停车修正：mux cancel 源 + 桥自解锁修复（T-20261208-45，2026-12-08）

- 卡：`.ai/tasks/T-20261208-45.md`｜负责人 `qoder`｜代次 1
- 前置诊断：`T-20261208-43`（`../00_v9.1_SCAN取消停止链_2026-12-08/DIAG.md`）
- 主理人裁定（2026-12-08，原文要点）：
  1. 撤权路径＝**mux 新增专用 `cancel` 源**（否决 estop 复用、SUP hold 扩权、暂缓）；
     源表排序 estop 1、cancel 2、其余顺延；取消期间桥以 ≥2 Hz 持续发零速（mux 0.5 s 超时），
     只有显式新任务启用才释放；同时修掉 `on_goal` 无条件清 `cancelled` 的自解锁。
  2. **5 s / 0.01 m 阈值不变**；授权修正探针测量口径（全分量速度含 `wz`、GT 运动前置、独立停稳），
     旧/新口径双份报告，L1 复跑的假 PASS 登记为已知限制。

## 0. 结论

| 项 | 结果 | 证据 |
|---|---|---|
| 安装代际 | 重建 `05f0d710…`（identity `983aa134…`），install 内含 8 源 mux 配置与新桥 | `build.log`、`generation_identity.txt` |
| 修正后 warmup w1 | **PASS**：GT 前置 0.2713 m（LIO 0.3313）、归零 0.101 s、停稳 0.0 m；legacy/new 双 PASS | `w1_console.out`、`raw_w1/`、`trace_w1.jsonl` |
| 修正后 warmup w2 | **PASS**：GT 前置 0.2505 m（LIO 0.3171）、归零 0.101 s、停稳 0.0 m；双 PASS | `w2_console.out`、`raw_w2/`、`trace_w2.jsonl` |
| 机制证据 | mux `[M6] 活跃源切换: scan_planner -> cancel`；`/scan_planner/cmd_vel` 取消后仍 0.29–0.30 m/s 约 2 s，而 `/cmd_vel` 在 0.1 s 内归零（Safety 覆盖，不是 SCAN 自停） | `raw_w*/mux.log`、trace |
| 阈值 | **未改**：`STOP_DEADLINE=5.0`、`STILL_WINDOW=5.0`、`STILL_TOL=0.01`、`MOVE_MIN=0.25`、`V_EPS=1e-3`；新增 `W_EPS=1e-3`（同量级角速度零点） | `scan_cancel_probe.py`、单测 AST 守护 |
| 修正前对照 | 旧代际 `1c678d77` 同场景 FAIL（T-43：0.17–0.68 m、取消后 1.3–5 s 仍出指令） | `../00_v9.1_SCAN取消停止链_2026-12-08/DIAG.md` |

## 1. 改动清单

| 文件 | 改动 |
|---|---|
| `navigation/platform/navigation_safety/config/cmd_vel_mux.yaml` | 新增 `cancel → /lite3/safety/cancel_cmd_vel`（priority 2）；原六源顺延为 3..8；注释登记来源（T-20261208-45 裁定） |
| `navigation/platform/navigation_safety/scripts/safe_cmd_vel_mux.py` | 仅注释：七源→八源（无逻辑改动） |
| `navigation/platform/navigation_safety/verify/v_mux_sources.sh` | 表结构断言 8 源/优先级 1..8、scan priority 8；新增 **M3b cancel 行**；`CANCEL=` 解析 |
| `navigation/algorithms/planning/local/spatial/scan/scripts/scan_bt_bridge.py` | 取消期间以 20 Hz 向 cancel 源发零速直到显式新任务；`is_hover_goal` 防悬停目标回清 `cancelled`；新增参数 `~cancel_cmd_topic`/`~cancel_cmd_rate` |
| `navigation/algorithms/planning/local/spatial/scan/verify/scan_cancel_probe.py` | 双口径：legacy（vx-only/LIO 前置，历史可比）＋ new（`hypot(vx,vy)` 且 `|wz|`、GT 前置与 GT 停稳）；取消动作改为等 **GT** 位移 > MOVE_MIN；退出码按新口径（GT 不成立 → INVALID） |
| `navigation/algorithms/planning/local/spatial/scan/verify/test_scan_bt_bridge.py` | 新增 `is_hover_goal` 正反例 5 条 |

## 2. mux 判件正反控（旧判件必须对新表报红）

- 旧判件（`git show HEAD~…:v_mux_sources.sh`，仅把 ROOT 换成仓根路径）对 8 源新表：
  `M2 表结构不符 N=8`、`M3 scan=…|8`、`M7 不对账` → **rc=5**（`mux_verifier_old_vs_new.out`）。
- 新判件：M1–M8＋M3b 共 **9 项 PASS / 0 FAIL，rc=0**（`mux_verifier_new.out`；M3b 检查 cancel 行、
  M4 守恒 `/cmd_vel`/20 Hz/hold、M5 唯一写者、M6 SUP 零速度发布者、M7 与 70_scan remap 对账）。

## 3. 安装代际重建

- 命令：`PROFILE=sim JOBS=6 bash docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f…`（`r5-builder`）。
- 新代际：`05f0d710b8fb809940912f9847ebb95a546489f5ae20619edc843030705b9ac8`；
  `install.ready.json` identity `983aa134…`（`generation_identity.txt`）。
- 安装树核对：`install/share/navigation_safety/config/cmd_vel_mux.yaml` 含 `cancel`（priority 2）；
  `install/share/lite3_scan/scripts/scan_bt_bridge.py` 含 `cancel_cmd_topic`。
- 旧代际 `1c678d77…` 保留未动。

## 4. 修正后 warmup 两跑（新代际，判据原样）

命令姿势：`SCAN_WS_SETUP=<新代际>/install/setup.bash`、`SCAN_BT_PROBE=<源>/scan_cancel_probe.py`、
`SCAN_GOAL_WARMUP=3`、`SCAN_CANCEL_TRACE=<证据>/trace_wN.jsonl`、`SCAN_BT_RUN=<证据>/raw_wN`。

| 跑 | 运动前置 GT / LIO | 归零（new） | 停稳（new） | legacy | 新口径 |
|---|---|---|---|---|---|
| w1 | 0.2713 m / 0.3313 m | 0.101 s | 0.0 m | PASS | **PASS** |
| w2 | 0.2505 m / 0.3171 m | 0.101 s | 0.0 m | PASS | **PASS** |

- 取消后 `/scan_planner/cmd_vel` 仍 0.29–0.30 m/s 约 2 s（SCAN 控制器照旧执行），但 `/cmd_vel`
  在 0.1 s 内变 0（trace 逐帧、mux 日志 `scan_planner -> cancel`）；GT 残余滑移 w1 0.0117 m / w2 0.0086 m
  发生在停稳窗开始前，窗内为 0。
- 失败原件保留：`w1_fail_typeerror_console.out` + `raw_w1_fail_typeerror/`（`res.update` 双参写法的
  过程缺陷，修正后重跑）；`w1_pregating_*`（legacy 门控补丁前的一轮，读数同向）。

## 5. 已知限制登记（L1 首轮假 PASS）

- T-43 L1 复跑曾在旧口径下得到「PASS 但取消后 GT 仍走 0.277 m」（锁存于 `wz=1.0` 原地旋转）。
  本卡新口径已纳入 `|wz|` 与 GT 前置；该假 PASS 作为**判据语义已知限制**登记，阈值未改。
- 本轮两跑的 BT outcome 字段为空串（BT 状态未捕获），不据此声明 BT 到达；取消场景只判停车链。

## 6. 自证与边界

- 单测：`test_scan_bt_bridge.py` → **ALL PASS**（含 hover 正反例）；`test_scan_cancel_trace` → **5 OK**；
  探针/桥 `py_compile` OK（整仓可写容器）。
- 门禁旁证：宿主 VCC 仍 `rc=6`、计数 68/798/524/45/69 不变（`vcc_after_fix.out`）。
- 未改 HDL/LIO/第三方；阈值未改；只属仿真域，不构成正式出口或真机许可。
- 判据载体变更（测量口径）以主理人 2026-12-08 裁定为依据，仅改测量与登记，未动阈值。