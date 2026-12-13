# NIST 楼梯建图评测链同步（T-20261214-02，2026-12-14）

> 最新更新时间：2026-12-14。按交接件
> `交接给qoder_NIST楼梯建图评测链同步_2026-12-14.md` 执行：真值面高从 dae 几何推导，
> 巡检 STEP_LEVELS 与采集 CROP.max_z 同步，旧真值留副本反控。只改数据面＋评测脚本几何
> 常量＋单测；判据函数 `score_against_truth` 本体与容差未动。

## 0. 结论摘要

- **三层已同步、评测链自洽**：真值面高 0／0.23／0.43／0.63／0.83／1.03（raw × 节点 0.59 ×
  sdf 1.0，`source.uri` 改 `z_scale=1.0`）；`STEP_LEVELS` 同步为同一组世界系高度；
  `CROP.max_z` 1.05→1.80（同时覆盖 DAE 文件顶 1.746 与世界顶 1.030）。
- **端到端 PASS（新真值）**：容器内新几何实跑，生成图 7 面，`matched_truth` **6/6**、
  `level_max_error_m` **0.015272**（容差 0.04）、`level_mae_m` 0.005781。
- **反控失败（旧真值副本）**：同一生成图对旧真值 `matched_truth` **3/6**、
  `missing_truth=[step2,step3,step4]` ⇒ 评测能区分新旧几何，不是怎么比都过。
  注意旧真值口径下 `level_max_error_m=0.029895` 仅统计 3 个被覆盖级，不可单看该数；
  决定性读数是 **3 级缺失**。
- **单测 9/9 OK**（原 7＋新增 2：真值-几何一致护栏、v2 重采图可被新真值接纳）。
- **门禁不红**：`world_registry --check` PASS（17 worlds/2 maps/16 stacks）、
  `test_world_registry.py` 4 tests OK、`dev.py lint` rc=5（断链 40 为既有基线、本提交零新增；`lint --all` 亦 rc=5）。
- **未同步层（scope 外，见 §6）**：`nist_stairs_120_nav_v1.json` 仍是旧几何派生图
  （z 0.1988–0.8904、`z_scale=0.51`），需另卡重新 inflate。

## 1. 层①·真值面高（从 dae 几何推导，未抄 v2）

### 1.1 推导公式与读数

公式：`world_z = dae_raw_z × node_scale_z × sdf_scale_z`（world pose z=0）。

- DAE `nist_stairs_120.dae`：positions-array 原始 z 层级
  `[0.338983, 0.38983, …, 1.745762]`（含 1e-6 级顶点噪声）；`<scale sid="scale">0.59 0.59 0.59</scale>`。
- `model.sdf`（s020x170）：`<scale>1.70 1.70 1.0</scale>`（collision/visual 两处一致）。
- 踏面顶（raw）：`0.3898305 / 0.7288135 / 1.067796 / 1.40678 / 1.745762`
  → ×0.59×1.0 = `0.229999995 / 0.429999965 / 0.62999964 / 0.8300002 / 1.02999958`
  → round6：**0.23 / 0.43 / 0.63 / 0.83 / 1.03**；地面 0。
- 全部读数与复算脚本输出落 `geometry_derivation.txt`（含 DAE sha
  `46825b44…`，与真值 `source.sha256` 一致；DAE 未改故该 sha 不变）。
- 踢面边高：ground→step1 = 0.23；级间 0.2（raw 差 0.338983×0.59）。

### 1.2 与 v2 支撑图逐面对比（解释差异，不作真值来源）

| 级 | 推导（世界系） | v2 提取 | 差 |
|---|---|---|---|
| step1 | 0.230000 | 0.227733 | −0.002267 |
| step2 | 0.430000 | 0.427070 | −0.002930 |
| step3 | 0.630000 | 0.599713 | −0.030287 |
| step4 | 0.830000 | 0.801819 | −0.028181 |
| step5 | 1.030000 | 1.002264 | −0.027736 |

最大差 0.0303 m。v2 是 PCD 提取（离散格、外点剔除、上表面采样偏内），真值是声明式几何；
两者口径不同，允许小差。真值取几何推导值，**不是把 v2 抄成标准答案**。

### 1.3 旧真值口径说明（为什么旧值≠旧世界几何）

- 旧真值 z `[0.198798,0.371688,0.544578,0.717468,0.890358]` ≈ `raw × 0.51`
  （`[0.198814,0.371695,0.544576,0.717458,0.890339]`）——只乘了 sdf z-scale，
  **漏了 DAE 节点 scale 0.59**。
- 旧 `STEP_LEVELS` `[0.117,0.219,0.321,0.423,0.508]` ≈ `raw × 0.59 × 0.51`
  （标称 `[0.1173,0.2193,0.3213,0.4233,0.5253]`；旧注释自述为 ray collision 实测，
  末级 0.508 与标称 0.525 的差为碰撞解析口径残差）。
