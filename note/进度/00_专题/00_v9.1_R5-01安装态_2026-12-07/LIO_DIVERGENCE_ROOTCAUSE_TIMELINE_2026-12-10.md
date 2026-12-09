# LIO 发散从发现到解决 · 根因时间线与结论边界（2026-12-10）

> 最新更新时间：2026-12-10。本笔记把"仿真 LIO 转向后发散"从**首次发现、错误假设、逐层排除、
> 真正根因、修复、验证到残余问题**按时间线写成可追溯档案，防止把中间结论误当最终结论。
> 所有数字均回指仓内/归档证据（§9 索引）；本笔记不改任何代码、launch、yaml、代际或判据。

## 1. 摘要

**结论：仿真 LIO 的"转向后发散"已解决。** 根因是仿真 mapping launch 把外参列表写成
`<param value="[…]">`，roslaunch 以字符串存储；faster_lio 用 `nh.param<std::vector<double>>`
读不到，回退空 vector 后 `MatFromArray` 越界读，外参成为**进程堆残留的未定义值**。
launch 编码修复（`<rosparam>` YAML 列表）＋节点侧显式校验（类型/长度/有限值，非法即拒启）后，
最终代际 `8139fc47…` 的安装态 Stage A **3/3 结构门全过**。

| 关键读数 | 修复前（发散轮） | 修复后 |
| --- | --- | --- |
| `SMOKE_LIO lio_loop` / `lio_gt_delta` | 112.216 m / 111.486 m（`evidence_turn_bag/run1`） | 0.736 m / 0.065 m（`evidence_extrinsic_fix`，单跑） |
| 飞点率 | 14.63% | 0.01% |
| 最终代际 3/3（`evidence_final_baseline_guard`） | — | `lio_gt_delta` 0.116/0.045/0.097 m、飞点 0.0001×3、0 Too few / 0 No Effective |

**结论边界（必须同时读）：**
1. 外参是根因的定性方向成立；但"修复前后"是**单跑比较、且伴随 faster_lio 源码版本增量**，
   未做严格单变量隔离（L1 N1/N2，见 `evidence_extrinsic_fix/L1_独立复核报告.md`）。
   表述应为「外参为主因之一；最终代际回归支持修复有效」。
2. **残余 `under` 波动不是发散**：干净代际 6 跑 `under_locked` 1.611–2.434°、极差 0.824°，
   已被矩阵 §26 裁定**不得作机制判据**（`evidence_under_locked/`）。
3. **A③ 不是 LIO 误差**：A③ 的 `drift` 与 `gt_drift` 都取自真值侧，量的是场景回程非归零；
   LIO 回环看 `SMOKE_LIO lio_gt_delta`。
4. **历史 sim LIO 读数带限定**：矩阵 §0（外参未定义）与 §26（under 不得作判据）。

## 2. 发现阶段（2026-12-08）

- 安装态 Stage A 在 `m1_world` 出现 **A④ 33.19%** 飞点（`evidence_flypoint_open/OPEN_SCENE.md`）；
  开阔场景两跑 A④ 仍 9.73%/10.09%（矩阵 §6）、LIO 末端 109/134 m（`evidence_flypoint_open/OPEN_SCENE.md`）。
- 带录制单跑出现 **`lio_loop≈112 m` vs `gt_loop≈0.73 m`**、`A④=14.63%`、转向后公里级漂移
  （`evidence_turn_bag/run1/roslogs/stageA.txt`）。
- 早期判读：T-17 初版 `/Odometry` 首达 0.15 m 在 15.977 s（误差 0.169 m，dz 占 95%）；
  §0 补采复核为 16.671 s、dz 占 99.4%——两者都是 `camera_init` 与 map 的 15° 帧差投影；
  按实际锚点 +15° 重配准后首达推迟到 **25.863 s**（turn 25.068 s 起，转向后约 0.8 s），
  四种锚点（0/±15/2.689°）末端均 ~218.5 m（`LIO_CAUSE.md` §0/A3）。
