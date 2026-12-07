# LIO 卡 B0 · 转向输入契约（run1/run2，2026-12-08）

- 任务：`T-20261208-21`；裁定：`.ai/LIO_DIVERGENCE_RULING_2026-12-08.md` §7.4。
- 安装代际：`2d8b2700…`（identity `483169f2…`），提交基线 `946b7e7a`。
- 采集：`scripts/verify/lio_turn_capture.py` + `lio_turn_capture_hook.sh`；分析：
  `scripts/verify/lio_turn_analysis.py`。只订阅，不发命令、不改 faster_lio/launch/sim_adapter/阈值。
- 两轮：
  - `run1_default`：缺省 Stage A（turn 指令 0.6 rad/s），`rc=0`，A④ 0.0021 PASS。
  - `run2_slow`：`scripts/verify/lio_turn_rate_probe.sh` 生成 `/tmp` 副本，**只把 Stage A 的
    `phase('turn180',0.0,0.6)` 改为 `0.3`**，生产 `m2_smoke.sh` 未改；`rc=1`，A④ 0.1170 FAIL。
    `turn_probe.diff` 与两个 sha 在证据内。

## B0-1 陀螺积分对真值：**契约成立**

| 跑 | turn 窗口 (sim s) | IMU 样本 | ∫ω_world,z | GT 航向变化 | 差 |
| --- | --- | ---: | ---: | ---: | ---: |
| run1_default | 28.229–33.544 | 1063 | 177.431° | 176.245° | **1.186°** |
| run2_slow | 25.014–36.049 | 2206 | 178.627° | 177.983° | **0.645°** |

- 两轮都 <5°；合成陀螺的量级/符号/分量在转向窗内成立。body-z 直接积分差 4.76°/5.37°，
  是机体 15° 俯仰的投影，按 world-z 口径不判失真。

## B0-2 逐点时戳：**契约不成立**

- `/rslidar_points` 的 `time` 字段（offset 20，float32）在 run1 的 45 个 turn 帧、
  run2 的 111 个 turn 帧中 **min=max=0.0，nonzero=0**；名义扫描周期 0.1 s。
- 代码链进一步坐实：`sim_adapter.repack_cloud` 把 `time` 写成全 0；
  faster_lio `pointcloud_preprocess.cc:219` 的 C16Handler 把 `curvature`（deskew 时间）硬置 0，
  注释明写 “C16 msg has no per-point time; curvature is the deskew time, keep zero”。
  `mappingA.log` 无 deskew/curvature 相关行（`deskew_grep.txt`）。
- ⇒ 转向窗内的帧内运动没有被逐点补偿。这是输入契约失败，不是 LIO 内部算法失败的证据。

## B0-3 慢转 0.6→0.3（诊断，不进验收）

| 跑 | turn 指令 | A④ 飞点 | lio_loop | 锚点 15° 后首达 0.15 m | 末端误差（锚点 15°） |
| --- | ---: | ---: | ---: | --- | ---: |
| run1_default | 0.6 rad/s | 0.0021 | 15.800 m | 28.949 s（turn 起 28.229，+0.720 s） | 24.547 m |
| run2_slow | 0.3 rad/s | 0.1170 | 175.557 m | 25.607 s（turn 起 25.014，+0.593 s） | 618.103 m |

- 慢转仍发散，且本轮末端误差更大；**没有“慢转明显收敛”的证据**。
  两轮各 1 次、跑间方差很大，不能据此判“与速率无关”，只能判“单靠降速不足以恢复”。
- 两跑的锚点 15° 校正后首达 0.15 m 都落在 turn 起点后 0.6–0.7 s，**发散起点仍在转向**。

## B0-4 缺省基线重复：**A④ PASS 不等于 LIO 稳定**

- run1_default 是 T-20 之后的一次缺省重复：A④ 0.0021 <1%，Stage A 判 PASS；
  但 `SMOKE_LIO lio_loop=15.800 m`、`lio_gt_delta=15.310 m`，分析口径末端误差 24.547 m。
- 即 **A④ 只数 `/cloud_registered` 的 `|z|>10 m`，水平面 15–25 m 的位姿误差可以带着 A④ 一起过**；
  A④ 不能单独充当 LIO 健康门。此点需在 R5-01 出口/矩阵中单独登记，不能拿本轮 PASS 写 LIO 稳定。

## 结论（B0，供裁定）

1. 陀螺契约成立（B0-1）；逐点时戳契约不成立（B0-2：time 全 0、C16 curvature 硬置 0）。
2. 慢转 0.3 未收敛（B0-3，单轮诊断）；缺省重复仍在转向后发散（B0-4），但本轮 A④ 因判据只看 z 而 PASS。
3. 按 §7.5：**卡 B 不应先做 faster_lio 可观测输出；应先修转向输入契约（逐点时间 / deskew）**，
   属仿真驱动线，仍一次只动一个变量，需主理人另批。卡 B0 关闭不等于 R5-01 关闭。

## 退净与完整性

- 两跑 Stage A 退净：四口零新增、本跑派生零残留（`run*/raw_logs/exitclean.A.txt`、console）。
- 样张 `lite3.pcd` 起前=退后（`raw_logs/pcd.sha256.*`）；世界件未留前后 sha，不作声明。
- 采集进程随 Stage A teardown 收尾；`meta.json` 记录 phase_log 和计数。
- 采集/分析脚本、`turn_probe.diff`、原始 console/logs 全部在 `run1_default/`、`run2_slow/`。