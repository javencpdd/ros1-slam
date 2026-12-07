# L1 复核 · R5-01 LIO 开阔场景对照（方案 3） · 8ee3c22b

- 被审提交：`8ee3c22b148408c1a7489b11d445cd08514c8fc5`
  （`test(R5-01): LIO 开阔场景对照（方案3）`，父提交 `4c37c146`）。
- 任务卡：`.ai/tasks/T-20261208-05.md`；安装代际 `ee805c11…`（identity `fb36267d…`）。
- 审验方式：独立 L1 子代理、只读复核；逐件读原件，并在 `ros1-slam-sim` 容器内实算
  harness/world sha256、generation `install.ready.json` identity，并用提交版
  `scripts/verify/flypoint_attribution.py` 对 run1/run2 重算归属（归因 JSON 逐字节一致），
  2026-12-08；主代理未参与判断。
- 结论：**PASS（12/12，无阻断）**

## 清单与证据

1. **变更面 PASS**：`git show --name-status 8ee3c22b` 共 225 件（223 A / 2 M）——代码面仅
   `subprojects/simulation/ws/src/lite3_gazebo_sim/verify/m2_smoke.sh`（M，+4/−1）与
   `subprojects/simulation/ws/src/lite3_gazebo_sim/worlds/m1_open_5m.world`（A，45 行）；
   其余全在 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/`（矩阵 +3/−2、
   `evidence_flypoint_open/` 全部证据）。`.ai/` 生成件未动；复核时工作树干净。
2. **判据/默认行为 PASS**：脚本 diff 仅在 `stage_a()` 内 4 增 1 删；`M2_WORLD` 空时
   `world_arg=()`，在容器 bash 5.0.17 + `set -u` 实测为空数组零参数展开，等价旧调用
   `roslaunch lite3_gazebo_sim m2_gazebo.launch`；非空时只把 `world:=…` 传给 stageA 的
   `m2_gazebo.launch`（:164-167），stageC（:591）不带 world 参数；install/share
   `m2_gazebo.launch` 的 `world` 默认仍为 `$(arg payload_dir)/worlds/m1_world.world`；
   A0–A④ 判定行与 `le "$FR" 0.01` 阈值行与父提交逐字相同。
3. **开阔世界夹具 PASS**：SDF 1.6，physics/`sun`/`ground_plane` 与 `m1_world` 同参；
   四面墙 pose ±6 m、尺寸 0.2×12×1.0 m，无箱；安装树
   `install/share/lite3_gazebo_sim/worlds/` 不含 `m1_open_5m.world`（安装产品未变）；
   运行时件 `/opt/ros1-slam/subprojects/simulation/ws/src/lite3_gazebo_sim/worlds/m1_open_5m.world`
   sha256 `e866c467…` 与提交件相同，mtime 12-07 19:05（两跑之前）。
4. **两跑世界启动 PASS（run1 证据面见非阻断 1）**：`run1_console.out`、`run2_console.out`
   均有 `[m2] stageA world=/opt/ros1-slam/subprojects/…/m1_open_5m.world`；
   `raw_run2/gazeboA.log:70` 记 gzserver `-e ode …/worlds/m1_open_5m.world`；
   运行时 harness `sim_ws/src/lite3_gazebo_sim/verify/m2_smoke.sh` sha256 `590427f5…`
   与提交版相同；`raw_run1/gazeboA.log` 起停日志未打印 gzserver 命令行（非阻断 1）。
5. **A0–A④ 判定与读数 PASS**：两跑 console 均 rc=1、`SUMMARY marks pass=10 fail=1`、
   `M2 SMOKE: FAIL`；A0 RTF 0.453/0.456、A① 10.0/9.8 Hz、A② 200/200 Hz、
   A③ GT drift 0.487/0.487、A④ 0.0973/0.1009（≥1% 唯一 FAIL）、三相位 out/turn/back 全 done；
   `raw_run1/stageA.txt`、`raw_run2/stageA.txt` 的 `lio_loop=109.068/134.160`、
   `lio_gt_delta=108.581/133.674`、`samples=239/233` 与 console 互核一致。
6. **录制帧/相位 PASS**：`run1/frames.jsonl` 296 帧（out 98 / turn 54 / back 88 / post 56）、
   `run2` 290 帧（pre 1 / out 93 / turn 53 / back 88 / post 55）；独立重算飞点：out/turn
   两跑均 0；back 20404/69090=29.53% 与 21459/68798=31.19%；post 39863/39863 与
   39195/39195 均 100%；与 `OPEN_SCENE.md` 表及 `attribution.json`/`attribution_run2.json`
   逐项一致。用提交版 `flypoint_attribution.py` + 提交版 world 重算 run1/run2，
   两个归因 JSON 与证据件逐字节相同，`attribution_stdout.txt`/`attribution_run2_stdout.txt`
   与对应 JSON 相同，`map_transform_missing=0`。
7. **归因结论 PASS（真值模型边界见非阻断 3）**：`attribution.json` open-1 post 质心
   (-95.397, -177.743, -57.205) m、truth NN 中位 196.732 m，与 OPEN_SCENE
   “约 (-95,-178,-57) m，NN 中位 196.7 m”一致；`conclusion=b_scattered`；
   `truth_samples=31641` 可用提交 world 复算。主结论（开阔场景未消除发散、后段整云/轨迹型
   发散）不依赖真值 NN 模型。
8. **原始日志/退净 PASS**：`raw_run1/`、`raw_run2/` 均有 `gazeboA.log`、`mappingA.log`、
   `stageA.txt`、`exitbase.txt`、`exitclean.A.txt`、`pcd.sha256.{before,after}`、
   `lite3.pcd.bak`；两跑 console 与 exitclean 均“零命中”进程、11311/11312/11313/11345
   四口 TCP=0/UDP=0 且相对基线零新增（PASS 行在 console）；`lite3.pcd.bak` sha256
   `047c72…` 与 before/after 一致；mappingA.log 显示 `m2_mapping.launch` 与
   `run_mapping_online` 均从 `ee805c11…/install/share` 解析。
9. **结论如实 PASS**：console 明判 `[FAIL] A④`、rc=1；`OPEN_SCENE.md` 明写
   “开阔场景未消除发散”“仍飞点 ⇒ 变量在插件/LIO 输入链”“m1_world 箱体布局不是必要条件”；
   未把 FAIL 洗成 PASS，未声称 LIO 已修复或正式出口。
10. **矩阵 PASS（代际标注见非阻断 4）**：`R5-01_RESULT_MATRIX.md` Stage A 行新读数
    9.73%/10.09%、LIO 109/134 m 与两跑一致；前半 2.23%/10.23%、14.7/79.4 m 与
    `STAGE_A_INSTALL.md` 表一致；仍为 `FAIL（安装接线 PASS）`，退出条件 A④<1% 可重复，
    §6 保留“R5-01 未达正式出口”；证据根表增列 `evidence_flypoint/`、`evidence_flypoint_open/`。
11. **作用域/阈值/第三方 PASS**：`git diff 8ee3c22b^ 8ee3c22b -- navigation/` 为空；
    无 LIO 参数/CSV/URDF/外参/生产代码/第三方源件改动；无 `.ai/TASKS.md`、
    `HANDOFF.md`、`state.json` 手改；未改 A0–A④ 阈值；新增 world 仅验证夹具；
    证据全落 `note/` 专题目录。
12. **代际身份 PASS**：两跑 console 与 `run*/meta.json` 的 install prefix 均为
    `…/ee805c1189edb19224090f6903dbff4b56559b289dbb1c85727a357b5c45a2ed/install`；
    容器内该代 `install.ready.json` identity_sha256=`fb36267d…`、`identity.json`
    build_key=`ee805c11…`，与 OPEN_SCENE/任务卡一致；LIO 节点来自该安装树。

## 非阻断

- OPEN_SCENE §1 写“`raw_run*/gazeboA.log` 的 gzserver 命令为 …/m1_open_5m.world”，
  实际仅 `raw_run2/gazeboA.log` 有该命令行；`raw_run1` 的直接证据是 console 的
  `[m2] stageA world=…` 行，加上运行时 world sha256 `e866c467…` 与提交件相同、
  harness sha256 `590427f5…` 与提交脚本相同。世界切换本身可核，建议把措辞改为
  `raw_run2` 或“console + 运行时指纹”。
- OPEN_SCENE §4 写 `run1/`、`run2/` 含“原始 mid360 数据”，实际只有 `fly/*.npy`（飞点）、
  `frames.jsonl`、`poses.jsonl`、`cmd.jsonl`、`tf_static.json` 等，未存原始点云；建议更正措辞。
- 归因真值模型（`scripts/verify/flypoint_attribution.py`）的地面采样仍硬编码为
  `m1_world` 走廊范围（x −2…7、y −4.5…4.5），未随开阔房 12×12 调整；`truth_samples=31641`
  为四面墙（collision+visual 各计一次）加旧地面片。复核实算 run1 飞点 |z| 最小 4.714 m，
  文中引用的 open-1 post 结论仍成立；run2 有 22.25% 飞点 |z|≤2 m，若按无限地面真值，
  `truth_free_gt_2m_frac=1.0` 会偏高。主判定（A④≥1%、post 100% 飞点帧、LIO 109/134 m）
  不受影响；建议下轮按 world 尺寸参数化地面采样。
- 矩阵头仍只标代际 `10644a56…`，本轮开阔场景/飞点证据实际为 `ee805c11…`
  （identity `fb36267d…`）；OPEN_SCENE 已可追溯，但矩阵行未注代际，建议补注。
- OPEN_SCENE “与 `m1_world` 的 33.19% 相比飞点率下降”中的 33.19% 是 `evidence_flypoint`
  单次带录制跑（A④ 同口径），矩阵基线无录制跑为 2.23%/10.23%；同型判断的
  back/post 幅度也不同（8.47%→29.5%/31.2%，95.47%→100%）。比较应带上下文，
  不影响“未归零/未消除发散”的结论。
- OPEN_SCENE 未记 world 夹具 sha256，且夹具未安装（运行引用源码树路径）；本次复核
  已实算 `e866c467…` 与提交件一致，建议把该 sha 与“夹具不随装”的边界写入证据，
  便于后续复跑定位。
- 录制器相位比率与 A④ 不同分母（录制器 queue_size=5、约 4.5 Hz；A④ 为 /cloud_registered
  全帧、|z|>10 原始帧判据）。`evidence_flypoint/README.md` §4 曾登记“两值不互算”，
  OPEN_SCENE 未重复该边界；建议沿用说明，避免误把 9.73% 与 100% 当同一分母。

**L1 判定：PASS。**