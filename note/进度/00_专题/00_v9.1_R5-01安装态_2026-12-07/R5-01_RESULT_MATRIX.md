# R5-01 结果矩阵（安装态，2026-12-08）

> 最新更新时间：2026-12-08

- 任务：`T-20261208-02`（终版汇总）；前置 T-69/T-70/T-71/T-20261208-01。
- **被审实现提交**：`b638d61a985a6efc3668af940f2143528cc01dac`；本文档提交时 HEAD
  `4573151a`（仅 SCAN L1 文档）。
- **安装代际**：`10644a56558e95810172590200be98b96b1d475de985c7f147eb6930fd812678`
  （identity `e7662526…`；由 83f2518e/b638d61a 正式重建，symlinks=0）。
- 早期代表/M2 证据绑定 `23f4d62a…`（identity `cb0afd77…`）；两代差异为 SCAN
  `70_scan.launch` 默认值与其 `scan_advanced_param_base.xml` 资源，矩阵已在 10644a56 复跑。
- 证据根：`evidence_install/`、`evidence_build/`、`evidence_matrix_final/`、
  `evidence_matrix_final2/`、`evidence_gate_head/`、`evidence_runtime{2,3b,3c}/`、
  `evidence_scan/`、`evidence_stagea/`、`evidence_hdl_install/`、`evidence_hdl_probe/`、
  `evidence_scan_cancel/`、
  `evidence_flypoint/`、`evidence_flypoint_open/`、`evidence_flypoint_raw/`、
  `evidence_scan_obs/`、`evidence_pose/`、`evidence_g5/`、`evidence_p4_probe/`、`evidence_p4_install/`。

## 1. 12 计划安装态矩阵（`evidence_matrix_final2/`）

| 计划 | verdict | PASS | FAIL | NOT_RUN | 套件 |
| --- | --- | --- | --- | --- | --- |
| mapping | PASS | 9 | 0 | 0 | 9 |
| localization | PASS | 7 | 0 | 0 | 7 |
| global_planning | PASS | 6 | 0 | 0 | 6 |
| local_planning | FAIL | 4 | 2 | 0 | 6 |
| tracking | PASS | 1 | 0 | 0 | 1 |
| perception | PASS | 1 | 0 | 0 | 1 |
| terrain | PASS | 1 | 0 | 0 | 1 |
| traversability | PASS | 1 | 0 | 0 | 1 |
| navigation | PASS | 5 | 0 | 0 | 5 |
| safety | PASS | 15 | 0 | 0 | 15 |
| integration | INVALID | 7 | 0 | 1 | 8 |
| map_views | INVALID | 0 | 0 | 1 | 1 |
| **合计** | — | **57** | **2** | **2** | **61** |

- 全部 spec 为 `install_full`，prefix 指 10644a56 install；59 份套件 import 日志
  `outside=[]`、`source_business=[]`（业务代码全落安装树）。
- 对照源矩阵 **58/2/1**：唯一差异 `integration.build_entrypoints` 为源码 build 入口
  套件，安装场景 NOT_RUN；`map_views.views` 两侧同为 R3-03 NOT_RUN。
- 登记红（`evidence_matrix_final2/local_planning.out`；明细见
  `evidence_matrix_final/red_verbose.out`，后者为 15:10 代际记录，其 `pose_mux` 旧文案
  以 final2 为准）：`local.execution_known_red` 27 tests、**3 ERROR**
  （E_LOCAL_SUPPORT；原 6 FAIL 未复现，成分漂移）；`local.pose_mux` **82 tests OK**
  但 known_red 恒记 FAIL；`map_views` 未跑，原因 R3-03。

## 2. 代表加载与无源码（`evidence_install/`）

- 平台 install-only 冒烟 A–F 6/6；定位 `pose_contract`、局部规划 `local.contracts`
  PASS；`outside/source_business` 全空。
- 无源码探针：15 个 ROS 包落 install；CSV sha256 `aa486c66…`；`nav_platform`、
  `map_service`、`navigation_localization`、`support_map`、`local_native` 全落 install。
- lite3：I-5 代际 `2f3932ad…` 按 x86_64 构建目标登记；**ARM 实载 NOT_RUN**。

## 3. 运行级（M2 安装产物）

| 工况 | 结果 | 关键读数 | 证据 |
| --- | --- | --- | --- |
| normal | **PASS** | 终点 0.0061 m（tol 0.15）、停稳、cmd 0 | `evidence_runtime2/normal_r1` |
| obstacle | **PASS** | 真实障碍 81 帧、零穿透、清障后 0 位移 | `.../obstacle_r1` |
| cancel | **PASS** | ACK 0.061 s、200 采样 0 非零、新任务 0.4418 m | `.../cancel_r1` |
| locloss | **PASS** | 1 s 归零、5 s 持续零、恢复 10 s 不复动 | `.../locloss_r1` |

- 安装树派生复跑：normal 0.0192 m（3b）、cancel ACK 0.061 s / 202 采样 0 非零（3c），
  `runtime_identity.txt` 显示 app_runner/launch/各节点均 install。
- 中间轮 `evidence_runtime3b/cancel_r1` 首跑 **FAIL**（`cancel_ack=false`，残留进程干扰）；
  清理后 3c 复跑 PASS，失败记录保留不改，最终读数以 3c 为准。
- P4：`p4_judge` 在历史完整根实跑 **1 PASS / 3 未通过**（rc=1），仅证明判定器入口。
  **安装态 P4 HDL 组合 NOT_RUN**；M2 四工况覆盖同类正常/障碍/定位失效/取消判据。

