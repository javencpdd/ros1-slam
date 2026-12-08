# T-20261208-52 独立 L1 复核报告

- 复核单元：`T-20261208-52` Stage A 转动后最早持续漂移环节定位与点云补录
- 会话：L1 独立复核会话（2026-12-08 21:20–21:40 CST，只读，非施工者）
- 复核者：独立 L1 复核者（Qoder；未参与本卡施工）
- 被审提交：`530887b6dff8baaae8816d7543b0d512fa22b3d8`（"fix(T-20261208-52): 逐帧 CSV 统一 LF，保证提交版逐字节可复现"，2026-12-08 21:19:42 +0800）
- 父提交：`57853066d5215c122a7e69058e29a2aad8755083`（"diag(T-20261208-52): 首个持续漂移定位在扫描更新……"，21:19:30 +0800）
- 基线：`3b81e7f1`；当前分支 `main`，未 push
- 日期：2026-12-08（CST）
- 临时目录：`/tmp/l1_t52/`（独立复算 `recheck.py`、`cloud_check.py`；六跑重生成件；坐标样例；读数记录）
- 唯一仓内写入：本文件
- 硬约束遵守：未重跑任何仿真；未 `git add/commit/push`；未改代码/证据/生产文件；除本文件外未落盘仓内；命令均以 `timeout` 包裹。

## 总评：**FAIL（首轮；数据与脚本层通过，文档/证据自包含层须订正）**

- **数据与脚本层可复现**：用提交内 `scripts/verify/lio_t52_turn_frames.py` 对六个 run 重生成，`turn_frames.json` + `turn_frames.csv` **6/6 逐字节一致（12/12 文件）**；B1–B3 的 `align_check_vs_t51` 均为 `d_yaw=0.0, d_t=[0,0,0]`。
- **关键结论独立复算全部命中**：onset、最后正常帧、首个异常帧、位置 0.10/0.15 m、onset..+1 与 +1..+3 的 GT/gyro/LIO 分解、T52 云/IMU/effect/丢帧、状态 dump 首异常，均与 README §2/§3 与 `input_vs_update_6runs.json` 一致；`qyaw(R_odom)` 与 `qyaw(Ry(15°)·R_odom)` 在 ψ≈120° 的实测差为 −4.36..−4.59°，确认 §1 的坐标修正是必要且正确的。
- **但有 8 项必须订正**：其中 3 项自产读数不支持（位置上界 0.079、effect 范围 393–416、“0.15 m 晚 0.5–1.3 s”），2 项跨跑范围/口径错（+1..+3 的 −1.4..+2.5、cmd→onset“六跑”），1 项把 A③ 的 GT 回环误当 LIO 复现（`drift=0.712` vs `lio_loop=94.851`），1 项 T52 证据未入提交（`logs/` 被 `.gitignore` 排除），1 项对照退化对齐（align_n=1/2）未登记。按项目 L1 纪律（数值不符/证据缺失判 FAIL），本轮判 **FAIL（文档/证据层订正）**；核心结论方向不被推翻，订正后可二轮。
- 另注：工作区已有两处未提交改动（README 与矩阵 §12 的 0.051–0.079→0.094，正确），但不在被审提交内；见 §9①。

## 1. 改动面、边界与仓态 — **PASS（提交面）**

