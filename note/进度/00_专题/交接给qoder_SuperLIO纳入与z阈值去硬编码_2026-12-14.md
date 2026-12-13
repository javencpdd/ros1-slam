# 交接给 qoder · Super-LIO 纳入 vendored 组件 ＋ z 阈值去硬编码

- 关联任务卡：`T-20261214-03`
- 交接人：`workbuddy`（系统工程视角）
- 日期：2026-12-14
- 主理人指令：把仓外的 Super-LIO 拉进算法组件中使用；避免在后续建图链路里再引入 `z_min/z_max` 这类硬约束。

---

## 0. 先分清这是两件事（不要混为一谈）

| | 事项 | 所在层 | 解决什么 |
|---|---|---|---|
| A | Super-LIO 纳入 vendored 组件 | 定位／估计器层 | FAST-LIO 在仿真转向动态下发散 |
| B | z_min/z_max 改为几何派生 | 建图后处理层（support map） | 面分类的高度阈值写死、随几何变更失效 |

**A 不会自动解决 B。** Super-LIO 换掉的是位姿估计器；`classify_surfaces` 的 `z_min=-0.06 / z_max=1.05` 是 support map 生成时的面分类阈值，用哪个 LIO 都照旧。两件事分别验收，不要用 A 的通过替代 B。

本卡交付的是**设计交接件**，不是直接改生产代码：A 给出同字节纳入方案与影响面，B 给出可独立执行的去硬编码方案。

---

## 1. 事项 A · Super-LIO 纳入 `navigation/vendored/10_slam`

### 1.1 已核实的事实（workbuddy 现读，勿照抄、可复核）

- 仓外源码：`/home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/src/Super-LIO/`，独立 git 仓库 `ros1` 分支，92 个文件、约 9.1 MB，含 `src/basic` 与 `src/super_lio` 两个 catkin 包、`LICENSE`（GPLv3）、完整 `CMakeLists.txt`/`package.xml`。
- 上游：Liansheng-Wang/Super-LIO 的 ros1 分支，RA-L 2026；许可 GPLv3（`package.xml` 中 `<license>GPLv3</license>`）。
- 构建先例：12-08 已用 `docker cp` 进 `ros1-slam-sim:/tmp/super_lio_test` 编译 rc=0；最小改动为 lidar_type 1→3(VELO16)、blind 2→0.5、gravity_norm→9.81、save_map false，并需 `relay_*.py` 把 `/rslidar_points` 转成 velodyne 点布局（timestamp 绝对 ns → 帧内相对 s）。
- **跨算法对照证据**（`evidence/CROSS_LIO_COMPARE.md`）：同一仿真发散 bag，Super-LIO 回环 **0.753 m**（逐帧 mean/max 0.0323/0.1225），GT **0.727 m**，FAST-LIO 在线 **484.200 m**（mean/max 1.6929/18.4627）。结论限定为"**仿真转向发散是 FAST-LIO 本项目配置/实现特异，不是输入数据通病**"。
- **证据边界（必须在交接件里写明）**：未接 A④（话题语义不同）、未做全指标精度评测、未定位 FAST-LIO 具体故障环节、真机上两套算法都平滑。**不得**据此宣称"Super-LIO 全面优于 FAST-LIO"或"已修复定位"。

### 1.2 纳入方案（按 vendored 纪律）

- 位置：`navigation/vendored/10_slam/super_lio/`（与 `faster_lio/` 并列）。
- 纪律（`navigation/vendored/README.md`）：第三方原件**只做同字节导入**，上游源码语义不改；确需的仿真/构建适配作为**显式补丁**登记在该包 `PROVENANCE.md`。
- 必做：
  1. 同字节复制源码树（排除 `.git`，但保留上游 commit/来源 URL 记录在 PROVENANCE）；逐件 sha 对齐，列证据表。
  2. 新增 `navigation/vendored/10_slam/super_lio/PROVENANCE.md`（上游 URL/分支/commit、许可 GPLv3、导入日期、补丁清单）。
  3. 更新 `navigation/vendored/10_slam/README.md` 的包表（新增一行：super_lio / 1.0.0 / GPLv3 / 补丁）。
  4. 核对 `tooling/build/profiles.json` 构建闭包：本目录挂 `navigation/` 源根下，按包名进闭包；`manifest_overrides` 键须以 `navigation/` 起头。确认 super_lio 是否进默认构建、是否需要显式排除。
  5. GPLv3 合规：仓内已有 GPLv3 组件先例（`00_drivers/livox_ros_driver2`、`30_3rd/*`），照既有登记方式处理。
