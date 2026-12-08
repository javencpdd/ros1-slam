# L1 独立复核报告 · T-20261209-08（T-62 帧内去畸变开关单变量 A/B）

- 复核人：Qoder 独立 session（独立 L1 复核人，未参与 T-62 施工；本报告为本轮唯一仓内新增文件，未改其他文件、未 `git add/commit/push`）
- 时间：2026-12-09
- 被审提交：**`fdf6554b`**（完整哈希 `fdf6554bd4dc82829f52b8af74c8f9e0214b0053`，`git rev-parse` 自算；父 `c7aaca4ce1b84b004fa66e8c9ddfddbd3c4d5bee`，即基线）；后续 `eda7f551a51cf7cf9c7fd3c9aec3cc8dc863e2dd` 仅补 8 份 `code_ref.txt`，无其他改动
- 范围：`evidence_deskew/**`、`R5-01_RESULT_MATRIX.md` §22、`scripts/verify/{lio_deskew_relay.py, lio_t62_deskew_{diag,run,ab}.sh}`

## 一、结论

**PASS。** 五条验收全部成立；判定按批准规则（未达"约 0 或 ≥50%"）正确落到"deskew 排除、转查 Ry15/法向/地图"。发现 4 条非阻塞项（见 §五），不影响结论。

## 二、五条验收对照

### 1) 中继仅改 time（K=1 透传、K=0 全 tmax）；header/IMU 不变；remap 仅 /tmp；逐帧日志 —— PASS

- 代码核对 `lio_deskew_relay.py`（blob `f8488156…`）：K=1 `pub.publish(msg)` 原消息直接转发（无重打时间戳）；K=0 以 `header=msg.header`、同 `fields/point_step/row_step/height/width/is_dense` 重建，仅逐点在 time 偏移处改写 `t'=tmax−K(tmax−t)`，其余字节原样；中继不触 `/livox/imu`。
- 逐帧日志六跑齐全：`relay/relay_time.jsonl`（含 subs）+ `.summary.json`；六跑 `skip` 帧 0。
- K=0 全帧不变式成立（非仅抽查）：B1 465/465、B2 447/447、B3 387/387 帧均 `out_tmin=out_tmax=tmax` 且 `out_nonzero=n`；如 B1 seq0 `tmax=0.082715→0.082715, n=5497`、seq1 `0.081410`；B2 首两帧同值（合成数据确定性）。
- K=1 全帧 `passthrough=true`（A1 470、A2 486、A3 449）。
- remap 仅在 /tmp：diag 脚本只把 `<remap from="/rslidar_points" to="/rslidar_points_dsk"/>` 注入 /tmp mapping 复制件的 faster_lio 节点；六跑 console 记录源件 sha 一致（gazebo `7c1e4211…`、mapping `857075f8…`、smoke `590427f5…`），/tmp 件 sha 互异；提交无 launch/world 改动。运行时证据：六跑 relay `max_subs=1`，且场景内无第二个 dsk 订阅者（cloud probe 订阅原始 `/rslidar_points`，console 节点清单可核）⇒ mapping 实际消费 dsk。
- 限制：/tmp 复制件与 `/tmp/m2_t62.diff` 内容未入证（仅 console 记 sha256；与 T-57/T-59/T-61 同惯例），当前主机无 sim_ws 源件，无法按 sha 重放核对内容；以"提交脚本 + 运行时空订阅数 + IEKF 计数"链路佐证。

### 2) A/B 交替各三跑；实载 K 核验；state dump+update probe；代际/场景/参数一致 —— PASS

- `lio_t62_deskew_ab.sh` 顺序 A1:1 B1:0 A2:1 B2:0 A3:1 B3:0；`driver.out` 六跑串行 21:42:23→21:56:40，无重叠；各跑 117–124 s，phase out/turn/back 全 done。
- 实载 K：六跑 `relay/deskew_param.txt` 1/0/1/0/1/0，relay summary `k` 同序；pilot_K1 为 K=1 预跑（472 帧、subs=1，21:39 先于 A1）。
- 代际 `a8a8e75b69f3…` 六跑一致；场景 m1_world(default)、起点 (0.000,0.000)、turn `wz=+0.6`、限幅 1.0 一致；`params.txt` 六跑 `global=0.1`（mapping 日志 PARAMETERS `/esti_plane_threshold: 0.1` 六跑一致）；`meta.json` 外参/开关六跑一致。
- `gp.fix_a=0`：全部 update_probe 行（439/437/449/425/426/364）`gp.fix_a` 唯一取值 0。
- state dump + update probe：`faster_lio_state.jsonl` 与 `update_probe.jsonl` 行数逐跑相等，且等于 mapping 日志 `IEKF Solve and Update … called times`（439/437/449/425/426/364）；六跑日志均见 `[state-dump] enabled`、`[update-probe] enabled`。
- 备注：六跑 `run.rc=1` 系 smoke 因 A③/A④ 已知发散 FAIL，非中断（T-61 有同款注释，T-62 README 未注，见 §五）。