- 即旧链存在两套缩放口径（真值少节点 0.59，巡检/采集含 0.59）。本次把真值改为
  **世界系口径**（含节点 0.59），与巡检/采集/评分统一。

## 2. 层②·STEP_LEVELS 与层③·CROP.max_z

- `STEP_LEVELS = [0.117,0.219,0.321,0.423,0.508] → [0.23,0.43,0.63,0.83,1.03]`：
  推导同 §1.1（世界系=raw×0.59×1.0），不是按 1/0.51 硬乘；注释同步 collision/visual 口径。
- `CROP.max_z = 1.05 → 1.80`：1.05 会砍掉新楼梯上半截（旧顶 0.89 时代余量 0.16）；
  1.80 同时覆盖 DAE 文件顶点顶 1.746（节点 scale 前，余量 0.054 m）与世界顶 1.030
  （节点 0.59 后，余量 0.77 m）。`min_x/max_x/min_y/max_y` 不变。
- `STAIR_X=1.1`、`GROUND_FRONT=-1.0`：xy 缩放仍 1.70，楼梯占位 x/y ±1.003 世界坐标未变，
  核对后保持不变；survey 的 y 列（−0.79…0.79）同理未动。
- `LEVELS`（脚本内未被使用）同步为新世界系面高，避免残留旧口径。

## 3. 改动清单

| 文件 | 改动 | 为什么 |
|---|---|---|
| `data/maps/generated/nist_stairs_120_s020x170_support.json` | step1–5 `z_reference`→0.23/0.43/0.63/0.83/1.03；edges 边高 0.23/0.2；`source.uri` `z_scale=1.0`；footprints/结构未动；新 sha `e43d7c1f…` | 层①；世界系口径真值 |
| `regression/gazebo3d_mapping.py` | `LEVELS`/`STEP_LEVELS`/`CROP.max_z` 与两段注释 | 层②③ |
| `regression/a3d_algorithm_matrix.py`、`a1_3d_combo_matrix.py`、`a5_gazebo3d_runtime.py`、`a5_v8x1_runtime.py` | stair goal/start z `.890358→1.03`、`.544578→.63` | 目标点按新面高 |
| `regression/test_gazebo3d_mapping.py` | 新增 `test_truth_file_matches_dae_geometry`、`test_truth_accepts_v2_recol_surfaces` | 防真值-几何再脱钩 |
| `data/maps/README.md` | §8 增「评测链同步」注记 | 索引同步 |
| `data/maps/registry.json`（**卡面 scope 外，披露**） | `nist_stairs_120` 条目 sha `bd0cc6c4…→e43d7c1f…` | registry 按内容 sha 校验，不改则红 |

- 旧真值副本：`truth_old_nist_stairs_120_s020x170_support.json`（本目录，随卡入库供反控/追溯）。
- `test_a5_v8x1_bridge.py` 中的 `.890358/.544578` 是 `should_snap` 合成数学用例，
  与真值几何无关，未改。
- 未改：DAE 原件、`model.sdf`、`.world`、生产导航代码、`score_against_truth` 本体
  （xy_tolerance 0.25／z_tolerance 0.04 均未动）、`note/进度/v8/` 历史证据。

## 4. 端到端验收读数

环境：容器 `ros1-slam-sim`，隔离域 `ROS_MASTER_URI=11313`/`GAZEBO_MASTER_URI=11355`；
代际 `00c10355…`；`m2_gazebo.launch` 载 `nist_stairs_120_s020x170.world`
（sha `80ed81fb…` 不变）+ `model_path=/opt/ros1-slam/data/maps/worlds`；
`gazebo3d_mapping.py` 全默认（full survey 26 poses＝5+3+3 地面＋5 级×3 x 偏移，scans=4，voxel 0.02，resolution 0.05，seed 0）。

- 生成图：7 面（m0 地面、m1–m4、m10 踏面、m5 0.866 为级间碎面），
  点云 7,765 点，`z_shift=0`；levels `[-1e-06,0.228693,0.43227,0.622088,0.814728,0.865957,1.022073]`。
- **新真值**：`matched_truth` 6/6、`missing_truth=[]`、`level_mae_m` 0.005781、
  `level_max_error_m` **0.015272 ≤ 0.04**（逐级 z_error：0.000001/0.001307/0.002270/
  0.007912/0.015272/0.007927）。
- **旧真值反控**：`matched_truth` 3/6、`missing_truth=[step2,step3,step4]` ⇒ **匹配失败**。
  旧口径 `level_max_error_m=0.029895` 只覆盖 ground/step1/step5 三级，不能当“通过”读；
  其中旧 step5 被级间碎面 m5（0.866）以零 overlap 抢占（score 本体只按 z 容差匹配），
  勿以“旧 step5 被匹配”作佐证。
