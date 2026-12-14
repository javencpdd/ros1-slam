# 交接给 qoder · Super-LIO 纳入建图算法组件 ＋ z 阈值去硬编码

- 关联任务卡：`T-20261214-03`（本交接件）／`T-20261214-04`（执行卡）
- 交接人：`workbuddy`（系统工程视角）
- 日期：2026-12-14（同日修订落位，见 §1 开头）
- 主理人指令：把仓外的 Super-LIO 拉进算法组件中使用；避免在后续建图链路里再引入 `z_min/z_max` 这类硬约束。
- 落位裁定：`navigation/algorithms/mapping/super_lio/`（**不在** `navigation/vendored/`）。

---

## 0. 先分清这是两件事（不要混为一谈）

| | 事项 | 所在层 | 解决什么 |
|---|---|---|---|
| A | Super-LIO 纳入建图算法组件（`algorithms/mapping`） | 定位／估计器层 | FAST-LIO 在仿真转向动态下发散 |
| B | z_min/z_max 改为几何派生 | 建图后处理层（support map） | 面分类的高度阈值写死、随几何变更失效 |

**A 不会自动解决 B。** Super-LIO 换掉的是位姿估计器；`classify_surfaces` 的 `z_min=-0.06 / z_max=1.05` 是 support map 生成时的面分类阈值，用哪个 LIO 都照旧。两件事分别验收，不要用 A 的通过替代 B。

本卡交付的是**设计交接件**，不是直接改生产代码：A 给出同字节纳入方案与影响面，B 给出可独立执行的去硬编码方案。

---

## 1. 事项 A · Super-LIO 纳入 `navigation/algorithms/mapping`

> **落位修订（2026-12-14，主理人裁定）**：本文件首版写的是 `navigation/vendored/10_slam/super_lio/`（与 `faster_lio` 并列）。
> 主理人裁定改为 `navigation/algorithms/mapping/super_lio/` —— Super-LIO 是**我们要用的算法**，不作为"第三方原件存档"对待。
> 下文 §1.2 已按新落位整段改写，§1.3 是这次落位牵动的文档面读数。**执行时不要回退到 vendored。**

### 1.1 已核实的事实（workbuddy 现读，勿照抄、可复核）

- 仓外源码：`/home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/src/Super-LIO/`，独立 git 仓库 `ros1` 分支，92 个文件、约 9.1 MB，含 `src/basic` 与 `src/super_lio` 两个 catkin 包、`LICENSE`（GPLv3）、完整 `CMakeLists.txt`/`package.xml`。
- 上游：Liansheng-Wang/Super-LIO 的 ros1 分支，RA-L 2026；许可 GPLv3（`package.xml` 中 `<license>GPLv3</license>`）。
- 构建先例：12-08 已用 `docker cp` 进 `ros1-slam-sim:/tmp/super_lio_test` 编译 rc=0；最小改动为 lidar_type 1→3(VELO16)、blind 2→0.5、gravity_norm→9.81、save_map false，并需 `relay_*.py` 把 `/rslidar_points` 转成 velodyne 点布局（timestamp 绝对 ns → 帧内相对 s）。
- **跨算法对照证据**（`evidence/CROSS_LIO_COMPARE.md`）：同一仿真发散 bag，Super-LIO 回环 **0.753 m**（逐帧 mean/max 0.0323/0.1225），GT **0.727 m**，FAST-LIO 在线 **484.200 m**（mean/max 1.6929/18.4627）。结论限定为"**仿真转向发散是 FAST-LIO 本项目配置/实现特异，不是输入数据通病**"。
- **证据边界（必须在交接件里写明）**：未接 A④（话题语义不同）、未做全指标精度评测、未定位 FAST-LIO 具体故障环节、真机上两套算法都平滑。**不得**据此宣称"Super-LIO 全面优于 FAST-LIO"或"已修复定位"。

### 1.2 纳入方案（落位 `navigation/algorithms/mapping/super_lio/`）

上游树是 `src/` 下两个**互相依赖**的 catkin 包，这两条是硬事实（现读上游 `CMakeLists.txt`）：

