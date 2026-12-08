# T-20261208-48 · 独立 L1 复核报告（二轮，只读，纯离线）

> 复核单元：`T-20261208-48` L1 二轮（Stage A 转向 IMU 输入正确性：陀螺坐标口径订正 + 加速度补测）
> 复核者：独立 L1 新 session（Qoder，只读，非施工者）
> 会话：本轮独立二轮复核 session，2026-12-08（CST；复核时刻 17:57）
> 被审提交（完整 40 位）：`6c1b78d73eed32590c3eded20f3d009d7bb66be4`
> （docs(T-20261208-48): 按 L1 首轮订正证据文档与 run3 机读件）
> 前置提交：`61645576f67c9dfdf7f2c5807fc4750a3c01edad`（陀螺口径订正）、
> `79252062031f6bd12047f048738b81468c6e67c4`（Stage A 加速度实测分析）
> 卡基线父：`f67401de9adca6262298d50524a2861ffc9b8dd3`
> 日期：2026-12-08（CST）
> 临时目录：`/tmp/l1_t48_r2/`（`run{1,2,3}_imu_readings.json`、`gyro_frame_readings.json`、`deep_compare.py`）
> 唯一仓内写入：本文件。未 `git add`/`commit`/`push`；未改判据/配置/数据；未重跑 Stage A 仿真
> （只跑离线脚本复跑与独立自查）。
> 复核时刻：HEAD=`6c1b78d7`；`origin/main=5b84bc33dd57ec78aa87e98c37bdc0a012b0da71`（未推进；领先 24 未推送）

## 0. 总评

**FAIL（6 个复核单元：第 4 单元 FAIL，其余 5 单元 PASS；仅 1 个阻塞项，一行级、不需重跑）。**

首轮 10 条一行级订正**逐条落地、我逐条自产复核通过**；全部核心读数自产复现且与在册机读件一致：

- 差分复跑：run1/run2/run3 `imu_readings.json` 与陀螺 `gyro_frame_readings.json` 递归深比对
  **4 件全部 0 差异**（run3 `ordering` 已由 null 重生成并首次自含）；两脚本 `--selftest` 全 PASS。
- spikes 全表（14 行）与 README §4.1 逐格一致；相位切换偏移范围实算 **3–79 ms**（run1 {44,3,5,3}、
  run2 {79,8,6,6}、run3 {30,4,4,6}）；run3 偏移 **30/4/4/6**、run2 back **Δv_gt=0.462** 均为机读件原值。
- run1 post 自产：`gyro_y` p10/p90=**∓0.0867**、符号翻转率 **0.989**、与 acc_x 相关 **0.953**
  （back：∓0.090/0.092、0.990、0.969；run2/run3 基线中位 |ω_y| 0.0066–0.0070）。
- run3 `ordering` ↔ `analysis/state_analysis.json` **逐字段一致**：turn_start 25.5、
  cov_ba1 首持续 26.351=**+0.851 s**、12 项 first_anomaly 异常戳全等。
- init bundle：run2 |mean| 9.812 / 剔除落地帧 9.5016（G/|mean|=1.0325，抬高 3.27%）；
  run3 9.8138 / 9.4741（1.0355，3.59%）——README §3.2 新口径逐字成立。
- `common.imu_topic`：三跑 meta `/mapping/imu_topic` 均 **null**；`faster_lio_outdoor.yaml:2-3`
  为 `common: imu_topic: /livox/imu`（README §2 订正正确）。

**唯一阻塞项（FAIL 原因）**：`LIO_CAUSE.md` §14 仍保留首轮 §3.2-4 已判定「与机读件不符」的同一误句
——「（首帧落地冲击只进均值末位/经验协方差）」：机读件 `init_bundle` 显示落地帧把 |mean| 抬高
**3.27%/3.59%**（9.5016/9.4741→9.812/9.814，差在十分位），不是「末位」；且与订正后 README §3.2
互相矛盾。该提交已改动 §14 相邻行（Δv 与 ω_y），此句为**订正 6 的孪生残留**，一行可改、不需重跑。

本报告不构成正式出口，不代签 done，不代发许可结论。

## 1. 首轮 10 条订正逐条核验 — PASS（10/10 落地）

对照首轮报告 §7 与 `git show 6c1b78d`（4 件：README、LIO_CAUSE、run3/imu_readings.json、首轮报告归档）：

