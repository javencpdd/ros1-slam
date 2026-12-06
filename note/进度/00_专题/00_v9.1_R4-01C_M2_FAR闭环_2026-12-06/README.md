# R4-01C M2 3D 导航闭环四工况 · 证据索引（T-20261206-13）

> 2026-12-06 起。正式产物 = 仓库源码 + `scripts/build/target_workspace.py` x86_sim 构建 + `scripts/verify/m2_loop_runner.sh` 运行。
> 本目录只放文档与证据索引；原始运行记录按 §4 的持久位置引用，压缩件随本目录提交。

## 1. 产物标识（复现入口）

| 项 | 值 |
|---|---|
| 被审仓库提交 | 见 bridge done 绑定提交（本目录与源码同提交） |
| 目标/ABI | `x86_sim` / `linux-amd64-noetic` |
| 构建键 | `workspaces/navigation/x86_sim/linux-amd64-noetic/eb60a068c394a2566e811768a440e4b564b7b5f1b9a345317a8d04af2e440fdc`（install.ready identity 37811d01…） |
| 构建镜像 | `ros1-slam:noetic-sim-builder`（环境摘要 SHA-256 见构建命令记录） |
| BT 树 | `navigation/platform/nav_bt/trees/navigate_with_planner.xml`，WaitArrival 0.05（运行时从 `$NAV_INSTALL_PREFIX/share/nav_bt/trees/` 加载，运行器/ L1 以 live bt_console cmdline 复核） |
| Faster-LIO | `ws/src/10_slam/faster_lio`（C16 curvature=0 补丁）+ `ws/src/70_bringup/lite3_bringup/config/faster_lio_sim_c16.yaml`（acc_cov 300） |
| 局部规划 | `navigation/algorithms/planning/local/spatial/local_native`（末点刷新）+ `fixtures/configs/local_native_app_mapped_m2_r401c.yaml`（assoc 0.01 / 投影窗 0.25 / goal_tol 0.005） |
| 运行图 | `navigation/platform/nav_platform/framework/fixtures/graphs/graph_3d_m2_lio_est_far_r401c.yaml`（plan_ref_z −0.05） |
| App | `navigation/platform/nav_platform/framework/fixtures/apps/m2_far_est_r401c.yaml` |
| 任务 | `data/maps/generated/m2_far_est_v1_task.json`（start 5.2,2.45；goal 3.9,2.45；tol 0.15） |
| 场景/世界 | `subprojects/simulation/ws/src/lite3_gazebo_sim/worlds/m1_world.world`（含 `feature_corridor_xwall` x=2.6） |
| 传感器 | GPU 射线 720×32（运行器从正式安装 URDF 生成 gpu_ray 载荷）+ `m2_gpu3d_cloud.py --h 720` → `/rslidar_points` |
| 运行器 | `scripts/verify/m2_loop_runner.sh` + `scripts/verify/m2_loop_case.py` |

### 1.1 支撑关联与到达判据（分别记录）
- 支撑关联容差：**M2 已批准 0.01 m**（正式配置保持）；lab 曾用 0.15 m，仅历史试验记录，不入正式产物。
- 任务终点到达判据：**GT 实测平面误差 ≤ 0.15 m**（外部评价），与局部 `goal_tolerance_m 0.005`（LIO 系收敛）是两件事。
- 观测到的修正：LIO z 漂移经 `plan_ref_z −0.05` + `contact_projection_max_m 0.25` 治理后，位姿 z 稳定落在支撑投影窗内。

## 2. 判据（正式判决器 m2_loop_case.py）

- **正常**：BT 对同一任务 `reached` + GT 末态平面 ≤0.15 + 实际停稳（末 1 s 位移 0、GT v=0、末 `/cmd_vel`=0）。
- **动态障碍**：真实障碍输入（`/v8/local/obstacles` 实帧）+ 触发时在运动 + 停车或绕行 + **零穿透**（GT 中心不进入箱体）。
- **定位失效**：运动中 kill 唯一定位发布源 → **1 s 内速度归零** → **持续停稳 5 s** → 恢复后 **10 s 内旧任务不复动** + 撤权（Safety HOLD）。
- **取消**：ACK + 撤权/命令抑制 + 停稳 + 旧任务重放被拒 + 重放后不复动 + **合法新任务可启动**。
- 横切：非零 `/cmd_vel` 仅出现在 Safety ACTIVE；GT 仅用于评价；EST 驱动导航。

## 3. 结果（2026-12-06 复跑，正式安装产物 + 正式运行器）

