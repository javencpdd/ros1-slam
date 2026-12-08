# LIO 发散因果定向（卡 A · 纯离线，2026-12-08）

- 任务：`T-20261208-17` 初版 + `T-20261208-20` 补采；数据：
  `evidence_flypoint_raw/run1`（294 对齐样本，14.977–44.280 s）与
  `evidence_lio_capture/run1`（284 帧 raw、1,782,894 点，15.339–44.667 s）。
- 探针：`scripts/verify/lio_cause_analysis.py`；`evidence_lio_cause/lio_cause.json`、
  `a3_curves.csv`、`lio_cause_stdout.txt`；补采分析在
  `evidence_lio_capture/run1/analysis/`。
- 不重跑仿真；不改 LIO/launch/阈值。
- **结论（按补充裁定 §7.1 降级）：发散由 180° 转向触发，机制未定；
  候选在 LIO 内部，或在转向时不成立的输入契约。**
  T-20 读数成立：A1 初始姿态≈单位阵、A4 raw map 系 `|z|>10 m` = **0 / 1,782,894 点**、
  A3 换锚点仍发散；但 A1–A5 只排除了锚点与位置野值，未检验合成 IMU 陀螺与逐点时戳。
  初版 `(d)` 的缺件已由 §0 补上。B0 回报：陀螺契约成立、逐点时戳契约不成立；
  卡 B 方向待主理人按 §7.5 裁定，暂不开。

## 0. T-20 补采（2026-12-08，`evidence_lio_capture/run1`）

- 安装代际 `2d8b2700…`，identity `483169f2…`；提交基线 `68402a3d`。
- 同轮 Stage A：`rc=1`、A0 0.432、A① 9.7 Hz、A② 199.9 Hz、A③ 0.488 m、
  A④ `0.1118`、`lio_loop=93.736 m`、`lio_gt_delta=93.248 m`。
- **A1**：`/Odometry` 首个捕获帧 stamp 15.339、frame `camera_init`，
  RPY=**(0.096°, -0.076°, 0.030°)**；前 1 s pitch ∈ [-0.223, -0.030]°。
  静态边 `base_link←rslidar` pitch +15.000°、`map←camera_init` pitch +15.000°。
  ⇒ `camera_init` 是首帧 body 系；锚点 15° 是必要的坐标对齐，不是重复施加。
- **A4**：raw `/rslidar_points` 经 `base_link←rslidar` 与 `/sim/odom_gt` 配准到 map，
  284 帧全部 `map_error=null`；`|z|>10 m` **0 点 / 1,782,894 点**（0.000000）；
  运动窗 0 / 1,492,760；out/turn/back/post 分相位均为 0。
  GT 时差 -0.203..-0.042 s，运动量级对应 ≤6 cm，不改变计数结论。
  ⇒ 输入无成片野值；同轮 A④ 的 11.18% 是 `/cloud_registered` 输出云，
  为位姿发散后的结果。`/rslidar_points` 是 `sim_adapter` 的输出（`min_range=0.1`、地下 `zcut`），
  也是 faster_lio 实际消费的输入；它不做高 z 截断，`|z|>10` 计数不受影响。
- **A2/A3 复核**：未加锚点旋转时首达 0.15 m 在 16.671 s，dz=+0.1537（占 99.4%）；
  这是 `camera_init` 与 map 的 15° 帧差投影，不是真实发散起点。
  按实际锚点 +15° 旋转后，**首达 0.15 m 推迟到 25.863 s**
  （turn 相位 25.068 s 起，即转向后约 0.8 s），101/283 样本 ≤0.15 m；
  0° 仅 11/283、-15° 仅 6/283。四种锚点末端均 218.5 m 量级。
  ⇒ +15° 锚点方向/量级正确；正确配准后轨迹在直行段贴合 GT，**发散从转向开始**，
  转向后的失一致属 LIO 内部机制。
- 详细读数与复跑命令：`evidence_lio_capture/run1/READING.md`、`sha256sums.txt`。

以下 A1–A5 为 T-17 初版记录，保留供追溯；冲突处以 §0 补采为准。

## A1 · camera_init 首帧姿态（T-17 初版：当时缺四元数）

- 现有 `poses.jsonl` 只有 x/y/z，**无四元数**，无法按裁定直接读 `/Odometry` 首帧 roll/pitch。
- 旁证（Kabsch 用前 60 样本估 LIO→GT 旋转）：RPY = (-79.797°, 2.689°, -15.230°)。
  该段运动近似直线，旋转估计病态，**不能当作 camera_init 实际姿态**，只登记为不可用旁证。