- `git show --stat 57853066`：37 文件、+36732，全部落在 `note/进度/…/evidence_lio_turnwindow/**`、`R5-01_RESULT_MATRIX.md`（§12 纯追加 15 行）、`scripts/verify/lio_t52_{turn_frames.py,cloud_probe.py,turn_diag.sh}`；无 vendored/生产 launch/yaml/URDF/插件源码改动。
- `git show --stat 530887b6`：仅 3 文件——`ctrl_deskewoff_run1_default/turn_frames.json`、`ctrl_deskewoff_run2_slow/turn_frames.json`（各 +1 行 `align_check_vs_t51: null`）、`scripts/verify/lio_t52_turn_frames.py`（`lineterminator='\n'`）。
- `git diff 3b81e7f1..530887b6 --name-status`：37 文件，全部为上述 evidence/脚本/矩阵；`grep scan.log` 零命中。`evidence_scan_obs/run8_diag/scan.log` 仅为工作区未暂存 ` M`，未入提交；暂存区空，未 push。
- 生产 launch/URDF/yaml/插件未改：T52 只在 `/tmp/m2_{gazebo,mapping}_t52.launch` 与 `/tmp/m2_smoke_t52.sh` 副本上设限幅/state dump；`runT52_A/logs/m2_t52.diff` 只含：
  - gazebo：`lin_accel_limit/ang_accel_limit=1.0`；
  - mapping：`debug/state_dump_en=true` + `state_dump_path=<evidence>/runT52_A/faster_lio_state.jsonl`；
  - smoke：`SIM_PKG` 与两处 `roslaunch` 路径改副本。
- 现状确认：判据定义（0.15 m 连续 5 帧）与 Stage A 出口未在提交内改写；矩阵 §12 明写“Stage A 出口未变，不启 M2 四工况”；S3 0.180 m 挂账。
- **仓态备注**：复核时 `git status --porcelain` 有 3 项未暂存——README、`R5-01_RESULT_MATRIX.md`（各 1 行 0.079→0.094，见 §9①）、`scan.log`。前两者属本卡工作区订正，尚需补提交；`scan.log` 应继续留在卡外。

## 2. 六跑可复现性 — **PASS（6/6 逐字节一致）**

重生成命令（全部 `timeout` 包裹；B1–B3 用 evidence 内 mapping 日志与 T-51 align JSON；T52 用 `runT52_A/logs/mappingA.log`；两对照无 mapping log）：

```text
python3 scripts/verify/lio_t52_turn_frames.py --run <run> --out /tmp/l1_t52/<name> \
  --mapping-log <B1|B2|B3>/mappingA.log  --align-json evidence_lio_straight/B_runB<k>_est_gt_align.json
python3 scripts/verify/lio_t52_turn_frames.py --run runT52_A --out /tmp/l1_t52/T52 \
  --mapping-log runT52_A/logs/mappingA.log
python3 scripts/verify/lio_t52_turn_frames.py --run evidence_lio_turn/run1_default|run2_slow --out /tmp/l1_t52/ctrl1|ctrl2
```

| 跑 | JSON | CSV |
|---|---|---|
| B1 / B2 / B3 | IDENTICAL | IDENTICAL |
| runT52_A | IDENTICAL | IDENTICAL |
| ctrl 0.6 / ctrl 0.3 | IDENTICAL | IDENTICAL |

- `align_check_vs_t51` 抽样：B1 `d_yaw=0.0, d_t=[0,0,0]`，B2/B3 同；T52/两对照为 `null`（未传 `--align-json`，符合预期）。
- CSV 行尾：提交 blob（`git cat-file`）CR=0/LF=37、36、30，工作区与重生成版一致；530887b6 的 `lineterminator='\n'` 使重生成字节等于提交 blob。注：57853066 的 CSV blob 已是 LF（本提交没有 CSV 文件 diff），提交信息“统一 LF”实际是“生成器改为 LF + 两份 ctrl JSON 补键”，表述可更精确（非阻断）。
- 复现边界：T52 的 `audit/turn_frames.json` 依赖**未入提交**的 `runT52_A/logs/mappingA.log`（见 §8/§9⑦）；B1–B3 的 mapping 日志已入提交，可自包含复现。

## 3. 关键结论独立复算 — **PASS（逐值命中）**

方法：自写 `recheck.py`，不复用施工代码；GT base→rslidar 取 `tf_static`（t=(0,0,0.34)、pitch 15°），运动前窗 `[out−2.0, out−0.1]` 一次 yaw+平移对齐，LIO 航向先左乘 `Ry(15°)`，误差按 GT 航向系分解；onset 用 GT yaw rate>0.05 连续 2 帧；首异常用锚定 `[onset−0.8, onset−0.3]` 中值的 |yaw err|>0.5° 连续 2 帧；位置 0.10/0.15 m 用连续 5 帧。