| 工况 | 运行目录 | 结果 | 读数 |
|---|---|---|---|
| 正常（三次独立启动） | `evidence_runs/normal_r1`、`evidence_runs/repeatability/normal_r1..2` | **3/3 PASS** | GT 终点 0.0286 / 0.0085 / 0.0005 m；每跑 BT reached、末 1 s 位移 0、GT v=0、末 cmd 0、非零命令仅 ACTIVE |
| 动态障碍 | `evidence_runs/obstacle_r1` | **PASS** | 箱体 m2_dyn_1 81 帧（sim12.162 运动中被触发）；停车（末距 1.0227 m）；零穿透（0 样本进入箱体，中心-箱最近 0.2194 m）；清障后零复动 |
| 定位失效 | `evidence_runs/locloss_r1` | **PASS** | kill sim13.764 → 停稳 14.043（0.28 s ≤1 s）；HOLD 撤权；停稳 5 s 位移 ≤1 cm；LIO 重启 16.218；恢复后 10 s 零复动；末 cmd 0 |
| 取消 | `evidence_runs/cancel_r1` | **PASS** | ACK cancelled；Safety stop_revoked；停稳；旧任务重放被拒且复动 0.000 m（撤销证据）；合法新任务 mission 9 启动并移动 0.545 m；非零命令仅 ACTIVE |

### 3.1 失败尝试（保留）
- 冷容器首跑落稳超时（GZ_SETTLE_TIMEOUT）→ 放宽落稳/就绪窗口后复跑；
- 运行目录复用致 runner trace 目录已存在崩溃 → 每例先清目录；
- 取消新任务窗口过短/与重放窗口重叠 → 事件驱动 + 按新任务时刻分窗；
- 一次起步阶段 Safety `output` 看门狗瞬态撤权（0.2 s tick 饿死）→ 复跑通过；已修复 enable 服务路径使 HOLD 可恢复，避免锁死。

## 4. 原始记录持久位置

- 运行输出：本目录 `evidence_runs/<case>_rN/raw.jsonl`（全量话题 JSONL）、`result.json`（正式判决）、触发事件、runner/gz/map 日志。
- 仓库内以 gzip 压缩件随本目录提交（放不进 git 的大文件不删、仅压缩）；校验：`gunzip -c <file>.jsonl.gz | sha256sum` 与索引登记一致。

## 4.1 C4 运动中取消增量（2026-12-07，T-20261207-05）

- 产物不变（同 build key `eb60a068…`）；判决器收紧为 13 项：局部 ACK 时延（实测 **0.038 s** ≤2 s）、ACK 后 ≤1 s 归零（停稳 12.357 vs ACK 12.377 同帧级）、持续停稳 5 s、ACK 起 **10 s 零非零 /cmd_vel（201 采样、0 非零）**、观察窗内**新时间戳**重放旧任务（13.689 s、mission 2、零位移）、**窗满后**（23.937 ≥ 取消+10 s）同坐标合法新任务（mission 9 起重试）**重新起步 0.4685 m**；缺重放事件/缺 ACK/采样窗不足判负。
- 证据：`evidence_c4/cancel_r1/`（raw.jsonl.gz、result.json、cancel_events.jsonl、new_task.json、new_task_watch.json、日志）。
- 起步 watchdog 瞬态沿用留档与限次重试/安全门限（原 R4-01C 记录保留于 `evidence_runs/cancel_r1` 各轮）。

### 4.2 C4 独立 L1 复跑（绑定 `0f48166a`）

- 报告：`L1_REPORT_C4_0f48166a.md`，结论 **PASS（含一次规程内重试，两轮均入档）**；判据失败闭合在首轮 raw 上突变实测（删重放事件/删 ACK/截断 +8 s 均判负）。
- 第 1 轮 FAIL 11/13：`zero_cmd_10s_after_ack`（ACK+40 ms 单帧 ZOH 尾随命令 vx=0.4685）+ `new_task_accepted`（看门狗瞬态致 `E_SAFETY_NO_PERMIT`，新任务仅 0.1464 m）；属已登记起步瞬态类。
- 第 2 轮 PASS 13/13：ACK 0.063 s、停稳同帧、5 s 位移 0.0、10 s 窗 **201 采样 / 0 非零**、窗内重放新时间戳 16.352（mission 2、位移 0.0）、窗后新任务 26.795（cancel+11.843）起步 **0.3774 m**、末 cmd 0。
- 第二轮产物按 L1 建议补入：`evidence_c4/cancel_r1_attempt2/`（raw.jsonl.gz、result.json、cancel_events.jsonl、new_task.json、new_task_watch.json）。

## 5. 独立 L1（绑定被审提交）

- 被审提交：`02f68569`（正式产物与运行器；本轮产物前缀 build key `eb60a068…`）。
- 独立 L1 报告：`L1_REPORT_02f68569.md`（同目录）。复核结论 **PASS**：锁 7/7 MATCH；已提交正常 3/3 独立重算一致（0.0286/0.0085/0.0005 m）；fresh 四例 normal 0.0173 / obstacle 零穿透 0.1922 m / cancel ACK+stop_revoked+重放 0.0+新任务 0.4093 m（按规程重试一次，第一次遇看门狗瞬态，已记录）/ locloss 0.27 s 归零+5 s 持续+10 s 零复动。
- 已知风险：Safety `output` 看门狗 0.2 s 在载荷抖动时可能瞬态撤权；enable 服务修复后可在新目标时恢复（L1 已记录）。

## 6. 失败尝试（保留）

- （复跑后按轮次登记：无效起步、判据不满足、环境故障等，均保留原始记录指针。）