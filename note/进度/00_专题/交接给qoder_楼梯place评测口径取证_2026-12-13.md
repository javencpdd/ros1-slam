# 交接给 qoder · 楼梯 place 评测口径取证

- 关联任务卡：`T-20261213-01`
- 交接人：`workbuddy`
- 日期：2026-12-13
- 性质：**只读取证**，不改生产代码、不改判据、不改图、不改 registry、不改 `note/进度/v8/` 历史证据
- 前置：上一张诊断卡 `T-20261212-07` 已 done；其交接件在 `交接给qoder_楼梯世界place滑动诊断_2026-12-12.md`

---

## 1. 为什么要开这张卡

上一轮诊断给出的结论是「锁错副本（xy）」，并据此写了重采陪跑指令 `陪跑指令_楼梯世界重采_2026-12-12.md`。但我在 2026-12-13 对原始点云做了一次直接复算，得到三条与旧结论**不一致**的读数，其中一条会动摇整个诊断口径。开工重采之前必须先把这三条查清楚，否则会按错误前提施工。

**我方（workbuddy）复算读数如下，供交叉核对，不作为定论：**

1. **pitch 变换本身正确。** 取 `data/maps/collections/nist_stairs_120_20261211_180200/scan.pcd`（464,152 点），按 manifest 的 `map_spawn_pitch=0.2617993877991494` 与 `map_spawn_xyz=(0,0,0.45)` 施加 `p_map = Ry(pitch)·p_ci + t`，远场地面（水平半径 5–40 m）得 z 均值 0.004 m、标准差 0.057 m，分位 1/50/99 = −0.025/0.000/0.035 m。地面完全平整 ⇒ 变换工具与外参声明无误。

2. **重影位移约 2.65–3.51 m，不是 8.6 m。** 在 map 系对逐高度层配准真簇（`x[1,3] y[-1,1]`）与重影簇（`y>1.2`）：z=0.40 时位移 3.51 m，z=1.00 时 2.73 m，单调收窄。重影簇点数 7,197，真簇 2,663，重影是真簇的 2.7 倍。**已登记的 HDL 漂移是 8.6 m，与重影间距对不上**，所以「锁到重影副本」解释不了这么大的漂移。

3. **场景几何退化是更可能的解释。** map 系下 97.3% 的点落在 `|z|<0.12` 的地面，仅 2.7% 高于地面；世界文件 `nist_stairs_120.world` 只有 `ground_plane` 与一座 2×2 m 的 `nist_stairs_120` 模型（SDF mesh 包围盒 x/y ±1、z 0.339–1.746）。无限大平面在 x、y、yaw 三个方向对配准零约束，可约束面积占地图水平范围（半径 43 m）的 0.07%。这与 `signed_dz.mean=-0.11, std=0.0`、`est z` 恒 0、8.6 m 漂移全落在水平面内三件事自洽。

---

## 2. 待取证问题（逐条给读数与结论）

### Q1 · HDL 实际载入了哪个系的地图

- 已知：`scripts/verify/stair_slide_replay.sh:42-44` 传 `map_name:="$MAPARG"`，上一棒回报里 `map_name_arg=collections/nist_stairs_120_20261211_180200/scan`，`globalmap_pcd=/home/ros1-slam/data/maps/$(arg map_name).pcd`。
- 要查：`scan.pcd` 是 faster_lio 的 camera_init 系原始落盘（manifest `pcd.source` 自述「未裁剪」）。`hdl_localization` 的 `GlobalmapServerNodelet` 载入时**是否**施加了任何坐标变换？
- 证据口径：读 nodelet 源码（`navigation/vendored/20_localization/hdl_localization/`）与 launch 参数，不要只看注释。给出「载入即原样 / 有变换」的明确结论 + 源码位置。

### Q2 · est 与 gt 是否可比

- 已知：`est_gt_ab_probe.py` 默认 `--est-topic /hdl_odom`、`--gt-topic /sim/odom_gt`，脚本注释明确 `/sim/odom_gt` 在**世界系**，`/hdl_odom` 在**当前 map_name 对应地图的 map 系**。
- 要查：`gt_shift=(0,0)` 在什么依据下取零？若 Q1 结论是「原样载入 camera_init 系」，那么 est 在倾斜 15° 的系、gt 在水平世界系，二者直接相减是否成立？
- 注意：`init_err.dz=0.11` 且 `signed_dz.mean=-0.11, std=0.0` 全程恒定——这个 0.11 是**真值高差**还是**系差常量**？必须分清。

