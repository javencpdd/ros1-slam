# T-20261223-02 A：时效与故障校验

> 最新更新时间：2026-12-23 CST。边界：仅 x86 受控测试；真机与 ARM **NOT_RUN**；不 push。与 T-20261223-01 共用共享协议并去重，未重复改造发布侧快照/心跳分离。

## 1. 实现要点

- **共享运行时轻量校验** `navigation/algorithms/common/traversability/navigation_traversability/live.py`：
  - 新增 `make_live_runtime`：把一次接受的观测拆成传感器源戳 `source_stamp`（ROS）、接收单调时钟 `received_wall`、评价完成时间 `evaluated_at`/`evaluation_wall_at`、有效期、故障位，以及来源/身份/TF、发布者代次/快照版本/摘要/心跳序号。
  - 新增 `live_runtime_error`：SCAN 与 local_native 在命令前（缓存命中与未命中相同路径）逐次核验：有限值与类型检查（源戳、接收墙钟、有效期、评价时间）、源龄（未来/过期）、墙钟租约（及墙钟倒退）、`stale/packet_lost/clock_regressed/fault_reason`、评价状态、view/capability 摘要、来源/地图/帧/TF、观测时间与评价记录一致性、最新发布者代次/快照版本/摘要/心跳序号。异常/非法/过期/故障一律 fail-closed。
  - `_fresh` 增加 `max_age_s/valid_until` 非有限与非法值拒绝；`_validate_live_observation` 拒绝非有限 cell 数值字段（`z_*`、`step_height_m/slope_deg/roughness_m/overhead_clearance_m/support_width_m`）。
  - `LiveObservationFeed` 保留评价完成时间；复用缓存时只更新源戳与接收时间；结果携带心跳原文与故障位供消费端构建运行时记录。
- **SCAN** `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/scripts/scan_local_bridge.py`：
  - `_publish_live_state` 写入 `live_runtime`；快照/心跳/旧全量路径与错误路径同步维护；`_dynamic_error` 在 cache hit/miss 之前无条件执行 `live_runtime_error`；`on_scan_cmd` 发布锁内再次复核当前源龄、墙钟租约与最新代次/故障，失效即零速；心跳仍只更新实时地形记录，不触碰 `cloud_at/cloud_ros_at`、`pose_*`、`localization_*`、取消与 `stop_latched`；`input_max_age_s=1.0` 保持。
- **local_native** `navigation/algorithms/planning/local/3d/local_native/ros_node.py`、`route_execution.py`：
  - 快照/心跳/旧全量回调写入 `shared['live_runtime']`；`_live_error` 每次命令/路线复核调用同一 `live_runtime_error`（对旧测试直接注入 evaluation 的情况提供同字段回退记录），随后再执行 `live_route_check`；控制器发布锁内 `check_active_route` 再次复核，保留 1s 输入门限、取消与停车锁存。

## 2. 自动化验证（sim-viz 容器，固定工作区安装后）

| 套件 | 结果 | 日志 |
| --- | --- | --- |
| traversability 全量（含新增运行时校验/时钟分离/故障与非有限值负控） | 93 tests OK, rc=0 | `evidence/tests/traversability.txt` |
| local_native 核心 + preflight + live fixture publisher | 32 / 9 / 1 tests OK, rc=0 | `evidence/tests/local_platform.txt` |

- 复现命令：
  - `python3 scripts/dev/dev.py test navigation/algorithms/common/traversability/tests`
  - `python3 scripts/dev/dev.py test navigation/algorithms/planning/local/3d/local_native/tests/test_local_native.py navigation/platform/nav_platform/framework/tests/test_traversability_preflight.py navigation/platform/nav_platform/framework/tests/test_live_fixture_publisher.py`
- 安装副本：`evidence/install_hash_check.txt` 逐项 MATCH；耗时/调用计数保留在 `evidence/timing.txt`（6000 格+100 心跳仍 `evaluate_calls=1`；桥侧 `evaluate_calls=0/route_live_calls=0/view_path_calls=0`）。

## 3. 负控覆盖

- 源龄过期（ROS 时钟）、墙钟租约过期、墙钟/源戳非有限、有效期非有限、评价时间非法/未来、观测时间与评价记录不一致。
- `stale` / `packet_lost` / `clock_regressed` / `fault_reason` 逐项 hold；心跳故障在既有 SCAN 命令缓存命中路径仍 hold 且零速。
- 发布者代次/快照摘要/快照版本/心跳序号与评价记录不匹配逐项拒绝；地图/帧/TF/能力版本/来源身份错配逐项拒绝。
- 非有限 cell 数值在快照构建与旧全量 `evaluate_live` 均被拒；SCAN 与 local_native 缓存/命令路径共用同一轻量校验。
- 既有 1s 输入门限、取消/停车锁存、心跳不续云与旧全量兼容测试继续通过。

## 4. 残余边界

- 真机与 ARM：**NOT_RUN**；实时地形仍为静态视图夹具回放，不是传感器实测。
- 本轮未重复执行完整 Gazebo 运行；A 卡为运行时校验逻辑，受控容器测试与已有视图仿真链路验证为主。