- 结论：A1 **缺件**（需首帧四元数或完整的非退化轨迹）。

## A2 · 分轴误差与 dz/水平位移比

- 首达 0.15 m：15.977 s，误差 0.169 m，分量 (-0.0408, +0.0291, **+0.1614**)；
  dz 占 95%。
- 起步段（14.977–17.077 s、22 样本）dz/水平位移：**中位 0.3467、std 0.0682**，
  符号变化 1 次。
- 判读：不是任务包/裁定预期的 ~0.26（sin15°）；单看该比值不支持“纯 15° 锚点投影”。

## A3 · 离线换锚点重算

| 锚点 pitch | 末端误差 | 最大误差 | 全程 ≤0.15 m? |
| --- | --- | --- | --- |
| 0° | 173.925 m | 173.925 m | 否（仅 10/294 样本） |
| +15° | 173.951 m | 173.951 m | 否（113/294） |
| -15° | 173.891 m | 173.891 m | 否（6/294） |
| A1 Kabsch 2.689° | 173.931 m | 173.931 m | 否（11/294） |

- 三种锚点都发散到同一量级；**锚点不是单独充分病因**（即使它对早期 z 分量有贡献）。

## A4 · raw 扫描按真值配准后野值率（T-17 初版：当时缺 raw 全帧）

- 现有证据 **无 raw 全帧点云**：`raw_cloud_files=[]`；`frames.jsonl` 只有 raw 计数/飞点。
- 不能重算“配准到 map 后 |z|>10”比例；此前的 `B_registration_only` 撤回继续有效。
- 结论：A4 **缺件**；输入野值假设仍未证。

## A5 · GazeboM1 与当前链的配置差异（文件实物）

| 项 | 当前 | 历史 GazeboM1 | 备注 |
| --- | --- | --- | --- |
| map→camera_init 静态锚点 | `m2_mapping.launch` z=0.45、pitch=0.2618、yaw=0 | 未引入（锚点为 2026-11-27 补） | **确定差异**；A3 显示非单独病因 |
| sim_extrinsic_zero | 默认 true（2026-12-04） | 生产外参（历史）；未知是否置零 | 需历史原件确认 |
| `time_sync_en` | true | 未知（同 yaml 可能 true） | 仅量化时域，未判因 |
| `use_sim_time` | yaml=false、launch 覆盖 true | 未知 | 当前 IMU/扫描均 sim 域 |
| 世界 | `m1_world.world` | 5 m 开阔（历史文档） | 当前障碍布局不同 |
| 历史 1.5 cm 基线 | — | 仅直行结论：turn 段机体**物理上从未转向**（IMU/LIO 姿态恒等），同次判据③记 26.411 m FAIL | 按补充裁定 §7.2 更正；物理仿真链无“真实转向且 LIO 稳定”基线 |
| LIO 二进制 | install `run_mapping_online` sha `a8a832ac…` | 历史构建未知 | 未做二进制差分 |
| Gazebo 驱动插件 | install `liblite3_planar_drive.so` `71cc13b6…` | 历史 `fcc3852b…`/`19211b76…`（R4-07I 前） | 版本差异未做 A/B |

- “只有两项不同”不成立：至少锚点、世界/障碍、插件构建、外参默认值都需核对；
  历史列不能凭记忆填，缺原件处标“未知”。

## 缺项与下一卡

- 初版缺的 A1 四元数、A4 raw 配准计数已由 T-20 补采补齐（§0），结论已按 §7.1 降级，见 §8。
- 转向输入契约（B0-1 陀螺积分、B0-2 逐点时戳）由卡 B0 检验；LIO 内部量
  （重力、零偏、协方差）仍缺，卡 B 待 B0 回报后另裁。未改参数。
- 不写“已解决”；R5-01 出口维持未达。

## 8. B0 转向输入契约（2026-12-08）

- 证据：`evidence_lio_turn/run1_default`（缺省）、`run2_slow`（Stage A turn 指令 0.6→0.3 的 /tmp 副本）；
  脚本 `scripts/verify/lio_turn_capture.py`、`lio_turn_analysis.py`、`lio_turn_rate_probe.sh`；
  读数汇总 `evidence_lio_turn/B0_READINGS.md`。