- 输入侧复核：raw `/rslidar_points` 经真值配准后 `|z|>10 m` = **0 / 1,782,894 点**、首帧 RPY≈0、
  锚点方向正确（`LIO_CAUSE.md` §0 A1/A4；T-20，`4f123140`）。
- 同期真机观察：同一套 FAST-LIO 在真机 bag 上平滑（`/home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/evidence/RESULT.md`）
  ⇒ 不是"任何转向都炸"。

## 3. 假设与排除（逐项）

| 假设 | 测法 | 读数 | 判定 | 出处 |
| --- | --- | --- | --- | --- |
| 点云位置野值 | raw 按真值配准到 map 后数 `\|z\|>10` | 0 / 1,782,894 点（0.000000） | **排除** | `LIO_CAUSE.md` §0；矩阵 §7 |
| `camera_init` 锚点/15° 投影错 | 四种锚点离线重算 | 四锚点末端均 218.5 m 量级；正确锚点下转向后 0.8 s 才越 0.15 m | **非单独病因** | `LIO_CAUSE.md` A3 |
| 陀螺尺度/契约 | 转向窗积分对照 | 缺省 1.186°、慢转 0.645°（<5°） | 契约成立 | 矩阵 §7（B0-1，`0272a6b1`） |
| 逐点 `time` 契约 | 读 turn 帧 `time` | turn 帧 time 全 0；C16Handler curvature=0 | **契约不成立**，但见下 | 矩阵 §7（B0-2） |
| 逐点 time 未消费是主因 | 输入侧修 `ae1950df`（294/294 帧非零）→ C16 消费 time（T-33） | 三跑 A④ 0.1182/0.1398/0.1515 FAIL、`lio_loop` 113.2/148.7/199.7 m；Velodyne 诊断 T-29 同样 0.1213 FAIL | **排除**（时间链不是主因） | 矩阵 §7（T-26/T-27/T-29/T-33） |
| A④ 可当 LIO 健康门 | 缺省重复实验 | A④ 0.0021 PASS 但 `lio_loop=15.8 m`、分析末端 24.5 m | **不成立** | 矩阵 §7（B0-4） |
| 载体速度阶跃/脉冲 | 限幅 1.0/1.0 三跑 | 仍发散 | **排除**（不足） | 矩阵 §10（T-50） |
| 直行也会漂 | 纯直行三跑 | 转向后 6/6 复现；直行 2/3 稳、1/3 仅 0.15 m 级次生偏差 | 转向触发成立 | 矩阵 §11（T-51） |
| 最早环节是否 IMU/deskew/丢帧 | 更新前后逐帧观测 | 扫描-地图更新在**转动起始**；IMU 输入、deskew、丢帧、匹配饥饿、状态量先兆均更晚或无关 | 锁定匹配层 | 矩阵 §12（T-52）、§14（T-54） |
| 时间基线/中继是主因 | time 清零 relay A/B | 匹配内部对应/几何为主，时间基线为次 | 部分相关、非主因 | 矩阵 §15（T-55） |
| 平面阈值（噪声点混平面） | `esti_plane_threshold` 0.10 vs 0.05 | 收紧后匹配减少且负航向更大 | **假说不成立** | 矩阵 §17（T-57） |
| 门控/陈旧对应 | `valid_corr` 分解＋修复 A | (A) 拒绝未清选择、旧残差入选约占首秒一半；(B) 有效对应几何自身负偏；单修 A 不足 | 匹配层双机制 | 矩阵 §18/§19（T-58/T-59） |
| 左侧几何固定偏置 | 反向转（-0.6 rad/s） | 偏差随方向翻转 | **固定左侧几何不成立**；方向对称 | 矩阵 §20（T-60） |
| 纯时间滞后 | 转向速率 0.6→0.3 | 速率减半而欠转仅 −11%（区间重叠） | **纯滞后不成立**；指向首转窗/地图几何 | 矩阵 §21（T-61） |
| deskew 是主因 | 中继 time 变换 A/B（K=1 vs K=0） | 关 deskew 仅 −13.6%、配对不一致 | **排除** | 矩阵 §22（T-62） |
| 在线外参估计是根因 | `extrinsic_est_en` A/B | 是可动杠杆而非已证根因（未达约 0 或 ≥50% 可重复） | 非根因 | 矩阵 §23（T-63） |
| 有效对应几何分布 | 几何桶（range/inc/res） | 负航向集中"高残差＋高入射角＋近距"；run3 loop 仅 1.7 m 时仍在 | 结构定位成立、非发散次生 | 矩阵 §24（T-64） |
| Huber 加权可晋级 | δ=0.05 3+3 A/B | 负航向约 −20% 可重复但非主导；A③ 恶化、A④ 2/3 FAIL | **不晋级，默认关** | 矩阵 §25（T-65） |