| 跑 | onset(0.05) | 最后正常 dt/yaw/resid(°) | 首个异常 dt/yaw/resid(°)/effect | 位置 0.10 m | 位置 0.15 m |
|---|---:|---|---|---:|---:|
| B1 | 26.843 | +0.129 / −0.3886 / −0.0798 | +0.232 / −1.0072 / −0.5720 / 394 | +0.629 | +0.926 |
| B2 | 27.004 | +0.049 / −0.1783 / −0.1134 | +0.145 / −0.5886 / −0.4005 / 408 | +0.455 | +0.849 |
| B3 | 26.141 | +0.073 / −0.3433 / −0.1911 | +0.163 / −0.7568 / −0.3662 / 393 | +0.965 | +1.467 |
| T52 | 26.990 | +0.056 / −0.3212 / −0.2171 | +0.149 / −0.6408 / −0.2418 / 406 | +0.551 | +1.070 |
| ctrl0.6 | 28.227 | +0.121 / −0.4082 / +0.0230 | +0.225 / −0.6890 / −0.1537 / — | +0.319 | +0.722 |
| ctrl0.3 | 25.013 | +0.088 / −0.0904 / −0.2041 | +0.175 / −0.5403 / −0.3371 / — | +0.286 | +0.594 |

- 与 README §2 表逐格命中（含四舍五入）；“首异常 onset+0.145..0.232 s、该帧 yaw −0.54..−1.01°、位置 0.051–0.094 m、effect 393–408、0.15 m 在 +0.59..1.47 s”成立。
- 跨跑“位置 0.15 m 比首异常晚”的逐跑差：B1 0.694、B2 0.704、B3 1.304、T52 0.921、ctrl0.6 0.497、ctrl0.3 0.419 s ⇒ **0.419–1.304 s**；README/矩阵写“0.5–1.3 s”偏低（见 §9③）。
- 输入 vs 更新（自产，与 `input_vs_update_6runs.json` 一致到 0.01°）：

| 跑 | 窗 | GT | gyro−GT | LIO−GT | LIO−gyro |
|---|---|---:|---:|---:|---:|
| B1 | onset..+1 | +25.683 | −0.169 | −1.856 | **−1.687** |
| B1 | +1..+3 | +66.795 | −0.161 | +0.001 | +0.162 |
| B2 | onset..+1 | +25.355 | +0.017 | −2.815 | **−2.833** |
| B2 | +1..+3 | +66.796 | −0.077 | −1.499 | −1.422 |
| B3 | onset..+1 | +25.624 | −0.118 | −2.426 | **−2.307** |
| B3 | +1..+3 | +66.795 | −0.218 | −0.497 | −0.279 |
| T52 | onset..+1 | +25.594 | −0.058 | −3.676 | **−3.617** |
| T52 | +1..+3 | +66.795 | +0.024 | −0.209 | −0.233 |
| ctrl0.6 | onset..+1 | +33.206 | −0.017 | −3.059 | **−3.042** |
| ctrl0.6 | +1..+3 | +66.765 | −0.026 | +2.421 | +2.447 |
| ctrl0.3 | onset..+1 | +16.057 | −0.155 | −2.845 | **−2.690** |
| ctrl0.3 | +1..+3 | +32.473 | −0.082 | −2.026 | −1.944 |

