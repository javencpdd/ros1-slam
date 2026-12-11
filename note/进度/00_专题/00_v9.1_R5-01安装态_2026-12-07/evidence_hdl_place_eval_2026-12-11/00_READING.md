# HDL place 地图/评测口径诊断（T-20261211-03，2026-12-11，只诊断不施工）

> 最新更新时间：2026-12-11。目标：查清 place `est_gt_offset=7.36–7.39 m` 的主因。结论先行：
> **不是单一原因**——由「注入位/评测 shift 的配对口径（先验差 ~5.75 m）＋ NDT 弱配准滑动（0–7 m 方差）
> ＋ 地图选择（生产跑用了 lite3.pcd 而非 sim_venue.pcd）」合成；建议按序另开两张 L2 卡
> （判据/工具默认映射 → 仿真地图/评测口径），估计器滑动仍走估计器线。未改任何生产件；出口仍「未达」。

## 0. 生产事实（固定）

- `mode_sim_hdl.launch`：`map_name` 默认 **sim_venue**（L10）、`use_imu` 默认 **false**（L13-14）。
- `lite3_localization/hdl_localization.launch`（L78）：`globalmap_pcd=/home/ros1-slam/data/maps/$(arg map_name).pcd`。
  实载证据：Arm A 链日志 `globalmap received: 40132 points -> NDT target`（sim_venue.pcd 126752 点降采样）；
  历史 lite3 链 `globalmap received: 4728 points`（lite3.pcd 5543 点降采样）；节点参数 dump
  `/globalmap_server_nodelet/globalmap_pcd` 在链日志内（`map_facts.txt` 曾误查 `/hdl_localization_nodelet/`
  命名空间，以链日志 globalmap 行与 launch 参数行为准）。
- place 评测：est=`/hdl_odom`（T-16 loc 用例为 `/hdl_odom_gated`）、gt=`/sim/odom_gt`；shift 由
  `est_gt_ab_probe --gt-shift-x/y` 给定（默认 0；T-15/16 跑用 5.2/2.45）。
- 生产历史跑（T-15/16）：`roslaunch … mode_sim_hdl.launch map_name:=lite3`（显式覆盖默认），
  place 7.367/7.370/7.367（映射平移 5.2/2.45 后）。

## 1. world→map 的原件推导（不拟合）

- **spawn**：`m2_gazebo.launch` 默认 `spawn_x/y=0`、`spawn_z=0.15`，世界 `m1_world.world`——
  机器人出生在世界原点。
- **URDF**：`lite3_planar.urdf.xacro` `base_to_rslidar` z=0.34、pitch 15°（R409 乙）。
- **TF**：链内无 world→map 变换；`/sim/odom_gt` 为世界系 `odom`（spawn 处≈(0,0)）。GT 实测
  `(1.1e-12, 2.3e-12, 0.11)` 坐实世界原点出生。
- **5.2/2.45 的来源**：`graph_3d_m2_lio_bt.yaml` 注释（lio_origin 必须与底座 map_spawn 一致；
  用默认 0/0 会得到 ≈5.75 m 常量偏移）+ `docker/sim.sh` 的 `M2_MAP_SPAWN_*`（默认 0；验收统一传
  5.2/2.45）。⇒ 这是 **M2/LIO 验收的 harness 约定**，不是 lite3.pcd↔world 的实测标定。
- **地图坐标读回（运行反推，仅诊断）**：lite3 稳定跑 est≈(4.98,2.49)（≈注入位 (5.2,2.45)）；
  sim_venue 三跑 est≈(5.0,4.2)（y 向被地图拉 +1.75）。两者都显示「先验≈注入位」特征。

## 2. 三臂对照（跑前已预锁定，见卡面 note）

| 臂 | 配置 | 读数（place, 20 s 窗） | 说明 |
| --- | --- | --- | --- |
| A（默认） | `map_name=sim_venue` + shift 0，三独立启动 | **6.436 / 6.524 / 6.453 m**（init 6.69/6.42/6.35；est≈(5.0,4.2)；hdl 10.0/7.8/9.7 Hz） | 3/3 落在 6.4–6.6，稳定；不满足预锁定「≤1.0 即纯口径」支，也不满足「≥5 即默认同样偏」的单纯读数（见 §4） |
| B（历史生产） | `map_name=lite3` + shift 5.2/2.45 | T-15 证据全链三例（`probe_cases2`）**7.367/7.370/7.367**；T-15 探针 0.22（20 s 稳）/2.69（6 s 窗）；T-16 链 7.361/7.366/7.369/7.399 | 配对正确时可达 0.22；滑动时 2.7–7.4 |
| C（隔离） | `map_name=lite3` + shift 0，单跑 | 中位 **4.13**、max 9.81、终值 est(−4.51,−1.36)（signed dx std 3.9） | 大幅滑动、无稳定常量偏移 |