**跨算法对照（同一仿真转向 bag，仓外只读回放，2026-12-09 02:55）**：
Super-LIO 295 帧、回环 **0.753 m** ≈ GT **0.727 m**；FAST-LIO 302 帧、回环 **484.2 m**、
逐帧位移 mean 1.69/max 18.46 m（GT 0.0064/0.010 m）。
⇒ **输入契约足以让另一套成熟 LIO 正常**，发散是 FAST-LIO 在本项目当轮配置/实现下的特异表现
（注意：当轮配置正含未定义外参，见 §5；该对照不回答"具体哪个环节"）。
出处：`/home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/evidence/CROSS_LIO_COMPARE.md`；
真机对照两套均平滑（同目录 `RESULT.md`）。

## 4. 关键转折：离线 bag 定位到外参（2026-12-09）

- 用实跑同一 bag 离线回放（独立 master、`--clock`、只放 `/rslidar_points /livox/imu /sim/odom_gt`），
  先出现 `Too few points … 2767, 1` ×300：整包点云降采样塌成 1 点（`evidence_offline_bag/`）。
- 先怀疑逐点去畸变（`DESKEW_EN` 开关）→ **排除**：诊断打印显示所有点已非有限值，
  `[diag] extrinsic extrinT_size=0 extrinR_size=0`、R 含 `1e152` 量级——问题在进入去畸变之前。
- 定位：launch 的 `<param value="[1.0, …]">` 被 roslaunch `type="auto"` 原样存成**字符串**；
  `nh.param<std::vector<double>>` 读失败 → 回退空 vector → `common_lib.h` 的 `MatFromArray`
  对空 vector 做 `v[0..8]` 越界读 ⇒ 外参未定义。参数服务器实证：`/mapping/extrinsic_R/T` 为 str；
  历史 sim 跑的探针 meta（`evidence_deskew/A1` 等）记录的也是字符串；
  **安装代际原装二进制同样塌缩**——不是仓外构建问题。
- 敏感度（同二进制、同数据回放）：零外参 under **1.26°** vs 工厂外参（T 差 4.4 cm）**2.45°**。
- 回放等价性判定：固定外参后回放健康（299 帧、0 Too few、under 1.261°、loop 0.715 m≈GT 0.727 m）；
  但实跑后段发散不能从 bag 复现（bag 缺实跑开头、实跑外参本身未定义）⇒ 按卡内规则，
  该 bag 只能做跨算法初筛，不能作 faster_lio 验证判据（`evidence_offline_bag/README.md`）。

## 5. 根因与修复（2026-12-09 → 12-10）

1. **launch 编码修复**（T-20261209-13）：`m1/m2_mapping.launch` 的零外参由
   `<param value="[…]">` 改为 `<rosparam>` YAML 列表（R=I、T=0 语义不变，`sim_extrinsic_zero:=false` 不变）；
   `--dump-params` 实证为列表。新代际 `05314210…`；单跑基线 430 mapping 行（samples=253、odom 309 行）、0 Too few、飞点 0.01%、
   `lio_gt_delta` 0.065 m、under 0.893°（`evidence_extrinsic_fix/`）。
   该修复经独立 L1 PASS（含"新代际 faster_lio 源版本也不同"的第二变量披露，N1/N2）。
