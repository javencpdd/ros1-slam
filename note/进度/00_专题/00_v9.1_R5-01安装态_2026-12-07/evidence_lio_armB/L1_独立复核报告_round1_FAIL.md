# T-20261208-50 独立 L1 复核报告（Stage A 仿真 B 组：载体限幅 1.0/1.0 三跑）

- 复核单元：`T-20261208-50`（B 组三跑：A④/回环/内态 + 斜坡生效证据；对照臂 A＝T-48 run1–3）
- 会话：L1 独立复核会话（2026-12-08 18:45–18:56 CST，只读，非施工者）
- 复核者：独立 L1 复核者（Qoder；未参与本卡施工）
- 被审提交：`3efd7b80a7a331a58bb58c4bd8fd254c2537a29e`
- 基线父：`37a000370f4ed9e267f6445045e5ea9fa15b7b4b`（＝`origin/main`，本卡仅此 1 个未推送提交）
- 日期：2026-12-08（CST）
- 临时目录：`/tmp/l1_t50/`（独立复算脚本 `recheck.py` 与输出 `recheck_out.json`）
- 唯一仓内写入：本文件（`evidence_lio_armB/L1_独立复核报告.md`）
- 硬约束遵守：未重跑 Stage A；未 `git add/commit/push`；除本文件外未落盘仓内任何文件。

## 总评：**FAIL**（仅 2 处文档级读数订正＋1 处措辞建议；范围/源码/数据/判定/边界均成立，无需重跑）

- 数据面全部可复算：GT 斜坡语义、IMU 切换窗脉冲、GT 几何、回环误差等均以独立脚本从 `gt/imu/odom.jsonl` 复算，与机读件逐值一致。
- FAIL 原因是 **README 两处读数与机读件/console 不符**（§0 A 组「A③ 漂移」两格、§2 三跑启动时间），属可一行订正的文档缺陷，不改变任何结论、不涉及代码与判据。

## 逐条结论

### 1. 范围与禁改 — **PASS**
- `git show --name-status 3efd7b80` 实含：插件 1 件（M）、`scripts/verify` **5 件**（新增 `lio_armb_diag.sh`、`lio_armb_compare.py`；修改 `lio_stagea_imu_probe.py`、`lio_stagea_imu_run.sh`、`lio_stagea_imu_diff.py`）、`evidence_lio_armB/` 51 件、矩阵 1 件（M）。任务卡文字「6 件」与括号枚举（2 新＋3 改＝5）不符，实为 **5 件**，提交内容与枚举一致、无越界。
- 禁改路径 diff 为空：`navigation/vendored`、`navigation/algorithms`、`scripts/verify/gate_chain.txt`、`lite3_gazebo_sim/urdf`、`lite3_gazebo_sim/launch`（`git diff 3efd7b80^..3efd7b80 -- …` 无输出）。
- 插件源码（读 `3efd7b80` 版）：
  - `rosnode_->param("lite3_planar_drive/lin_accel_limit", lin_accel_limit_, 0.0)`、`…/ang_accel_limit … 0.0`，成员默认 `0.0` ⇒ **默认 0＝关闭**；
  - `stale`（命令超时）分支 `cmd_ = Twist()`，且限幅启用时 `stale_now` 直接置 `vx_app_=vy_app_=wz_app_=0` ⇒ **超时仍立即零速**；
  - 默认路径不下发限幅块，行为与旧版等价。
- 生产配置零泄漏：仓内 `*.launch/*.urdf/*.xacro/*.yaml` 与容器 `install/share` 均 grep 不到 `*accel_limit`；仅 `/tmp` 实验 launch 设参（`temp_diff.txt`）。

