# T-20261209-09 · 在线外参估计开关单变量 A/B（extrinsic_est_en，诊断）

- 卡：`.ai/tasks/T-20261209-09.md`｜负责人 `qoder`｜代次 1｜基线 `9420c505`
- 授权：主理人 2026-12-09 批准“extrinsic_est A/B（推荐）”
- 单变量：同代际 `a8a8e75b…`、同场景/起点/turn180 wz=+0.6、R=I/T=0；仅 `/tmp` mapping 末尾覆盖 `mapping/extrinsic_est_en`：A=true（开估计）、B=false（关，当前仿真生产默认）
- 关键前提订正：`m2_mapping.launch` 的 `sim_extrinsic_zero` 默认 **true**，已把 `extrinsic_R=I/T=0/extrinsic_est_en=false`；生产 yaml 的 true/工厂 T 被该 launch 覆盖。**故 B=false 是现状，A=true 是新配置**（非“关估计去修现状”）。

## 0. 结论

**在线外参估计对固定欠转有部分作用，但不可重复，不能确认为根因；生产保持 est=false。**

- 首秒 `under=−Σd`：A=true **0.016/1.724/2.347**（均值 **1.362**，中位 1.72）→ B=false **3.493/2.138/1.941**（均值 **2.524**，中位 2.14）。
- 均值降 **46%**，中位降 **19%**；配对差 **−3.477/−0.414/+0.406**（2/3 降低，A3 反向更差）。A1 几乎归零（0.016）是强信号，但 A3 不成立 ⇒ **未达“约 0 或 ≥50% 且可重复”**，不能判定为源。
- 逐扫描均值（24 帧）：A −0.065/−0.145/−0.160（均 −0.123）→ B −0.189/−0.086/−0.143（均 −0.139）；A 仅低 11%，配对仅 1/3 更优（A1<B1，A2/A3 反而更差）⇒ 首秒均值的改善主要由 A1 拉动，**逐扫描不支持可重复改善**。
- T-61 0.6 直连对照（under 均值 1.83、区间 1.36–2.11）：A=true 1.362 低于 1.83 但区间与 T-61 重叠（A3 2.347 超上界），B=false 2.524 高于 T-61 ⇒ 跑间波动主导。
- 其他：Σgn A −0.054/−0.793/−1.236 → B −1.922/−1.060/−1.598；effect 394.5/400.3；残差 0.0475/0.0506；`lio_loop` A 33.2/69.9/20.5（均值 41.2）→ B 93.5/50.8/57.2（67.2）；飞点 A 8.5% → B 11.5%。均值改善但同样由 A1/A3 拉动，不能当稳定。
- 首异常：A +1.320/+0.307/+0.111 s；B +0.264/+0.207/+0.170 s；A1 显著推迟。
- **两轮尝试**：attempt1 注入点位于 `sim_extrinsic_zero` 条件 param 之前，被重置 false（两臂均 false），原件压缩保留；attempt2 注入移到 launch 末尾，A/B 实载 `ext_global` 分别 true/false（含 pilot_A1=true 探针）。

**判定：外参估计是“可动杠杆”而非已证根因；保持生产 est=false。下一步应默认关闭观测 `offset_R_L_I/offset_T_L_I` 在 est=true 下的逐扫描演化（尤其 A1 vs A3），解释为何仅部分跑次被纠正，再决定是否调整外参初始化/估计策略（属 L2）。**

## 1. 读数

| 跑 | est | 首秒 Σd | under | Σgn | effect | res_abs | lio_loop | fly | A③ | A④ | 首异常 dt | 0.15 m dt |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| A1 | 1 | −0.016 | 0.016 | −0.054 | 386.1 | 0.0522 | 33.176 | 0.0917 | 0.662 F | 0.0917 F | +1.320 | +0.441 |
| B1 | 0 | −3.493 | 3.493 | −1.922 | 406.6 | 0.0540 | 93.503 | 0.1357 | 0.533 F | 0.1357 F | +0.264 | +0.871 |
| A2 | 1 | −1.724 | 1.724 | −0.793 | 393.0 | 0.0473 | 69.872 | 0.0882 | 0.616 F | 0.0882 F | +0.307 | +1.011 |
| B2 | 0 | −2.138 | 2.138 | −1.060 | 403.4 | 0.0460 | 50.825 | 0.0885 | 0.667 F | 0.0885 F | +0.207 | +1.912 |
| A3 | 1 | −2.347 | 2.347 | −1.236 | 404.4 | 0.0431 | 20.479 | 0.0741 | 0.778 F | 0.0741 F | +0.111 | +1.504 |
| B3 | 0 | −1.941 | 1.941 | −1.598 | 391.0 | 0.0519 | 57.197 | 0.1195 | 0.746 F | 0.1195 F | +0.170 | +0.767 |

- 实载核验：A1–A3 `ext_est_global=true`，B1–B3 `false`（pilot_A1 也 true），`private=<unset>`；其余参数（plane 0.10、限幅、probe）六跑一致。
- 统计：A under 均值 1.362/中位 1.724/范围 0.016–2.347；B 2.524/2.138/1.941–3.493。A 的 loop/fly 均值更小，但方差大。
- 首异常/0.15 m 取自 T-52 逐帧 audit。
- 六跑 `run.rc=1` 系 smoke 因 A③/A④ FAIL（已知基线）所致，out/turn/back 全 done，非中断；`pilot_A1` 目录内路径仍为改名前的 `test_A1`（probe/cloud meta），ext=true 回读成立；`/tmp` 最后一跑 diff 归档为根目录 `m2_t63.diff`（B3）。

## 2. 两轮尝试与限制

- **attempt1（无效）**：`mapping/extrinsic_est_en` 注入在 `sim_extrinsic_zero` 条件 param 之前，被其 false 覆盖；A/B 两臂实际均 false（`ext_param` 全 false）。原件压缩 `attempt1_both_false/attempt1_raw.tar.gz`。
- **attempt2（有效）**：注入移至 `</launch>` 前（最后参数），覆盖条件 param；pilot_A1 先证 true 后跑六跑。
- 限制：三跑/臂、单场景/代际；A1 近零与 A3 反向使结论只能是“部分/不可重复”；外参估计值与轨迹耦合，不能从三跑断言因果。
- 生产 launch 已是 est=false + R=I/T=0；本卡不改生产；A=true 仅为诊断臂。
- A④ 不作稳定门；S3 挂账；M2 未启动。

## 3. 文件

- `{A1,B1,A2,B2,A3,B3}/`：`update_probe.jsonl`、`analysis/`、`audit/`、`faster_lio_state.jsonl`、`cloud/`、`roslogs/`、`console.out`、`params.txt`、`ext_param.txt`、`run.rc`
- `pilot_A1/`（est=true 探针）、`attempt1_both_false/`（无效轮压缩）、`driver.out/rc`
- 工装：`scripts/verify/lio_t63_ext_diag.sh`、`lio_t63_ext_run.sh`、`lio_t63_ext_ab.sh`；沿用 `lio_t54_update_analysis.py`、`lio_t52_turn_frames.py`
- 未改 launch/world/判据/阈值/生产/代际；Gazebo 独占窗；只 commit 不 push。