- `basic/`（92 KB）：`project(basic)` + `add_library(basic ...)`，依赖 Eigen3、PCL(common,io)、catkin；**不含节点**。
- `super_lio/`（580 KB）：`project(super_lio)`，`add_executable(super_lio_node src/apps/super_lio_node.cpp)`、`add_executable(relocation_node src/apps/relocation_node.cpp)`，`add_message_files(CloudPose.msg, CloudPose2.msg)` + `generate_messages(...)`，`find_package(PythonLibs REQUIRED)`。
- **依赖关系**：`super_lio/CMakeLists.txt:17-20` 的 `find_package(catkin REQUIRED COMPONENTS roscpp rospy basic ...)` 按**包名**解析 ⇒ `basic` 必须与 `super_lio` 同层可见，且**保留原名**（改名＝改上游语义 + 改 include/依赖路径）。

- 位置：`navigation/algorithms/mapping/super_lio/`，与 `lite3_slam/`、`pcd2grid/` 并列。建议形：

  ```text
  navigation/algorithms/mapping/super_lio/
  ├── PROVENANCE.md      # 本仓唯一新增文件
  ├── basic/             # 上游原件，同字节
  └── super_lio/         # 上游原件，同字节（launch/、config/ 随原件保留）
  ```

  是否保留上游的 `src/` 折叠层由执行时按 `profiles.json` 的解析方式定；能跑通的两种都行，但**要在 PROVENANCE 里写明实际用的是哪种**，别让后来人猜路径。

- 纪律（要求不变，可复核面换了）：
  1. 上游源码**同字节**导入（排除 `.git`；`src/super_lio/logs/`、`src/super_lio/map/` 是空目录，随原件保留即可）。注意：`navigation/vendored/README.md` 的「第三方原件只做同字节 git mv」**在本落位不再字面适用**（本包不在 vendored），所以可复核性必须由 `PROVENANCE.md` 独自承担：逐件 sha 表 + 上游 URL/分支/commit + 补丁清单，三者缺一不可。
  2. 适配按「上游有没有给参数口」分流（2026-12-14 现读订正；本文件首版写"全部走补丁"不准）：
     - **有参数口 ⇒ 写壳包 yaml，不改上游**：`src/super_lio/src/ros/ROSWrapper.cpp:13-37` 用 `nh.getParam` 读 `/lio/map/save_map`、`/lio/map/save_map_dir`、`/lio/map/save_interval`、`/lio/ros/lidar_topic`、`/lio/sensor/lidar_type`、`/lio/sensor/blind`、`/lio/sensor/maxrange` 等 ⇒ `lidar_type 1→3`、`blind 2→0.5`、`save_map false` 全是**配置**，在壳包新增一份 yaml 就够。
     - **没有参数口 ⇒ 才打补丁并登记**：★2026-12-14 19:30 复读订正★ `g_gravity_norm` **有参数口** ——
       `src/super_lio/src/ros/ROSWrapper.cpp:39` 的 `nh.getParam("/lio/sensor/gravity_norm", g_gravity_norm)`
       会覆盖 `src/super_lio/src/lio/params.cpp:35` 的默认值 9.7946；`config/livox_360.yaml` 里的
       `lio.sensor.gravity_norm` 就是这个口。原文「是源码常量、要 9.81 只能改源码或先参数化」**作废**。
       ⇒ 本包现读**零必需补丁**：`lidar_type`(`ROSWrapper.cpp:29`)、`blind`/`maxrange`/`extrinsic`/`save_map`
       全是 yaml 口，适配面整体落在壳包。
       另：2026-12-14 起第三方已允许改（`note/09` 红线 4 现文），日后真遇到无口处可直接改并登记，
       不必再申请"唯一许可例外"。
     - `/rslidar_points`→velodyne 点布局的 `relay_*.py` 属**接缝**，放壳包不放上游树。
     - 判据一句话：**能写成 yaml 的绝不写成补丁**。补丁清单越短，"原件 vs 我们改的"越看得清。
  3. 上游 `super_lio/launch/`、`super_lio/config/`（8 套数据集：hesai_XT16 / M2DGR / NCLT / r3live / livox_360 / MCD_ATH / NTU / relocation）随原件保留，**不得**被当作本仓仿真入口；本仓入口走 `lite3_slam` 的 launch/config。
