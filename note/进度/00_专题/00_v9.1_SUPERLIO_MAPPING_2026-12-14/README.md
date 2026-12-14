# 00_v9.1_SUPERLIO_MAPPING_2026-12-14 · 专题（T-20261214-04）

> 最新更新时间：2026-12-14。五件事 A→B→C→D→E 在本卡完成。本文件是入口；各块证据见同目录。

## A · Super-LIO 同字节纳入 `navigation/algorithms/mapping/super_lio/`

- **落位**：`navigation/algorithms/mapping/super_lio/`（非 vendored；2026-12-14 主理人裁定「在用算法不作存档」）。
  导入上游 `Liansheng-Wang/Super-LIO` `ros1@60b57aaac8dc397f80c56364e7ccb008c300cc29`
  （2026-06-12），`rsync -a --exclude='.git'`，保留 `src/` 折叠层与 `LICENSE`/`README.md`/`docs`。
- **同字节**：导入 67 个上游文件，逐件 sha256 与上游 **0 差异**（含 `logs/.gitignore`，已 `git add -f` 绕开根
  `.gitignore` 的 `logs/`）；目录内仅两个登记件：`PROVENANCE.md`（URL/分支/commit、逐件 sha 表、
  **补丁清单为空**）与 `.gitattributes`（`alias.h -text` 换行保真）。证据：`superlio_import.txt`。
- **构建**：`basic` 与 `super_lio` 两包同层原名；`profiles.json` 的 `local_packages` 与
  `lite3`/`x86_sim` 两 target roots 均登记（只登一个会因 `find_package(catkin COMPONENTS … basic …)`
  按包名解析而在配置期失败）。plan 读数：`lite3` 32 包、`x86_sim` 45 包，均含两包。
  临时工作区 `catkin_make -j4` 编译通过：`libbasic.so`、`super_lio_node`、`relocation_node` 全部产出。
- **许可**：GPLv3（`LICENSE` sha `3972dc97…`；两 `package.xml` `<license>GPLv3</license>`），
  照 `lslidar_msgs`/`30_3rd` 先例随包分发许可文本。
- **跨算法对照读数（如实引用，不作推广）**：同一仿真转向发散 bag、仓外只读回放（2026-12-09）——
  Super-LIO 295 帧回环 **0.753 m**（逐帧 mean/max 0.0323/0.1225），GT **0.727 m**；
  FAST-LIO 302 帧回环 **484.200 m**（mean/max 1.6929/18.4627）。
  出处：`note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/LIO_DIVERGENCE_ROOTCAUSE_TIMELINE_2026-12-10.md`
  §3（原件 `/home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/evidence/CROSS_LIO_COMPARE.md`）。
- **四项证据边界（必须同时引用）**：
  1. 未接 A④ 飞点/健康门（两套算法话题语义不同，A④ 不可直接对比）；
  2. 未做全指标精度评测（只有回环与逐帧位移，不是完整精度结论）；
  3. 未定位 FAST-LIO 具体故障环节（该对照不回答"哪个环节"，且当轮配置含未定义外参，见时间线 §4）；
  4. 真机上两套算法都平滑（发散是仿真场景表现）。
  ⇒ **不得**据此宣称"Super-LIO 全面优于 FAST-LIO"或"已修复定位"。
- **未做（另裁）**：不设默认 estimator、不改话题契约、不动 FAST-LIO、不改上游包名 `basic`；
  `g_gravity_norm=9.7946` 参数化/补丁、relay 接缝脚本均未实施，已在 PROVENANCE §2 登记为后续执行项。

## B · z_min/z_max 几何派生方案（只出方案）

见 [`B_z_threshold_design.md`](B_z_threshold_design.md)。要点：`band=[floor_z-0.06,
floor_z+height_ref+0.10]`，`height_ref` 由世界资产（DAE×节点 scale×sdf z-scale，NIST=1.03）派生，
不用评分真值；与 `z_align`（分类后用观察地面平移）和 `absorb_near_floor_m`（0.08 吸收）互不冲突；
判据/容差不动，验证用单测 9 例＋3 新护栏＋e2e 复算＋旧几何高度反控。列独立卡施工。

## E · N3 活文档订正

- `note/开发避坑指南/04_算法与路径映射.md` 现行段旧名清零：建图行、组件表、构建目录清单、
  wrapper 叙事改为 `faster_lio_adapter` / `lio_mapping.launch` / `lio_sim.launch` /
  `robots/lite3_bringup/config/mapping/faster_lio.yaml`；历史列保留 `lite3_slam` 并注「2026-12-14 去壳删除」。
- 与 `navigation/README.md`（super_lio 索引＋vendored 例外注）指向一致；历史证据零回改。

## C · vendored 取证（只取证，不迁移）

- 21 个 vendored catkin 包逐包四列表（构建闭包/外部引用/证据文档/判定）：
  [`vendored_evidence/vendored_evidence.md`](vendored_evidence/vendored_evidence.md)＋机器可读
  `vendored_inventory.tsv`/`refs_detail.json`/`plan_*.json`。
- 判定：闭包 root 6（含仅 x86 的 `elevation_mapping`）/ 依赖带入 10 / 仅登记 5；
  `package.xml` 23 份排除 `thirdparty/` 捆绑后 21 包，与分层 README 4+1+4+7+5 自洽。
- 三组反控（临时移出→plan→m2 smoke→恢复）：`lslidar*` 无闭包差异；`elevation_mapping`
  移出使 x86 闭包 45→41（连带 kindr/kindr_ros/message_logger）⇒ **构建面在用**；`kindr_rviz_plugins`
  无闭包差异，但该组两次 smoke 均 A④ 飞点（25.8/25.9%，drift 正常，与移出变量无因果，单列）。
  恢复后 profiles sha 与备份逐字节相同（`041ecff7…`）。原始读数：`vendored_evidence/controls/`。

## D · 待裁呈报（本卡不裁决）

见 [`D_vendored_disposition.md`](D_vendored_disposition.md)：三选项 A 维持现状（推荐）/ B 只退役反控无影响包
（lslidar 双包现场先确认；kindr_rviz 需基线先绿）/ C 全迁出（不推荐，砸 R4-07I 审计链）；
未删/未迁任何 vendored 包、未改 R4-07I 裁决。