- 存活：Arm A×3 与 C 本轮实测 echo -n1 成立，average rate 10.005/8.249/10.038/9.425（A2 的 `hdl_hz`=7.81，见《L1 订正》）；Arm B 为历史引用（未重跑）。
- 预锁定门执行说明（按字面）：Arm A 3/3 中位 6.44/6.52/6.45 **均 ≥5** ⇒ 字面命中「默认配置同样偏」支
  （继续查资产/估计器）；同时 3/3 均 >1.0 ⇒ 「纯口径即达标」不成立。§4 据此把「配对口径」定为
  主因之一（~5.7 m 先验差）而非全部，并用 Arm C 与资产对照继续归因。

## 2a. L1 订正（2026-12-11）

- N1：Arm A 第 2 跑 average rate 8.249 / `hdl_hz` 7.81；「9.4–10.0 Hz」措辞已改为逐跑实值。
- N2：全链三例 7.367/7.370/7.367 的归属改为 T-15 证据（`probe_cases2`）；T-16 链实值为
  7.361/7.366/7.369/7.399（≈7.36–7.40）。
- N3：预锁定门第二支按字面成立（A 3/3 ≥5），§2 说明已按字面改写；结论仍为"非单一原因"。
- N5：Arm B 为历史引用（未重跑），存活措辞已拆分。
- N4/N6 为互相关口径与孤儿计数（证据固有 +1），不订正、如实保留。

## 3. 地图资产对照（lite3.pcd vs sim_venue.pcd）

- lite3.pcd：5543 点（NDT 目标 4728），bbox ≈ 73.9×58.8 m，centroid (−3.91, 2.11, −1.37)，稀疏。
- sim_venue.pcd：126752 点（NDT 目标 40132），bbox ≈ 81.2×70.3 m，centroid (2.07, 0.36, 0.29)，稠密。
- 0.5 m 占据栅格互相关：zero-shift 1089、自由平移最优 1135 @(−2.0,−3.5)、加 15° 旋转最优 1223
  ⇒ **弱刚性对齐**（不足以证明同场地刚性变换关系；两图非同一几何的直接证据）。
- 结论：生产跑用的 lite3.pcd 不是该仿真世界的建图产物（sim_venue.pcd 才是）；lite3 亦仅为
  5543 点稀疏件。地图资产不匹配**成立**（背景主因）。

## 4. 裁定表

| 假设 | 证据强度 | 判定 | 建议 |
| --- | --- | --- | --- |
| 纯坐标映射口径 | 注入位 (5.2,2.45) vs GT(0,0) 先验差 **5.75 m**；lite3+5.2/2.45 稳定跑 **0.22 m**；sim_venue 隐含偏移 (5.0,4.2) | **成立（主因之一，量级 ~5.7 m）** | 另开 **L2「判据/工具默认映射」** 卡（建议先做）：为每个 map 声明 initialpose↔map_name↔shift 三元配对并工具化，禁止按跑拟合偏移 |
| lite3.pcd vs 合成场地不匹配 | 运行用 lite3（4728 NDT 点）而非 sim_venue（40132）；两图弱刚性对齐（1089/1135/1223）；bbox/质心不同 | **成立（背景主因）** | 另开 **L2「仿真地图/评测口径」** 卡：声明仿真域地图（sim_venue）与其映射口径；不重采 lite3.pcd |
| 仍指向 HDL/NDT | 同一 lite3+shift 配对 0.22↔7.37；Arm C 中位 4.13/终值 4.71/max 9.8 的滑动；估计≈先验 | **成立（方差主因）** | 退回**估计器线**（既有 A/B 序列）；不把滑动塞进判据 |

**合成结论**：7.36–7.39 m 不是单一原因；其中 ~5.7 m 可归因于「注入位/shift 配对口径」，
0–7 m 的波动来自 NDT 弱配准/滑动（先验主导、多峰），地图选择错误（lite3 非仿真域地图）是背景。
建议顺序：① L2 判据/工具默认映射 → ② L2 仿真地图/评测口径 → ③ 估计器滑动另线。
本卡不宣称任何"已修复"；place 判据未动。

## 5. 底账 N1 顺手关闭

- `evidence_map_inventory/01_PCD_INVENTORY.md`：`ramp_multi_x10/x40/x50.pcd` 的 manifest 出处已改注为
  **v1 manifest（`c5a40721`，`--frames 10`）**，并注明现盘 v2 manifest（`e8622d22`，`--frames 20`）
  不含这三张；sha/点数/分类/结论未改。

## 6. 边界

- 未改 world/map/PCD/判据/阈值/launch 默认/HDL 估计器/gate/rearm；未处理 staleness/ok 传播；
  未迁移 faster_lio、未切 Super-LIO；R5-01 出口仍「未达」。
- 数据拟合（如 sim_venue 隐含偏移 (5.0,4.2)）只作「诊断候选」，不写生产口径。

## 7. 目录

```
armA_simvenue_{1,2,3}/   默认臂三跑（driver/hdlchain/place_ab/map_facts）
armC_lite3_shift0/       lite3+shift0 单跑
map_compare.txt          两图 bbox/质心/互相关诊断
（Arm B 引用 evidence_hdl_locfix_2026-12-10/ 与 evidence_hdl_gate_locloss/ 的历史读数）
```