- “onset..+1 陀螺输入 ≤0.22°、更新侧 −1.69..−3.62°”成立（gyro−GT 实际 ≤0.17；0.22 来自 +1..+3 的 B3）。
- “+1..+3 各跑不一致（−1.4..+2.5°）”漏了 ctrl0.3 的 −1.94°（见 §9④）。
- “cmd→onset 六跑 LIO−gyro ≤0.06°”只有 B1–B3/T52 有值；两对照窗口内无 IMU 样本，JSON 为 `null`（见 §9⑤）。
- 状态 dump 首异常（6×MAD、3 帧，dt 相对 onset；自产与 README §2 表逐值命中）：B1 bg +0.726/ba +1.028/cov_rot2 +5.326/cov_ba2 +1.740/cov_grav2 +0.834；B2 +5.654/+2.747/+5.356/+1.647/+0.849；B3 +4.475/+1.063/+3.573/+1.667/+0.777；T52 +0.250/+1.245/+5.258/+1.748/+0.849；`grav_norm` 四跑均无异常（—）。全部 dt 均晚于对应首异常帧（0.232/0.145/0.163/0.149 s），“状态量先兆均更晚”成立；T52 bg 的 +0.25 s 值 0.00192（≈0.002 rad/s）对 MAD 9.1e-5 的统计命中，判断合理。
- 坐标口径：取 B1 实际数据中 GT yaw≈120° 的帧（30.49–30.88 s），`qyaw(R_odom)` 为 109.11/113.17/115.48/119.55/123.27°，`qyaw(Ry(15°)·R_odom)` 为 113.57/117.69/120.04/124.14/127.63°，差 **−4.36..−4.59°**；修正后与 GT（114.07..127.26°）差约 ±0.5°，未修正差约 4.0–5.0°。§1 的修正确实必要且方向正确。注：简单解析构造 `Ry(−15°)·Rz(ψ)` 只给 −0.85°（`Ry15·Rzψ·Ry−15` 给 +6.5°）；−4.5° 是实际姿态（含 roll/pitch/倾斜）下的实测值，README 用“共轭旋转”作机理简称，数值以实测为准（非阻断措辞）。

## 4. T52 同条件补录契约 — **PASS（读数全部命中）**

- 代际/配置：`4806aadd…`（identity `7527e1e1…`）、限幅 1.0/1.0、state dump 开、`/rslidar_points` 补录；与 B 组同代际/同限幅（B 三跑 meta 亦 1.0/1.0）。
- cloud（`cloud/cloud.jsonl`，462 行；`cloud/meta.json` 计数 cloud=462/imu=9544/odom=438）：`time` 462/462 非零；`t_min` 中位 0.0189（0.0002–0.0322），`t_max` 中位 0.0818（0.0701–0.0996）；header 间隔中位 0.1010；`end_calc−下一 hdr` 中位 −0.0185（−0.1453..+0.0232）；与 README §3 逐值一致。
- 丢帧：header 间隔 >0.15 s 共 **14** 处（0.190–0.226），下一 hdr 为 2.316/2.701/3.849/6.251/6.751/11.551/14.050/15.651/19.349/**28.848**/33.648/37.152/37.457/37.647；转向窗（26.9–32.6 s）内唯一一处即 28.657→28.848（0.191 s），晚于首异常 27.139 s 与 0.15 m 28.060 s；LIO 侧同窗亦缺 1 帧（28.742→28.932，0.19 s）。README 命中。
- 端到端 stamp：438 个被 LIO 消费的帧，`end_calc` 与最近 `/Odometry` stamp 中位 0.0000 s、最大 **5.5 ms**；另有 **24 帧**（hdr 0.13–2.70 s）在 LIO 启动前捕获，无对应 `/Odometry`（README 未注明 438/462，见 §10③）。
- IMU 覆盖：9544 条；每个 `[hdr, end_calc]` 扫描 14–20 样本（中位 17；<14 或 >20 均 0 个），扫描内最大间隙 **5.0 ms**（中位 5.0 ms）⇒ README “14–20、5 ms”成立。
- effect（`logs/mappingA.log` 438 行）：转前窗 `[turn−4, turn−0.3]` 中位 **400**，转窗 `[onset, onset+3]` 中位 **361**、最小 **228**；首个异常帧 effect **406**。与 README §3 命中。
- state：`faster_lio_state.jsonl` 438 行，stamp 与 `odom.jsonl` 438 行逐帧相同（最大差 0.0000 s），且 vendored `laser_mapping.cc:349` 的 `DumpStateDebug()` 在 `update_iterated_dyn_share_modified` 之后、`PublishOdometry` 之前 ⇒ “每扫描一条、更新后”成立；“更新前状态未记录”成立。
- 缺失量：更新前状态、匹配残差/innovation、逐点 XYZ 均未记录（`lio_t52_cloud_probe.py` 只读 `time` 字段与 header/到达时，无 Publisher）；`livox_points_plugin.cpp:615` 的 `offset_time=(1e9/200000)*i` 与 `sim_adapter.py:187` 的 `*1e-9` 透传核实，README “5 µs×i、序号合成”成立。
- console：`SMOKE drift=0.712 gt_drift=0.712 rate_pts=9.8 rate_imu=200.0 fly_ratio=0.1276 rtf_motion=0.447`、`SUMMARY marks pass=9 fail=2`、`M2 SMOKE: FAIL` 与 README 一致；但 **`SMOKE_LIO lio_loop=94.851 gt_loop=0.712 lio_gt_delta=94.139` 才是 LIO 复现读数**，README/矩阵引用的 `drift=0.712` 是 `/sim/odom_gt`（GT 回环），见 §9⑥。