- 必做：
  1. 同字节复制两个包，逐件 sha 对齐，列证据表（落 `note/进度/00_专题/00_<本卡专题>/`）。
  2. 新增 `navigation/algorithms/mapping/super_lio/PROVENANCE.md`：上游 URL / 分支 `ros1` / commit / GPLv3 / 导入日期 / 补丁清单 / **不进 vendored 的一句理由**（本卡裁定 + 「在用算法，非存档」）。
  3. `navigation/README.md` 的「自研包与接口索引」补一行 `super_lio`；「工作边界」里"第三方副本保持原件"旁注明本例外。`lite3_slam/README.md` 补一句"算法本体另有 `super_lio` 可选，**默认仍为 faster_lio**"。
  4. 构建闭包：`tooling/build/profiles.json` 必须**同时**登记 `basic` 与 `super_lio`（只登 `super_lio` 会因为 `find_package(basic)` 找不到包直接 fail）；`manifest_overrides` 键以 `navigation/` 起头。两者进默认 target 还是只进一个显式 target，结论落盘。改了这个文件就要按 `note/04_配置改动diff.md` 的段格式登记（`## YYYY-MM-DD / T-20261214-04 标题` + 条目行），不要造 `## Rnnn` 老段。
  5. GPLv3 合规：照既有先例（`00_drivers/lslidar_msgs` GPL-3.0、`30_3rd/*`）登记。Super-LIO 还 `find_package(PythonLibs REQUIRED)`，随镜像分发时许可文本随包。
- **不在本卡范围**：改话题契约去适配、把 Super-LIO 设为默认 estimator、跑全指标精度评测、动 FAST-LIO、改上游包名 `basic`（`basic` 这个名字过于通用，真要改是另一次裁定，别顺手改）。

### 1.3 这次落位牵动的文档面（现读，执行时逐条核）

| 文档 | 现写什么 | 本卡怎么处理 |
| --- | --- | --- |
| `navigation/maps/navigation_maps_service/README.md`（第 3–4 行） | 「建图算法归 `navigation/algorithms/mapping`」 | 不改。本卡选这一侧，正是因为这句给了 non-vendored 的合规落点 |
| `note/计划书v9.1/13_总体架构整合与冻结审查.md` §3 | `algorithms/mapping/` 有槽位；`maps/` 只到 registry/storage/bundle/views/adapters/validation | 不改冻结文档；如主理人要登记"第三方进自研树"的例外，另卡 |
| `note/开发避坑指南/04_算法与路径映射.md` 第 52 行 | 第三方算法列在 `vendored/10_slam/faster_lio` 等 | 本卡不新增行；04 只登记配置偏离，`super_lio` 的归属说明留在 PROVENANCE＋本专题 |
| `navigation/vendored/10_slam/README.md` | 包表只有 `faster_lio` 一行 | **不动**（本卡不进 vendored，别顺手加行） |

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
- [ ] A 含同字节纳入路径（`navigation/algorithms/mapping/super_lio/`，`basic`＋`super_lio` 两包同层且保持原名）、PROVENANCE 模板、构建闭包（两包都登记）与 GPLv3 合规核对项
- [ ] A 如实引用 0.753/0.727/484 三读数并写明四项证据边界，不作"全面优于/已修复"宣称
- [ ] B 含 z_min/z_max 从几何派生的方案、与 z_align 的配合、判据不变下的验证法，列为独立卡
- [ ] 本卡只写文档；不改生产代码/判据、不动上游源码、只 commit 不 push

## 4. 边界与风险

- 上游源码同字节导入；任何适配必须走 PROVENANCE 登记的显式补丁，不许直接改原件。
- **落位不在 vendored，可复核性只剩 PROVENANCE 一处**：sha 表、上游 commit、补丁清单三样缺一，后来人无法区分"原件"与"我们改的"。
- `basic` 与 `super_lio` 必须同层可见（`find_package(catkin COMPONENTS ... basic ...)` 按包名解析）；只搬 `super_lio` 会在配置阶段直接 fail。
- 不把 Super-LIO 设为默认 estimator、不改话题契约、不动 FAST-LIO、不改上游包名——这些是另一次裁定。
- `classify_surfaces` 的判据函数与 `score_against_truth` 的容差本卡一律不动。
- 只 commit 不 push；报未提交、未推送数。

