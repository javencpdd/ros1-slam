# LIO 飞点逐帧归属取证（方案 1，2026-12-08）

- 授权：L2 交接包 `LIO_DIVERGENCE_HANDOFF_2026-12-08.md`；本批只做方案 1 的定位取证，
  不建桥卡、不改生产代码、不调 LIO 参数、不改判据阈值。
- 安装代际：`ee805c11…`（identity `fb36267d…`）；场景 `m1_world`；Stage A 驱动不变。
- 唯一新增变量：`flypoint_capture` 录制器（`M2_SMOKE_HOOK` 挂载）；其余与
  `STAGE_A_INSTALL.md` 的安装态跑法一致。

## 1. 本次运行

- 命令：`docker/sim.sh smoke stageA`，容器 `ros1-slam-sim`（6 GB），显式安装前缀。
- 结果：rc=1，A0–A③ PASS；**A④ 飞点 0.3319**（≥1%），三相位 out/turn/back 全 done；
  RTF 0.368、点云 9.5 Hz、IMU 200 Hz、GT drift 0.491 m；`lio_loop=63.966`、
  `gt_loop=0.491`、`lio_gt_delta=63.475`（`run1_console.out`）。
- 录制：278 帧、81.6 s、`fly_frames=171`、总点 128,160、飞点 32,717（25.53%，
  与 A④ 33.19% 的差异来自订阅队列/统计窗，见 §4）。
- 退净：进程零残留、11311/11312/11313/11345 零新增监听（`run1_console.out`）。

## 2. 逐相位读数（`attribution.json`、`run1/frames.jsonl`）

| 相位 | 帧 | 飞点帧 | 点数 | 飞点 | 飞点率 | 飞点质心（map） | 真值 NN 中位 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| pre | 1 | 0 | 400 | 0 | 0 | — | — |
| out | 91 | 20 | 35,775 | 36 | 0.10% | (44.6, 3.2, -0.75) | 37.7 m |
| turn | 51 | 24 | 23,127 | 35 | 0.15% | (23.8, 1.0, -0.66) | 37.5 m |
| back | 84 | 76 | 38,039 | 3,222 | 8.47% | (-24.9, -48.5, -6.5) | 52.7 m |
| post | 51 | 51 | 30,819 | 29,424 | **95.47%** | (-46.8, -93.5, -11.7) | 100.4 m |

- 相界（sim 时戳）：out 14.72、turn 24.47、back 29.85、post 38.67。
- 首次飞点：第 41 帧（out, 19.25 s，1/390 点）；但**爆发**在 back 末段：
  第 225 帧（38.48 s）275/609 点，随后 post 每帧 ~95–100% 全云为飞点。
- 全部飞点对真值几何（地面 + 墙体 + 6 盒 + 特征墙，22,897 采样点）：
  NN 中位 96.2 m、p90 131.6 m，**≤0.3 m 占比 0、>2 m 占比 100%**；
  即飞点不落在任何墙/地面几何上，而是整片云远离场景。
- 结论：**(a) 相位/位置集中**——89.93% 飞点在 post 相位，back 末段开始爆发；
  out/turn 近乎干净。不是 (b) 全程散布，也不是 (c) CSV/量程型稀疏野值。

## 3. 判读边界

- 本读数说明 A④ 的飞点是**后段整云/轨迹发散**（远离真值场景），不是墙面/地面
  输入野值；out/turn 的 71 个飞点虽远离场景但量极小，属另一类零散点。
- `m2_smoke.sh` 的 `on_cloud` 回调**未按运动窗门控**（只有点云/IMU 频率用了
  `mot`），因此 post 段整云飞点也计入 A④ 分母/分子；A④ 读数会放大“后段发散”。
  本批不改该判据载体，只登记机制。
- 采样差异：录制器 `queue_size=5` 且从 hook 起录，A④ 为 `queue_size=1`；
  两者绝对值 25.53% vs 33.19% 不互算，但逐相位形态一致。
- 仿真结果不构成真机许可；本批未改 LIO、插件、world、URDF、CSV 或阈值。

## 4. 文件

- `scripts/verify/flypoint_capture.py`、`flypoint_capture_hook.sh`、
  `flypoint_attribution.py`（仅验证工具；未改生产代码）。
- `run1/`：`frames.jsonl`、`fly/*.npy`、`poses.jsonl`、`cmd.jsonl`、
  `tf_static.json`、`meta.json`、`capture.log`。
- `attribution.json`、`attribution_stdout.txt`、`onset.txt`、`run1_console.out`。