- **不在本卡范围**：改 TurtleBot/导航栈的话题契约去适配、把 Super-LIO 设为默认 estimator、跑全指标精度评测、动 FAST-LIO。这些需另卡裁定。

---

## 2. 事项 B · z_min/z_max 去硬编码（独立可执行）

### 2.1 现状（已核实）

- 第三方 `navigation/algorithms/perception/elevation.py` 的 `mapping_pipeline(points, resolution, z_tol, min_cells)` **没有** z_max/z_min；噪声滤波（体素分列、z_tol 聚类、min_cells 剔除）已在其中。
- 硬约束来自本仓 `gazebo3d_mapping.py:189` `classify_surfaces(..., z_min=-0.06, z_max=1.05)`：面 z 超 `[z_min,z_max]` 判 `z_out_of_band` 丢弃。这是**面分类的语义边界**，不是去噪。
- 生产节点 `w3_elevation_node` 的 z_min/z_max（-2.0/2.0）是**直方图分箱范围**（源码注释：跨帧固定，否则同格两帧同值不同读），与本节无关，不要动。
- 这个阈值导致昨晚的风险：`CROP.max_z`/`surface_z_max=1.05` 与新几何最高面 1.03（e2e 1.022）只差 0.028 m。

### 2.2 交办的目标（只写方案，不改生产判据）

- 让"合法地面高度范围"从真值几何派生，而非写死：例如从 support 真值的地面 z 与最高面 z 推出区间并留可配置余量；或在只保留 z_min 防地下异常的前提下，用相对判据（与地面层聚类的关系）替代绝对 z_max。
- 说明这个改动与已有 `z_align`/`absorb_near_floor_m`（近地碎片并入地面）如何配合，避免把"去硬约束"做成"去掉地面基准"。
- 给出不改 `score_against_truth` 容差（xy 0.25 / z 0.04）的前提下，如何验证派生阈值不破坏现有 9 个单测与 e2e 评分。
- 列为**独立卡**执行；本卡只产出方案，不动 `classify_surfaces`、不动判据、不动 `map_from_pcd.py`。

---

## 3. 验收标准

- [ ] 交接件明确区分 A（定位层纳入 Super-LIO）与 B（建图层去 z 硬约束），不混谈
- [ ] A 含同字节纳入路径、PROVENANCE 模板、构建闭包与 GPLv3 合规核对项
- [ ] A 如实引用 0.753/0.727/484 三读数并写明四项证据边界，不作"全面优于/已修复"宣称
- [ ] B 含 z_min/z_max 从几何派生的方案、与 z_align 的配合、判据不变下的验证法，列为独立卡
- [ ] 本卡只写文档；不改生产代码/判据、不动上游源码、只 commit 不 push

## 4. 边界与风险

- 上游源码同字节导入；任何适配必须走 PROVENANCE 登记的显式补丁，不许直接改原件。
- 不把 Super-LIO 设为默认 estimator、不改话题契约、不动 FAST-LIO——这些是另一次裁定。
- `classify_surfaces` 的判据函数与 `score_against_truth` 的容差本卡一律不动。
- 只 commit 不 push；报未提交、未推送数。

## 5. 回报格式

新卡 ID 与代次；A/B 两块方案摘要；同字节导入的证据计划；PROVENANCE 草案要点；构建闭包与 GPLv3 结论；B 的派生公式与验证法；提交 SHA、未提交/未推送数；一句明确结论——哪些可立即执行、哪些必须另卡裁定。
