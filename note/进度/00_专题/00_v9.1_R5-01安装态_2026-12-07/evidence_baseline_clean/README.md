# T-20261209-14 · 干净代际 05314210… 安装态基线 3+3 稳定性验证

> 最新更新时间：2026-12-09。诊断卡：在已修复外参实载的干净代际上，重复 2×3 次独立启动的安装态转向基线，
> 预锁定稳定性门。不改 launch/判据/生产/代际；只 commit 不 push。原始 bag 未入仓（在仓外 `/tmp/extroot`）。

## 0. 一句话

**结构稳定 6/6（无发散、无塌缩、飞点 0.01%），但 under 指标未达预锁定稳定带**：
6 跑 under 1.493–2.424°（极差 **0.931°** > 0.6°；r2_1/r2_3 超 2.0°）。
⇒ 机制卡（T-64/T-62/T-65）在新基线上的复评**不能按现口径直接开**；需先定 under 口径/设计或放宽门（属判据载体改动，另裁）。

## 1. 设计与预锁定门（建卡时锁定，跑前公示）

- 代际：`05314210a484ff6f3117aa43fa6bd8b4e882f241b855afc0b87bbe9578d0c0f6`（identity `f6c4941c…`），
  安装态（`NAV_INSTALL_PREFIX=<代际>/install`），工装 `scripts/verify/lio_turn_bag_run.sh`
  （T-20261209-04）+ `lio_t57_plane_diag.sh` → `m2_smoke.sh stageA`；每跑独立启动全部进程。
- 每跑门：闭环 out/turn/back 全 done；0 Too few；0 No Effective；fly<1%；`lio_gt_delta`≤1.0 m；
  RTF≥0.25（否则 INVALID 整轮重跑）。
- 聚合门：6 跑 under 极差≤0.6° 且全部 ∈ [0.4, 2.0]°。
- 每跑外参跑内实读：list 9/3（R=I、T=0），6/6 齐。

## 2. 读数

| 跑 | onset (s) | n | under (°) | Σgn (°) | effect | 残差 | fly | lio_gt_delta (m) | RTF | mapping 行 | Too few | No Eff |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| r1_1 | 25.895 | 10 | 1.680 | −0.513 | 424.7 | 0.0162 | 0.0001 | 0.069 | 0.440 | 430 | 0 | 0 |
| r1_2 | 26.450 | 10 | 1.770 | −0.685 | 418.1 | 0.0165 | 0.0001 | 0.064 | 0.445 | 443 | 0 | 0 |
| r1_3 | 25.711 | 10 | 1.493 | −0.403 | 419.6 | 0.0197 | 0.0001 | 0.049 | 0.444 | 433 | 0 | 0 |
| r2_1 | 26.060 | 10 | **2.270** | −0.602 | 418.3 | 0.0205 | 0.0001 | 0.088 | 0.449 | 438 | 0 | 0 |
| r2_2 | 26.260 | 10 | 1.643 | −0.381 | 422.9 | 0.0168 | 0.0001 | 0.083 | 0.416 | 416 | 0 | 0 |
| r2_3 | 25.639 | **9** | **2.424** | −0.512 | 417.2 | 0.0172 | 0.0001 | 0.120 | 0.446 | 431 | 0 | 0 |

统计：under **min 1.493 / max 2.424 / 极差 0.931 / 均值 1.880**；Σgn 极差 0.304°；
effect 417.2–424.7（极差 7.5，1.8%）；残差 0.0162–0.0205（极差 0.0043）；fly 恒 0.0001；
`lio_gt_delta` 0.049–0.120 m；RTF 0.416–0.449。

## 3. 门判定

| 门 | 结果 |
| --- | --- |
| 每跑结构门（6 跑） | **PASS 6/6**（0 Too few / 0 No Effective / fly 0.01% / lio_gt_delta≤0.12 m / RTF≥0.416 / 相位全 done） |
| 外参实读 6/6 | **PASS**（list 9/3、R=I、T=0） |
| under 全部 ∈[0.4,2.0]° | **FAIL**（r2_1 2.270、r2_3 2.424） |
| under 6 跑极差≤0.6° | **FAIL**（0.931°；第 1 轮极差 0.277°、第 2 轮 0.781°） |

