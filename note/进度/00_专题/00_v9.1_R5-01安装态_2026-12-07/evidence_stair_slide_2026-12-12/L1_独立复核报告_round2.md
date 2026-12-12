# 楼梯世界 place 系统性滑动诊断 独立 L1 复核报告（第二轮，被审 `798ac26f` ＋ `2d8bd1fb`）

**结论：PASS。** 被审提交 `798ac26f532c692f8680fba78244ff56325da771`（2026-12-12 22:55:55 +0800）＋订正 `2d8bd1fb074b47646717292d9e224d5069af3f5f`（2026-12-12 23:12:55 +0800），复核日期 **2026-12-12**（会话 `l1-t20261212-07-stairs-r2`）。首轮四项阻断 **B1–B4 全部闭合**，**N1–N10 全部订正**，且订正为可复算：我用仓内脚本在宿主只读重生成 `ground_plane_fit.json`、`surface_comparison.json`、`geometry_check.json`、`feature_clusters.json` 与 7 份 `analysis.json`，**全部与仓内件逐字节相同**（含 `p95_dxy_linear`）。只读性 PASS：两提交只落 `scripts/verify/stair_slide_*`（5 个诊断脚本）与证据目录，生产代码/判据/阈值/`data/maps/**`（四份新图＋`registry.json`）/`.world`/launch 零改动，`T-20261208-25` 未触碰，未 push（未推送 **3**：`f9223d7d`、`798ac26f`、`2d8bd1fb`）。新发现 3 条非阻断观察（N11–N13：驱动脚本内 logger 路径为 `/tmp`、`.world` 注释陈旧未点名、N9 措辞不完整）与 1 条状态信息（N14）。本轮无阻断项。

## 复核信息

- 任务卡 `.ai/tasks/T-20261212-07.md`（`STAIR-SLIDE-DIAG`，代次 1，`qoder`，状态 `in_progress`，作用域 `note/进度/00_专题/`＋`scripts/verify/`，基线 `4b65e9a9`）；首轮报告 `L1_独立复核报告.md`（B1–B4＋N1–N10）；证据目录 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_stair_slide_2026-12-12/`。
- 复核性质：只读；除本报告外未写仓库任何文件，未 commit、未 push；临时输出只落 `/tmp/l1_t07_r2/`。**未重跑实时 Gazebo/HDL**（按指令，双稳态且耗时）；只跑宿主只读离线脚本 `stair_slide_geometry.py`、`stair_slide_analyze.py`、`scripts/ops/lint_notes.py` 与首轮遗留的独立脚本 `/tmp/l1_t07/recompute.py`。
- 坑位预检：`.ai/pitfall/T-20261212-07.json` 存在（`pitfall_preflight/v1`，scope `["note/进度/00_专题","scripts/verify"]` 与卡一致）。
- 首轮报告入库件的字节同一性（与首轮会话草稿比对）：**无法核实**（`/tmp/l1_t07/` 只留 `h2.py`/`h2b.py`/`recompute.py`/`lint.txt`，无报告副本）。

## 1 只读性（PASS）

```text
$ git status --short                 # 写本报告前
（空）
$ git show --stat 2d8bd1fb | tail -1
 19 files changed, 1486 insertions(+), 433 deletions(-)