- **B0-1 陀螺契约成立**：turn 窗内 `∫ω_world,z` 对 GT 航向变化，两跑差 **1.186° / 0.645°**（<5°）。
- **B0-2 逐点时戳契约不成立**：`/rslidar_points` 的 `time` 字段在 turn 帧 min=max=0、nonzero=0；
  `sim_adapter` 写全 0；faster_lio `pointcloud_preprocess.cc:219` 的 C16Handler 把 deskew 时间
  `curvature` 硬置 0（注释明写 C16 无逐点时间）。`mappingA.log` 无 deskew 行。
- **B0-3 慢转诊断**：0.3 rad/s 仍发散（末端 618.1 m 对缺省 24.5 m；各 1 轮，跑间方差大）；
  不能判“与速率无关”，只能判“单靠降速不收敛”。
- **B0-4 缺省重复**：A④ 0.0021 PASS，但 `lio_loop=15.800 m`、分析口径末端 24.5 m；
  锚点 15° 校正后首达 0.15 m 在 turn 起点后 0.72 s。**A④ PASS 不能当作 LIO 稳定**。
- 判读：转向输入契约（逐点时间/deskew）不成立；按 §7.5，卡 B 不应先做 faster_lio 可观测输出，
  应先修仿真驱动的逐点时间/deskew 链（待另批）。
- 本卡零生产改动；未改 faster_lio、launch、sim_adapter、验收阈值；不写 PASS/FAIL 解。


## 9. T-26/T-27：输入侧已修，消费侧仍丢弃

- T-26（`ae1950df`）：`sim_adapter` 将 fratopa `offset_time` 透传到 `/rslidar_points.time`；
  代际 `6e2319fc…` 的 Stage A 采集 294/294 帧非零，`time_min` 最小 0.005840 s、
  `time_max` 最大 0.094495 s；`--selfcheck` PASS。输入侧契约已落地。
- 同轮 A④ 仍 0.1220 FAIL、`lio_loop=114.714 m`：因为 T-27 确认 C16Handler 仍把
  `curvature` 置 0（`pointcloud_preprocess.cc:219`），消费侧未改。
- T-27（`26be9cfb`，只读）：VelodyneHandler 能读 time（`time_scale` 需 1000 得 ms），
  但会失去 C16 机体盒、只留 blind 球；yaml 明写“绝不可修正为 2”。
- T-29（`a462fa80`，诊断）：同一代际用 temp launch 切 Velodyne，time 295/295 非零，
  但 A④ 0.1213 FAIL、`lio_loop=54.064 m`（C16 为 114.714 m），仍几十米级发散；
  **B 证伪**，生产未改。剩 A（C16 消费 time，需 vendored 例外）待裁。

## 10. T-33：A 已落地，仍不收敛

- 授权：主理人选项 **A**；vendored 第二例外（note/04 登记）。C16Handler 在输入含
  `time` 时按 velodyne 布局读点、保留 `C16SelfMaskHit`、`curvature=time*1000`；
  无 `time` 时原路径与 `curvature=0` 不变。源码只增 35 行、0 删除。
- 构建：最终代际 `f54652f5…`、identity `797c0b1a…`；Stage A 三跑 rc=1，A④
  **0.1182/0.1398/0.1515 FAIL**，`lio_loop` 113.2/148.7/199.7 m，分析末端
  （锚点 15°）383.6/411.7/663.1 m；A③、A①②A0、退净均 PASS。
- 运行时 C16 路径实载：`lidar_type 4`、`Using C16 Lidar`、C13 盒回执（只覆盖
  C16Handler）、`In num≈2734`；`/rslidar_points` time 290–297/290–297 帧非零。
- 判读：逐点 time 已从输入透传到 C16 消费端，LIO 仍在 turn 后约 0.7–1.9 s 首达
  0.15 m（按 +15° 锚点校正口径）、末端数百米 ⇒ **A 不足以解决发散**；“time 未消费”假设关闭。
  下一层（`offset_time` 基准与 header stamp 对齐、deskew 语义、LIO 内部重力/零偏/协方差）
  属新授权族，按 L2 呈报，未自行开工。证据：`evidence_lio_c16/READING.md`。

## 11. T-38（卡 B）：内部量先异常的是零偏/重力协方差

- 授权：主理人按裁定 §3 开卡；只读 dump（默认关闭），不改参数/阈值/launch/判据。
- 实现：`laser_mapping.h/.cc` 新增 51 行、0 删除；`debug/state_dump_en=false` 默认关闭，
  启用时逐帧写 `stamp/grav/bg/ba/23×23 cov` JSONL。note/04 第三例外。
  代际 `1c678d77…`（identity `edebd4c1…`）。