## 5. 回报格式

新卡 ID 与代次；A/B 两块方案摘要；同字节导入的证据计划（含 `basic`＋`super_lio` 两包 sha 数）；PROVENANCE 草案要点；构建闭包（两包都登记了吗）与 GPLv3 结论；B 的派生公式与验证法；提交 SHA、未提交/未推送数；一句明确结论——哪些可立即执行、哪些必须另卡裁定。

---

# 追加授权（2026-12-14 16:58 主理人裁决）：B、C、D、E 四件事合在 `T-20261214-04` 一张卡

> 原卡只含 A（Super-LIO 纳入）＋ B（z 阈值方案）。主理人随后把 scope 扩到工作区全树，并决定把下面 C/D/E 一并塞进本卡，**不另开三张**。上面 §0–§5 对 A/B 的约束继续有效；本节只加不覆盖。
> 施工顺序仍是 **A → B → C → D → E**（先收主线，再取证，再呈报，最后顺手订正）。

## 6. 事项 C · vendored 取证（只取证，不迁移、不删除）

主理人的问题是「vendored 里还有哪些在用、要不要把用到的迁去对应目录」。**workbuddy 的工程判断是先取证不迁移**：迁移不省编译、不快运行，只会砸掉 R4-07I 建立的同字节＋PROVENANCE 审计链。取证产物要能支撑后面的裁决，不能只是 grep 汇总。

### 6.1 证据面（落盘 `note/进度/00_专题/00_v9.1_SUPERLIO_MAPPING_2026-12-14/vendored_evidence/`）

做一张**逐包四列表**（TSV 或 markdown 表都行），每个 vendored 包一行，四列各带可复跑命令与读数：

| 列 | 要回答什么 | 现读命令起点（自行复核，别照抄结论） |
|---|---|---|
| 构建闭包 | 进不进 `lite3` / `x86_sim` 的 roots 与传递依赖 | `python3 -B scripts/build/target_workspace.py plan --target lite3`，再看包内 `package.xml` / `CMakeLists.txt` 的 `find_package(catkin COMPONENTS ...)` 互依 |
| 外部引用 | 谁在包外真的用它（`package.xml` 依赖、`$(find pkg)`、`pkg="pkg"`、python import） | 排除 `navigation/vendored/**` 自身 launch 的自命中；区分"包名"与"话题名" |
| 证据文档 | 被哪些 note / registry / provenance 登记 | `grep -rn '<pkg>' note/ navigation/platform/nav_platform/registry/ scripts/verify/third_party_coverage.py` |
| 判定 | 在用／依赖带入／仅登记／待裁 | 必须写明判据，不许只凭一面向 |

workbuddy 上一轮现读（**仅作起点，你须复跑并在表里给出自己的读数**）：顶层 14 个包目录，`30_perception/libraries/kindr/` 下另有 kindr 系列；`lite3`/`x86_sim` roots 命中的是 `faster_lio`、`livox_ros_driver2`、`message_transformer`、`hdl_localization`、`hdl_global_localization`，`x86_sim` 另加 `elevation_mapping`；`fast_gicp`、`ndt_omp`、`scan_planner`（目录 `plan_manage`，**包名不等于目录名**）、`bspline_opt`→`path_searching`→`plan_env`、`traj_utils`、`message_logger`、`kindr*` 是传递依赖；`lslidar_driver` / `lslidar_msgs` 只见文档登记与 `premap_check.sh:21` 的"禁止运行的进程名"匹配。

### 6.2 三个反控（取证的核心，不能省）

对 `lslidar_driver`+`lslidar_msgs`、`elevation_mapping`、`kindr_rviz_plugins` 三组各做一次：

1. **只在临时副本**里把该包从 `tooling/build/profiles.json` 的 `local_packages` / 对应 target roots 移出；
2. 跑 `plan --target lite3|x86_sim`，记录闭包差异；再跑一条仿真 smoke（`m2_smoke.sh` 或框架 smoke）；
3. 恢复原文件，**给出恢复后 `git diff` 零漂移的证据**。

