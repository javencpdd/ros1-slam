# R3-02 局部规划与跟踪 · 证据（2026-12-03）

## 1. 基线：local_planner 242 项 / 7 FAIL / 3 ERROR

原件：`local_planner_242.txt`（`Ran 242 tests in 12.809s`、`FAILED (failures=7, errors=3)`）。

| # | 用例 | 类型 | 根因类 |
|---|---|---|---|
| 1 | `test_continuous_feedback_replans_only_after_segment_completion` | ERROR | A 起点 z 关联 |
| 2 | `test_delayed_feedback_terminal_controller_settles_with_replan` | ERROR | A |
| 3 | `test_jittered_transport_completes_without_crossing_contact` | ERROR | A |
| 4 | `test_r3_actual_feedback_cannot_complete_in_removed_ground_cell` | FAIL | A |
| 5 | `test_r3_far_overshoot_and_wrong_layer_hold_are_safe_refusals` | FAIL | A |
| 6 | `test_r3_late_stop_and_delayed_feedback_settle_before_next_plan` | FAIL | A |
| 7 | `test_r3_micro_correction_keeps_original_collision_and_lease_guards` | FAIL | A |
| 8 | `test_r6_transfer_overshoot_continues_without_certifying_completion` | FAIL | A |
| 9 | `test_mid_step_catchup_keeps_real_segment_trackable_without_support_snap` | FAIL | A |
| 10 | `test_slightly_off_target_is_docked_not_completed` | FAIL | A（复现后确认同源） |

## 2. 根因 A（9/10）：起点 z 关联窗 = 几何容差 1e-6

**复现**（`zdrift_probe.json`，`scripts/verify/r3_02_zdrift_probe.py --scenario step`）：

```
tick 0 : x=-0.3942  z=0.001455  vz=0.145521   ← 跟踪器给出上台阶的 z 速度
tick 10: z=0.007276 → E_LOCAL_SUPPORT
         start requires a matching z support | z=0.0073 z_tol=1e-06 候选=0 歧义=False 地图=1
```

**机理**

- `local_native.Config.support_assoc_tol_m` 默认 `1e-6`，与几何容差 `support_tol_m` 同值；
- `resolve(start, 'start')` 要求起点 z 与某一层 `z_reference` 之差 ≤ 该窗；
- 台阶/斜坡过渡时，机体 z 落在两层之间（本例下层 0、上层 0.15，实测 0.0073），**两层都不在 1e-6 内** ⇒ 拒绝。

**为什么不是"随便放宽"**

- 0.10 是 `support` 规划的关联窗、0.01 是 2026-11-27 特批的 `support_assoc_tol_m`（仅限指定装配）；两者都不能在本包被扩大或改成默认。
- 但这 9 项红测的真实含义是：**"估计位姿的高度"不等于"支撑接触高度"**，与 R3-01 已修的 `start_relay` 是同一类基准问题。

**候选处置（需 L2 裁定，本包不擅自改判据）**

| 方案 | 内容 | 影响面 |
|---|---|---|
| A1 | 默认 `support_assoc_tol_m` 仍 1e-6，但 `plan()` 对 **start** 先按"最近的下方支撑"投影并记录 `assoc_projected_m`，超出 0 则要求显式开启 | 产品语义变更，需裁定 |
| A2 | 装配侧显式给 `support_assoc_tol_m`（如 0.02），本包只把 9 项测试改成显式声明而非依赖默认 | 不改产品默认，但等于承认"默认配置下上台阶会拒" |
| A3 | 视作夹具不真实：测试把机体 z 当支撑 z 积分；改为"支撑高度离散"（未上台阶前报下层高度） | 只动测试模型 |

## 3. 根因 B 已被排除：docking 用例同属 A 类

原判"另一类"是看断言得出的（`assertLess(vz,0)` 失败）。实跑该用例的输入后确认同源：

```
plan(layers, (-0.4,0,0) → (0.6,0,0.15))  → 4 段，第二段 z=0.15
pose = (target.x+3.9e-5, 0, target.z+9.66e-6)
track_segment → {velocity:[0,0,0], stop:True, reason:E_LOCAL_SUPPORT}
```