### 2. 斜坡语义自产验证 — **PASS**（读数见下表「自产读数」）
- 由 `runB*/gt.jsonl` 独立拟合：`out` 启动速度斜率 **1.000/1.000/1.000 m/s²**、`back` 启动 **0.998/0.998/0.998**、`post` 减速 **−1.000**（均为 1.0 限幅的预期值）；`turn` 角速率上升斜率 **0.983/0.983/0.984 rad/s²**，到达 0.5 rad/s 用时 **0.54/0.53/0.54 s**（≈0.6 s 到 0.6 rad/s）——与卡面「约 1.0 m/s²、约 1.0 rad/s²、~0.6 s」一致。
- `back` 段角速率衰减斜率 **−0.958/−0.964/−0.962 rad/s²**、衰减止于 **0.54 s**、衰减窗内额外转角 **9.91/9.94/9.92°**（与回程相位总 +10.01/+10.05/+10.02° 自洽）。
- 由 `runB*/imu.jsonl` 独立复算切换窗 `[b−0.25, b+0.5]`：峰值 **9.869–12.010 m/s²**、单帧 Δv **0.0493–0.0600 m/s**、积分 **7.372–7.502**（≈9.8×0.75 s）；`|acc|≥30` 计数 **各恰 1 次**（t=0.196/0.219/0.258 s，186.1–186.2 m/s²，生成落地）。
- 对照 A 组原件（`evidence_lio_stagea_imu/run{1,2,3}/imu.jsonl` 独立复算）：逐相位峰值 100.289/83.761/104.312/111.692（run1）、≈100.29（run2）、≈100.28（run3）；单帧 Δv 最大 0.5585/0.5015/0.5015；`|acc|≥30` 计数 4/5/5。机读副本 `A_run*_imu_readings.json` 与原件全部共享字段逐值一致（唯一增量：新增 `count_ge30` 字段，值 4/5/5 与我复算相同）。

### 3. A/B 数值一致（≥8 项抽查） — **FAIL**（12 项逐值一致；2 格取数源不符，见订正 1）
逐值一致项：
1. B `fly_ratio`：console 0.0922/0.0823/0.0339 ＝ `ab_compare.json` ＝ README/矩阵；
2. B `drift`：console 0.913/0.669/0.747 ＝ README/矩阵；
3. B 回环误差：`ab_compare` ＝ `imu_readings.loop_error` 225.166/119.715/178.910（我独立复算逐位相同）；
4. B 切换窗峰值：`ab_compare.peak_absacc_max` ＝ `transition_metrics` 12.008/12.010/12.007；
5. B GT 几何：README §0/§3 ＝ `gt_geometry`（out 4.851/4.852/4.868；turn 180.06/177.03/177.99；back yaw +10.01/+10.05/+10.02；start_end 0.914/0.669/0.747）；
6. B cov 首持续：`ab_compare` ＝ `state_analysis.first_anomaly` 27.871/28.154/27.204（turn 后 +1.108/+1.219/+1.141 s）；
7. A `fly_ratio`：`ab_compare` ＝ A console 0.1535/0.1334/0.1377；
8. A 回环误差：`ab_compare` ＝ A 副本 574.663/333.159/390.832（独立复算相同）；
9. A 组副本 vs 原件：共享字段逐值一致（仅 `spikes.count_ge30` 增量）；
10. A cov 首持续：`ab_compare` ＝ A `state_analysis` 26.36/26.552/26.351；
11. §4 表 GT 速度变化 ＝ `transition_metrics.gt_dv_abs`（B1 0.43/0.50/0.50/0.50；B2 0.43/0.50/0.49/0.50；B3 0.45/0.50/0.49/0.50）；
12. §5 表 turn 起点/局部 0.15 m（+0.008/+0.023/+0.051 s）＝ 机读件。
不符项（订正 1）：README §0 A run2/run3 的「A③ 漂移」取 0.496/0.486（实为 `gt_start_end_m`），console `drift=` 为 **0.494/0.485**；B 行与其余列无误。

