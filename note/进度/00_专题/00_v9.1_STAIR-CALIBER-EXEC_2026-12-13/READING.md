# 楼梯 place 评测口径取证（T-20261213-02，2026-12-13）

> 最新更新时间：2026-12-13。只读取证：不改生产代码/判据/图/registry/历史证据；
> 新读数与旧读数并列，不覆盖。B 组变换图落 `readings/B_mapframe/`（卡内作用域）。

## 0. 结论摘要

- **Q1**：`GlobalmapServerNodelet` **原样载入** `scan.pcd`——只做 `loadPCDFile` + voxel 0.1 降采样，
  `frame_id` 标成 `"map"` 仅是标签；UTM 偏移仅当同名 `.utm` 文件存在（本例不存在）→ **无任何旋转/平移补偿**。
- **Q2**：est/gt **不可直接相减**：`/hdl_odom` 的 **z 被上游硬编码为 0**（nodelet 代码三处），
  gt 是世界系 base_link（z=0.11）；`signed_dz=-0.11` 是**系差常量**，不是真值高差误差；
  est xy 在倾斜 15° 的 camera_init（被标 map）系、gt 在世界系 → 直接比 xy 含旋转项（8 m 处 ≤~0.3 m）。
  这些都不能解释 8.6 m。
- **Q3（A/B 回放）**：A（原样图）median **5.6258** / p95 11.4306 / max 11.9822；
  B（`Ry(15°)+t` 变换图）median **0.7473** / p95 **13.3345** / max **14.3648**。
  **B 初段/中位显著改善，但尾段与最大值反而更差** → 评测口径是**次级偏差**，不是 8.6 m 的主因。
- **Q4（有约束世界反控）**：`m1_world` 同口径实时跑 median **0.0571** / max **0.1749** →
  同一“原样倾斜图 + gt_shift=0”约定下有约束世界不滑 ⇒ 与场景几何强相关。
- **Q5**：逐层重影位移 3.43/3.60/3.00/3.14/2.68 m（世界系，方向 +x/+y），随高度收窄；
  bag 内**采集期 LIO 漂移峰值 3.706 m**（t≈30.2 s，方向 +2.2/+3.0），终值 3.3 m；
  pitch 残差 0.028° 量级 ≤0.001 m/1 m，**量级否定**；刚性复制解释要求位移恒定（实测不恒定）→
  **机制＝采集期估计慢漂（推断级，支持读数充分；缺逐层时间对齐的闭环证据）**。
- **主因排序**：① **场景退化**（无限地面、可约束面积 ~0.07%、97% 点为地面）+ 估计器滑动（双稳态）；
  ② 评测口径（帧/`gt_shift`）为次级常量/初段偏差；③ 采集重影（2.7–3.6 m）是独立缺陷，量级对不上 8.6 m。
- **对重采陪跑指令的建议：建议停（暂停执行）**——其前提“锁错副本（xy）”只解释 ~3 m 量级，
  且已证实由采集期漂移产生；8.6 m 主因是场景退化 + 估计器滑动，重采不解决地面退化。见 §6。

## 1. Q1 · HDL 实际载入了哪个系的地图

- 源码（`navigation/vendored/20_localization/hdl_localization/apps/globalmap_server_nodelet.cpp`）：
  - `initialize_params()`：`:42` 读 `globalmap_pcd`；`:47` `pcl::io::loadPCDFile`；`:48` `globalmap->header.frame_id = "map"`（仅标签）；
  - `:50-61` 仅当 `<pcd>.utm` 可打开且 `convert_utm_to_local=true` 才做 UTM 平移（本图无 `.utm`，`ls` 证据在 `Q1_source_and_params.txt`）；
  - `:63-72` voxel `downsample_resolution`（launch 给 0.1）降采样；**无旋转/平移**。
  - launch（`lite3_localization/launch/hdl_localization.launch:78-80`）：`globalmap_pcd=/home/ros1-slam/data/maps/$(arg map_name).pcd`、`convert_utm_to_local=true`、`downsample_resolution=0.1`。