即 `vz=0` 不是"docking 分支被删"，而是**支撑关联先拒了**（9.66e-6 超出 1e-6 窗 10 倍）。故 **10/10 同一根因**。

原始断言原文（备查）：

```
assertLess(out['velocity'][2], 0.) → AssertionError: 0.0 not less than 0.0
```

期望"略微偏离目标时给出向下的对位速度"，实测 `vz=0.0`。与 A 类不同：**不报错、只是不动**。可能原因：docking 分支被某次改动降级为 hold，或该用例依赖的容差/开关已变。需单独查 `track_segment` 的"微调对位"分支。

## 4. 本包已做/未做

- 已做：基线固定（242/7F/3E）、根因 A 复现到 tick 与数值、9+1 分类、两套候选处置。
- 未做：处置本身（等 L2 口径）、根因 B 的代码级定位、R3-02 其余出口（Local Native/TEB/SCAN 独立运行、Trajectory 消费者、候选运动经 Safety、真实运动读数）。

## 5. 建议（提请 L2）

证据表明 `support_assoc_tol_m` 的默认值 `1e-6` 与"位姿是估计值"这一事实不匹配：

| 数据点 | 偏差 | 结果 |
|---|---|---|
| 台阶中段（`zdrift` tick10） | 7.276 mm | `E_LOCAL_SUPPORT` |
| dock 用例 | 9.66 µm | `E_LOCAL_SUPPORT` |

- 2026-11-27 裁决把 `support_tol_m`（几何）与 `support_assoc_tol_m`（起点关联）分离，正是为了让起点可以"近似落层"；但两者默认同值，等于没分离。
- 建议：`support_assoc_tol_m` 默认取 **0.02**（远小于 support 规划的 0.10、到达的 0.25、`min_clearance` 0.05，且能覆盖实测 7.3 mm 与 9.7 µm 两类偏差），并在 status 里记录实际偏差 `assoc_delta_m`。
- 若不准：则 10 项红测按"默认配置下上台阶/微调必拒"登记为已知限制，R3-02 出口降级为"归因完成、处置挂起"。

## 6. 反证：默认值不能单方面改（负结果，已回退）

把 `support_assoc_tol_m` 默认改成 0.02 后实测 **7F/3E → 11F/3E**，新增 5 项红测全部在锁默认值语义：

| 新增红测 | 说明 |
|---|---|
| `test_default_tol_keeps_history` | 断言默认值就是 1e-6 |
| `test_explicit_large_support_tol_emits_note_not_silent_inherit` | 断言不静默继承大容差 |
| `test_outside_support_tolerance_is_still_rejected` | 断言超出窗必拒 |
| `test_overshoot_wrong_height_does_not_certify_target_support` | 同上 |
| `test_cellless_completion_uses_existing_radius_and_vertical_tail` | 依赖严格关联 |

**结论**：`1e-6` 是被测试锁定的受控默认值，改它属判据变更，必须 L2 裁决。已**完整回退**（`git checkout` 两文件），基线恢复 7F/3E。

即使 `support_assoc_tol_m=0.02`，3 项 ERROR 仍存在（`z=0.0218 > 0.02`）——因为夹具的 z 是连续积分、漂移无界，任何固定窗都会被越过。**根因不止"窗太小"，还有"估计位姿是否应被投影到支撑面"这一语义**：真正的解法是选面后投影并记录 `assoc_delta_m`（A1），而非调窗。

因此本项处置只能由 L2 定 A1/A2/A3；在此之前这 10 项保持红，不做数字粉饰。

## 7. 参考类型与 Safety 契约现状（静态核查）

