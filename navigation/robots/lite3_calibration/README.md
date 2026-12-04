# lite3_calibration

Lite3 标定数据包。**只放标定事实，不放换算代码。**

- `calibration/robot_extrinsics.json`：`schema_version: 2`，单源多 Profile。
- 生产 Profile `lite3-m2-mid360-factory-20261128`：工厂标定值，`t2_status=nominal_pending_field_freeze`；
  未经现场运动验证，不得宣称已固化。
- 仿真 Profile `lite3-m2-mid360-sim-zero-20261205`：已核实仿真 LIO 的 body 与 rslidar 同点，
  `body_from_sensor=identity` + `allow_identity_body=true`；T2 仍由共享 `base_from_sensor` 派生，不是单位阵。

加载与 T2 派生在 `navigation_localization`；Profile 选择在 `nav_platform.assembly.calibration`。
本包不提供 `$(find ...)` 之外的运行入口。