2. **节点侧显式校验**（T-20261210-02，第三方例外**第十例外**）：`mapping/extrinsic_T/R` 载入后校验
   类型/长度（T=3、R=9）/有限值；任一不符 `LOG(ERROR)`，`InitROS` 返回 false、入口 rc=1 退出
   （不再进入处理）；新增 `mapping/allow_fallback_extrinsic`（默认 **false**，仅显式 true 才回退
   R=I、T=0 并 WARNING）；启动 `LOG(INFO)` 打印外参尺寸与实值。
   诊断代际 `8139fc47…`；正反控 5/5：正确列表打印实值并启动；字符串/长度 2/NaN 均 ERROR+exit 1、
   无节点、0 条 `[ mapping ]`；字符串+开关 ⇒ WARNING 回退并启动（`evidence_extrinsic_guard/`）。

## 6. 验证链

| 环节 | 证据 | 关键读数 |
| --- | --- | --- |
| 单跑基线 | `evidence_extrinsic_fix/`（T-20261209-13，提交 9d592c57 起） | 430 mapping 行（samples=253、odom 309 行）、0 Too few、fly 0.0001、`lio_gt_delta` 0.065 m、under 0.893°；L1 PASS（N1/N2 第二变量） |
| 干净代际 3+3 | `evidence_baseline_clean/`（T-20261209-14，41605602） | 结构 6/6 稳（0 Too few/No Effective、fly 0.0001、`lio_gt_delta` 0.049–0.120 m）；under 1.493–2.424°（极差 0.931°，预锁定门 FAIL） |
| 指标裁定 | `evidence_under_locked/`（T-20261210-01，47c9bb31） | `under_locked` 1.611–2.434°、极差 0.824°；Δgt 极差 0.128° vs Δlio 极差 0.740° ⇒ **under 不得作机制判据**（矩阵 §26） |
| 节点侧正反控 | `evidence_extrinsic_guard/`（T-20261210-02，00052334） | 5/5 PASS（见 §5） |
| 最终代际回归 | `evidence_final_baseline_guard/`（T-20261210-03，e3fbe2a6） | 3/3 结构门全过：`lio_gt_delta` 0.116/0.045/0.097 m、fly 0.0001×3、RTF 0.433–0.449、0 Too few/No Effective、pcd sha 一致、退净零新增；对照基线无显著退化（effect 417.8≥0.9×420.1、res 0.0197≤1.5×0.0178）；矩阵 §27 |

**为什么修复后的结论可信、但归因要留余地**：最终代际（含 launch 修复＋节点校验）3 次独立启动
在结构门与基线对照上全过，且每跑都实测到"外参 list 9/3＋`[extrinsic]` 实值回执＋无 fallback"；
但"修复前 vs 修复后"不是同一二进制的单变量对照（新代际还含默认关的 T-58/T-64/T-65 增量），
所以写作"外参为主因之一"。

## 7. 被否定的中间结论（"曾判断 X，后被 Y 推翻"）

| 曾判断 | 实际 |
| --- | --- |
| "faster_lio 算法本身在转向时坏" | 外参未定义（输入数据未被污染）；外参修复后同一算法 3/3 稳定；跨算法对照也表明输入契约本身可用 |
| "deskew 是欠转/发散主因" | T-62 关 deskew 仅 −13.6%、配对不一致 ⇒ 排除（且当时数据带外参污染） |
| "在线外参估计能救" | T-63 只是可动杠杆，未达约 0 或 ≥50% 可重复 ⇒ 非根因 |
| "Huber 加权可晋级" | T-65 只贡献约 20% 负航向、A③ 恶化、A④ 2/3 FAIL ⇒ 默认关不晋级 |
| "under 可作机制判据" | 干净基线噪声（极差 0.824°）≥ 历史机制效应（0.4–0.5°）⇒ §26 裁定不得作判据 |
| "A③ 漂移是 LIO 误差" | `drift`/`gt_drift` 同取真值侧 ⇒ 场景回程非归零（0.67–0.73 m），非 LIO 误差 |
| "turn bag 可逐位复现实跑" | bag 缺实跑开头（实跑首帧 15.569、bag 首云 15.692，见 `evidence_offline_bag/README.md`）⇒ 只能做跨算法初筛（T-20261209-12 判定第三支） |
| "去畸变关掉能证明 deskew 无贡献" | 离线回放塌成 1 点实为外参越界读，与 deskew 无关（§4） |