### Q3 · A/B 回放：换地图后漂移是否变化

- 方法：用同一 `bag`（`data/maps/collections/nist_stairs_120_20261211_180200/readings/`，归档在 `/home/jack/ros1-slam-archive/maps/nist_stairs_120_20261211_180200/replay.bag`），两种地图分别跑 `scripts/verify/stair_slide_replay.sh`：
  - A 组：原样 `scan.pcd`（camera_init 系）——复现已登记读数 `err_median_dxy=8.3255`。
  - B 组：把 `scan.pcd` 按 Q1 结论施加 `Ry(pitch)+t` 后另存一份**新文件**（落在证据目录，不改原 PCD、不改 registry），作为 map 系图喂入。
- 判据：比较两组 `err_median_dxy`、`err_max_dxy`、`signed_dz.mean/std`、`final`。若 B 组水平漂移显著缩小 ⇒ 主因是**评测口径**；若不缩小 ⇒ 主因是**场景退化**，与地图系无关。
- 提示：B 组若因 nodelet 参数/frame 约定跑不通，记为 `INVALID` 并写清卡在哪，**不要**改成「PASS」或推测性结论。

### Q4 · 换场景对照：有几何约束的世界是否不滑

- 方法：选一个有墙/柱的世界（`m1_world` 或 `two_level_boxes`，以 `data/maps/registry.json` 已登记为准），用同口径 `est_gt_ab_probe.py` 跑一次 place 复验。
- 判据：若水平漂移显著小于楼梯世界 ⇒ 佐证「场景退化」；若同样漂 ⇒ 说明问题在定位链本身，与场景无关。
- 边界：只取证，不改任何世界的图或判据。

### Q5 · 重簇判定是否可靠

- 已知：Q2 的原始复算里，map 系 z>0.30 的高结构全部连成**一个**连通域（x[1.18,4.35] y[-0.58,4.87]），真簇与重影簇在地平面上是相接的；逐层位移随高度从 3.51 m 收窄到 2.65 m，不是刚体平移。
- 要查：逐层位移随高度收窄能否由「估计器在采集期间持续慢漂」解释？还是由 pitch 残差/网格 scale（上一棒提到 DAE scale 0.59）解释？
- 判据：给出机制解释 + 至少一组支持读数；判不了就写 `INCONCLUSIVE`，附还缺什么证据。

---

## 3. 边界（硬约束）

- 全程只读诊断；**不得**改生产代码、`scripts/verify/stair_slide_*.sh` 原件、`map_from_pcd.py`、`registry.json`、任何 PCD、任何 world/model 文件。
- B 组的变换后 PCD 只能新建在证据目录（建议 `data/maps/collections/nist_stairs_120_20261211_180200/readings/` 下另起子目录），不覆盖原图。
- `note/进度/v8/` 历史证据一律不动。
- 不改判据、不改验收口径、不改已登记读数；新读数另存，与旧读数并列呈报。
- 只 commit 不 push（push 归主理人）。
- 坑位预检：本卡 scope 仅 `note/进度/00_专题/`，docs-only。

## 4. 回报格式

按 `note/进度/00_专题/交互施工协议_人敲命令qoder陪跑_2026-12-12.md` 的回报结构，逐条给：

1. 新卡 ID 与代次
2. Q1–Q5 各自的**读数 + 结论 + 证据路径**（判不了的明确写 `INCONCLUSIVE`，附缺什么）
3. A/B 两组读数对照表
4. 主因排序（评测口径 / 场景退化 / 采集重影）及依据
5. 是否建议停掉 `陪跑指令_楼梯世界重采_2026-12-12.md` 的执行（该指令基于「锁错副本」前提，若主因改写则应停）
6. 提交 SHA、未提交批数、未推送数

## 5. 我方未验证、不得当定论的一条

`stair_slide_replay.sh` 把 `scan.pcd` 原样喂给 HDL，这点我在脚本层面核实了；但 **HDL 内部是否做了补偿、0.11 m 的 dz 是否由此而来，我没有验证**。这条正是 Q1/Q2 要查的核心——在你给出读数前，我不预设答案。