- Stage A 三跑：1 PASS/2 FAIL；A④ 0/0.0882/0.3656，末端 89/128/313 m；
  turn 起点 24.942/24.806/25.167，按 **+15° 锚点口径**首达 0.15 m 均在 turn 后
  （2.22/0.75/0.82 s）；未锚定口径 16.55–16.95 s 即越 0.15 m，属锚点投影，非内部量先行。
- **15.977 s 处无内部量异常**：turn 前直线段基线下最大 |z| 1.8–3.0（阈值 6）。
  首批持续越界在 turn 后 0.12–0.84 s，三跑阶跃响应排序一致：
  `cov_ba1`（2466–3157σ）> `cov_ba0`（1414–1899σ）> `cov_grav1/0`（894–1022σ）>
  `ba_norm`/`grav*`（80–111σ）；位置协方差与轨迹误差随后。
- 判读：转向时加速度计零偏与重力的**协方差**先爆炸；仍不能区分输入加速度在转向时不成立
  与 LIO 模型/可观测性退化。调参另裁；本卡不调参，Stage A 仍 FAIL，出口未变。
  证据：`evidence_lio_internal/READING.md`。

## 12. T-47：仿真-真机输入契约差分（纯离线，只列候选）

- 卡：`T-20261208-47`；数据：仿真 `evidence_lio_turn/run1_default、run2_slow`（2d8b2700，帧 `rslidar`）
  ＋真机 bag（仓外，sha256 `9706535e…feeb1bd8`，118.6 s）。零重跑、零配置改动。
- 脚本：`scripts/verify/lio_real_bag_extract.py`（容器内 rosbag 只读抽取）、
  `scripts/verify/lio_simreal_diff.py`（D1–D5＋静态读数＋`--selftest`）；读数 `evidence_lio_simreal/readings.json`（R1–R20）。
- 关键读数：
  - D1 加速度：仿真 ≈9.83 m/s²（重构，σ 0.28）vs 真机 **1.0279 g**（σ 0.31；转向 0.33 g）⇒ 单位差 9.55×、噪声差 ~10×。
  - D2 点云：仿真 6.3k 点/帧、`time` 字段在但**两跑 nonzero=0**；真机 20k 点/帧、**无 `time`**、
    `timestamp` float64 绝对纳秒（跨度 100.03 ms）。deskew 排除：T-33 有 deskew 仍 0.118–0.152 FAIL，
    T-20/B0 无 deskew 亦发散，真机无 deskew 平滑（0.036/0.068 m 逐帧）。
  - D3 陀螺-重力一致性：**两侧均不作判据**——仿真纯 yaw/零倾角（退化），真机受平移加速度污染（odom 去平移未改善）。
  - D4 陀螺：仿真 turn 内 z 均值 0.5633 vs GT 0.5821（**−3.2%**）、run2 原生 0.2733 vs 0.2823（**−3.2%**；50 Hz 重采样口径 0.2656=−5.9% 属混叠，不作物理解释，L1 O1）；
    时滞因真值近恒速+噪声主导 **不可辨识（INVALID）**，不硬报 ms。
  - D5 形态：仿真原地纯 yaw（ω 0.60/0.30、vx=0、pitch/roll≈0）；真机移动转（0.45 m/s、路径 7.9 m、
    峰值 1.14 rad/s、pitch 9.1°/roll 3.3°）。
  - 静态：`sim_adapter --no-imu`（`m2_gazebo.launch:46`，活动 IMU=Gazebo 插件）⇒ 交接中
    “sim_adapter 中值+LPF 时滞”假设**不适用**；仿真外参置零且 `est_en=false`，生产为工厂外参 + `est_en=true`。
- 候选排序（只按读数，不写因果）：①陀螺尺度偏低（**经 T-48 订正为坐标投影伪差，见 §13；原读数保留**）；
  ②加速度单位/噪声；③转向形态（移动转带倾角 vs 原地零倾角）；④外参/估计开关（算法线，步③授权）；
  ⑤点云密度/时间字段（deskew 已排除）。
- 边界：真机无外部真值，不量化漂移；本卡不重跑、不改参、不判因果。
  证据：`evidence_lio_simreal/README.md`、`readings.json`、`real_meta.json`、`bag_info.txt`。

## 13. T-48：T-47 陀螺口径订正（rslidar→base_link）

- 卡 `T-20261208-48`；纯离线复用 `evidence_lio_turn/run1_default、run2_slow`；T-47 报告原样保留。
- 变换方向（双证）：URDF `base_to_rslidar` = rpy(0, +15°, 0)（`lite3_planar.urdf.xacro:21,59-62`）；
  数据 `conj(q_gt)⊗q_imu` 均值 **15.00°/14.98°（轴 Y）**；转向窗发布陀螺 x/z=−0.2672≈−tan15°。
  selftest 已知旋转：正确方向恢复 [0,0,0.6]，反方向误差 30.000°。