## 5. 历史对照 — **PASS（数值命中；边界须补登记）**

- `evidence_lio_turn/run1_default/cloud_time.jsonl` 252 帧、`run2_slow` 348 帧：`time_min/time_max/time_nonzero` 全为 0/0/0，README “全 0＝deskew 关”成立；两跑 `cmd.jsonl` turn 相位 `wz` 分别为 0.6/0.3。
- 首秒 LIO−gyro（自产）：ctrl0.6 **−3.042**、ctrl0.3 **−2.690**；+1..+3 +2.447/−1.944；0.3 未按 0.6 比例减半，README 与矩阵命中；“固定时间基线偏移解释不成立”的逻辑成立。
- **边界**：两对照的 T-51 对齐 `align_n=1/2`（B/T52 为 17–19），yaw 偏移仅 1–2 帧估计（0.1664/−0.0826，差约 0.25°）；−3° 量级远大于该不确定度，结论方向不变，但 README §6 应登记；T-21 代际 `2d8b2700` 与 B/T52 `4806aadd` 不同构建、不同速度，属“天然对照、不同代际”，§6 已保留限定，§0/§4 的建议加内联限定（非阻断）。
- 历史 B0-3 表（`B0_READINGS.md`）的 p015 28.949/25.607 与本轮 ctrl 0.722/0.594 相对 turn 的值一致。

## 6. 一致性（README ↔ 矩阵 §12 ↔ 证据）— **PASS（除 §9 列出的数值外无矛盾）**

- README §0/§1/§2/§3/§4 与矩阵 §12：onset 0.145..0.232、yaw −0.54..−1.01、位置 0.10/0.15 m 范围、LIO−gyro −1.69..−3.62、deskew 对照、T52 点云/IMU/effect/丢帧、S3 挂账、M2 未启动，均一致；未见与证据矛盾的数值（除 §9①–⑥）。
- “两解释 A/B + 最小实验（4.85 m→2.4 m 或反向转）”表述清楚；4.85 m 自产为 4.851/4.858/4.870/4.869（B1/B2/B3/T52），成立；2.4 m 为提出值，无数据，属实验设计。
- 缺失量（更新前状态、innovation/残差、逐点 XYZ）在 README §3/§4/§6 如实登记；S3 0.180 m 挂账、M2 未启动、生产参数/外参/判据未改，均与矩阵 §11/§12 一致。
- 早期 T-50 `turn_local_015=26.771` 在 B1 `imu_readings.json` 中确为 `first_above_015_stamp`（after_turn 0.008），B1 新口径 p015 27.769；README §6 的更正说明成立。

## 7. 脚本质量 — **PASS（附边界）**

