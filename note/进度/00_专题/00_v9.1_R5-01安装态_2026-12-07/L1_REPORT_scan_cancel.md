# L1 复核 · R5-01 SCAN 取消 ACK/悬停接线 · 0c53b199

- 被审提交：`0c53b19948a3794fb7c5146db4d72766cff6efa4`
  （feat(R5-01/SCAN): 取消 ACK/悬停接线与安装态复跑）。
- 任务卡：`T-20261208-15`；安装代际 `2d8b2700…`（identity `483169f2…`）。
- 审验方式：独立 L1 子代理、只读复核；2026-12-08；逐件读原件，
  在 `ros1-slam-sim` 容器内实跑契约桥单测、核对安装树与代际身份；
  主代理未参与判断。
- 结论：**PASS（9/9，无阻断；非阻断 6 条，其中 N1 为语义边界）**

## 清单与证据

1. **变更面 PASS**：`git show --name-status` 共 42 件 = 39 新增 + 3 改
   （`navigation/algorithms/planning/local/spatial/scan/scripts/scan_bt_bridge.py`、
   `.../verify/test_scan_bt_bridge.py`、`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/R5-01_RESULT_MATRIX.md`
   及 `evidence_scan_cancel/` 39 件证据）。全部落在任务卡白名单（两代码件 +
   note 专题目录）内；`.ai/TASKS.md`、`.ai/HANDOFF.md`、`.ai/state.json` 未入提交；
   工作树干净。
2. **判据/阈值/生产 launch 未改 PASS**：diff 仅上述 4 类，无 launch/参数/资源件。
   原取消探针 `verify/scan_cancel_probe.py`（R4-07I-3 `8e9d92e0` 原件）未动：
   `MOVE_MIN=0.25`、`STOP_DEADLINE=5.0`、`STILL_WINDOW=5.0`、`STILL_TOL=0.01`、
   `V_EPS=1e-3`、`GOAL=(-0.474,3.598)` 逐字沿旧。
3. **桥接实现 PASS**：`scan_bt_bridge.py` +39 行 —— 新增 `~cancel_topic`
   默认 `/v8/bt/cancel`、`~cancel_ack_topic` 默认 `/v8/local/cancel_ack`；
   `on_cancel` 发布 `'%d:cancelled' % seq` ACK、`odom` 可用时向 `goal_topic`
   （`/scan_planner/goal`）发当前位姿悬停 goal（orientation.w=1）；`state['cancelled']`
   期间丢弃 bspline 与 arrived 转发；`on_goal` 新目标重置该标志；`cancel_sequence`
   对 `7:current:operator`→7、`bad`→0 容错（split(':')+int，ValueError 回 0）。
   无 cancel 时 goal/bspline/arrived/status/pose 原路径不变（原 12 项单测全过）。
   安装树 `.../2d8b2700…/install/share/lite3_scan/scripts/scan_bt_bridge.py` 含
   cancel 分支，与源码 `cmp` 一致（sha256 `3ee8d08e2ec1…` 双侧同值）。
4. **单测 PASS**：容器 `ros1-slam-sim` 内实跑 `verify/test_scan_bt_bridge.py`
   （容器内源码/测试与提交件 sha 一致：`3ee8d08e…` / `e6fe6616…`）→ 14/14
   `ALL PASS`，rc=0；含新增 2 项 `cancel seq parsed`、`bad cancel seq defaults to 0`。
5. **安装代际/身份 PASS**：`.../x86_64/2d8b2700…/install.ready.json` 的
   `identity_sha256=483169f2cf744c319920c282aa15eb147f0cd609d2827b078dc4b2d495fa1d91`，
   与 `SCAN_CANCEL.md` 记载一致；`evidence_scan_cancel/build.log` 有 lite3_scan
   scripts 安装行、`rc=0`；raw1–3 的 roslaunch/tree/节点路径均指向该代际 install。
6. **三跑读数 PASS**：cancel1 `raw1/scan_cancel_run1/probe.json` =
   `verdict PASS, cancel_to_zero_s 0.0, still_disp_m 0.0, cancel_ack "1:cancelled",
   bt_outcome "cancelled"`；`cancel1_console.out` 与 `raw1/.../harness.log` 内嵌 JSON
   逐字一致。桥日志 `SCAN cancel observed: seq=1, hover goal published`（sim 15.371），
   arrival monitor `goal received at (43.461, 164.188)`（sim 15.371）⇒ 悬停目标已被
   SCAN 消费；FSM 随后 GEN_NEW_TRAJ（16.5–18.2 障碍重规划失败日志在 `scan.log`）；
   BT 日志 `[bt] cancel requested seq=1 scope=current`。cancel2/3
   `{"verdict":"INVALID","reason":"SCAN never moved before cancel"}`，`fsm_transitions.log`
   60/61 行全 `[FSM]: state: INIT`、`scan.log` 持续 `wait for goal.`，console 与
   raw2/raw3 harness 逐字一致。