- **结论：原样载入。** HDL 的 “map” 系＝PCD 数据所在的 camera_init 系（倾斜 15°），只是被改了个名字。

## 2. Q2 · est 与 gt 是否可比

- **est z 不是估计量**：`hdl_localization_nodelet.cpp:458/465/475` 在 TF 与 `/odom` 发布时把
  `translation.z` / `position.z` **硬编码为 0**；实测四个 run 的 est z 逐帧 0.0、零方差。
- gt：`m2_gazebo.launch:16-18` 默认 `gt_odom_frame=odom`、`gt_base_frame=base_link`、
  `/sim/odom_gt` 发世界系 base_link 位姿（z=0.11）。
- 因此 `signed_dz=-0.11` 是**系差/原点常量**（est z 不测量、gt 为 base 高度），不是真值高差误差；
  直接用它判断“高度误差/锁层”**不成立**（与 T-07 L1 B1 一致）。
- xy：est 在倾斜 15° 的 camera_init（标 map）系、gt 在世界系；直接相减含旋转项，
  8 m 处上界 ≈ (1−cos15°)·8 ≈ 0.27 m + 原点点差，远不足以解释 8.6 m。`gt_shift=(0,0)` 只是
  平移约定（锚点平移为 0），**不包含** 15° 旋转补偿。
- 结论：**est/gt 的 z 不可比，xy 仅近似可比**；8.6 m 不是由“坐标系口径”产生的。

## 3. Q3 · A/B 回放（同一 bag）

- 方法：`scripts/verify/stair_slide_replay.sh`，同一 bag（sha `df25d47a…`）。
  A=`collections/…/scan`（原样）；B=`collections/…/readings/B_mapframe/scan_mapframe`（`p_map=Ry(15°)·p+t`，t=(0,0,0.45)）。
- B 图：`data/maps/collections/nist_stairs_120_20261211_180200/readings/B_mapframe/scan_mapframe.pcd`，
  sha `18cae3be…`，464,152 点；原图 sha `2d14645b…` 未动。
- 读数（`pair_tol=0.02`，`A_replay_raw/analysis.json`、`B_replay_mapframe/analysis.json`）：

| 组 | init dxy | median | p95 | max | final est (x,y) | signed dx mean±std | signed dy mean±std |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A 原样 | 0.1788 | **5.6258** | 11.4306 | 11.9822 | (7.772, −3.486) | +4.583±3.795 | −2.724±2.091 |
| B map 系 | 0.0371 | **0.7473** | **13.3345** | **14.3648** | (6.605, 7.509) | +1.143±2.060 | +3.932±5.302 |

- 判读：B 的 **init/median 明显改善**（起段口径确实生效），但 **p95/max 反而更大、终点仍偏 ~10 m**
  → “评测口径”只能解释初段/中位的一部分，**解释不了登记量级（8.6 m）的尾段漂移**。
- 方法注记：回放管线自身不稳定（T-07 同管线 m1_world 回放也出现 5.59 m 滑动），故 A/B 仅作
  同一管线内的相对比较；Q4 用实时跑做更强的反控。首轮 A 尝试曾被残留可视化栈污染
  （ROS 时钟 12559 s vs 雷达戳 8–67 s，HDL 全判 timeout→NaN），已清理后重跑，污染轮未留档（如实披露）。

## 4. Q4 · 有约束世界反控（实时）

- `m1_world` + `collections/m1_world_20261211_175756/scan`（同为原样倾斜图、同为 gt_shift=0），
  同一 HDL 参数（use_imu=false 等）实时 45 s：`Q4_live_m1world/analysis.json`
  - median **0.0571 m**、p95 0.1412、max **0.1749**、final est (0.070,−0.007)。
- 对照 T-07 反控 0.0539（同量级）。结论：**同一评测口径下，有墙/柱的世界不滑** → 8.6 m 与场景几何强相关。