| # | 首轮要求 | 现状 | 自产核对 |
|---|---|---|---|
| 1 | README §4.1 run3 四行偏移 41/2/6/2→**30/4/4/6 ms**；run2 back Δv_gt **0.462** | 已改（diff 行级可见） | `run3/imu_readings.json#spikes` 实算 30/4/4/6；run2 back 0.462 ✓ |
| 2 | 范围统一 **3–79 ms**（§0/§4.1 表头/LIO_CAUSE §14） | 三处均已为 3–79 | 全表 12 个相位切换实算 min 3、max 79 ✓ |
| 3 | 「四跑均复现」→「**三跑**均复现（每跑 4 个相位切换）」 | 已改（§0） | 证据仅 run1–3、各 4 次 ✓ |
| 4 | LIO_CAUSE §14：Δv_imu 分跑列示 + 生成落地归属 | 「（run2/3）=0.501–0.502（run1 0.419–0.558）」「各 4 次；run2/run3 另有生成落地 186」 | run1 0.419–0.558、run2/3 0.501–0.502 ✓ |
| 5 | §3.2 落地帧改写：|mean| 9.5016/9.4741→9.812/9.814、约 3%、不计则 G/|mean|=1.0325/1.0355 | README 已逐字改写 | 机读件 norm/norm_excl 实算 3.27%/3.59%、1.0325/1.0355 ✓ |
| 6 | 「gyro 无对应」→ ω_y 同步 100 Hz 交替（幅值/翻转/相关） | §0/§4.2/LIO_CAUSE 三处已改（±0.087、翻转 0.99、相关 0.94） | 自产见 §2.2（±0.0867–0.092、0.989–0.990、0.953–0.969）✓ |
| 7 | §2 「`/mapping/imu_topic`」→「`common.imu_topic`（yaml:2-3；meta 为 null）」 | 已改 | meta 三跑全 null；yaml:2-3 实读 ✓ |
| 8 | 重生成 `run3/imu_readings.json`（ordering 非 null） | 已重生成（单 hunk：null→29 行 ordering） | 与复跑递归 0 差异；ordering 已含 ✓ |
| 9 | §5 脉冲口径统一并注明（相位口径 +3/+8/+4） | 表头「转向脉冲（距相位起）」+3/+8/+4 | spikes turn 偏移 3/8/4 ✓；+0.83/+0.87/+0.85 s = ordering 0.827/0.869/0.851 ✓ |
| 10 | 判读改读数式、机制列候选（提交说明含 §4.1/§4.2 改写） | §4.1「判读（读数级）…列为候选机制（待 §7 臂 B 验证）…不称其为传感器数据错误」；§4.2「判读（读数级）…机制候选为接触/速度控制振荡」 | 未写「已证实因果」✓ |

附：首轮报告 `L1_独立复核报告.md` 已随本提交归档（227 行），与工作树 `L1_独立复核报告_round1_FAIL.md`
**逐字节一致**（`git show 6c1b78d:… | diff -` = IDENTICAL），无篡改。

## 2. 自产抽查（读数全部自产，≥4 项） — PASS

### 2.1 spikes 全表与两处关键读数