### 3) 首秒 under=−Σd、Σgn、逐扫描 d_yaw、A③/A④、飞点、首异常；T-61 对照 —— PASS

- 复算见 §三，六跑逐值零差。T-61 0.6 组 under `+2.02/+1.36/+2.11`（均值 1.83）自 `evidence_rate/README.md` 核得；README/矩阵报出 K1 1.43–3.09、K0 1.40–2.50 区间。

### 4) 判定边界按规则落地 —— PASS

- 实测 0.864×（−13.6%），非"约 0"、非"≥50%"，配对 2/3 略低且 B1>A1 ⇒ 按卡规则"未消失 ⇒ deskew 排除"。README/矩阵写"下一步转查 Ry15 投影/法向扇区/地图几何"，均为待查而非已证实（全文无"已证实/根因"式表述）。
- 控制口径已注：K=1 中继臂 2.37 高于 T-61 直连 1.83（中继/时序或跑间波动），有效对照为同中继 K1 vs K0；未把 K=1 当 T-61 复现。
- A④ 全 FAIL（飞点 6.3–27.1%）不作稳定门（README §2/矩阵明示）；S3 挂账、M2 未启动；矩阵 §22 仅尾部 +14 行，未动前文判据/阈值。

### 5) 不改 launch/world/阈值/生产/代际；Gazebo 独占；只 commit 不 push —— PASS

- 提交 249 文件（+199850）= 244 证据 + 矩阵 §22 + 4 个新脚本；无 launch/world/vendored/ws/src/生产配置。 /tmp 覆盖项（plane 0.10、限幅 1.0、debug 探针）与 T-54/T-59/T-61 诊断链同值同法。
- Gazebo 独占：六跑串行；exitbase 四口 TCP/UDP=0（既存 rosout 107024 属 R26 不入判据），exitclean 三面 PASS ×6。
- 仅本地提交：`origin/main..HEAD` 落后 **44** 个提交，`git branch -r --contains fdf6554b` 空；`run8_diag/scan.log` 不在 fdf6554b/eda7f551，工作区仅其既有脏改动。

## 三、复算表（独立重算 vs README/矩阵）

| 跑 | K | GT 1s Δyaw | 首秒 Σd | under | Σgn | 逐扫描均值 d_yaw | effect | res | lio_loop | fly | A③ | A④ | 首异常 dt | 0.15 m dt |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| A1 | 1 | +25.65° | −1.427 | 1.427 | −0.989 | −0.066 | 392.8 | 0.0507 | 83.888 | 0.1383 | 0.925 F | 0.1383 F | +0.240 | +0.936 |
| B1 | 0 | +25.29° | −2.503 | 2.503 | −1.303 | −0.118 | 384.4 | 0.0585 | 34.511 | 0.0632 | 0.784 F | 0.0632 F | +0.065 | +0.764 |
| A2 | 1 | +25.29° | −3.090 | 3.090 | −1.111 | −0.243 | 388.3 | 0.0517 | 46.817 | 0.2711 | 0.803 F | 0.2711 F | +0.098 | +1.082 |
| B2 | 0 | +25.23° | −1.399 | 1.399 | −0.514 | −0.086 | 408.6 | 0.0478 | 160.055 | 0.1294 | 0.600 F | 0.1294 F | +0.246 | +0.649 |
| A3 | 1 | +25.45° | −2.598 | 2.598 | −1.247 | −0.119 | 409.5 | 0.0451 | 148.619 | 0.1427 | 0.603 F | 0.1427 F | +0.181 | +0.573 |
| B3 | 0 | +25.68° | −2.244 | 2.244 | −1.300 | −0.142 | 387.8 | 0.0513 | 77.041 | 0.0788 | 0.748 F | 0.0788 F | +0.070 | +0.476 |

