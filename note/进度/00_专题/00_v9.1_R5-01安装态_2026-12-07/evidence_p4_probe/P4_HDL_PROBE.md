# P4 HDL 安装态链复探（2026-12-08）

- 任务：`T-20261208-11`；代际 `ee805c11…`，`mode_sim_hdl.launch` 全量从安装树启动。
- 结果：`/hdl_odom` **有消息**，`rostopic hz` 连续 10 次约 **9.93–10.56 Hz**；
  `grep error/fatal/Failed to load/Spawn service/process has died` **0 命中**。
- 说明：上一轮「180 s 无消息」是启动期 spawn/时序问题；同一代际本轮复探已出流。
- 退净：`residual=0`、11311/11313/11345 `listeners=0`。
- 边界：本探针只证 HDL 安装链可启动/可出流；**P4 四工况尚未跑**，不写 P4 PASS。
- 文件：`p4_hdl_probe2.out`、`p4_hdl_console.log`、`teardown.txt`。