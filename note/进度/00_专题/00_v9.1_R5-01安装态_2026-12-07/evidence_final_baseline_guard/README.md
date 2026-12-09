# T-20261210-03 · 最终代际 8139fc47… 安装态 Stage A 回归确认

> 最新更新时间：2026-12-10。本卡在含 **launch 外参修复**与**节点侧外参校验（第十例外）**的最终代际
> `8139fc47…` 上做安装态 Stage A 回归（3 次独立启动），确认 LIO 发散修复在当前 HEAD 成立，
> 并作为下游 SCAN P4 复跑的前置基线。不改 launch/yaml/world/判据/阈值/生产配置/代际；只 commit 不 push。

## 0. 结论

**PASS**：3/3 独立启动结构门全过；与干净基线无显著退化；**SCAN P4 的 LIO 发散前置阻塞解除**。
外参缺陷链路（launch 编码 + 节点装载）在最终代际上均已修复且逐跑可证。

## 1. 每跑核验（3/3 一致）

- 代际：`build_key=8139fc47…`、identity `39cb9f21…`（＝`install.ready.identity_sha256`）、
  `libfaster_lio.so=b52e7030…`、`run_mapping_online=1e4b0001…`；
  三跑的 node `exe` 与 `/proc/<pid>/maps` 命中均指向该代际安装树（见各跑 `fingerprints.txt`）。
- 安装 launch 与仓库源逐字节同（`d0566569…`）；跑的 `/tmp` 副本仅注入 debug/`esti_plane_threshold` 行。
- `roslaunch --dump-params` 与跑内 `rosparam get`：`mapping/extrinsic_R/T` 均为 **list 9/3**。
- 启动日志：`[extrinsic] T(3)=[0, 0, 0] R(9)=[1, 0, 0, 0, 1, 0, 0, 0, 1]` ×3；
  fallback WARNING 计数 **0**。

## 2. 三跑读数

| 跑 | onset | legacy under* | under_locked* | Σgn | effect | mean_res_abs | lio_loop | gt_loop | lio_gt_delta | fly | A①/A② | RTF | mapping 行 | Too few | No Eff |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| fb1 | 25.503 | 0.642 | 0.842 | −0.141 | 415.2 | 0.0185 | 0.656 | 0.540 | 0.116 | 0.0001 | 10.0/200.0 | 0.449 | 433 | 0 | 0 |
| fb2 | 25.482 | 0.555 | 0.740 | +0.079 | 413.3 | 0.0198 | 0.794 | 0.750 | 0.045 | 0.0001 | 9.6/200.0 | 0.433 | 412 | 0 | 0 |
| fb3 | 26.836 | 0.939 | 1.130 | −0.262 | 425.0 | 0.0209 | 0.685 | 0.588 | 0.097 | 0.0001 | 10.0/200.0 | 0.443 | 436 | 0 | 0 |

\* legacy under 与 under_locked **仅诊断列**，按矩阵 §26 裁定不作 PASS/FAIL 门（本卡未用作判据）。
相位 done：3/3 `out=True turn=True back=True`；样张 `lite3.pcd` sha 起停一致 3/3；
退净：四口相对基线零新增 3/3、本跑派生进程差集为空（`exitclean.A.txt`）。

## 3. 结构门（预锁定，卡面）

| 门 | 结果 |
| --- | --- |
| 相位全 done | PASS 3/3 |
| 飞点 <1% | PASS（0.0001×3） |
| lio_gt_delta ≤1.0 m | PASS（0.045/0.097/0.116） |
| RTF ≥0.25 | PASS（0.433/0.443/0.449） |
| 0 Too few / 0 No Effective | PASS 3/3 |
| lite3.pcd sha 起停一致 | PASS 3/3 |
| 退净四口零新增 | PASS 3/3 |

## 4. 与 `evidence_baseline_clean/`（6 跑）对照（预锁定「显著退化」）

| 指标 | 基线（6 跑） | 本卡（3 跑） | 预锁定门 | 判定 |
| --- | --- | --- | --- | --- |
| lio_gt_delta | 0.049–0.120 m | 0.045–0.116 m | ≤0.30 m | PASS |
| fly | 0.0001 | 0.0001 | <1% | PASS |
| effect 均值 | 420.13 | 417.83 | ≥0.9× 基线 | PASS |
| mean_res_abs 均值 | 0.0178 | 0.0197 | ≤1.5× 基线 | PASS |
| 发散/塌缩 | 无 | 无 | 无 | PASS |

⇒ **无显著退化**，不触发「停止并报告」，SCAN P4 前置基线成立。

## 5. 边界与证据

- 未改 launch/yaml/world/判据/阈值/生产配置/代际；`scripts/verify` 无改动（复用 T-20261209-04 工装）。
- 每跑目录：`meta.json`、`run.rc`、`fingerprints.txt`（node pid/exe/lib、identity、install launch sha、
  dump-params、跑内 rosparam 回读）、`update_probe.jsonl`、`faster_lio_state.jsonl`、
  `capture/{odom,gt,imu,cmd,cloud_time}.jsonl`、`analysis/{update_analysis.json,update_turn.csv}`、
  `roslogs/{mappingA,stageA,gazeboA}.log`、`roslogs/{exitbase,exitclean.A}.txt`、`pcd.sha256.*`、
  `roslogs/smoke_marks.txt`。
- `under_locked_diag/`：现有 6 跑复算脚本在 fb1–3 上的**诊断**输出（非判据）。
- 汇总：`summary.json`；绑定：`code_ref.txt`；L1：`L1_独立复核报告.md`。
- A③ 每跑仍 FAIL 且 `drift=gt_drift`（场景回程非归零，非 LIO 误差；见 `../evidence_extrinsic_fix/` §3）。
- 原始 bag 未入仓（仓外 `/tmp/extroot`）。

## 6. 复现

```bash
export ROS_MASTER_URI=http://127.0.0.1:11313
T58_ROOT=/tmp/extroot GEN=8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b \
  RUN_NAME=fbN bash scripts/verify/lio_turn_bag_run.sh
python3 scripts/verify/lio_t54_update_analysis.py --run <run_dir> --out <run_dir>/analysis
python3 scripts/verify/lio_under_locked_recompute.py --root <turn_dir> --runs fb1,fb2,fb3 --out <diag_dir>
```