- 新旧口径并列（原生时间戳积分；GT yaw 边界插值）：
  run1 旧 **−3.280%** → 新 **+0.114%**（内部窗 +0.152%）；
  run2 旧 **−3.264%** → 新 **+0.144%**（内部窗 +0.201%）。
- 判读：T-47「陀螺尺度偏低 −3.2%」=**rslidar 帧投影伪差**（z 分量少乘 cos15°），订正后残差
  ≈ **+0.1%~+0.2%**，属边界插值/噪声，不构成可重复输入错误。候选①撤销并下调；
  其余候选顺次前移（加速度单位/噪声 → 转向形态 → 外参/估计开关 → 点云契约）。
- 证据：`evidence_lio_stagea_imu/GYRO_FRAME_ADDENDUM.md`、`gyro_frame_readings.json`；
  脚本 `scripts/verify/lio_gyro_frame_correct.py`（`--selftest` 3 项 PASS）。

## 14. T-48：加速度补测与相位速度阶跃（输入侧定位）

- 卡 `T-20261208-48`；三跑 Stage A（run1/2/3，代际 1c678d77 + 只读 state dump）；
  探针 `scripts/verify/lio_stagea_imu_probe.py`（提前启动覆盖初始化）与 `lio_stagea_imu_run.sh`；
  真机 bag 只读全量抽取对照。A④ 0.1535/0.1334/0.1377 均 FAIL（fly 13–15%）。
- 加速度契约：活动发布端＝Gazebo IMU 插件（frame rslidar；`sim_adapter --no-imu`，无第二发布者）；
  run2 干净段与 GT 比力模型（`R_gt@Ry(15°)`）逐相位残差均值 ≤0.09 m/s²、std ≤0.81（x）；
  首 bundle 均值 norm 9.812/9.814、**G/|mean_acc|=0.9998/0.9996**；`MAX_INI_COUNT=20` 后经验
  `cov_acc_` 被配置值覆盖 ⇒ **初始化 G 归一化契约成立**（落地帧使 |mean| 9.5016/9.4741→9.812/9.814，约 3%；
  不计则 G/|mean|=1.0325/1.0355；经验协方差被配置覆盖）。
- **可重复输入缺陷**：每个相位切换后 3–79 ms 出现单帧 ~100 m/s²（10g）脉冲，Δv_imu（run2/3）=0.501–0.502 m/s（run1 0.419–0.558），
  与 GT 速度阶跃（0.34–0.49 m/s）一致；run1/run2/run3 全复现（各 4 次；run2/run3 另有生成落地 186 m/s²）。
  载体以 SetLinear/SetAngularVel 瞬时改速（配置/源码读数）与脉冲同相位出现，列为**候选机制**；
  IMU 读数在脉冲处与 GT 速度变化一致（未见传感器数据错误）；
  真机无此形态（全量 23707 帧 max 36 m/s²、>6MAD 0.38%，无相位锁定）。
- **偶发缺陷**：run1 back/post 出现 100 Hz 交替振荡（acc ±11.25 m/s²、ω_y ±0.087 rad/s，符号翻转 0.99、与 acc_x 相关 0.94；q 噪声两跑相同），
  run2/run3 未复现 ⇒ 机制候选（接触/速度控制振荡），监控项。
- 时序（三跑一致）：转向脉冲（距相位起 +3/+8/+4 ms）→ 轨迹局部 0.15 m +0.03～0.09 s → cov_ba/grav 首持续异常 +0.83～0.87 s；
  输入脉冲最早，协方差异常不早于输入与轨迹偏差。
- 候选排序（更新）：①相位切换速度阶跃脉冲（可重复）；②偶发 100 Hz 接触振荡（监控）；③点云密度/时间契约；
  ④外参零+`est_en=false` vs 工厂+`est_en=true`（算法线另授权）。已排除：陀螺尺度（§13）、初始化 G 归一化、
  sim_adapter 滤波（不适用）、deskew。
- 决策/待裁：提交单变量对照方案——载体/cmd 入口加速度限幅斜坡（a_max≈1.0 m/s²），臂 B 三跑对照臂 A
  （run1–3 已备）；不改 LIO 参数/外参开关/判据。证据：`evidence_lio_stagea_imu/README.md` 与 `run{1,2,3}/`。