| 跑 | 相位 | 偏移 (ms) | \|a\| (m/s²) | Δv_imu | Δv_gt | README §4.1 |
|---|---|---|---|---|---|---|
| run1 | out/turn/back/post | 44/3/5/3 | 100.289/83.761/104.312/111.692 | 0.501/0.419/0.522/0.558 | 0.449/0.474/0.411/0.448 | 逐格一致 |
| run2 | pre（落地）/out/turn/back/post | —/79/8/6/6 | 186.123/100.291/100.286/100.285/100.287 | 0.931/0.501×4 | 0.566/0.487/0.487/**0.462**/0.387 | 逐格一致 |
| run3 | pre（落地）/out/turn/back/post | —/**30/4/4/6** | 186.118/100.300/100.276/100.276/100.276 | 0.931/0.502/0.501×3 | 0.566/0.412/0.412/0.412/0.337 | 逐格一致 |

- 任务点名的 run3 偏移 30/4/4/6、run2 back Δv_gt 0.462 **与机读件/README 三方一致**。
- 范围 3–79 ms 成立；run2 back |a| 100.285 显示 100.29 属 0.005 半位舍入（与首轮同口径，不计错）。

### 2.2 run1 post（及 back）gyro_y 自产统计

| 段 | n | 中位\|ω_y\| | p10/p90（有符号） | 符号翻转率 | corr(ω_y, acc_x) |
|---|---|---|---|---|---|
| run1 post | 1122 | 0.0786 | **∓0.0867** | **0.989** | **0.953**（剔尖峰 0.987） |
| run1 back | 1776 | 0.0825 | ∓0.0898/0.0920 | 0.990 | 0.969（剔尖峰 0.988） |
| run2/3 各相位基线 | 1056–1954 | 0.0066–0.0070 | ≈∓0.013 | 0.48–0.51 | ≈0 |

- README/LIO_CAUSE 的「±0.087 rad/s、符号翻转 0.99、与 acc_x 相关 0.94」与自产读数同量级同方向：
  ±0.087 = post 的 p10/p90 幅值；0.99 成立；相关 0.94 相对自产 0.953–0.969（原始窗口）/0.946
  （turn+back+post 合并窗）为**保守下限**，不构成过度声称，无订正要求（如需可注明口径）。
- 「run1 专属、run2/run3 无」成立。

### 2.3 run3 ordering ↔ state_analysis 一致性

- `ordering.turn_start=25.5` = `state_analysis.turn_start=25.5`；`first_cov_ba_grav_sustained=26.351`
  = cov_ba1 首持续（sustain=3）→ **+0.851 s** = `first_cov_after_turn_s` ✓。
- `ordering.first_internal_anomaly` 12 项与 `state_analysis.first_anomaly` **逐键逐值相等**。
- `turn_local_015`：25.557（+0.061 s）与 README §5 run3 一致；`ordering.first_015m_stamp=2.989`
  （锚点口径，dz=−0.47 m 初始 z 瞬态，README §4.2/§5 已注明），负值 −22.511 s 属该口径固有。

### 2.4 两脚本 `--selftest` 与 README §8 差分复跑

- `lio_gyro_frame_correct.py --selftest`：3/3 PASS（正方向恢复 [0,0,0.6]；反方向 30.000°；正控 15.000°/Y）。
- `lio_stagea_imu_diff.py --selftest`：2/2 PASS（静止比力 [−2.539,0,9.476]；四元数正控 15.00°/Y）。
- 差分复跑（`--out /tmp/l1_t48_r2/`，`--real-dir evidence_lio_simreal`）vs 在册件，递归深比对：
  run1、run2、run3、gyro_frame_readings **4 件全部 0 差异**（含 spikes/init_bundle/force_model/tf/ordering/real 块；
  run3 ordering 首次与在册一致）。陀螺复跑：旧 −3.280%/−3.264% → 新 +0.114%/+0.144%，mount 15.00°/14.98°。
- 复跑件 sha256：`9f71960b…`（run1）/`fa4e674e…`（run2）/`ab383102…`（run3）/`cdd311a3…`（gyro）。

### 2.5 附加自产核对

- init bundle（JSON 实算）：run2 n=569/n_excl=568、norm 9.812（G=0.999796）、norm_excl 9.5016
  （G/|mean|=1.0325）、spike_in_bundle=1、抬高 3.27%；run3 n=520/519、9.8138（0.999617）/9.4741（1.0355）、
  3.59% —— README §3.2 每个数字成立。
- meta：三跑 `/mapping/imu_topic` 均 null；yaml `common.imu_topic: /livox/imu` 位于第 2–3 行。
- 参考真实机与 §3.4/§3.3 等其余读数本轮未重算（首轮已复现且本提交未触碰对应载体）；本提交仅改 4 件文档/机读件。

## 3. 判读口径 / 方案 / Stage A 出口 — PASS

- §4.1/§4.2 已改为读数式表述：机制（SetLinear/SetAngularVel 瞬时改速；接触/速度控制振荡）均写为
  **候选**并指向臂 B 验证；§7 保留「若限幅后发散消失，才可把速度阶跃列为已证实输入缺陷」。
  未出现「已证实因果」。§0 决策行、§6 候选排序与 §7 方案未被本提交改动（diff 无对应 hunk）。
- 决策方案保持：单变量（载体/cmd 入口加速度限幅斜坡，a_max≈1.0 m/s²、ω_max≈1.0 rad/s²）；
  臂 A=run1–3（已备）、臂 B=限幅后三跑（每臂 ≥3）；**未执行**（仓内无臂 B 目录/新代际）。
- 未动 LIO 算法参数/外参开关/判据/安装代际：禁改面 diff 0 字节（见 §5）；范围 diff 无 launch/yaml/urdf。
- Stage A 出口条件保持：README §9「A④<1% + LIO/GT 回环一致且连续三轮可重复 + M2 四工况复验通过」；
  `STAGE_A_INSTALL.md` 不在本卡 diff。

## 4. 文档自洽（本轮新查） — FAIL（1 行）

1) **阻塞项**：`LIO_CAUSE.md` §14 首 bullet 末句仍为「…⇒ **初始化 G 归一化契约成立**（首帧落地冲击
   **只进均值末位**/经验协方差）」。与机读件不符（run2/run3 落地帧抬高 |mean| 3.27%/3.59%，差在十分位，
   非末位；不计则 G/|mean|=1.0325/1.0355），并与订正后 README §3.2（「约 3%；不计则 1.0325/1.0355」）
   互相矛盾。属首轮 §3.2-4 判定的孪生残留（订正 6 仅点名 README；本提交已改 §14 相邻行但未改此句）。
   **一行级订正见 §7-1，不需重跑。**

