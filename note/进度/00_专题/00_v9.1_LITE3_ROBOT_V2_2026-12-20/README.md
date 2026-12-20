# 2026-12-20 · Lite3 robot.v2 声明能力 profile 模板

- 文件：`navigation/platform/nav_platform/configs/robot/lite3_robot_v2.json`
- 机器人：`robot_id=lite3`，`model=Lite3`，`kinematics=quadruped_kinematic`
- 能力值（全部 `level=declared`、`composition_use=prohibited`，`sample_size=0`，无项目实测）：
  - `max_step_height_m = 0.12 m`（12 cm 台阶）
  - `max_slope_deg = 15.0 deg`（15° 坡）
  - `max_roughness_m = 0.03 m`（可通过不规则道路，按当前 irregular 块 1–3 cm 起伏取 3 cm 上限）
  - 平地：无独立数值字段，作为 `flat` 基线写入 `evidence.applicable_boundary`
  - `min_clearance_m = 0.35 m`、`brake.max_decel_mps2=1.0`、`latency_s=0.1`：沿用现有 `robot_v2_declared` 设计包络，仍为 declared/prohibited
  - `max_speed_mps`、`success_rate` 未给出，保持 unknown（不填造值）
- 校验：`navigation/platform/nav_platform/contracts/test_robot_v2.py` 新增 profile 校验测试，14 tests OK；`navigation_interfaces.validator.validate('robot', profile)` 返回 True；`robots_capability.query_capabilities` 将四项及 brake 归入 `unverified`，`max_speed_mps` 归入 `unknown`（符合 declared 不得直接用于组合/运动的铁则）。
- 边界：这是用户确认的 Lite3 能力声明，不是实测 `tested`；未接入固定/自由任务或黑盒运动层动态读取；真机/ARM NOT_RUN；旧证据不回改；只 commit 不 push。