- 逐行读数：`e2e_newgeom/score_readings.txt`；原始产物 `generated_support.json`、
  `generated_info.json`、`generated_points.npz`、`mapping.log`、`gazebo.log`、`roscore.log`。

## 5. 单测与门禁

- `cd navigation/platform/nav_platform/regression && python3 -m unittest test_gazebo3d_mapping`
  → **Ran 9 tests OK**（7 既有 + 2 新增；新增含阳性对照：v2 图对新真值 6/6 且 ≤0.04）。
- `python3 subprojects/console/console/ops/world_registry.py --check`
  → `PASS world registry: 17 worlds, 2 maps, 16 stack bindings`。
- `python3 subprojects/console/console/ops/test_world_registry.py` → **Ran 4 tests OK**。
- `python3 scripts/dev/dev.py lint` → rc=5（断链 40，为既有基线，非本卡引入；`lint --all` 亦 rc=5）。
- `data/maps/registry.json` 解析：`nist_stairs_120` 条目 sha 已与新真值文件一致。

## 6. 未同步层与披露（如实呈报）

1. **`nist_stairs_120_nav_v1.json`（registry `nist_stairs_120_nav`）仍为旧几何派生图**：
   z `[0.198798…0.890358]`、`source.uri z_scale=0.51`。它是旧 support 图 inflate 0.20 m 的
   产物，重新派生不在本卡 scope（交接件同步项未列），且需按新真值重跑 inflate 工具；
   列待另卡。消费者：registry 条目、配套 `_app.yaml`/`_task.json`。
2. `registry.template.json` 同条仍为旧 sha `bd0cc6c4…`（模板占位，非运行时消费，未动）。
3. `build_map_from_points` 默认 `surface_z_max=1.05` 未改：新顶 1.03 仍在范围内
   （本次 e2e 顶面 1.022 被保留），但余量仅 0.02 m，若未来噪声抬高顶面可能被截，
   属潜在余量问题，未越权改（交接件层③只点名 CROP）。
4. 真值 footprint 维持 x±1.7（xy 缩放 1.70 未变）；DAE 节点 0.59 对 xy 的既有偏差
   （console 场景按 raw×sdf、不含节点 0.59）是 T-20261213-04 已登记的既有口径，本卡未动。
5. `source.sha256` 仍是 DAE 文件 sha（`46825b44…`）——“按既有算法重算”即 DAE sha，
   DAE 未改所以数值不变；变的只是 `uid#` 里的 `z_scale`。
6. `lite3_gazebo_sim/README.md:130` 仍有 0.890358 的历史跑次叙事（非活消费者、
   不在本卡 scope，登记备查）。
7. registry.json 修改在卡面 scope 白名单之外（scope 只列 support json 与 README），
   为保持 registry sha 校验一致而改，在此披露；未改 registry.template.json。

## 7. 边界声明

- 未改 DAE 原件（OPN-05）、`model.sdf`、`.world`、生产导航代码、判据/阈值/score 本体、
  `note/进度/v8/` 历史证据。
- 只 commit 不 push；bag 未动、未进 Git。
- 反控使用本卡保留的旧真值副本，未消费、未改写任何历史证据。

## 8. 证据清单

```
geometry_derivation.txt           三层推导原件（DAE 解析、公式、v2 逐面对比、旧口径核对）
truth_old_nist_stairs_120_s020x170_support.json   旧真值副本（反控/追溯）
e2e_newgeom/generated_support.json / generated_info.json / generated_points.npz
e2e_newgeom/score_readings.txt    新真值 6/6 与旧真值 3/6 反控逐行读数
e2e_newgeom/mapping.log / gazebo.log / roscore.log   运行原件
```

## 9. L1 注记（2026-12-14）

- 独立 L1：**PASS**（被审提交 `666fd3ff`；无阻断，6 条 N 非阻断）。核心复算：真值独立重算
  最大差 4.2e-7、单测 9/9、e2e 新真值 6/6（max 0.015272）、旧真值反控 3/6 缺 step2/3/4、
  registry sha 一致、门禁 PASS；DAE/sdf/world/score 本体零 diff。
- 审后订正（本文件与 `gazebo3d_mapping.py` 注释，另提交）：§4 survey 26 poses（原写 21）、
  lint rc=5（原写 exit 0）、注释 ≤0.031（原 ≤0.028）；其余 N 已按原文记录（见 L1 报告 §3）。
- 二轮（订正复核）：PASS，审 `e70f54a8`；N7（§5 lint 表述）已随归档订正。
- 报告：`L1_独立复核报告.md`（含 §6 二轮小节）。
