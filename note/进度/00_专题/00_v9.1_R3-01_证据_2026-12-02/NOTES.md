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