2) O 级（不阻塞，随 §7-1 顺手可改，见 §7-O1）：LIO_CAUSE §14 时序行「转向脉冲 **+0～8 ms**」在 §5
   统一为相位口径（+3/+8/+4）后成为口径混合（0 为 state 口径、8 为相位口径），建议「+3～+8 ms
   （距相位起）」或口径无关的「≤8 ms」。
3) O 级（见 §7-O2）：LIO_CAUSE §14「即载体以 SetLinear/SetAngularVel 瞬时改速，IMU 如实测到阶跃——
   **传感器数据不错，是载体运动不连续**」仍为机制断言，而 README §4.1 已改为候选机制待臂 B；
   建议对齐（首轮 O1 残留）。
4) O 级（见 §7-O3）：run3/imu_readings.json `ordering.turn_spike_offset_ms=0.0` 为 **state 口径**
   （run2 同 0.0、run1 3.0），与 README §5 相位口径 +4/+8/+3 ms 并存；建议 §5 补一句口径注。

除上述外，README 全表（§0/§2/§3.2/§4.1/§4.2/§5）与机读件逐项一致；LIO_CAUSE §13/§14 的新改行
（3–79、Δv 分跑、ω_y）与机读件一致。

## 5. 范围与边界 — PASS

- `git diff f67401de..6c1b78d --stat`：**55 件，+66679/−2**，仅 `scripts/verify`（6 件，5A+1M）
  + `evidence_lio_stagea_imu/`（46 件：原 45 + 首轮报告归档）+ `evidence_lio_simreal/`（2 件 A，
  real_imu_all/real_odom_all）+ `LIO_CAUSE.md`（M）。本提交 6c1b78d 仅 4 件：README、LIO_CAUSE、
  run3/imu_readings.json、L1 报告（归档）。
- 禁改面 `git diff f67401de..6c1b78d -- subprojects navigation/vendored
  navigation/robots/drivers/lite3_drivers/scripts/sim_adapter.py
  navigation/algorithms/mapping/lite3_slam/config scripts/verify/gate_chain.txt`：**0 字节**；
  范围 diff 无 `*.launch/*.yaml/*.urdf/*.xacro`（0 件）。
- `origin/main=5b84bc33dd57ec78aa87e98c37bdc0a012b0da71` 未推进（HEAD 领先 **24** 未 push）；
  父链核对：6c1b78d^=79252062、7925206^=61645576。
- 证据目录无 `*.py/*.sh/*.launch` 代码副本（0 件）；T-47 报告 `evidence_lio_simreal/README.md` 未动。
- 工作树残留均为复核前既有：`D L1_独立复核报告.md`（round1 改名）、`M evidence_scan_obs/run8_diag/scan.log`
  （被审三笔 0 次触碰）、`?? L1_独立复核报告_round1_FAIL.md`；暂存区 0 件。本复核只写本文件；
  临时件全在 `/tmp/l1_t48_r2/`；未启动 ROS/容器，未重跑仿真。

## 6. 可交付性 — PASS（待 §7-1 一行修正后即齐备）

- 「输入侧定位 + 单变量方案待裁」四要素齐备：证据（run1–3 原始件 + 机读件 + 真机对照）、读数
  （§3.3/§3.4/§4.1/§4.2/§5，本轮重点项已自产复现）、候选排序（§6，陀螺候选已撤销、速度阶跃列①、
  接触振荡监控、点云/外参保留）、方案（§7 单变量、每臂 ≥3、未执行、风险与读数清单明确）。