### 4. 两处混杂识别 — **PASS**
- **回程 +10° yaw 为 B 组特有**：A 组 back 相位 yaw 变化 +0.04°/0.00°/0.00°，B 组 +10.01/+10.05/+10.02°，且机制可复算（wz 由 0.6 按 1.0 rad/s² 衰减 0.54 s 期间继续转 ~9.9°），README §3/§7 与矩阵 §10 已如实登记为执行副作用，并写明「A④/回环改善量不可单独归因于脉冲消除」。
- **B1 振荡为 B 组内孤立**：`alternation_by_phase.post.alt_median` B1 11.043 vs B2/B3 0.011；原始 IMU 复核 B1 post `gyro_y` ±0.103/0.107、相邻符号翻转 1018/1028（≈100 Hz 交替），B2/B3 仅 ±0.03–0.04、翻转率约 50%（噪声）⇒ B2/B3 无此振荡；B2/B3 无振荡仍发散，支持「振荡非必要因素」；README §6 亦注明与 A run1（T-48）同型。
- **结论句边界**：README §0/§7、矩阵 §10、提交信息均只写「**消除速度阶跃不足以恢复定位**（非充分）」与「脉冲已消除」，未写「脉冲为发散原因已证」。
- **范围声明**：明确「不进入 M2 四工况复验、不改写 Stage A 结论、R5-01 仍未达正式出口」（README §7/§9、矩阵 §10）。

### 5. 代际/加载证据 — **FAIL**（实物均 PASS；README §2 启动时间三处错误，见订正 2）
- 代际实物（容器 `r5-builder`，只读核对）：`identity.json` sha256＝**7527e1e19c4f…8aeeb**（＝`generation_identity.txt` 的 identity_sha256）；`install/lib/liblite3_planar_drive.so` sha256＝**65f8b6a8827a…58510**（＝所记 lib sha）；`strings` 含 `accel_limit`；`install.ready.json` 存在且其 `identity_sha256` 相符；`identity.json.generation.build_key`＝目录名 **4806aadd…592**；代际 src 视图内 `lite3_planar_drive.cpp` sha256＝**afe41d1998…452fc**，与被审提交源码逐字节一致。
- `plugin_load_lines.txt`：容器原件 `/tmp/m2_payload/logs-20261208_{103545,103910,104145}/gazeboA.log` **各恰 1 条**加载行，均含 `lin_accel_limit=1.000 ang_accel_limit=1.000`；加载时刻 1796726164.50/1796726368.92/1796726524.16=**18:36:04/18:39:28/18:42:04 CST**，分别先于三跑 pre→out（18:36:41/18:40:09/18:42:40 CST），并与 `temp_diff` 的 `/tmp` launch 创建秒（18:35:45/18:39:10/18:41:45 CST）一一对应；同批 A 组旧日志（092634…）无参数字段，符合「旧 lib 未含该参数」。
- `build.log`：于 `4806aadd…` 路径下构建，含 `lite3_planar_drive` 目标编译/链接（liblite3_planar_drive.so）；文中 VTK 缺文件告警为系统包噪声，非构建失败。
- 不符项（订正 2）：README §2 写「启动时间 **18:16/18:19/18:24** 与三跑对应」，实际为 **18:35:45/18:39:10/18:41:45**（launch 创建）或 **18:36:04/18:39:28/18:42:04**（插件加载行）；该时间无法指向任何一条实测日志。

### 6. 边界 — **PASS**
- `origin/main=37a000370f4ed9e267f6445045e5ea9fa15b7b4b`，HEAD=被审提交，`git rev-list --count origin/main..HEAD`＝1；无任何远端分支包含 `3efd7b80`（未 push）；暂存区为空；`run8_diag/scan.log` 仅为工作区未暂存改动、不在被审提交。
- 证据目录 21 MB，全部为文本/JSONL/CSV（最大 3.5 MB `imu.jsonl`），无 bag/pcd/大数据异常；`probe.log/probe.pid` 等为正常小件。

## 自产读数（独立脚本复算，仅摘主表）

