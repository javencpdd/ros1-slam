# T-20261208-38 · 卡 B：faster_lio 内部量逐帧可观测（run1–3）

- 授权：主理人明令（2026-12-08）按裁定 §3 开卡 B；只读调试输出，不改算法参数/阈值/launch/判据；
  不据此调参，调参另裁；连续 3 轮 FAIL 停手上报；只 commit 不 push。
- 基线 HEAD `fdf77f56`；本卡代码新增 51 行、0 删除。
- 结论：**输出已落地并实跑；15.977 s 前后没有任何内部量先异常。**
  turn 起点后 0.1–0.9 s 最先持续越界的是**加速度计零偏协方差 `cov_ba` 与重力协方差 `cov_grav`**
  （三跑阶跃响应排序一致），位置协方差与 0.15 m 误差随后才动。
  Stage A 三跑 1 PASS / 2 FAIL，A④ 0/8.82/36.56%、末端 89/128/313 m ⇒ **发散未解决**。
  本卡只定位，不调参、不写 PASS 解。

## 1. 变更（note/04 第三例外）

| 文件 | 改动 |
| --- | --- |
| `include/laser_mapping.h` | `#include <fstream>`；`DumpStateDebug()` 声明；成员 `state_dump_en_`(默认 false)、`state_dump_path_`(默认 `/tmp/faster_lio_state.jsonl`)、`ofstream`、帧计数 |
| `src/laser_mapping.cc` | 读 `debug/state_dump_en`、`debug/state_dump_path`；启用时打开/截断文件；每帧映射更新后写一行 JSONL：`seq/stamp/grav[3]/bg[3]/ba[3]/cov[23×23 行主序]`，flush；首帧打 `[state-dump] first frame cov=23x23` |

- 默认关闭时仅一次 bool 判断，不打开文件、不写盘；算法、参数、launch、yaml、阈值均未改。
- 源码 sha256：`.h` 改前 `249fa231…` → 改后 `008a47ba…`；`.cc` 改前 `25ef07e2…` → 改后 `f7fa5c25…`。
- 构建：代际 `1c678d772ab7a6472a602e087012fbb2af22d041d66b1b61cd5c14792fe79b7a`，
  identity `edebd4c12e9561cb9e033d94fd29c2c5c66fe06cf16439fa70bdfaf01cc2d1af`，
  `libfaster_lio.so` `175f45ca…`；`build.rc=0`，编译行 `laser_mapping.cc.o`；
  安装二进制 `strings` 含 `[state-dump] enabled ->`/`first frame cov=`。
- 启用方式：诊断脚本 `scripts/verify/lio_state_dump_diag.sh` 在 `/tmp` 生成 launch 副本，
  仅加两行 `debug/state_dump_*`，diff 入各 run `temp_diff.txt`；生产 launch 未改。

## 2. 三跑（同场景 Stage A，安装代际 1c678d77）

采集：`lio_turn_capture.py`（hook）+ state dump；每跑独立启动。

| 跑 | rc | Stage A | A④ | `lio_loop` | `gt_loop` | 分析末端（锚点15°） | turn 起点 | 首达 0.15 m（锚点15°） | dump 帧/窗 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| run1 | 0 | **PASS 11/11** | 0.0000 | 34.202 m | 0.480 | 89.212 m | 24.942 | 27.166（turn 后 2.22 s） | 419 / 2.562–44.456 |
| run2 | 1 | FAIL | 0.0882 | 24.727 m | 0.498 | 127.629 m | 24.806 | 25.552（turn 后 0.75 s） | 419 / 2.547–44.443 |
| run3 | 1 | FAIL | 0.3656 | 51.175 m | 0.498 | 313.031 m | 25.167 | 25.985（turn 后 0.82 s） | 418 / 2.641–44.641 |

- run1 的 A④ 0 与 Stage A PASS **属跑间方差，不归因于 dump**：dump 仅旁路写盘，
  且同代际未开 dump 的 T-35 复跑 A④ 为 0.0696–0.3272。三跑合计 1 PASS/2 FAIL，仍发散。
- 退净与失败原件：各 run `console/rc/raw_logs` 保留；辅助节点清理见 §5。

## 3. 15.977 s 判读（用户指定）

- 以 turn 前直线段（15.0–turn−0.5 s）为基线、要求连续 3 帧越 6×MAD：
  - **15.977 s 附近所有内部量的最大 |z| 仅 1.8–3.0（<6），没有先异常的量。**
    该时刻的 0.15 m 首达是 15° 锚点投影（T-20/T-33 已证），不是 LIO 内部量先行。
- 首批持续越界（turn 起点后）：
  - run1：`bg2` 25.064（+0.12 s）→ `ba1` 25.659 → `cov_ba1` 25.762；
  - run2：`cov_ba0/cov_ba1/cov_grav1` 25.649（+0.84 s）→ `bg2` 25.750；
  - run3：`grav0` 25.775（+0.61 s）→ `grav1` 25.875 → `cov_ba1` 25.985。
- turn 阶跃响应（turn−2…−0.2 s 对 turn+1…+3 s，按基线 std 归一）三跑排序高度一致：

| 排序 | run1 | run2 | run3 |
| --- | --- | --- | --- |
| 1 | `cov_ba1` 2527σ | `cov_ba1` 3157σ | `cov_ba1` 2466σ |
| 2 | `cov_ba0` 1780σ | `cov_ba0` 1899σ | `cov_ba0` 1414σ |
| 3 | `cov_grav1` 928σ | `cov_grav1` 1022σ | `cov_grav0` 939σ |
| 4 | `cov_grav0` 894σ | `cov_grav0` 982σ | `cov_grav1` 930σ |
| 5 | `ba_norm` 111σ | `ba_norm` 103σ | `ba_norm` 90σ |

- 判读：转向时滤波器对**加速度计零偏与重力**的不确定度先爆炸，随后才是位置协方差与轨迹误差；
  这是“哪个量先异常”的定位结果。它仍不能区分“输入加速度在转向时不成立”与“LIO 模型/可观测性
  在转向时退化”，两者都需另卡验证（例如 IMU 加速度对真值、离线重放），本卡不调参。
- 观测器副作用边界：dump 每帧 flush 会轻微改变时序；run1 PASS 不作为“dump 改善”证据。

## 4. 交付边界

- 不改算法参数、阈值、launch、yaml、判据；默认 `debug/state_dump_en=false`，生产路径不变。
- Stage A 仍 2/3 FAIL；R5-01 未达正式出口；不写“已解决”。
- 连续 3 轮 FAIL 停手规则：本卡为一次性定位卡，未做参数迭代；若后续调参卡连续 3 轮 FAIL 应停手。
- 失败原件保留；只 commit 不 push。

## 5. 证据

- `run{1,2,3}/state.jsonl`（419/419/418 帧，23×23）、`analysis/state_analysis.json`、`state_series.csv`；
- `run{1,2,3}/analysis_turn/turn_contract.json`、`odom.jsonl`、`gt.jsonl`、`cloud_time.jsonl`、
  `temp_diff.txt`、`run{1,2,3}_console.out`、`run{1,2,3}.rc`；
- `build.log`/`build.rc`、`install_identity.txt`、`source_sha_before_h/cc.txt`、`source_sha_after.txt`；
- 辅助节点清理记录（见 `teardown_check.txt`）。