## 5. Q5 · 逐层重影位移随高度收窄的机制

- 逐层复算（`Q5_layer_shift.json`，map 系；真簇 `x[1,3],y[-1,1]`，重影簇 `y>1.2`）：

| 层 z | 真簇点数 | 重影点数 | 位移 (m) | 方向 (x,y) |
| --- | --- | --- | --- | --- |
| 0.20 | 102 | 324 | 3.428 | (+1.965, +2.808) |
| 0.43 | 217 | 498 | 3.596 | (+1.944, +3.026) |
| 0.63 | 47 | 134 | 3.003 | (+1.561, +2.566) |
| 0.83 | 79 | 122 | 3.142 | (+1.599, +2.705) |
| 1.03 | 75 | 207 | 2.682 | (+1.263, +2.366) |

- bag 内**采集期** LIO（`/Odometry`）对 GT 的漂移（`Q5_bag_drift.json`，锚点换算后按戳配对 552 对）：
  t=10 s 0.52 m → t=20 s 1.98 m → **峰值 3.706 m @ t=30.2 s**（方向 +2.2/+3.0）→ 终值 3.3 m。
- 机制判读：
  - **采集期慢漂成立**：漂移峰值 3.71 m、方向 (+2.2,+3.0) 与逐层重影 (+2.0~+1.3, +2.8~+2.4) 同向同量级；
    逐层位移随高度变化 ⇒ 各层在漂移的不同时刻被扫到（非刚性复制）。
  - **pitch 残差/网格 scale 否定**：全点拟合残余倾斜 0.028°（`T-07 ground_plane_fit` 全点口径），
    ≤0.001 m/1 m，量级差 3 个数量级；且误差随高度应收宽而非收窄（实测相反）。
  - **闭环缺口**：没有逐点时间戳，无法把每一层精确对齐到漂移时刻 → 结论为**支持性推断**，
    严格闭环判据需逐层时间标签（缺）。

## 6. 主因排序与对重采陪跑指令的建议

1. **场景退化（主因）**：无限地面（97.3% 点 |z|<0.12；可约束面积 ~0.07%）+ 少特征 ⇒ NDT 在水平面内
   多峰；实测双稳态（T-07 8.48 / 0.33 m）、B 组尾段仍 10–14 m、Q4 有约束世界 0.057 m。
2. **评测口径（次级）**：帧倾斜/`gt_shift=0` 带来常量（dz −0.11 系差）与初段/中位偏差
   （B median 5.63→0.75），但不能解释尾段；且 est z 上游硬编码 0，z 通道不可用于判层。
3. **采集重影（独立缺陷）**：2.7–3.6 m，由采集期漂移（峰值 3.71 m）产生，已进入登记支撑面图；
   量级对不上 8.6 m，但会增加 NDT 多峰。
- **对 `陪跑指令_楼梯世界重采_2026-12-12.md` 的建议：停（暂停执行）。**
  依据：该指令的“锁错副本（xy）”前提只能解释 ~3 m；新证据指向场景退化 + 估计器滑动为主因；
  按原指令重采不会消除地面退化。若仍要重采，目标应改为“降低采集期漂移、去除重影”，
  并先另卡裁定评测口径（z 通道、倾斜帧比对）与估计器约束方案。

## 7. 证据清单

```
Q1_source_and_params.txt        nodelet 载入逻辑 + launch 参数 + .utm 缺失
Q2_frames_and_z.txt             发布代码 z=0 硬编码 + GT 帧 + 实测帧/z
A_replay_raw/                   A 组回放：run/hdl/logger/est_gt_log/analysis（bagplay 已裁剪）
B_replay_mapframe/              B 组回放（同上）
Q4_live_m1world/                有约束世界实时反控（同上）
bag_odom_gt.json                bag 内 /Odometry 与 /sim/odom_gt 原始（556/2964 条）
Q5_bag_drift.json               采集期漂移时间线（峰值 3.706 m @ t=30.2 s）
Q5_layer_shift.json             逐层重影位移（3.43/3.60/3.00/3.14/2.68 m）
（B 组图）data/maps/collections/nist_stairs_120_20261211_180200/readings/B_mapframe/scan_mapframe.pcd
（B 组图 sha：18cae3be9c10d2a8963b67e2d0110a9fda87269267b94192c226d11cfa7b230d）
```