## 4. SCAN 安装态（`evidence_scan/`，代际 10644a56）

- 资源修复：`advanced_param.xml` 逐字节副本随 `lite3_scan` 安装；安装态展开
  **8/8 PASS**。
- 实载：三工况 Gazebo 均从 install 加载扫描 CSV；节点 7/7。
- 工况：正常 **FAIL**（重规划段持续漂移、dist_end 3872.659）、取消 **FAIL**
  （无 ACK、停后位移 0.4983 m）、定位失效 **PASS**（3.572 s 归零/0 m）、
  障碍 **NOT_RUN**（未证注入进入栅格）。
- 登记缺口：SCAN 里程计/规划发散、无取消 ACK 消费者、障碍输入未证、
  plan_manage 无 install 规则（launch 仍未随装）、`scan_bt_bridge` 无 cancel 分支。

## 5. 最终门禁

- `dev.py gate`：11 件，非零 2 件 → **ISO(rc=1)** 在册已知态、**VCC(rc=6)** 在册基线；
  其余 9 件 rc=0。
  - 初跑：`evidence_matrix_final/dev_gate.out`，2026-12-07 15:10，代际 23f4d62a。
  - HEAD 复跑（b638d61a 触及 `syn_face` 内脚本后）：`evidence_gate_head/dev_gate_head.out`，
    2026-12-07 17:17，提交 0d61f617，读数同（PYST 69 件全过）；首跑 PYST rc=123 为
    只读挂载下 `py_compile` 写缓存失败，非语法失败，处置见同目录 `README.md`。
- `gate_chain`：同读数（`evidence_matrix_final/gate_chain.out`）。
- `p4_judge`：历史根 rc=1（见 §3），安装态未跑。

## 6. 出口判定与阻塞

**R5-01 未达正式出口。** 已完成安装态矩阵、代表加载、M2 四工况、SCAN 安装资源与
三工况取证，以及 Stage A 安装态实跑（接线 PASS、验收 FAIL）；下列项仍缺证据或裁决：

| 项 | 状态 | 阻塞 / 责任 / 退出条件 |
| --- | --- | --- |
| P4 HDL 组合 | NOT_RUN（链通、回归前置未对齐） | `/hdl_odom` 约 10 Hz、零加载/spawn 错误（`evidence_p4_probe`）；P4 安装态两跑 `place` 的 est_gt 偏 **11.829/31.951 m**；对齐探针显示 HDL 初值 t+3 接近 (3.43,2.25)、t+10/-49 m、t+20/-382 m 发散 ⇒ 阻塞为 **HDL 仿真定位发散**（同 LIO 族）+ `hdl_gate` 缺失（`evidence_p4_install/P4_INSTALL_ATTEMPT.md`）；退出：HDL 定位稳定且 gate 可注入后跑四工况 |
| Stage A | FAIL（安装接线 PASS） | 两轮 10/11：A0–A③ 全过，A④ 飞点 2.23%/10.23%；LIO 相对位移 14.7/79.4 m。方案 3 开阔场景两跑仍 A④ 9.73%/10.09%、LIO 109/134 m ⇒ 场景几何排除；pose 相对误差 **0.15 m 首达 15.977 s（out，dz +0.161 为主）**、1 m 于 22.374 s、5 m 于 33.473 s，末端 173.925 m 且非单调；IMU/扫描均为仿真域，扫描相对 `/clock` 滞后 0.146 s（<1 s 自同步门）；raw 传感器系 B 判读已撤回（`evidence_pose/POSE_TIMESTAMP.md`，代际 `ee805c11…`）；责任算法线；退出＝A④<1% 可重复后同代际复跑 |
| G5 | PASS（活动消费链） | 安装包 `nav_platform/nav_maps` 解析 `v8_m1_hdl@2`，注册/实物 sha `f0cfe4a9…` 一致、task map 同版；全表 9/11 OK，`v8_m1_hdl@1`、`ramp_scan10@2` 为未消费历史偏差，登记数据债不擅改（`evidence_g5/G5_MAP_CONSUMPTION.md`） |
| 独立多层（two_floor） | NOT_RUN | 场景执行器未接 install 产品 |
| SCAN 正常 | FAIL（登记缺口） | 里程计/规划发散；修复属 SCAN 行为决策 |
| SCAN 取消 | 接线 PASS；运动取消 FAIL | warmup 两跑 ACK `1:cancelled`，still_disp **0.5097/0.015 m**（判据 0.01）；cancel1 静止仅证接线，cancel2/3 INVALID；见 `evidence_scan_cancel/SCAN_CANCEL.md` |
| SCAN 障碍 | INVALID（安装态两跑） | 注入箱未被 `/grid_map/occupancy` 看见（0.6/0.4 分数：1/0 点 <20）；首规 120 点、还原成功、世界/PCD 未变。见 `SCAN_OBSTACLE_INSTALL.md`；阻塞 SCAN 栅格可见性/刷新链；退出：同点回读 ≥20 点后再判 |
| FAR 跨层 / Safety 最终授权 / OPN-03 在线 CAP | 待裁/授权 | 按原登记分项，不阻塞其余安装态验证 |

- 因此不接续 R5-02 技术债终审；后继工作包为 R5-01 运行门禁补齐（P4 HDL、Stage A/G5、
  多层场景）与 SCAN 缺口裁决。