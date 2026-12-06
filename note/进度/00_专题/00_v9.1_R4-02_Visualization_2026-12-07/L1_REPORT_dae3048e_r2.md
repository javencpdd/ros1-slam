# L1 独立复核报告 · R4-02 切片 B（round2）

- 被审 SHA：`dae3048e14207937f2842b1d32e12075b959f80e`
- 复核者：全新 L1 独立 session（只读；容器 `r4c-run`，仓库挂载 `/opt/ros1-slam`）
- 复核时间：2026-12-07 CST

## 检查结果

### 1. 提交范围 — PASS
`git show --stat dae3048e`：21 文件，全部落在
`note/进度/00_专题/00_v9.1_R4-02_Visualization_2026-12-07/`（README + evidence_gateway/*）与
`subprojects/visualization/`（README、connections/readonly_gateway.py、connections/ws_write_attempt.py、
launchers/visualization.py、layouts/rviz/replay.rviz）。无域外文件。

### 2. 正控（单脚本，先起 replay 后立即 export ROS_MASTER_URI） — PASS
- `foxglove_ws_check` → HANDSHAKE OK；TOPICS n=27；DATA OK n=3 topic=/v8/local/pose；
  TF(local ROS) map:base_link OK；TF(ws client) map:base_link OK edges=1；**VERDICT PASS**，RC=0
- `ws_write_attempt` → advertise / publish / call_service / set_param / advertise_service /
  subscribe-outside-whitelist **6 项 REFUSED**，disallowed-subscribe-data NONE，**VERDICT PASS**，WRC=0
- `replay_summary.json`：records_total=13716（rate 2.0，源 sha256=3a822b79…）；
  实测 `grep -c '"event": "refused"'` = 6；`detach` 输出 `stopped=['roscore','replayer','gateway'] remaining=[]`；
  `TEARDOWN_CLEAN`；/tmp/l1_c 已删除。

### 3. 负控（空域 master 11457 + gateway 19108） — PASS
探针输出 HANDSHAKE OK、TOPICS n=2、DATA FAIL、TF 两路 FAIL，**VERDICT FAIL**，
REASON 缺关键话题 ['/v8/local/pose','/v8/bt/status','/v8/local/status','/v8/3d/global/path']，RC=1；
roscore/gateway 已杀，`NEG_TEARDOWN_CLEAN`。三态通道成立（正控 PASS ≠ 负控 FAIL）。

### 4. RViz 实渲截图 — PASS
`evidence_gateway/rviz_replay.png` 为真实 RViz 窗口渲染：Fixed Frame=map（Global Status OK）、
Grid、global_path 黄色折线穿网格、est_pose、TF 显示启用，base_link 三轴在原点可见。
首版 EOL 对话框截图保留于 `rviz_replay_dialog.png`（未覆盖）。

### 5. 证据交叉核对 — PASS
- `replay_summary.json` published 各值求和 = **13716** = records_total（复算一致）
- `probe_wrong_source.out`：VERDICT FAIL、PROBE_RC=1
- `after_client_close.txt`：RViz 关闭后 roscore(11443)+readonly_gateway(19096) 仍存活（断连不退净后台）
- `detach.out`：`remaining=[]`；`after_detach.txt`：0 字节
- `write_attempt.out`：6 REFUSED / VERDICT PASS；`gateway.log`：6 条 refused（advertise/publish/
  call_service/set_param/advertise_service/subscribe，total=6）

## 异常（非阻断）

- **A1 前置残留会话**：复核开始时容器内存在上一次中断复核遗留的活跃 session（master 11461 / ws 19112，
  pids 69515/69657/69658），阻塞 replay 启动（"已有可视化会话在跑"）。先 detach 清除后重跑，
  本报告全部读数在干净端口 11455/19106、无并发会话下取得。
- **A2 detach 非幂等**：会话文件已被移除时再次 detach，`cmd_detach` 在 `os.unlink` 抛
  `FileNotFoundError` traceback（进程实际已停止，退出码 1）。建议后续对 unlink 加存在性保护；
  不影响本切片判据。

## 结论

**PASS**。dae3048e 在 VIS-T02/03/05/06 本地口径下全部复现：只读网关正/负控、6 类写操作拒写、
RViz 实渲、客户端断开后续服务存活与 detach 退净。

域外（不判 FAIL）：Foxglove 浏览器导入、Raw/Plot 面板、远程观察（OPN-06）。