## 8. L1 二轮注记与订正（2026-12-13）

- 独立 L1：**PASS**（审 0ee406f1；N1–N13 非阻断）。核心读数独立复现：B 图与 `Ry(15°)·scan.pcd+(0,0,0.45)` **逐点 bit-exact**；A/B/Q4 三份 analysis 用仓内脚本重生成逐键一致；Q5 位移与漂移峰值 3.706 m @ t=30.22 s 精确复现；bag 本体解出 556/2964 条与 `bag_odom_gt.json` 逐值相同。
- 订正/注记（不影响结论）：
  - **N1**：`Q1_source_and_params.txt` 中「`:42 读 globalmap_pcd`」应为源码 **`:45`**（其余 :47/:48/:50-61/:63-72 准确）。
  - **N2**：A/B 两份 `est_gt_log.json` 与 T-07 `baseline_stairs120`/`stairs120_mapframe` **逐字节相同**（sha `1e6df37d…`/`94e9db20…`）；本轮为新壁钟重跑（确定性回放复现），非拷贝，特此披露。
  - **N3**：Q4「45 s」为**壁钟**；sim 实际 ≈19.3 s（est 窗口 17.073 s），与 T-07 反控 20.27 s 同量级。
  - **N4**：Q5「终值 3.3 m」是采样线末点（t=55.02 s，3.317 m）；完整时间线末点 t=59.02 s 为 **3.431 m**。
  - **N5**：A 回放 median **5.6258 未复现登记值 8.3255**——回放管线自身不稳（T-07 `control_m1world` 回放 5.5904/39.08 佐证）；A/B 仅作相对对照，结论依赖 Q4 实时反控与 Q5 漂移读数，不依赖 A 的绝对值。
  - **N6**（继承读数）：「97.3% 点 |z|<0.12」来自 T-20261213-01 交接件；T-07 `geometry_check.json`（|z|<0.08 口径）实测 `ground_fraction_all=0.9724`，方向一致；「可约束面积 ~0.07%」由 2×2 m/(π·43²)≈0.069% 复算。属继承/背景读数，不影响 Q1–Q5。
  - **N7**（环境可核性）：`/home/ros1-slam`（launch 写死）与 `/opt/ros1-slam` 数据面在复核机不存在，运行时 checkout 与当前仓同源**无法核实**；缓解＝bag 本体 sha 已核（`df25d47a…`），仓库内数据链（B 图、全部读数）均可复算。
  - **N8**（无法核实）：READING §3 所述「污染轮（ROS 时钟 12559 s vs 雷达戳 8–67 s）」无留档，为自述，L1 未能核实。
  - **N9**：Q5 所述「map 系」＝按锚点 `Ry(15°)+t` 换算后的世界系（即 B 图内容系）；与 A 组 HDL 所称 map（camera_init 系）名同实异，后续引用请带锚点口径。
  - **N10**（信息，Q4）：Q4 logger 两次 dump（est=153 / gt=909 → gt=910），最终文件 910 帧；取最终版，结论无影响。
  - **N11**：B 图仅 x/y/z（无 intensity），HDL 启动打印 `Failed to find match for field 'intensity'`（PCL 以 0 填充），不影响几何/NDT 读数。
  - **N12**：lint rc=5／docs `548≠537` 均为既有基线；本提交新增未索引 md 使孤儿 +1（既有规律）。
  - **N13**（流程提示）：L1 报告写入使工作树出现 1 个未跟踪文件（预期）；被审提交 `0ee406f1` 当时未提交 0、未推送 8，本批归档后未推送为 9。