| 跑 | out 斜率 (m/s²) | back 斜率 | turn 角速率斜率 (rad/s²) / 到 0.5 rad/s | back 衰减斜率 / 额外转角 | 切换窗峰值 (m/s²) | 帧 Δv 峰 (m/s) | \|acc\|≥30 | 回环末端误差 (m) | cov 首持续 (s) / turn 后 | console drift |
|---|---|---|---|---|---|---|---|---|---|---|
| B1 | 1.000 | 0.998 | 0.983 / 0.54 s | −0.958 / 9.91° | 9.876–12.008 | 0.0600 | 1 | 225.166 | 27.871 / +1.108 | 0.913 |
| B2 | 1.000 | 0.998 | 0.983 / 0.53 s | −0.964 / 9.94° | 9.869–12.010 | 0.0600 | 1 | 119.715 | 28.154 / +1.219 | 0.669 |
| B3 | 1.000 | 0.998 | 0.984 / 0.54 s | −0.962 / 9.92° | 9.875–12.007 | 0.0600 | 1 | 178.910 | 27.204 / +1.141 | 0.747 |
| A1 | 阶跃（无法拟合） | — | — | — / 0.00° | 83.761–111.692 | 0.5585 | 4 | 574.663 | 26.360 | 0.493 |
| A2 | 阶跃 | — | — | — / 0.00° | 100.285–100.291 | 0.5015 | 5 | 333.159 | 26.552 | 0.494 |
| A3 | 阶跃 | — | — | — / 0.00° | 100.276–100.300 | 0.5015 | 5 | 390.832 | 26.351 | 0.485 |

（A1 的 turn 相位峰 83.76 低于「A 100–112」分档；该分档为逐跑最大值口径，README/矩阵用法一致，仅提示。）

## 订正清单（一行级）

1. `evidence_lio_armB/README.md` §0 表：A run2 的「A③ 漂移」`0.496` → **`0.494`**；A run3 的 `0.486` → **`0.485`**（取 console `drift=`；或将该列注为 gt_start_end 并另列，二者不可混用）。
2. `evidence_lio_armB/README.md` §2 表：「启动时间 18:16/18:19/18:24」→ **「18:35:45/18:39:10/18:41:45 CST（launch 创建；加载行 18:36:04/18:39:28/18:42:04）」**。
3. （建议，非阻断）§6「acc 峰值 ~14.76」实为 post 振荡峰（`phases.post.acc.norm_max=15.097`，14.76 可在 spikes 列表溯源）；建议改「振荡峰 ~14.8（相位 max 15.10）」。

## 命令摘要（全部只读；`timeout` 包裹）

- `git show --name-status/--stat 3efd7b80`；`git diff 3efd7b80^..3efd7b80 -- navigation/vendored navigation/algorithms scripts/verify/gate_chain.txt …/urdf …/launch`（空）；`git rev-parse`、`git rev-list --count origin/main..HEAD`、`git branch -r --contains`、`git diff --cached --name-only`、`git status --short`。
- 读插件源码 diff（默认值/stale 分支）；grep 生产 launch/urdf/yaml 与容器 `install/share`。
- 独立复算：`python3 /tmp/l1_t50/recheck.py`（自写实现：相位边界 cmd.wall→imu stamp 插值、GT 速度/角速率最小二乘斜率、切换窗统计、几何/回环对齐复算）。
- 容器只读核对（`docker exec`）：`sha256sum identity.json install.ready.json install/lib/liblite3_planar_drive.so devel/…`；`strings … | grep accel_limit`；`grep "lite3_planar_drive] loaded" /tmp/m2_payload/logs-20261208_*/gazeboA.log`；`date -d @<epoch>` 时间换算。

## 复评条件

- 仅需按「订正清单」1、2 修正文档（两行），无需重跑 Stage A、无需重建代际；订正后本报告范围内所有判据即为 PASS，可按 L1 收口流程归档。