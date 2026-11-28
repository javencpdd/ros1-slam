# A5 首次真实运动取证（2026-11-29）

## 结论
本专题此前所有 A5 运行都是 `/cmd_vel` 恒零。本次首次取到**非零速度与真实位移**：

| 指标 | 读数 |
|---|---|
| 非零速度帧（12 s 窗口，>1e-3） | **10** |
| 最大线速度 | **0.504 m/s** |
| GT 实际位移 | **0.042 m** |
| 当时 local reason | `E_LOCAL_NO_TASK_IDENTITY`（新的门，非运动失败） |

## 打通这段链路依次修掉的四个阻断
1. `global.start` 无人发布 → 新增 `v8.fw.start_relay`（`11906f64`），且必须 `latch=True`（`0bb1e376`）
2. `E_LOCAL_CLEARANCE`：`safe_ceiling` 用几何容差重判"我站在哪张面"，地面被当成头顶天花板
   → 面归属改用关联结果（`6ad60c76`）
3. `E_LOCAL_CHECKER`：首点 z 差 0.76 mm → 首点感知的两段校验（`1a9eb207`）
4. `hold / tail_pending`：`_support_contains_segment` 用几何容差判段端点
   → observed→pose 与 pose→tail_end 改用 `support_assoc_tol_m`（`e382654e`）

四处的共同点：**"点/段属于哪张面"是关联问题，不是几何安全问题**，
一路都用 `support_tol_m`（1e-6）判，导致估计噪声 0.76 mm 就把整条链路锁死。
碰撞、净空、制动、到达判据全程未放宽。

## 环境与复现
```
清 /v8 节点 → SKIP_PROBE=1 NO_GOAL=1 EXPECT_NODES=10 GRAPH=graph_3d_m2_lio_bt.yaml bash scripts/verify/p4_nav_hdl.sh
→ python3 scripts/verify/bt_goal_once.py --x 6.5 --y 2.6
```
隔离模式必须：`m2_gazebo.launch gt_odom_frame:=gt_odom gt_base_frame:=gt_base`
+ `m2_mapping.launch map_spawn_x:=5.2 map_spawn_y:=2.45 isolate_gt:=true`

## 未完成
- `E_LOCAL_NO_TASK_IDENTITY`：BT 的 task identity（goal_seq/mission）未传到 local，
  需查 `/v8/bt/goal_meta` 与 local 的 identity 校验接口
- A5 四例的完整判据（到达误差、障碍安全、定位失效停车、取消/重放）尚未逐项取证
