# T-20261208-33 · C16Handler 消费逐点 time（授权 A，run final1–3）

- 时间：2026-12-08 06:47 开卡（CST）；最终三跑 23:31–23:44 **UTC**（容器时区，= 12-08 07:31–07:44 CST）；
  宿主 `jack`，容器 `ros1-slam-sim` / `r5-builder`。
- 基线：HEAD `6ab26bc6`；授权：主理人选项 **A（推荐）**（C16Handler 最小 vendored 例外）。
- 变更：`navigation/vendored/10_slam/faster_lio/src/pointcloud_preprocess.cc` 的 C16Handler；
  note/04 第二例外登记。未改 LIO 参数、launch、yaml、阈值、sim_adapter。
- 结论：**例外已实现、已装入正式代际并实际运行；A④ 三跑仍 FAIL（11.82–15.15%），
  LIO 仍几十至数百米发散，转向后失一致的模式不变。A 方案不足以解决发散。**
  本卡不写“LIO 已修复”，不写 PASS/FAIL 的 LIO 解；R5-01 出口维持未达。

## 1. 变更与边界

- C16Handler 先扫 `msg->fields` 是否有 `time`：
  - 有 ⇒ 按 `velodyne_ros::Point` 布局读点，保留 `C16SelfMaskHit` 机体盒，
    `curvature = time * 1000`（秒→ms；与当前 yaml `time_scale: 0.001` 的毫秒口径一致，
    C16 分支不读 `time_scale_`）；
  - 无 ⇒ 原 `leishen_ros::Point` 路径与 `curvature = 0` 原样保留。
- 源码 diff 对 C16Handler **只新增 35 行、0 删除**；HEAD blob
  `32b3160a672649fbf556e508337fbdcb3cf5fd7e5ee65cff8c0975e7cb0f4507`，
  最终工作树 `e1b7279baca671352702f607803af6e5fe2f4aaf422890ad3ef27d900297bd50`。
- 说明：首个候选代际 `d26be9c5…` 的源码曾误删原路径一行未使用的
  `Eigen::Vector3d pt_vec;`（死代码、无行为影响）。该行已恢复并重建最终代际
  `f54652f5…`；`d26be9c5` 的四跑仅作补充证据，不作为验收入口。
- note/04 已登记第二例外（2026-12-08，授权 T-20261208-33）。vendored 的
  `PROVENANCE.md` 仍只记 61cc5fe9 的 curvature 归零，未随改（字节冻结以 note/04 为准）。

## 2. 构建与安装绑定

| 项 | 值 |
| --- | --- |
| 最终代际 | `f54652f571dd004da4b9bdbcee1d775102594e4f71fb9a8283c5a03aa0ce1717` |
| identity | `797c0b1a652aae459126e5f97eca92e5d3a71f1a4fe11d5bcd3a977c8d7dbc9e` |
| setup sha256 | `42e35f97c20127488ca0b80af92e9711e37a5cadcd381e5a8b7968dba58864a9` |
| build rc | 0（`build_final.rc`；编译行 `[81%] Building CXX … pointcloud_preprocess.cc.o`） |
| install `run_mapping_online` | `2f8084c59e21a9f84137ee6bed812e6242e0fa47e9b68e51547693b733757632` |
| install `libfaster_lio.so` | `5e4ec9bf9f63169990c99bfc88bec977e6610c901b6be719a7f674e262df641c` |
| 对照代际 `6e2319fc…`（C16 未消费 time） | `run_mapping_online b7fef38a…`、`libfaster_lio.so 8d76dcfa…` |

- 自 `ae1950df`（T-26 输入侧提交）以来，影响构建的源码提交只有本卡 C16 块；
  `a462fa80` 仅新增诊断脚本。故两代际的 LIO 二进制差异可归到 C16Handler。
- 三跑均 `MODE=install prefix=…/f54652f5…/install`，四个 rospack 包
  （`lite3_gazebo_sim`/`lite3_bringup`/`lite3_slam`/`livox_laser_simulation`）全部落在该代际 install。

## 3. C16 路径实际生效的运行时证据

- `mappingA.log` 三跑均：`lidar_type 4` → `Using C16 Lidar` →
  `[C13-乙] 盒生效回执 … 只覆盖 C16Handler`；首帧起 `[ mapping ]: In num ≈ 2734`（点云非空）。
- `/rslidar_points` 三跑逐帧 `time` 均非零（见 §4）；`velodyne_ros::Point` 布局含
  `x/y/z/intensity/time/ring`，`sim_adapter` 的 repack 六字段齐全。
- 逻辑链：C16 分支被 `time` 字段命中 → `fromROSMsg<velodyne_ros::Point>` 成功
  （否则 `In num` 为 0）→ 每点 `curvature = time*1000` 非零。未加临时探针，未改生产日志；
  **`curvature` 非零系上述代码路径的逻辑推断，不是运行时逐点直接读数。**