## 8. 仍开放项

- **残余 `under` 的机制来源未解**：干净基线上 `under_locked` 仍有 0.824° 跑间极差，且波动在
  LIO 首秒转向响应本身（Δlio 极差 0.740° vs Δgt 0.128°）；未定指标之前不得用 under 复评机制卡
  （矩阵 §26）。可选项（放宽带+配对 / 改口径 / 增跑次 / 暂缓）见 `evidence_baseline_clean/README.md` §6。
- **SCAN P4**：其 LIO 发散前置已解除（矩阵 §27），但 P4 复跑本身是下一件事。
- **节点侧校验旁带**：`InitROS` 检查返回值后，未知 `lidar_type` 也从"继续跑"变为"拒启"
  （fail-closed，已在 `evidence_extrinsic_guard/README.md` 披露）。
- **治理/选型**：faster_lio 目录迁移、Super-LIO 切换属 L2，不在本线。

## 9. 证据索引

| 路径 | 提交/时间 | 用途 |
| --- | --- | --- |
| `LIO_CAUSE.md` | 2026-12-08（T-17/T-20 初版+补采） | 发现阶段的输入/锚点复核与早期判读 |
| `R5-01_RESULT_MATRIX.md` §0、§10–§25、§26、§27 | 2026-12-08～12-10 | 假设与排除的逐卡判定、外参限定（§0）、under 裁定（§26）、最终回归（§27） |
| `evidence_turn_bag/run1/` | 2026-12-08（T-20261209-04） | 原始仿真转向 bag 与发散轮 |
| `/home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/evidence/CROSS_LIO_COMPARE.md`、`RESULT.md` | 2026-12-09 02:55 / 02:09 | Super-LIO 跨算法对照（仿真 bag 与真机 bag） |
| `evidence_offline_bag/` | 2026-12-09（T-20261209-12，25ea2fdb/8092ad4e） | 回放诊断：外参字符串→越界读的发现与敏感度 |
| `evidence_extrinsic_fix/` | 2026-12-09（T-20261209-13，9d592c57/47c9bb31→L1 526e0fe2） | launch 修复、代际 05314210…、单跑基线 |
| `evidence_baseline_clean/` | 2026-12-09（T-20261209-14，41605602） | 干净代际 3+3 稳定性 |
| `evidence_under_locked/` | 2026-12-10（T-20261210-01，47c9bb31） | under 口径改造与"不得作判据"裁定 |
| `evidence_extrinsic_guard/` | 2026-12-10（T-20261210-02，00052334） | 节点侧校验（第十例外）与正反控 |
| `evidence_final_baseline_guard/` | 2026-12-10（T-20261210-03，e3fbe2a6） | 最终代际 8139fc47… 3/3 回归 |

## 附：时间线一览

- 2026-12-08：Stage A 发散暴露（A④ 33.19%、LIO 公里级）；T-17/T-20 输入复核；B0 契约；T-26/T-33 逐点 time 链。
- 2026-12-08～09：T-50～T-65 单机制排查（限幅/直行/最早环节/时间基线/平面阈值/门控/反向转/速率/deskew/外参估计/几何桶/Huber）。
- 2026-12-09：Super-LIO 跨算法对照（仿真 0.753 m vs 484.2 m；真机两套平滑）；离线 bag 回放塌成 1 点 → 定位外参字符串根因。
- 2026-12-09：launch 改 `<rosparam>`；代际 05314210…；单跑基线 + L1。
- 2026-12-09～10：干净代际 3+3；under 口径改造与裁定（§26）。
- 2026-12-10：节点侧外参校验（第十例外，代际 8139fc47…）；最终代际 Stage A 3/3 回归（§27）。