- `lio_t52_cloud_probe.py`：只 `rospy.Subscriber`（`/rslidar_points`、`/livox/imu`、`/Odometry`），无 Publisher；只写 `cloud/imu_index/odom_index.jsonl` 与 `meta.json`，不发布/不改参数。
- `lio_t52_turn_diag.sh`：只对 `/tmp` 副本设 `lin/ang=1.0` 与 `debug/state_dump_*`，`diff`+`sha256sum` 落盘后 `exec` smoke；`runT52_A/logs/m2_t52.diff` 只含预期三处；console 首部 temp 件 sha 与 `logs/` 实物一致（`3d7e53…`/`65d1d7…`/`cf2fac…`/`066ce9…`）。
- `lio_t52_turn_frames.py`：6/6 逐字节复现；CSV LF；`--mapping-log` 解析 `I1208`；`np.trapz` 可用（本机 numpy 版本）。边界：mapping 日志日期硬编码 `I1208`/`2026-12-08`（换日不可用，非阻断）；`effect` 依赖 mapping 日志（未传则 JSON 无 effect 列，无法复现提交版）。
- 工作区 CSV=提交版=重生成版（§2）；无脚本与实跑限幅/路径不一致。

## 8. 证据自包含性 — **FAIL（1 项）**

- `runT52_A/logs/` 被 `.gitignore:13` 的 `logs/` 规则排除：`git check-ignore` 命中 `runT52_A/logs/mappingA.log`；HEAD 不含 `mappingA.log`（sha256 `bd761909…`）、`gazeboA.log`（`17cb168b…`）、temp launch/smoke/diff。T52 的 `audit/turn_frames.json` 的 effect 列依赖该未提交日志；console/README 也未登记 mapping 日志 sha。故“提交版逐字节可复现”对 T52 不成立（工作区可复现，但 clone 不可）。
- 另按项目 `note/` 纪律（不放 `*.sh/*.launch` 等代码副本，代码引用记 `code_ref.txt` 的 commit+path+blob sha），`runT52_A/logs/` 的 launch/smoke/diff 属代码副本，不应入 `note/`；数据日志（mapping/gazebo）可留。建议：数据日志放非忽略路径并提交/登记 sha；代码副本留 `/tmp` 或改 `code_ref.txt`（本条不影响数值复核，但影响证据合规）。

## 9. 必须订正清单（逐条可执行）

1. **位置上界 0.051–0.079 → 0.051–0.094**：README §0 L12、矩阵 §12 L208 的 HEAD 版仍是 0.079；自产首异常帧 norm 为 0.0613/0.0697/0.0556/0.0755/0.0788/0.0938（B1 最大 0.0938）。工作区未提交改动已改为 0.094（正确），**请补提交**（README+矩阵两文件）。
2. **effect 范围 393–416 → 393–408**：README §0 L15、§4 L89、矩阵 L208。首异常帧 effect 为 394/408/393/406；416 是 T52 的**最后正常帧**。若想写“最后正常+首异常”合并范围，应写 388–416，不能写“首个异常帧 393–416”。
3. **“0.15 m 晚 0.5–1.3 s”改口径**：README §2 L40、矩阵 L208。按首异常→0.15 m 逐跑差 0.694/0.704/1.304/0.921/0.497/0.419 s ⇒ **0.419–1.304 s**；按最后正常→0.15 m 为 0.506–1.394 s。建议写“0.4–1.3 s（相对首异常）”或“0.5–1.4 s（相对最后正常）”，并注明参照点。
4. **“+1..+3 各跑不一致（−1.4..+2.5°）”漏 ctrl0.3**：README §2 L62。六跑 LIO−gyro 为 +0.16/−1.42/−0.28/−0.23/+2.45/−1.94 ⇒ **−1.94..+2.45°**；若只写 B/T52+ctrl0.6，应注明“四跑”。
5. **“cmd→onset 窗六跑 LIO−gyro ≤0.06°”改“四跑”**：README §2 L60。仅 B1/B2/B3/T52 有值（−0.002/+0.060/−0.001/−0.011）；两对照窗口内无 IMU 样本，`input_vs_update_6runs.json` 为 null。
6. **T52 复现段改引 `SMOKE_LIO lio_loop=94.851`**：README §3 L78、矩阵 L211。`m2_smoke_t52.sh:211,280` 的 A③ `drift` 取自 `/sim/odom_gt`（GT 回环），`gt_drift` 取自 model_states；真实 LIO 读数是 `SMOKE_LIO lio_loop=94.851 gt_loop=0.712 lio_gt_delta=94.139`（B 组 46.160/40.970/53.325）。应把该行作为“复现原异常”的主证，A③/A④ 仅作 smoke marks。
7. **T52 证据入提交/登记 sha**：`runT52_A/logs/` 被 `.gitignore` 排除，HEAD 无 `mappingA.log`/`gazeboA.log`/temp 件/diff；T52 audit 的 effect 列不可从提交复现。请把数据日志移到非忽略路径（或登记 sha256+外置件），并在 README §5/矩阵证据行写明；`note/` 内的 launch/smoke/diff 代码副本按项目纪律改 `code_ref.txt`（commit+path+blob sha）或留 `/tmp`。
8. **登记对照退化对齐**：README §6 增一句：`ctrl_deskewoff_run1_default/2_slow` 的 T-51 对齐 `align_n=1/2`（B/T52 17–19），yaw 偏移为 1–2 帧估计（差约 0.25°），但其 −3.04/−2.69° 首秒亏损与 B/T52 同量级、方向一致，故结论不变；仍属“天然对照、不同代际”。