## 4. 最终代际 Stage A（安装态三跑）

采集器 `lio_turn_capture.py`；每跑独立启动，`LIO_TURN_DURATION=120`。

| 跑 | rc | A④ 飞点率 | `lio_loop` | `gt_loop` | 逐帧 time 非零 | time_min 最小 | time_max 最大 | 分析末端误差（锚点15°） | 首达 0.15 m（锚点15°，相对 turn 起点） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| final1 | 1 | **0.1515 FAIL** | 199.657 m | 0.488 | 297/297 | 0.006180 s | 0.094395 s | 663.094 m | 25.461 s（turn 24.804，turn 后 0.66 s） |
| final2 | 1 | **0.1398 FAIL** | 148.731 m | 0.492 | 290/290 | 0.006440 s | 0.094515 s | 411.731 m | 27.697 s（turn 25.815，turn 后 1.88 s） |
| final3 | 1 | **0.1182 FAIL** | 113.173 m | 0.492 | 294/294 | 0.005980 s | 0.094195 s | 383.670 m | 25.556 s（turn 24.430，turn 后 1.13 s） |

- 三跑 A①②A0、A③、退净（四口零新增监听、本跑派生零残留）、样张 pcd sha 均 PASS；
  唯一失分项为 A④（`SUMMARY marks pass=10 fail=1`），故 Stage A 总判 FAIL、rc=1。
- 逐帧跨度中位 0.0656–0.0658 s（首尾点被 `min_range` 过滤，不必等于 0.1 s）。
- 发散均在 turn 触发：锚点 15° 校正后首达 0.15 m 落在 turn 起点后 0.66–1.88 s，
  与 T-20（turn 后约 0.8 s）、B0-4（0.72 s）同型。

## 5. 对照

| 配置（同 Stage A 口径） | 代际 | A④ | `lio_loop` | 分析末端误差 |
| --- | --- | --- | --- | --- |
| C16 curvature=0（T-26 同轮） | `6e2319fc…` | 0.1220 FAIL | 114.714 m | 218.5 m（T-20 同口径） |
| VelodyneHandler 诊断（temp launch，B） | `6e2319fc…` | 0.1213 FAIL | 54.064 m | — |
| **C16 消费 time（本卡最终）** | `f54652f5…` | **0.1182–0.1515 FAIL** | **113.2–199.7 m** | **383.6–663.1 m** |

- 三跑 A④ 全部 ≥1%，`lio_loop` 与 C16 基线同量级或更大；不构成改善证据。
  B0 已示跑间方差大（缺省重复 A④ 0.0021 而 `lio_loop` 15.8 m），本卡不据单跑差异宣称优劣，
  只按“三跑均 FAIL”判 A 不足。
- A④ 是 `/cloud_registered` 的 `|z|>10 m` 比例，不是 LIO 健康门；通过也不代表轨迹稳定。

## 6. 补充：候选代际 `d26be9c5…` 四跑（源码含死变量删除，已废弃重建）

| 跑 | rc | A④ | `lio_loop` | `gt_loop` | 分析末端误差（锚点15°） |
| --- | --- | --- | --- | --- | --- |
| run1 | 未捕获 | 0.0696 FAIL | 35.556 m | 0.526 FAIL（A③ 边际超 0.5） | 140.999 m |
| run2 | 未捕获 | 0.0963 FAIL | 31.396 m | 0.494 | 251.516 m |
| run3 | 未捕获 | 0.3272 FAIL | 45.605 m | 0.490 | 141.796 m |
| run4 | 1 | 0.1476 FAIL | 86.279 m | 0.488 | 262.978 m |

四跑 A④ 亦全部 FAIL，与最终代际结论一致；`run1` 的 A③ 0.526 属真值闭环抖动
（LIO 不驱动底盘，跑2–4 与 final 三跑均 ≤0.5）。

## 7. 判读与边界

- **A 方案已按授权落地并实跑，但不足以解决转向后发散**：C16 现在消费逐点 time，
  LIO 仍在 turn 后失一致，A④ 三跑 FAIL、末端误差 383–663 m。
- 该结果不回写判据、不调阈值、不改 launch/参数；FAIL 原件保留。
- 下一步若继续 LIO 内部因素（重力/零偏/协方差/deskew 语义，如 `offset_time`
  基准是否与 header stamp 对齐），属新的授权族，须主理人另裁；本卡不自行开工。
- 证据文件：`final{1,2,3}/{cloud_time.jsonl, meta.json, imu.jsonl, gt.jsonl, odom.jsonl,
  cmd.jsonl, analysis/turn_contract.json, raw_logs/{mappingA.log,stageA.txt,exitclean.A.txt,
  pcd.sha256.*}}`、`final{1,2,3}_console.out`、`final{1,2,3}.rc`、
  `build_final.log`/`.rc`、`install_identity_final.txt`、`source_sha_{before,after,final}.txt`；
  补充四跑同构于 `run{1..4}`。