## 附：独立 L1 复核记录（qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-04` / `f5009891465341988cdc1ed80f6d5b6fc9a550bc`（12 位 `f50098914653`）。
- 复核日期：2026-12-10。方式：从仓库原始件只读核对＋独立复算；未起仿真/Gazebo、未改代码、未 push。
- 环境读数：`git rev-list --count origin/main..main`=78；`git status --porcelain` 仅 `M …/evidence_scan_obs/run8_diag/scan.log`、`D ws/.gitkeep`（均未入被审提交，属既有）。

### 逐项结果

| # | 项 | 结果 | 证据命令/读数 |
| --- | --- | --- | --- |
| 1 | 结构（规划件 §3 九节） | PASS | §1 摘要、§2 发现、§3 假设与排除、§4 关键转折、§5 根因与修复、§6 验证链、§7 被否定结论、§8 仍开放项、§9 证据索引，九节齐全（另有附时间线） |
| 2 | 数字可追溯 | **FAIL** | 见下「源值抽核」：除「单跑基线 299 帧」外全部逐字节一致 |
| 3 | 结论边界 | PASS | 四条边界均在（§1 边界 1–4）；外参按 N2 写「主因之一、单跑比较未做严格单变量隔离」（§1 边界 1、§6 末段）；全文无「所有历史发散都由外参造成」 |
| 4 | 入口指针 | PASS | `git show f5009891 -- note/开发维护入口.md` 仅 +1 行（+167 中的 1 行）；链接 `进度/00_专题/…/LIO_DIVERGENCE_ROOTCAUSE_TIMELINE_2026-12-10.md` 相对 `note/` 可解析且目标存在；其它内容未动 |
| 5 | 提交卫生 | PASS | `git show --stat f5009891`=2 files/+167；`--name-only` 无 .py/.sh/.launch/.yaml/.xml；未改代码/代际；`note/` 未新增可执行文件；未提交 2（scan.log / ws/.gitkeep）、未推送 78 |
| 6 | 反证 | PASS | 三个反证独立复算一致；笔记未把修复前后写成严格单变量对照 |

### 源值抽核（我读到的源值）

| 抽核项 | 源文件→源值 | 判定 |
| --- | --- | --- |
| run1 发散轮 | `evidence_turn_bag/run1/roslogs/stageA.txt:5` `SMOKE_LIO lio_loop=112.216 gt_loop=0.730 lio_gt_delta=111.486 samples=250`；`:6` `fly_ratio=0.1463` | 一致 |
| 单跑基线 | `evidence_extrinsic_fix/roslogs/stageA.txt:4` `SMOKE_LIO lio_loop=0.736 gt_loop=0.672 lio_gt_delta=0.065 samples=253`、`fly_ratio=0.0001`；README 表 `mapping 行/Too few/No Effective=430/0/0`、`A④ 0.01%`、`under 0.893`；README 全文无「299 帧」（唯一帧数 `update_probe.jsonl 430 帧`）；`run_summary.json` `mapping_lines=430`，`capture/odom.jsonl` 309 行 | 0 Too few/fly/0.065/0.893 一致；**「299 帧」不一致** |
| 干净基线 6 跑 | `evidence_baseline_clean/summary.json` `lio_gt_delta.values=[0.069,0.064,0.049,0.088,0.083,0.12]`（min/max 0.049/0.12）；`under` 1.493/2.424、`range=0.931` | 一致 |
| under_locked | `evidence_under_locked/summary.json` min 1.610749 / max 2.434317 / range 0.823568；README 表 Δlio 20.761–21.501（极差 0.740）、Δgt 23.068–23.196（极差 0.128） | 一致 |
| 最终代际 | `evidence_final_baseline_guard/summary.json` `lio_gt_delta` 0.116/0.045/0.097、`effect_mean` 417.8333、`res_mean` 0.019733、基线 420.1333/0.0178 | 一致 |
| 跨算法 | `/home/jack/ros1-slam-archive/super_lio_minimal_2026-12-09/evidence/CROSS_LIO_COMPARE.md`：Super-LIO 0.753 / GT 0.727 / FAST-LIO 484.200 | 一致 |
| LIO_CAUSE | `LIO_CAUSE.md` §0/A3：`0 / 1,782,894`、四锚点末端 218.5 m、25.863 s（turn 25.068 s） | 一致 |
| 矩阵 §7/§10–§25 | 1.186/0.645；0.1182/0.1398/0.1515；113.2/148.7/199.7；0.1213；0.0021/15.8/24.5；−13.6%；−11%；约 20%；T-64 run3 1.697 m | 一致 |