## 10. 非阻断备注（不影响订正后可 PASS）

1. README §2 L40 “0.15..0.23 s”建议统一为精确的“0.145..0.232 s”（§0/矩阵已是精确值）。
2. README §2 L41 只写“B1/B2 最后正常帧已含 0.05–0.13 s 转动”，实际 B3/T52/两对照也同样（dt 0.049–0.129 s、yaw −0.09..−0.41°）；建议改“六跑该帧均已含”。
3. README §3 “end_calc 与 LIO 发布 stamp 最大 5.5 ms”只对 438 个被消费帧成立；24 帧（hdr 0.13–2.70 s）为 LIO 启动前捕获，无 `/Odometry`，建议注明“438/462”。
4. 矩阵“t 0.019–0.082 s”是 `t_min/t_max` 的中位值，不是范围；README 已给 0.0002–0.0322/0.0701–0.0996，矩阵可写“中位”。
5. README §5 复现入口的“`--mapping-log` 可选”应改“B1–B3/T52 必带才能复现 effect 列；两对照不带”；B1–B3 另需 `--align-json` 指向 T-51 对齐 JSON，T52 不带。
6. `scripts/verify/lio_t52_turn_frames.py` 的 mapping 日志前缀/日期硬编码 `I1208`/`2026-12-08`；建议注释“仅适用本日日志”，或参数化日期（非本卡阻断）。
7. 坐标伪差“共轭旋转”是机理简称：简单 `Ry(−15°)·Rz(ψ)` 解析构造只给 −0.85°（`Ry15·Rzψ·Ry−15` 给 +6.5°）；−4.5° 是实际姿态下的实测值。若要更严谨，可写“实测在 ψ≈120° 处差 −4.5°”。
8. `runT52_A/probe.log` 顶部有 `Unable to register with master ... 11313`（启动早于 master 的重试）；cloud 数据 462 帧与 meta 已落，属正常重试，不影响读数。
9. `note/` 代码副本纪律（同 §8）：T-51 的 `temp/*.launch/*.sh` 是历史先例；本卡新增应按 R828 纪律只做清单、不新增代码副本。
10. 530887b6 提交信息“逐帧 CSV 统一 LF”可更精确：本提交实际改的是生成器 LF + 两份 ctrl JSON 补 `align_check_vs_t51: null`，CSV blob 在 57853066 已是 LF；不影响复现结论。
11. `input_vs_update_6runs.json` 无提交内生成器（`scripts/verify` 仅三个脚本）；其 18 个窗口值已由本轮独立复算逐项命中，但若要求机读复现，建议补生成脚本或注明由 `turn_frames` 列汇总。
12. B 组“逐点 time 有”是代际/配置推断（B 跑无 cloud_time 探针；T52 同代际已直测 462/462 非零）；README §2 表可注明“同代际推断，T52 直测”，以免把 B 的 deskew 开当成逐跑实测。