判据：① 移出后闭包/Smoke 断了 ⇒ 实证在用，**不得退役**；② 没断 ⇒ 只能说"在本取证面内未见影响"，仍不能直接删。

### 6.3 三个易误判（写进报告，防止后来人重蹈）

- `framework/terrain_observer.py:5`、`stair_gait_guard_node.py:125` 的 `elevation_mapping` 是**话题名** `/elevation_mapping/elevation_map`，生产者是自研 `elevation_gridmap_publisher.py`，不等于 vendored 包在跑。
- `premap_check.sh:21` 提 `lslidar_driver` 是查"不许有雷达驱动占 UDP 端口"，是**冲突检测对象**，不是消费者。
- `flat2d_stack_*`（台账 0 引用却互引 186）、`deeprobotics_local_height_map`（零源码却被引 19 处）、`stair_gait_guard_node.py`（launch 0 命中但作 graph 实例）是仓内**零引用误判前科**。

## 7. 事项 D · 取证后呈报（L2，本卡不自决）

取证完成后写一节「vendored 处置待裁」，把三选项带证据呈报主理人：

| 选项 | 内容 | 我的推荐 |
|---|---|---|
| A 维持现状 | 包留 vendored，只在 README 标清"在用但原件" | **推荐**：零收益零风险，保住 R4-07I 审计链 |
| B 只退役反控无影响的包 | 须逐包给反控读数，且真机雷达驱动先问现场 | 可讨论，但不先斩后奏 |
| C 把所有在用算法迁出 vendored | 等于推翻 R4-07I 裁决，改 PROVENANCE/04 台账/构建闭包/全部引用 | 不推荐；若主理人要，另开卡 |

**本卡不得**：改 R4-07I 裁决、删任何 vendored 包、迁任何包、动 `note/04` 的历史段（新段可追加）。呈报完就停，等主理人裁。

## 8. 事项 E · N3 活文档订正（顺手，以前 scope 外干不了）

`T-20261214-05` 的 L1 留了 N3：`note/开发避坑指南/04_算法与路径映射.md`（约第 34/52/67/120/158 行）仍把 `lite3_slam`、`10_slam_mapping(_sim).launch`、`faster_lio_outdoor.yaml` 当现行；而 `navigation/README.md:3,32,90` 又把这份活文档引为"现行寻址为准"——自相矛盾。

按 05 的实际结果改成现行名（大致：`faster_lio_adapter`、`lio_mapping.launch`、`lio_sim.launch`、`navigation/robots/lite3_bringup/config/mapping/faster_lio.yaml`），**行号以现读为准**，改完核对新名在文档内自洽。只动这一份活文档，**不回改历史证据**。

## 9. 合并后的验收（ replaces §3；A/B 原四条继续有效）

1. A/B 分列不混谈；Super-LIO 两包同层原名、同字节、PROVENANCE、构建闭包与 GPLv3 核对齐。
2. A 如实引用 0.753/0.727/484 与四项证据边界，不作"全面优于/已修复"宣称。
3. B 给出几何派生方案、与 `z_align` 配合、判据不变下的验证法，**只出方案不改判据/不动 `classify_surfaces`**。
4. C 逐包四列取证表落盘，每列有命令与读数；包数与目录实读自洽。
5. C 三组反控全做，恢复后 `git diff` 零漂移；断则明确写"实证在用，不得退役"。
6. D 待裁三选项带证据落盘，且本卡未删/未迁 vendored 包、未改 R4-07I。
7. E 活文档旧名在现行段清零、与 `navigation/README.md` 指向一致；历史证据零回改。
8. 红线（非目标六条）全程未破；只 commit 不 push，报未提交/未推送数。

## 10. 合并后的回报格式

卡 ID 与代次；A/B/C/D/E 五块各一段（每块给"结论＋证据路径＋读数"）；vendored 取证表路径与三组反控结果；待裁三选项与你的推荐；N3 改了哪几行；额外自主处理项及理由；提交 SHA、未提交/未推送数；一句结论——哪些已完成、哪些等主理人裁。