- 缺证情况：无新增缺证；唯一待办是 §7-1 的一行文档修正（不涉及数据/判据/代码）。

## 7. 一行级订正清单（交施工者）

1. **（阻塞）** `LIO_CAUSE.md` §14：将「（首帧落地冲击只进均值末位/经验协方差）」改为
   「（落地帧使 |mean| 由 9.5016/9.4741 抬到 9.812/9.814，约 3%，不计则 G/|mean|=1.0325/1.0355；
   方向不变 ≤0.001°；经验协方差被配置值覆盖）」——与 README §3.2 同口径。不需重跑。
2. O1：`LIO_CAUSE.md` §14 时序行「转向脉冲 +0～8 ms」→「+3～+8 ms（距相位起）」或「≤8 ms」。
3. O2：`LIO_CAUSE.md` §14「传感器数据不错，是载体运动不连续」→ 与 README §4.1 对齐的读数式
   （「读数与命令速度跃变同相位；机制候选待臂 B 验证」）。
4. O3：`evidence_lio_stagea_imu/README.md` §5 补一句「ordering 块 turn_spike_offset_ms 为 state 口径
   （run1/2/3=3.0/0.0/0.0），本表为相位口径」。

## 8. 复核命令摘要（复跑/分析命令均加 timeout 300、只读）

- `git rev-parse HEAD|origin/main|6c1b78d^|79252062^`；`git show 6c1b78d --stat`；
  `git show 6c1b78d -- README.md LIO_CAUSE.md run3/imu_readings.json`；
  `git diff f67401de..6c1b78d --stat|--name-status`；禁改面 6 路径 diff（0 字节）；`git branch -vv`；
  `git rev-list --count origin/main..HEAD`；`git show 6c1b78d:…L1_独立复核报告.md | diff - 工作树round1`。
- `python3 scripts/verify/lio_gyro_frame_correct.py --selftest`；
  `… --sim-dir evidence_lio_turn/run1_default --sim-dir …/run2_slow --out /tmp/l1_t48_r2/gyro_frame_readings.json`。
- `python3 scripts/verify/lio_stagea_imu_diff.py --selftest`；
  `… --run evidence_lio_stagea_imu/run{1,2,3} --out /tmp/l1_t48_r2/run{1,2,3}_imu_readings.json --real-dir evidence_lio_simreal`。
- `python3 /tmp/l1_t48_r2/deep_compare.py`（递归深比对，0 容差）；独立统计脚本（spikes 全表/偏移范围、
  run1 post/back 的 gyro_y p10/p90/翻转率/corr、init_bundle norm、meta/yaml、ordering↔state_analysis）。
- 源码/配置实读：`faster_lio_outdoor.yaml:2-3`；`run{1,2,3}/meta.json`；`run3/analysis/state_analysis.json`。

## 9. 附：关键自产读数与哈希

- spikes：run1 {44,3,5,3}、run2 {79,8,6,6}、run3 {30,4,4,6} ms；范围 3–79 ms。
- run1 post：p10/p90 ∓0.0867、med|ω_y| 0.0786、翻转 0.989、corr 0.953；back：∓0.090/0.092、0.0825、0.990、0.969。
- run3 ordering：turn_start 25.5；cov_ba1 26.351（+0.851 s）；first_anomaly 12/12 戳与 state_analysis 全等。
- init bundle：run2 9.812/9.5016（0.999796/1.0325，+3.27%）；run3 9.8138/9.4741（0.999617/1.0355，+3.59%）。
- 复跑件 sha256：run1 `9f71960be5f475571a1e84ec1756db347bf7b56c21145380f559b4fa0f4c4288`、
  run2 `fa4e674e3de8bb5ecbab80538549393ae48c24220758996b4332e2b23847f460`、
  run3 `ab383102afd1bc2585fbdd68671989908e55dabd099875133b1d4323f85e6204`、
  gyro `cdd311a33bc7d539ae9d35b0912402844ed848ca1c0e7ddbd90bfff847e3d49e`。

—— 复核结束。总评 FAIL：10 条订正全部落地、核心读数全部自产复现、范围/边界/方案合规；
唯一阻塞为 LIO_CAUSE §14 一行孪生残留（与机读件不符、与 README §3.2 矛盾），一行级修正后
即满足本卡验收口径（不改算法参数/外参开关/判据）。