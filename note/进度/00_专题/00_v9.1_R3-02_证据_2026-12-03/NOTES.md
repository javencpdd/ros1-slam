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
| 10 | `test_slightly_off_target_is_docked_not_completed` | FAIL | **B（另一类）** |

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

## 3. 根因 B（1/10）：`test_slightly_off_target_is_docked_not_completed`

```
assertLess(out['velocity'][2], 0.) → AssertionError: 0.0 not less than 0.0
```

期望"略微偏离目标时给出向下的对位速度"，实测 `vz=0.0`。与 A 类不同：**不报错、只是不动**。可能原因：docking 分支被某次改动降级为 hold，或该用例依赖的容差/开关已变。需单独查 `track_segment` 的"微调对位"分支。

## 4. 本包已做/未做

- 已做：基线固定（242/7F/3E）、根因 A 复现到 tick 与数值、9+1 分类、两套候选处置。
- 未做：处置本身（等 L2 口径）、根因 B 的代码级定位、R3-02 其余出口（Local Native/TEB/SCAN 独立运行、Trajectory 消费者、候选运动经 Safety、真实运动读数）。