$ git diff --name-only 4b65e9a9..HEAD | grep -vE '^(note/进度/00_专题/|scripts/verify/stair_slide_)' | grep -c .
0
$ git diff --name-only 4b65e9a9..HEAD | grep -cE 'data/maps|\.world$|\.launch$|ws/src|\.yaml$|\.cpp$|\.h$'
0
$ git diff --stat 4b65e9a9..HEAD -- data/maps
（空）
$ git rev-list --count origin/main..HEAD ; git status -sb | head -1
3                                   # f9223d7d、798ac26f、2d8bd1fb
## main...origin/main [领先 3]
```

- `2d8bd1fb` 的 19 个文件＝`scripts/verify/stair_slide_{analyze.py,geometry.py,live.sh,logger.py,replay.sh}`（5 个 A）＋证据目录 14 件（`L1_独立复核报告.md`、`scripts_archive.txt`、`surface_comparison.json` 为 A；`READING.md`、7 份 `analysis.json`、`feature_clusters.json`、`geometry_check.json`、`ground_plane_fit.json` 为 M）。**无**生产代码/判据/阈值/`data/maps/**`/`.world`/launch 改动。
- 7 份 `analysis.json` 的订正内容经 `git diff 798ac26f 2d8bd1fb` 逐行核：**每个文件仅新增 5 行 `p95_dxy_linear`**（基线 1＋pair_tol 三档 3＋锚点 1），**无任何既有读数被改动**。
- `feature_clusters.json` 逐格比对（旧件 `798ac26f` vs 现件）：`nist_stairs_120` 12500 点、`s020x170` 22833 点、`m1_world` 80901 点与 top14 栅格**逐格相同**；变化仅为新增 `m1_world_v2` 条目（109818 点）与去掉每格 `z_min/z_max`——属新增，非改数。
- `T-20261208-25` 未触碰：`.ai/` 被 `.gitignore:58` 忽略（提交不可能触及）；卡文件 mtime `2026-12-08 05:53`；`.ai/state.json` 仍 `status=blocked` / `owner=human` / `updated_at=2026-12-08 05:53:11`；其作用域文件（`scripts/sim/two_floor_nav.py`、`…/two_floor_nav`）不在本次 diff 内。
- 证据目录无 `*.py`/`*.sh`/`*.launch`（18 json / 35 log / 2 md / 2 txt），符合「`note/` 不放可执行代码」。

## 2 B1 闭合（PASS）—— H1 降级 INCONCLUSIVE

- READING §0 第 2 条：「**H1（锁错层/踏面）：INCONCLUSIVE**。四个 run 的 est z **逐帧精确 0.0、零方差**（退化通道），无法用 z 判定是否跨踏面；**只能确证 xy 持续漂移**…锁层既不能证实也不能排除」；§3 标题改 **INCONCLUSIVE** 且结论句同义；§6-2 明写「**锁层一支因 z 通道退化未排除**」。原「不是锁错层」表述已消失（全文 grep 无）。
- 独立复算（读 `live_*/est_gt_log.json` 原始帧）：四个 live run 的 est z `np.unique=[0.0]`、方差 `0.0`、min=max=`0.0`；gt z 恒 `0.10999999992620897`。**分段 est_z min/max 全部为 0.000**：`live_stairs120_run2` 4 段、`live_stairs120` 5 段、`live_s020x170` 4 段、`live_control_m1world` 3 段（与各 `analysis.json` 的 `segments_10s` 一致）。⇒ 零方差读数属实，H1 降级有据。
- 首轮附带项（est 源）已补：见 N9。

## 3 B2 闭合（PASS）—— 锚点结论收窄 ＋ 地面拟合可复算

- READING §0「**帧锚点**：est/gt 侧**不作结论**（因 z≡0，Ry 修正退化为 x·cos15°，±15° 同读数）；仅保留地面平面拟合的独立支撑」；§4c「est/gt 侧…**退化，不作锚点结论**」；§6-3「帧锚点 est/gt 侧退化、仅地面拟合间接支持 → 次要」。首轮指出的「帧锚点不是主因」已删。
- 退化机制独立验证：`live_stairs120_run2` 用 `+15°` 与 `−15°` 分别复算得**完全相同**读数 init 0.0019 / 中位 8.3078 / p95(lower) 9.4661 / max 9.6462（与 `analysis.json` 的 `anchor_corrected_world_frame` 逐位相同）；首轮脚本对 s020x170（0.017/4.2355/11.2887/11.607）与反控（0.0347/0.0521/0.1227/0.1454）同样 ±同值。
- 地面拟合复算：`python3 scripts/verify/stair_slide_geometry.py "$PWD" /tmp/l1_t07_r2` 重生成件与仓内 `ground_plane_fit.json` **逐字节相同**。读数（`raw_camera_init_full_points` → `world_frame_full_points`）：nist_120 **15.024 → 0.028**、s020x170 **15.023 → 0.029**、m1_world 15.538 → 0.593、m1_world_v2 16.494 → 1.554 ⇒ 「全点 15.02–16.49° → 0.03–1.55°；楼梯两图 0.028/0.029°」**逐项属实**；子集 `|z|<0.3` 口径 0.037/0.099/0.127/0.314 ⇒ 「0.04–0.31°」属实。首轮 N6 的「拟合子集未归档、无法复现」已由脚本内口径定义消除。

## 4 B3 闭合（PASS）—— 世界占位（DAE 0.59）＋ 逐面对照

- 同一脚本重生成 `/tmp/l1_t07_r2/surface_comparison.json`，与仓内件**逐字节相同**；占位链路核对（脚本 `world_occupancy()` 与实物一致）：
  - `nist_stairs_120`：DAE `data/maps/worlds/nist_stairs_120/meshes/nist_stairs_120.dae` 40 顶点 local bbox x,y∈[−1,1]、z∈[0.3389831,1.745762]；文档内**唯一** `<scale>0.59 0.59 0.59</scale>`（visual_scene 节点 `Plane_001`）；`model.sdf` scale `1 1 1`；world include pose `2 0 0 0 0 0` ⇒ bbox **x[1.41,2.59] y[−0.59,0.59] z[0.20,1.03]**，踏面层 0.20/0.23/0.40/0.43/0.60/0.63/0.80/0.83/1.00/1.03。
  - `nist_stairs_120_s020x170`：同一 DAE（`model.sdf` uri 指向该网格）× 节点 0.59 × sdf scale `1.70 1.70 0.51` × world pose `0 0 0` ⇒ **x,y[−1.003,1.003] z[0.102,0.525]**，踏面层 0.102/0.117/0.204/0.219/0.306/0.321/0.408/0.423/0.510/0.525。
  - 与 READING §4a 表逐格一致。
- 逐面结论（`surface_comparison.json`）核对：
  - 非地面面 z gap：nist_120 最大 **0.0070 m**（m9/m10），其余 0.0020–0.0034；s020x170 0.0019–0.0062 ⇒ 「全部非地面面 z gap ≤0.007 m」成立（地面面 m0 已显式排除，READING 措辞为「非地面面」）。
  - xy：m8（x[3.3,4.7] y[2.0,4.3]）、m9（x[3.2,4.4] y[2.1,4.1]）、m13（x[3.0,4.3] y[2.2,4.5]）、m17（x[2.9,4.1] y[2.2,4.8]）经我按占位 bbox 判定为**整块在占位外**（x_min 2.9–3.3 > 2.59），并集 x 2.9–4.7 / y 2.0–4.8 ⇒ 与 READING 一致；m7/m12/m16/m18 为「中心在外、部分外溢」，READING 已用「footprint 普遍外溢」区分，未夸大为「整块在外」。
  - 占位外高程点比例 `elevated_points_outside_occupancy_fraction` = **0.8182 / 0.5406**（总点 12500 / 22833）⇒ 「81.8% / 54.1%」属实。
  - 「重复结构已进入登记支撑面图」：支撑面图 `data/maps/generated/nist_stairs_120_recol_v1.json`（10 面，`surface_z` 含 0.226/0.226、0.423/0.423、0.602/0.602、0.802/0.802 重复对）即为证据；`git diff 4b65e9a9..HEAD -- data/maps` 为空 ⇒ **只记录、未改图** ✓。
- 处置差异说明（非阻断）：首轮 B3 要求「把 `geometry_check.json` 的 `console_world_scene_bounds` 更正为节点缩放后的值」；实际做法是**删除该陈旧字段**（连同 `tread_footprints_xy`），正确占位改由 `surface_comparison.json.world_occupancy` 承载，READING §4a 声明「先前引用的 console 场景 bounds…已作废」。结论等价，判闭合。

## 5 B4 闭合（PASS）—— 脚本入库 ＋ 机读件可再生

- 五个脚本 sha256 与 `scripts_archive.txt` **逐行一致**：
  `stair_slide_logger.py eefe98a0…258984c`、`stair_slide_live.sh ca54195c…610aa7`、`stair_slide_replay.sh 2068314d…211a70`、`stair_slide_analyze.py 9e72012d…540ca`、`stair_slide_geometry.py a9c5c495…fa3c72`；调用命令 6 条与实跑一致（宿主两条已实跑验证）。
- `python3 scripts/verify/stair_slide_analyze.py <证据>/live_stairs120_run2/est_gt_log.json /tmp/l1_t07_r2/a.json` → 与仓内 `analysis.json` **逐字节相同**，含 `p95_dxy_linear`（基线 9.6174；0.005 档 9.6362；锚点 9.4668）。另把 7 个 run 全部重生成：`baseline_stairs120`、`control_m1world`、`live_control_m1world`、`live_s020x170`、`live_stairs120`、`live_stairs120_run2`、`stairs120_mapframe` **全部逐字节相同**。
- `stair_slide_geometry.py` 重生成 `geometry_check.json` / `ground_plane_fit.json` / `feature_clusters.json` / `surface_comparison.json` 四件**全部逐字节相同**（脚本只写 `<out_dir>`，未触仓库）。
- p95 口径溯源：`scripts/verify/est_gt_ab_probe.py:149` 为 `sorted(dxy)[int(0.95*(len(dxy)-1))]`，与 `stair_slide_analyze.py` 的 `p95_dxy` 同式 ⇒ 「lower 口径与 `est_gt_ab_probe` 一致」属实（另并列 `p95_dxy_linear`）。
- 交叉验证（独立实现）：首轮遗留 `/tmp/l1_t07/recompute.py`（穷举最近邻配对，非脚本内贪心指针）对当前证据复跑，与仓内 `analysis.json` 吻合（例：反控 tol 0.02 pairs 203 / q 1.0 / init 0.0358 / 中位 0.0539 / max 0.1505；锚点 ±15° 同值 0.0521）。⇒ 机读件非自证。

## 6 N1–N10 逐条

| 编号 | 订正位置 | 核验读数 | 判定 |
| --- | --- | --- | --- |
| N1 | READING §2 表 `live_control_m1world` init dxy | 表写 **0.0358**；`analysis.json` 基线 0.0358；0.005 档 0.1007（首轮所指串行值已分离） | 闭合 |
| N2 | §3「xy 持续漂移但**非单调**」 | 复算段末 x：run2 2.018→7.099→6.311→7.935；s020x170 1.133→4.865→10.646→10.307（与文中 0.00→2.02→7.10→6.31→7.94 / 0.00→1.13→4.87→10.65→10.31 一致），并补 y 分量指向 | 闭合 |
| N3 | §5「pair_quality 0.28–0.69」＋四行表 | 实读 0.540 / 0.279 / 0.690 / 0.311（tol 0.005），pairs 189/102/140/126、中位 8.5218/5.4545/0.0535/0.3435，**逐格与 JSON 相等** | 闭合 |
| N4 | §2 注「p95 采用 lower 口径…`p95_dxy_linear` 已并列」 | 7 份 `analysis.json` 均含 `p95_dxy_linear`（本次仅新增该字段）；lower 口径与 `est_gt_ab_probe` 同式 | 闭合 |
| N5 | §2 注「logger.log 末行 est=351，归档 JSON 为 350」 | `live_stairs120_run2/logger.log` 两行：est=350 gt=2026 / est=351 gt=2028；JSON 实为 est 350 / gt 2028 | 闭合 |
| N6 | §4c「全点最小二乘…子集 `|z|<0.3` 口径 0.04–0.31°」 | 见 B2；口径定义已入脚本，可复算 | 闭合 |
| N7 | §1 末条「卡 baseline 字段 4b65e9a9，建卡时 HEAD 为 f9223d7d」 | 卡与 `state.json` 基线 `4b65e9a9`；`f9223d7d` 为交接件提交（22:38:29） | 闭合 |
| N8 | §1「这三项是 launch 命令行实参（见 `stair_slide_live.sh`）」 | `stair_slide_live.sh`/`stair_slide_replay.sh` 实参 `use_imu:=false publish_extrinsic:=false tf_x:=0.0 tf_y:=0.0 tf_z:=0.34 tf_pitch:=0.2617993877991494`；`hdl.log` 仅见 `use_imu: False`（7 份各 1 处） | 闭合（措辞见 N13 附注） |
| N9 | §1「est 源为 `/hdl_odom`（记录 frame_id=`map`、child=`base_link`）；`robot_odom_frame_id=odom` 属被禁用的预测项参数」 | `stair_slide_logger.py` 订阅 `/hdl_odom`＋`/sim/odom_gt`；4 个 live run `est_frame_id=map`/`est_child_frame_id=base_link`/`gt_frame_id=odom`；`hdl.log:1162 enable_robot_odometry_prediction: False`、`:1179 robot_odom_frame_id: odom`；launch `hdl_localization.launch:59-60` 确为预测块参数 | 闭合（措辞不完整，见 N13） |
| N10 | §1 方法表第 2 行补 mapframe | `stairs120_mapframe/analysis.json` 中位 0.7473 / p95 13.3345 / max 14.3648，文中写 0.7473 / 13.33 / 14.36 | 闭合 |

## 7 口径（PASS）

- 实测/推断分离：§2/§3 标「实测」；§4b 末段显式标「推断（标注为推断）…需采集面另卡复核」；§4c 明确「方向性结论成立，但**不足以**量化 est/gt 的锚点贡献」。
- 未宣称 place 达标 / HDL 修复 / 出口达成：全文 `grep` 仅出现三处否定式（页首「不宣称 place 达标、不宣称 HDL 已修复」、§5「不是根因」、§7「未宣称达标或修复；R5-01 出口仍『未达』」）。
- 主因排序只给方向：§6 标题「只给方向，不选型」，四条均为方向（重采/出生位/占位外结构检测；分辨率与下采样实验、取带 z 的 est 源；口径次要；多次独立启动统计），未选型、未改判据。
- `--allow-identity-frame` 未使用：7 份 `hdl.log` 命中 0，`stair_slide_*` 脚本内亦无。
- 边界声明与实测一致：§7「未改任何生产代码/判据/阈值/四份新图/registry/世界文件/bag/launch；未 push；`T-20261208-25` 未触碰」与第 1 节实测逐条相符。
- 验收标准（卡）：三假设各有正反读数（H1 INCONCLUSIVE＋xy 漂移确证；H2 高度对齐/xy 外溢；H3 FAIL）＋主因排序 ✓；全程只读 ✓；平地反控 `live_control_m1world` 0.0539 m ✓；只 commit 不 push ✓。

## 8 状态

- lint（只读）：`python3 scripts/ops/lint_notes.py` → **rc=5**，范围 **671** 份 md，断链 40 / 孤儿 518 / 戳失真 23 / 空件 0 / 同名 12 组（既有基线面；较首轮 670/517 的 +1 孤儿即本次入库的 `L1_独立复核报告.md` 未挂索引；写本报告后将再 +1）。
- 未提交 0（写本报告前；写后 +1 = 本报告）／未推送 3。
- 容器侧路径（`/opt/ros1-slam/sim_ws/...`、`/tmp/stairbags/...`、安装代际 `00c10355…`）与归档驱动脚本是否与实跑件逐字节同一：**无法核实**（`/tmp` 副本已不存在，宿主无容器环境）。

## B / N 清单

**B1–B4：全部闭合**（B1 见 §2、B2 见 §3、B3 见 §4、B4 见 §5）。本轮无新增阻断项。

**N11（非阻断，可复算性细节）** `stair_slide_live.sh` 与 `stair_slide_replay.sh` 内调用的是 `python3 /tmp/stair_logger.py`，而 `scripts_archive.txt` 的调用命令写 `python3 scripts/verify/stair_slide_logger.py <out.json>`。归档驱动脚本在全新容器中不能直接按字面重跑（需先把 logger 拷到 `/tmp`）。不影响本轮结论：产出机读件的 `analyze.py`/`geometry.py` 已实测可再生且逐字节一致。建议后续把驱动脚本内路径改为归档路径，或在 `scripts_archive.txt` 注明「实跑时 logger 位于 `/tmp`」。

**N12（非阻断，文档精度）** `subprojects/simulation/ws/src/lite3_gazebo_sim/worlds/nist_stairs_120_s020x170.world:7` 的注释仍写未乘节点 0.59 的层高「0 / 0.1988 / 0.3717 / 0.5446 / 0.7175 / 0.8904 m、tread 0.720 m」（真实 0/0.117/0.219/0.321/0.423/0.525，tread≈0.425）。READING §4a 只声明「先前引用的 console 场景 bounds…已作废」，未点名该 `.world` 注释。本卡只读、**不能改 `.world`**（正确），建议 READING §4a 补一句「世界文件注释口径陈旧，以 `surface_comparison.json` 为准」。

**N13（非阻断，措辞完整性）** READING §1「`robot_odom_frame_id=odom` 属被禁用的预测项参数」不完整：该参数除预测块（`hdl_localization_nodelet.cpp:276-283`，受 `enable_robot_odometry_prediction=False` 关闭）外，还用于 `publish_odometry`（`hdl_localization_nodelet.cpp:437-463`）选择发布 TF 的分支——`canTransform(robot_odom_frame_id, odom_child_frame_id)` 成立则发 `map→odom`，否则发 `map→base_link`；本次记录的 `est child=base_link` 说明走的是 else 分支。结论（est 源为 `/hdl_odom`、frame `map`/`base_link`）不变且已核实，建议改述为「该参数同时决定发布 TF 的父/子帧，本次落在 else 分支」。

**N14（信息）** `feature_clusters.json` 新增 `m1_world_v2` 条目（109818 点）并去掉每格 `z_min/z_max`；`geometry_check.json` 删去陈旧 `console_world_scene_bounds` 与 `tread_footprints_xy`（无既有读数被改，见 §1）。lint 孤儿 +1。

复核人：独立 L1 会话 l1-t20261212-07-stairs-r2