- 均值/比值：K1 under 2.3717→2.372，K0 2.0487→2.049，比值 0.864×（−13.6%）；配对 B1>A1、B2<A2、B3<A3 ⇒ 2/3。
- 复算来源：`analysis/update_analysis.json`（onset_plus1 窗：sum_d_yaw/mean_effect/mean_res_abs/sum_gn_step；turn_frames 均值与 sweep 回归）；`gt.jsonl`（qyaw，onset→+1 s）；`audit/turn_frames.json`（first_abnormal_yaw_frame / first_pos_015_frame 的 dt_zero）；`roslogs/stageA.txt`（lio_loop/fly/drift）；六跑逐值零差。
- 回归复核：slope −0.009..+0.037、|corr|≤0.26；逐扫描帧数 24×5+B3 20，与 README 一致。
- 口径附注：README 的 under 用 T-54 分析口径（Ry15 对齐后 pre/post yaw；与 T-61 同源）；若改用 probe 原始 `d_yaw_deg` 直加，六跑偏差 ≤0.095°（如 B1 2.427 vs 2.503），原始口径均值 2.308/1.985（0.860×、配对 2/3），结论不变。

## 四、边界

- 单代际（a8a8e75b）、单场景、每臂三跑；under 跑间波动大（1.40–3.09），结论限于区间/方向，不外推。
- 中继臂本身对 under 有偏移（K1 均值 2.37 vs T-61 直连 1.83）：有效对照是同中继 K1 vs K0；"中继增一跳/时序或跑间波动"为未分解猜测，README 已如实标注。
- K=0 的 deskew no-op 依赖 faster_lio 时间处理前提（卡已批准），节点内未加"skew 归零"独立仪表；本卡只证"关闭后 under 未消失"。
- GT 1s Δyaw 用原始 qyaw（不加 Ry15），与 T-61 "0.6 组 +25.3..+25.5°" 口径一致；若加 Ry15 会整体 +0.8° 左右，不影响臂间对照。

## 五、残余风险与非阻塞建议

1. **`roslogs/data_sha256.txt` 缺失**：T-57/T-59/T-61 各跑均有该证据清单，本卡六跑+pilot 未生成（工装未含此步）。替代：`pcd.sha256.before/after` 六跑+pilot 全同（`047c7257…`）且 smoke `[PASS] 样张 lite3.pcd sha256 未变`。建议后续按惯例补清单，不影响本卡判定。
2. **README §0 残差区间笔误**：K1 写 "0.0451–0.0507"，实际 A2 为 0.0517（应为 0.0451–0.0517）；仅文字，K0 更高、无方向性改善的结论不变。
3. **run.rc=1 未注**：六跑 rc=1 均因 smoke A③/A④ 已知发散 FAIL；建议比照 T-61 README 补一句，避免误读中断。
4. **/tmp 复制件/差异文本未归档**：仅 console sha；remap 证据链为"提交脚本+运行时 max_subs=1"。如需更强可追溯，后续卡可在 roslogs 留存 diff 文本。
5. 中继一跳对 under 的定量影响未分离（需直连 K=0 臂，非本卡范围）；A④ 仍全 FAIL，仅作非稳定门。

## 六、命令摘录

```bash
git rev-parse fdf6554b                        # fdf6554bd4dc82829f52b8af74c8f9e0214b0053（父 c7aaca4c…）
git show fdf6554b --stat                      # 249 files changed, 199850 insertions(+)
git show fdf6554b --name-status | grep -vE 'evidence_deskew|RESULT_MATRIX'   # 仅 4 个新脚本
git rev-parse fdf6554b:scripts/verify/lio_deskew_relay.py                    # f8488156…（6/6 blob 与 code_ref 一致）
git rev-parse eda7f551:scripts/verify/lio_deskew_relay.py                    # 同 blob（eda7f551 仅 code_ref）
git branch -r --contains fdf6554b             # 空集（未 push）
git rev-list --count origin/main..HEAD        # 44
git status -sb                                # main...origin/main [领先 44]；仅既有 scan.log 脏改动
git show fdf6554b --name-only | grep scan.log # 无
python3（内联）  # 六跑 relay 全帧不变式（K=0 out_tmin=out_tmax=tmax、out_nonzero=n；K=1 passthrough）
python3（内联）  # update_analysis/gt/audit/stageA 复算：Σd/under/Σgn/effect/res、GT Δyaw、首异常/0.15 m、回归
python3（内联）  # update_probe 逐行 gp.fix_a 唯一值 0；IEKF called times == probe 行数
```