7. **文档/矩阵一致性 PASS（语义边界见 N1）**：`evidence_scan_cancel/SCAN_CANCEL.md`
   表 cancel1 PASS / cancel2/3 INVALID，明写“不记为取消失败，也不并入 PASS 串”
   “不构成正式出口或真机许可”；矩阵新行 `SCAN 取消 | cancel1 PASS；cancel2/3 INVALID`
   与证据一致，`SCAN 正常` 独立为 FAIL（登记缺口）；`R5-01_EXIT_ASSESSMENT.md` 未动，
   “R5-01 未达正式出口”维持 ⇒ 无虚假正式出口。
8. **失败原件保留 PASS**：raw1（含探针前 11313 残留→teardown 两段）、raw2/raw3 全量
   （bt/fsm/gazebo/mapping/mux/roscore/scan/speed_cap/probe）随提交入库；
   raw1–3 `probe.err` 均 0 字节；teardown “残留进程: (空=净)”“11313 监听: 0”。
9. **未越界/未手改生成件 PASS**：提交集外 0 件；三份 `.ai` 生成件未动；矩阵为 note
   手维件，改动仅证据根行 + SCAN 行拆分（3 行增量）；console/harness/raw 三方读数互核
   一致，未见二次改写痕迹。

## 非阻断

- **N1（语义边界，重要）**：cancel1 的“运动中取消”前置仅名义成立。证据链：三份
  `bt.log` 均无 `[bt] goal queued/dequeued/global path requested`（该安装二进制
  strings 实查含此文案）；raw1 `scan.log` 在 sim 15.371 之前无 `goal received`、
  全程无 `bspline ->` 转发；`fsm_transitions.log` 取消前只有 INIT/`wait for goal.`；
  首次 `/cmd_vel` 查询即 0 ⇒ SCAN 取消前未被 goal 驱动、0.0 s/0.0 m 为静止区间读数。
  探针 moved 前置只能由 `/LIO/odom_vehicle` 自身跳变满足（run1 FSM 初始体高
  9.631，run2/run3 为 0.151/-0.015）。故 cancel1 PASS 只证明 ACK/悬停接线
  （bridge+arrival monitor 日志闭环），不证明“运动中被取消→刹停”。`SCAN_CANCEL.md`
  的“三跑…goal 未被消费/未起步”一句宜显式覆盖 cancel1；矩阵 cancel1 单元格
  未加该句限定。后续复跑应先确认 planner 已消费 goal（或探针重发布/加 latch）再取消。
- **N2**：抑制语义偏强。桥在 `on_cancel` 置 `cancelled` 后向 `goal_topic` 发悬停目标，
  自身 `on_goal` 回声同一毫秒清标志（raw1 `bt.log` 15.371 行两连：`SCAN cancel observed`
  →`SCAN goal observed: path status reset to E_PLAN_RUNNING`），`SCAN_CANCEL.md`
  “抑制取消后的 bspline/arrived”只在该回声前生效；本轮取消后无 bspline/arrived True
  转发，无观测影响。
- **N3**：任务卡验收“单测覆盖 ACK/悬停”字面未达——新增 2 项仅覆盖 `cancel_sequence`；
  ACK 发布与悬停目标由安装态 cancel1 运行证据覆盖（纯函数测试不含节点回调）。
- **N4**：BT 将本桥 ack 记为 stray（raw1 `bt.log` `ack seq=1 has no matching cancel
  frame on the wire; recorded, not acted on`）——桥 ack 回 BT 输入侧，BT 只认可
  `/v8/local/cancel` 线上异源帧做佐证；本轮 BT 腿经自身 cancel 输入停止，无副作用，
  后续若要求 BT 以 ack 停腿需对齐线序。
- **N5**：文档同步滞后——`navigation/algorithms/planning/local/spatial/scan/README.md`
  仍写“单测（12 项）”（现 14 项）；`SCAN_INSTALL.md` §3/46 行仍登记“scan_bt_bridge
  无 cancel 分支”（历史轮次属实但未随本次增量更新；该件在任务白名单内）。
  `probe.json` 的 `ack_note` 为旧口径静态文案（“未有取消 ACK 消费者”），与实测
  `1:cancelled` 并存，不入判据。
- **N6**：raw1 teardown 相位 `closed_loop_controller` exit code -6（`scan.log`
  Shutdown 之后），在判定窗口外；清理净（无残留、11313=0），不影响本判。

**L1 判定：PASS（9/9）。** 本次 PASS 覆盖：接线实现、单测与安装树一致、三跑读数
如实登记（PASS/INVALID 分列、失败原件保留）、矩阵一致、无越界与虚假正式出口；
不构成“运动中取消刹停”语义验证，亦不构成正式出口或真机许可（见 N1）。