| 项 | 现状 | 位置 |
|---|---|---|
| 四种 `reference_type` | `path / waypoint_stream / trajectory / none` 全枚举并校验 | `local_planner/ros_node.py:41-43,88-89,154-155` |
| 原生参考契约用例 | **16 OK**（`tests.test_native_references`） | `planner/tests/test_native_references.py` |
| Safety 候选两类 kinds | `twist` 与 `trajectory_ref`，非此二值即 `E_SAFETY_FIELD` | `safety/safety_core/contracts.py:163-164` |
| `trajectory_ref` 生产者 | **无**（local 只发 twist）；契约具备、生产未接 | 全局检索仅命中 safety 自身 |
| 7F/3E | 同源、受控默认值，处置待 L2（§5/§6） | — |

**R3-02 剩余出口（本包内可继续，不受 L2 阻塞）**

1. `trajectory_ref` 生产者：让 local 在装配声明时以 `kind=trajectory_ref` 输出候选，并跑一次 Safety 授权链路。
2. TEB / DWA 组件独立运行（`manifest_nav2d_teb.json` / `manifest_nav2d_dwa.json` 存在，需实跑与消费者一致性）。
3. 局部真实运动读数（vx/vy/wz 与轨迹跟踪误差）在 `v8_m1_hdl v2` 上复采。

## 8. A1 受控接触投影（R3-02 L2 裁决后）

**判据未动**：`support_tol_m=1e-6`、`support_assoc_tol_m=1e-6` 默认均未变；0.01 特批范围未动；未新增全局数值阈值。

**机制**（`local_planner/local_native.py`）：

| 项 | 内容 |
|---|---|
| 开关 | `contact_projection_enabled`，**默认 False** ⇒ 与今天行为逐字节一致 |
| 窗口 | `min(contact_projection_max_m or max_step_m, max_step_m)`，复用已治理的台阶能力，不引入新数 |
| 候选 | 点落在真实 cells（接触点是点，不用机体半径）＋ 高度差在窗口内 ＋ 高度唯一 |
| 拒绝 | 多层歧义（窗口内两个不同高度）、无 cells、超窗、面在估计位姿上方且无合法转层依据 |
| 记录 | `assoc_delta_m`、`contact_projection{surface_id, assoc_delta_m, window_m, basis, map_version}`、`projected` |
| 不覆盖 | `estimated_pose` 原样保留；TF/定位反馈不写；轨迹/碰撞/净空/制动判据未放宽 |
| 认证禁止 | 投影**不得**用于 `target_supported`/到达认证；预测位姿一律严格关联 |

**正反控探针**（`r3_02_contact_projection_probe.py`）：**11/11 PASS**

平地 7.3 mm、台阶过渡 7.3 mm、坡道分带 10 mm 均按预期投影并记录 delta；同 XY 分层歧义、错误目标层、离开支撑 0.5 m、未观测区域、漂移 0.21 超窗、地图换版记录——全部按预期拒绝或如实记录。同一平地在**默认关闭**下仍返回 `E_LOCAL_SUPPORT`（证明默认未放宽）。

**诊断：投影开启后 242 项变化**（`projection_on_suite.txt`，仅进程内改默认，产品默认不变）

| | 默认关闭 | 投影开启 |
|---|---|---|
| 结果 | 7 FAIL / 3 ERROR | **5 FAIL / 3 ERROR** |
| 修复 | — | `test_r6_transfer_overshoot...`、`test_slightly_off_target_is_docked...` |

**剩余 3 ERROR 的独立归因（夹具问题，非产品）**

以 `test_continuous_feedback_replans_only_after_segment_completion` 为例，失败点 `z=0.1164`；此时点位 `x≥0.4` 只落在 `deck(z=0.15)` 内，即估计位姿在**它自己所站支撑面下方 3.36 cm**——物理上不可能。夹具用 `actual += 0.01*vz` 连续积分、无高度观测校正，属夹具 z 积分语义问题。按裁决「不得未经裁决修改原验收预期」，此处**只呈现证据，不改测试**，提请 L2 定性。

**剩余 5 FAIL** 均集中在 `track_segment` 的到段/保持/停止分支（`E_LOCAL_SUPPORT`/`hold`/`E_LOCAL_COLLISION`/`track` 与期望不符），需按 `track_segment` 的段完成与 tail 判据逐条收敛，未在本切片下结论。