### 发现

- **N1（成立，blocking）**：§5 第 1 条与 §6 表把「299 帧」挂在 `evidence_extrinsic_fix/` 单跑基线上，证据不支持——该跑 `run_summary.json` 为 `mapping_lines=430`、`too_few_points=0`，stageA `samples=253`，`capture/odom.jsonl` 309 行；「299 帧」实为 `evidence_offline_bag` 回放 R2/R4 的 odom 帧数（其 README 表 `odom 299`）。建议改为「430 mapping 行（samples=253）、0 Too few」。
- **N2（部分成立，非阻断）**：§2「早期判读…15.977 s…dz 95–99%」把 T-17 初版（15.977 s、dz 95%）与 §0 补采（16.671 s、dz 99.4%）压成一句；两读数均在 `LIO_CAUSE.md`，但 99.4% 对应 16.671 s，不是 15.977 s。
- **N3（部分成立，非阻断）**：§7「bag 缺实跑开头（首云 15.569 不在包内）」——15.569 是实跑首帧（odom），bag 首云为 15.692（`evidence_offline_bag/README.md`）；「缺实跑开头」结论正确，措辞宜改「实跑首帧」。
- **N4（部分成立，非阻断）**：§7「输入/外参被污染」易读作输入数据被污染，与 §2/§3（raw `0/1,782,894`、输入契约可用）冲突；实际只有外参未定义，建议改「外参未定义」。
- **N5（部分成立，非阻断）**：§2「LIO 末端 109/134 m（矩阵 §6）」——矩阵 §6 只写「开阔场景仍 9.73/10.09%」，109.068/134.160 出自 `evidence_flypoint_open/OPEN_SCENE.md`；数值可溯，引用节号不全。

### 结论

**`L1 FAIL`**。Blocking：**N1**（§5/§6「299 帧」与 `evidence_extrinsic_fix/` 证据不符）。其余第 1/3/4/5/6 项 PASS；N2–N5 为非阻断措辞/引用问题。修 N1（改写两处帧数）后可复审。

### 边界

除本节外未改任何文件；不改历史证据与既有判定；未 push。

## 附：独立 L1 复核记录（round 2，qoder-L1 独立子会话）

- 被审卡/提交：`T-20261210-04` / `a85d3558110301a473804e6d52bdeb1b1f413863`（12 位 `a85d35581103`）；父提交 `f5009891`（round1 被审版本）。
- 复核日期：2026-12-10；方式：只读核对＋独立抽核源值（不采信施工者总结）；未跑仿真；未 push。
- 环境读数：`git rev-list --count origin/main..main`=79（round1 记录 78＋本轮订正 1）；`git status --porcelain` 仅既有 `M …/evidence_scan_obs/run8_diag/scan.log`、`D ws/.gitkeep`（均未入本轮提交）。

### 逐项结果

