# L1 首轮独立复跑原件

来源：L1 复核（qoder-l1-t43-scan-cancel 会话）在 `ros1-slam-sim` 容器内的独立复跑，
由施工侧从容器 `/tmp/l1_t43/` 原样复制（未改动内容）。

- `trace_l1.jsonl`：旁路逐帧（同 `scan_cancel_trace` 格式）。
- `raw_l1/`：harness 日志、`probe.json`、FSM 等。
- 判决：`{"verdict": "PASS", "cancel_to_zero_s": 2.004, "still_disp_m": 0.0}`。
  该 PASS 属**假 PASS**：取消时 GT 已真实运动 0.195 m，取消后 GT 再走 0.277 m（cmd 0.3 m/s 约 2.0 s），
  随后 `cmd=(vx 0, wz 1.0)` 原地旋转、探针按 `vx` 锁零、停稳窗平移 0。详见 `../DIAG.md` §10。
