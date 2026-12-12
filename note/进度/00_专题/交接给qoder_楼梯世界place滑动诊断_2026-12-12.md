# 交接给 qoder：楼梯世界 place 系统性滑动诊断

> 2026-12-12。发文方：workbuddy（机器人系统视角）。用户裁定：开诊断卡，查两个楼梯世界
> place 中位 8.33 / 7.22 m 的来源。**纯诊断**：不改生产代码、不改判据阈值、不改新生成的
> 四份支撑面图与 registry；不宣称 PASS，不宣称 HDL 已修复。

## 1. 现象（已核实，不要重新测一遍当发现）

四份新采集的 HDL place 读数（manifest `consumers.hdl_place` 逐字段）：

| 世界 | NDT 点数 | init dxy | 中位 / p95 / max (m) | signed dx / dy (m) |
|---|---|---|---|---|
| `m1_world_v2` | 46,648 | 0.1431 | 0.1396 / 0.1759 / 0.1852 | +0.131 / +0.018 |
| `m1_world` | 49,171 | 0.0860 | 0.0521 / 0.1268 / 0.1743 | +0.052 / +0.005 |
| `nist_stairs_120_recol` | **135,781** | 0.4045 | **8.3255** / 10.4416 / 10.6186 | **+4.456±2.187 / +5.186±2.522** |
| `nist_stairs_120_s020x170_recol` | **115,674** | 2.1193 | **7.2225** / 11.8143 / 12.0606 | **+6.459±3.204 / −1.254±2.343** |

**系统判断（先泼冷水，别当成“再调调参数就好”）**：

- 偏差是**系统性**的：`dx` 两例都显著为正，量级 4~6 m，不是噪声；`init` 就已经 0.40 / 2.12 m
- NDT 目标点数平地约 4.7 万、楼梯 11.5~13.6 万——**配准目标密度差 2.5 倍**
- 这两个楼梯世界的前身就登记过「NDT 弱配准滑动」「同一配对 0.22↔7.37 跳变」
  （`R5-01_EXIT_ASSESSMENT.md §2b.13`，T-20261211-03 三臂对照）
- IMU 指数发散已排除（`use_imu=false` 固化后无指数发散）；**不要回头查 IMU**

**待验假设（按优先级）**：

1. **配准锁错楼层/踏面**：密集重复几何（五级踏面）让 NDT 在多个局部最优间滑动；
   判据＝同一静置 bag 分段回放，估计位姿是否在不同层间跳
2. **地图真值与世界几何的映射问题**：这两个世界用 `model://nist_stairs_120`（第三方网格），
   支撑面图的 6/10 个面与世界实际踏面是否逐一对齐未核过；判据＝逐面高度/边界对照
3. **配对口径**：est 与 gt 的时间对齐与空间配对（`pair_tol=0.02`）在楼梯上是否失效；
   判据＝放宽/收紧 pair_tol 的中位偏差曲线

## 2. 进场与建卡

```bash
cd /home/jack/ysc-code/ros1-slam
python3 .ai/bridge.py status
python3 .ai/bridge.py resume --as qoder --session <你的会话ID>
python3 .ai/bridge.py check
python3 .ai/bridge.py new "楼梯世界place系统性滑动诊断" --as qoder \
  --scope note/进度/00_专题/ scripts/verify/ \
  --goal "用现有bag回放与est/gt探针定位两个楼梯世界place系统性滑动的机制，区分配准锁错层/地图几何错配/配对口径" \
  --accept "三个假设各有正反读数并给出主因排序" \
  --accept "全程只读诊断，不改生产代码/判据/图/registry" \
  --plan-id STAIR-SLIDE-DIAG --baseline 4b65e9a9
python3 .ai/bridge.py claim <新卡ID> --as qoder --session <你的会话ID>
```

## 3. 诊断手段（都有现成件，不要造轮子）

- **bag 回放**：四份采集的外置 bag 在
  `/home/jack/ros1-slam-archive/maps/<collection_id>/replay.bag`（约 300 MB/份），
  话题含 `/hdl_odom`、`/sim/odom_gt`、`/tf`、`/rslidar_points`、
  `/livox/lidar` 等；manifest 的 `bag.archive_path`/`sha256` 可直接取
- **est/gt 探针**：`scripts/verify/est_gt_ab_probe.py`（`--seconds`/`--pair-tol`/
  `--est-topic`/`--gt-topic`/`--gt-shift-x/y`/`--out`）
- **既有对照**：`R5-01_EXIT_ASSESSMENT.md §2b.13` 与
  `note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/` 的三臂读数

## 4. 执行顺序（单变量、留原件）

1. **复现基线**：用楼梯世界的 bag 回放跑一次 `est_gt_ab_probe`，确认能复现 8.33 / 7.22 m 量级；
   stdout/stderr → `.txt`，rc → `.rc`，输出 json → 证据目录。**不能复现就先停**，不要猜。
2. **假设 1（锁错层）**：同一 bag 按时间分段（例如 0–10 s、10–20 s、20–30 s）分别算
   est−gt 偏差与 z 分布；若偏差随段落跳变且 z 跨踏面高度 → 支持锁层假设。
3. **假设 2（地图几何错配）**：把 `nist_stairs_120_recol_v1.json` /
   `nist_stairs_120_s020x170_recol_v1.json` 的 surface 列表（各 10 / 6 面）逐面与
   `.world` 实际踏面高度、边界对照；列出**哪几面对不上**。只读，不改图。
4. **假设 3（配对口径）**：对同一 bag 跑 `--pair-tol` 0.005 / 0.02 / 0.05 三档，
   比较中位/p95；若变化显著 → 说明配对口径是放大器而非根因。
5. **反控**：用 `m1_world` 的 bag 跑同样的 2/3/4，确认平地不出现同型跳变——
   这是「现象与几何复杂度相关」的关键反证。
6. 写 `READING.md`：三假设各自 PASS/FAIL/INCONCLUSIVE + **主因排序** + 建议下一步
   （是改地图生成参数、改配准初值、还是改配对口径），每条附路径与行号/读数。

## 5. 边界与硬约束

- **不改**任何生产代码、判据、阈值、四份新图与 registry、`.world`、bag、launch
- 不宣称 place 达标、不宣称 HDL 已修复、不改 R5-01 出口判定
- 第三方 NIST 网格的资产许可未明（OPN-05），诊断内部用可以，**不得据此对外分发**
- 所有原始输出落证据目录 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_stair_slide_2026-12-12/`
- 只 commit 不 push；独立 L1 绑定被审 SHA；报未提交/未推送数

## 6. 回报

新卡 ID 与代次；三假设各自读数与结论；主因排序与建议；是否复现基线成功；
反控结果；L1 结论与被审 SHA；`status`/`check`/未提交未推送数。