| # | 项 | 结果 | 证据命令/读数 |
| --- | --- | --- | --- |
| 1 | N1 已修 | PASS | `grep -n "299 帧"` 仅命中 `:89`（§4 offline_bag 回放，正确；README 行 76–78 R4 行=299 odom 帧/0 Too few/under 1.261/loop 0.715）与 round1 附录 `:180/:191/:201/:209`（历史记录）；§5（`:97`）与 §6（`:111`）均为「430 mapping 行（samples=253、odom 309 行）」，独立核源：`evidence_extrinsic_fix/run_summary.json:61-62` `mapping_lines=430`/`too_few_points=0`、`roslogs/stageA.txt:5` `samples=253`、`capture/odom.jsonl`=309 行。`git show a85d3558` 各 hunk 与 N1–N5 一一对应（N1×2；N2 15.977/16.671 分写；N3 实跑首帧 15.569/bag 首云 15.692；N4「外参未定义（输入数据未被污染）」；N5 补 `evidence_flypoint_open/OPEN_SCENE.md` 引用） |
| 2 | 订正未引入新错 | PASS | `git diff f5009891..a85d3558` 共 5 hunk：4 个内容 hunk 恰含上述 6 处订正、第 5 hunk 仅新增 round1 附录＋文件末尾换行，无其它改动；新写数值独立回源一致（`LIO_CAUSE.md:53` 15.977 s/0.169 m/dz 95%、`:33` 16.671 s/dz 99.4%、`:35-37` 25.863 s/turn 25.068 s；`evidence_offline_bag/README.md:112`；`OPEN_SCENE.md:15-16` 109.068/134.160） |
| 3 | 抽核 3 处源值 | PASS | ① `evidence_turn_bag/run1/roslogs/stageA.txt:5` `lio_loop=112.216`、`:6` `fly_ratio=0.1463`；② `evidence_final_baseline_guard/summary.json` per_run effect 415.2/413.3/425.0，`fleet.effect_mean=417.8333`，复算 (415.2+413.3+425.0)/3=1253.5/3=417.8333；③ `evidence_under_locked/summary.json` min 1.610749/max 2.434317/`range=0.823568`，复算 2.434317−1.610749=0.823568 精确一致 |
| 4 | 边界未变 | PASS | §1 边界四条齐全（`:21-29`）；外参归因仍为「主因之一、单跑比较未做严格单变量隔离」（§1 边界 1、§6 末段 `:117-120`，diff 未触及）；无越界表述 |
| 5 | 卫生 | PASS | `git status --porcelain` 仅既有两项（scan.log / ws/.gitkeep）；`git rev-list --count origin/main..main`=79；`git show --name-only a85d3558` 仅笔记 1 个 .md（无代码/launch/yaml） |
| 6 | 反证 | PASS | f5009891 版本确有缺陷（`:96` §5/`:110` §6「299 帧」），与 round1 附录 N1 记录一致；a85d3558 版 §5/§6 已无该缺陷 ⇒ 历史记录与现状不矛盾（附录「修 N1 后可复审」已兑现） |

### 发现

- **N1（成立，已修）**：两处「299 帧」均改为「430 mapping 行（samples=253、odom 309 行）」，已按上表独立回源验证。
- **N2–N5（部分成立，订正成立）**：均已按 round1 建议改写/补引，新措辞经源值抽核无新错。
- **本轮新发现**：无阻断项。观察一条（非阻断）：round1 附录未存在于 f5009891（其文件止于附时间线），系随本轮订正提交一并入仓，故「原样保留」无独立已提交快照可逐字节比对；附录内容与任务背景所述 round1 报告（FAIL/N1 blocking/78 次未推送/被审 `f50098914653`）一致，无矛盾。

### 结论

**`L1 PASS`**。N1 已修并回源；订正范围与 N1–N5 一一对应、未引入新错；三处独立抽核源值一致；边界与卫生维持；无 blocking。

### 边界

除本节（追加于文件末尾）外未改任何文件；未跑仿真；未改历史证据与既有判定；未 commit、未 push。