## 11. 结论

- **总评 FAIL（首轮，文档/证据层订正）**。数据与脚本层 6/6 逐字节可复现，独立复算的 onset/首异常/位置分解/输入更新分解/云 IMU effect 丢帧/状态首异常全部命中；核心结论——“最早有直接证据的异常在扫描更新侧，IMU 预测输入、deskew、丢帧、匹配饥饿、状态先兆均可排除或更晚；两解释 A/B 待最小实验”——未超出证据，方向成立。
- 但 README/矩阵仍有 3 处自产读数不支持的数值/范围、2 处跨跑口径错、1 处把 A③ 的 GT 回环当作 LIO 复现、1 处 T52 证据未入提交、1 处对照退化对齐未登记；按项目 L1 纪律判 FAIL。完成 §9 八条后，可提交二轮 L1；二轮重点为：6/6 复现仍成立、effect 393–408、0.4–1.3 s、`lio_loop=94.851` 引用、T52 日志自包含、对照 align_n 登记。
- 本卡结论不能作为 L1 收口；S3 0.180 m 挂账、M2 未启动、生产参数/外参/判据未改、`run8_diag/scan.log` 未入提交，均保持。

## 12. 命令摘要（全部只读；实质命令均 `timeout` 包裹）

- `git show --stat 57853066 530887b6`；`git diff 3b81e7f1..530887b6 --name-status`；`git show 530887b6`；`git cat-file -p <rev>:<csv>` 查 CR/LF；`git check-ignore -v runT52_A/logs/mappingA.log`；`git status --porcelain`；`git diff HEAD -- README.md R5-01_RESULT_MATRIX.md`。
- 复现：`python3 scripts/verify/lio_t52_turn_frames.py` ×6（B1–B3 带 evidence mapping + T-51 align；T52 带 logs/mapping；两对照不带）；`cmp` 12 文件 6/6 IDENTICAL。
- 独立复算：`python3 /tmp/l1_t52/recheck.py`（六跑逐帧、窗口积分、effect、state）；`python3 /tmp/l1_t52/cloud_check.py`（462 帧云契约、IMU 覆盖、丢帧、end_calc/odom、effect 窗口）；`python3` 内联（坐标 120° 样例、0.15 m 逐跑差、4.85 m 距离、历史 cloud_time 全 0）。
- 读取：`evidence_lio_turnwindow/{README.md,B1|B2|B3/*,runT52_A/**,ctrl_*/*,input_vs_update_6runs.json}`、`R5-01_RESULT_MATRIX.md` §12、`evidence_lio_armB/runB*/{meta.json,console.out}`、`evidence_lio_turn/{run1_default,run2_slow}/**`、`scripts/verify/{lio_t52_turn_frames.py,lio_t52_cloud_probe.py,lio_t52_turn_diag.sh,lio_est_gt_align.py}`、`navigation/vendored/10_slam/faster_lio/src/laser_mapping.cc`、`subprojects/.../livox_points_plugin.cpp`、`navigation/robots/drivers/lite3_drivers/scripts/sim_adapter.py`、`runT52_A/logs/m2_smoke_t52.sh`。

## 备注（不影响总评）

- 本报告只核验提交 530887b6（含父 57853066）的改动面、可复现性、自产读数与文档/证据一致性；未重跑仿真、未启动 M2、未触碰容器与生产参数，属离线/文档层复核。
- 复核时工作区的 README/矩阵 0.079→0.094 未提交改动不属于被审提交；本报告按提交版判错并同时记录工作区已修正，避免把未提交状态误当已交付。