## 4. 判读

1. **结构性稳定成立**：6 跑全部无发散、无点云塌缩、飞点 0.01%、回环误差 0.049–0.120 m、
   effect/残差集中（1.8%/26% 极差）。干净基线在"会不会坏"这一层是稳的。
2. **under 指标不稳定**：极差 0.931°，与历史 A/B 要分辨的效应量级（约 0.4–0.5°）同阶甚至更大。
   历史同口径的臂内极差亦为 0.5–1.7°（如 T-62 K1 1.427/3.090/2.598、T-65 A 2.866/2.719/2.379）——
   本次干净基线没有改善这一噪声水平。
3. **窗口采样贡献部分方差**：r2_3 窗内仅 9 帧（余 10 帧），单帧 d_yaw（±0.3–0.6°）直接放大总和；
   onset 取自 GT（阈值法），各跑相位并不锁定。
4. 因此：**在定 under 口径/设计之前，机制卡复评不可开**——否则 0.4–0.5° 的机制效应无法与
   ≥0.9° 的跑间噪声分离（这正是本卡要拦下的情形）。可选项见 §6。

## 5. 证据与边界

- 每跑目录：`meta.json`、`run.rc`、`extrinsic_readback.txt`、`update_probe.jsonl`（T-54 探针）、
  `faster_lio_state.jsonl`、`capture/{odom,gt,imu,cmd,cloud_time}.jsonl`、
  `analysis/{update_analysis.json,update_turn.csv}`、`roslogs/{mappingA,stageA,gazeboA}.log`、
  `roslogs/{exitbase,exitclean.A}.txt`、`roslogs/pcd.sha256.*`、`roslogs/smoke_marks.txt`。
- 汇总：`summary.json`（含末表与门结果、notes）。
- 边界：原始 `turn_raw.bag`（6×约 72 MB）留在仓外 `/tmp/extroot`，未入仓；如需复放需先归档对应 bag。
  A③ 每跑仍 FAIL 且 `drift=gt_drift`（场景回程非归零，非 LIO 误差；见
  `../evidence_extrinsic_fix/README.md` §3 判读 1）。
- 工装与代际未改：`lio_turn_bag_run.sh` blob `a76bdd57…`、`lio_t57_plane_diag.sh` blob `9585332c…`、
  `lio_t54_update_analysis.py` blob `c17bf7fc…`；代际 identity `f6c4941c…`。

## 6. 下一步选项（需裁定；属判据载体/设计改动）

- **A. 放宽 under 稳定带**（如极差 ≤1.0°）并按配对/交错设计复评机制卡——最省事，但可分辨效应
  下限随之抬到 ~0.5–0.7°。
- **B. 改 under 口径**（P8/05 载体改动）：锁转向相位（以 cmd 起点为锚、插值到固定时刻）或改
  残差/effect 等更稳定的代理指标（本次残差极差 26%、effect 1.8%，显著更稳）。
- **C. 增跑次**（每臂 ≥5）并用配对统计——成本最高，不解决单帧窗口采样问题。
- **D. 暂不复评机制卡**，先做不依赖 under 的项（如节点侧外参校验另卡、T-64 几何桶的
  计数型指标复读）。

## 7. 复现

```bash
export ROS_MASTER_URI=http://127.0.0.1:11313
T58_ROOT=/tmp/extroot GEN=05314210… RUN_NAME=<name> bash scripts/verify/lio_turn_bag_run.sh
python3 scripts/verify/lio_t54_update_analysis.py --run <run_dir> --out <run_dir>/analysis
```

（跑间按 `m2_smoke` 自带退净；6 跑 exitclean 四口全 0、本跑派生进程差集为空。）