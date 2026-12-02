# R3-01 全局规划 · 切片 1 证据（2026-12-02）

> 任务 `T-20261202-03`；基线 `64d6aeda`（R3-03 收口后）。本切片只记录已实测读数；R3-01 未收口。

## 1. S1 普查：FAR 平面化落点

| 位置 | 现状 |
|---|---|
| `far_node.py:296` | `self.path_z`（状态） |
| `far_node.py:653-656` | `_frame` 把 start/goal 的 z 同时改成 `path_z` |
| `far_node.py:722-723` | 路径点全部改成 `path_z` |
| `far_node.py:809-810` | `~path_z` 参数默认 None |
| `graph_3d_m2_lio_est_far.yaml:76` | 唯一装配点：`path_z: 0.0`（R2 临时适配） |

## 2. 本切片改造

1. 装配改为 `path_z_mode: none`（退出临时平面化）。
2. `far_node` 增加显式模式：
   - `~path_z_mode: none`（默认）→ 即使配了 `path_z` 也不平面化；
   - `~path_z_mode: fixed` → 保持旧行为（平面化到 `path_z`）；
   - 其他值 → `E_FAR_PATH_Z_MODE` 拒绝启动。
3. `status` 的 ok 帧新增 `path_z_mode`，运行可直接看出是否仍在平面化。

## 3. 测试

| 套件 | 结果 |
|---|---|
| `planner/tests/test_far_node.py` | **22 OK**（新增 2 例：path_z 未设时任务帧保留真实 z；fixed 才平面化） |
| framework 全量 | **493 OK**，rc=0（`framework_full.txt`） |

## 4. 未完成（R3-01 不收口）

1. 多层/斜坡 A* 真实路线（同 XY 异层、斜坡）未跑。
2. Route 与 WaypointStream 生命周期/取消/序列未见 nova 原生实现，仍走 FAR 适配。
3. 2D GlobalPlanner/Navfn/Costmap 独立宿主未落地。
4. 正式 L1 未送审。

## 5. 实采坡道融合与正式 A*（2026-12-03，L2-01 后）

**采集**（`ramp_capture_manifest.json`，4 个位姿，各 10 帧，共 516197 点）：

| spawn | map<-rslidar | PCD |
|---|---|---|
| (-5.0,0,0.6) | t=(-5.000,0,0.450), rpy=(0,15.00,0) | `ramp_multi_x50.pcd` |
| (-4.0,0,0.7) | t=(-4.099,0,0.564), rpy=(0,4.99,0) | `ramp_multi_x40.pcd` |
| (-2.6,0,0.9) | t=(-2.704,0,0.810), rpy=(0,5.01,0) | `ramp_scan10_multi.pcd` |
| (-1.0,0,1.0) | t=(-1.102,0,1.093), rpy=(0,5.01,0) | `ramp_multi_x10.pcd` |

- 各 `map<-rslidar` 平移与 spawn 一致 ⇒ LIO 的 map 原点=world 原点，可直接融合；不是"各自独立 map 拼贴"。
- PCD 不入库（14 MB），只登记 sha256 与采集参数。

**融合分带**（`build_layered_support.py --mode band`）：

- 每 XY 格取最低点（避免墙/天花板当支撑），沿 x 0.35 m 分带，带内 z 取中位数。
- 只连**实际相邻**（footprint gap ≤0.15 m）的带；2.1 m 空洞的 b01 不再与 b08 硬连。
- 只保留最大连通块：`b05..b19`，x∈[-4.3,1.0]，z 0.107→0.729。

**A\* 正控**（`ramp_band_route.json`）：

- `b05(-4.05,-0.35,0.107) → b19(0.85,-1.75,0.729)`，52 点、14 次转层、高差 **0.621 m**。
- 每点 z 等于所属带 `z_reference`，且落在该带真实 cells 内；路径不经过坡下 ground。

**负控**（`ramp_band_negatives.json`）：

| 用例 | 结果 |
|---|---|
| start_z=0.50（跨层） | `E_PLAN_GOAL_INVALID` |
| goal_z=0.60（错目标层） | `E_PLAN_GOAL_INVALID` |
| 起点在 cells 外 | `E_PLAN_GOAL_INVALID` |
| start_z=0.15（0.10 m 容差内） | 合法吸附 `b05`（既有容差，非放宽） |

**边界**：坡底 x<-4.3、坡顶 x>1.0 仍未覆盖；本图登记为 `ramp_scan10 v2`（label 注明），不冒充全坡。

## 6. B2：FAR 目标层定位与能力边界（2026-12-03）

**源码结论**

- 适配器不丢 z：`_frame` 用 `_xyz(waypoint)` 真实 z；`path_z_mode=none` 下不做平面化。
- FAR 原生按点云连通性给航点（`/way_point` 的 z 由算法地形决定），**没有"指定目标层"接口**。
- 因此 `goal z=0.513317 → 实收 0.1163` 不是适配器压平，而是 FAR 能力边界；`E_FAR_CANCEL_UNACKED/E_FAR_TERRAIN` 属算法侧失效，不能以消息连通判 PASS。

**适配器改动（不伪造能力）**

| 项 | 说明 |
|---|---|
| `~goal_layer_tol_m`（默认 0.10） | 目标层判据阈值 |
| `status.goal_layer_matched` | `True/False/None`（无目标时不冒充） |
| `status.goal_z` / `status.waypoint_z` | 如实记录两端高度 |
| 测试 | `test_02d_goal_layer_mismatch_is_reported_not_hidden`；planner 23 OK |

**能力边界**：FAR 不支持"指定目标层"的跨层场景时应由 Assembly 拒绝该组合；本轮只加判据与状态，不改 Assembly 选择逻辑（留待 C 项/装配校验）。
