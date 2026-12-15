# 交接给 qoder：Console 按当前需求清理与可用化（2026-12-15）

> 主理人裁定（2026-12-15，用户令）：**不为旧设计留兼容**。当前 Console 是 host-only P3 demo 控制面，按
> 现在仓库的真实能力删改：删掉 2D MBF 遗留、废弃地图编辑/旧地图库残留；让网页至少可用于
> **参考 Gazebo 世界/地图、测试建图、测试定位、测试导航、录制 bag 包**；并把 estimator 选择透传到整链。
> 施工顺序：`T-20261215-05`（后端栈/launch/agent/录包）→ `T-20261215-06`（UI 清理与地图/世界全覆盖）。
> 后卡 `blocked_by` 前卡，单战线串行。

## 0. 现读事实（本文件撰写时）

- Console 代码在 `subprojects/console/console/`（不是 README 里旧的 `scripts/console/`）；启动脚本实际是
  `subprojects/console/console/start_agent.sh`；README/页面提示里的 `scripts/console/start_agent.sh` 是旧路径。
- **2D 遗留**：`console.html` 的“后端”下拉含 `2D MBF（/move_base_simple/goal）`；`console.js` 仍有
  `/move_base_simple/goal` 发布、`/move_base/cancel`、`/move_base/status`、`/move_base/*costmap` 监听、2D 任务分支。
  v9.1 的 2D 导航栈已在 R3-06F 退役，`stacks.json` 里没有任何 2D 栈；这是纯 UI 死路径。
- **地图/世界**：`world_registry.json` 17 个 world；`gazebo_sim` 实际有 20 个 `.world`（未登记的 3 个：
  `worlds/m1_open_5m.world`、`scenarios/ramp_nav/worlds/ramp.world`、`worlds/ramp_scan.world`；执行时逐项核对，
  不保留坏选项）。
  `ui/assets/data/maps.json` 只有 2 项（`two_floor_nav`→`open`、`nist_stairs`→`nist_stairs_120_s020x170`），
  因为根级 PCD/YAML（`data/maps/lite3.yaml/.pgm`、`mapped_*.pcd`、`m1_world_synth_v1.pcd`）已清空，
  `data/maps/console/` 也不存在；`build_maps_index.py` 仍有 3 条死 PCD 规则（缺件跳过）。
- **栈**：`stacks.json` 12 条；`sim_m1` 支持 4 个 world、`stairstudy` 9 个、`sim_nist` 固定、`scan_ramp` 固定；
  `scan_nav_sim.launch` 内 `m2_mapping.launch` 没有 `estimator` 参数；`m1_mapping.launch` / `m2_mapping.launch` /
  `lio_sim.launch` 已支持 `estimator:=faster_lio|super_lio`。
- **录包**：`bag_record` 栈存在（`rosbag record ...`），当前话题含 sensors/tf/`/Odometry`/`/planning/bspline`/
  `/global_path`/`/scan_planner/*`/`/cmd_vel`/`/nav/bt/status`，未含 `/nav/local/pose`、`/hdl_odom*` 等。
- **陈旧路径**：`agent.py` 多处 `run_script(['python3','scripts/ops/build_maps_index.py', ...])`（实际文件在
  `subprojects/console/console/ops/build_maps_index.py`）；`voxel_stream` 栈命令用 `/opt/ros1-slam/scripts/console/...`；
  `finalize_saved_map` 与 `save_map` 仍按旧 `data/maps/lite3.pcd` 口径。
- **定位**：现有 `mode_sim_hdl.launch`（需 `map_name`，PCD 面清空）/`mode_localize.launch`（真机驱动链）；
  R5-01 在册 HDL 仿真发散阻塞未解除；Console 不能凭空宣称定位 PASS，只能提供可启动可观测的测试栈并如实标注。

## 1. 目标能力（验收总纲）

1. **参考 Gazebo 世界/地图**：页面能选到当前登记的全部 world（不只剩 2 张支撑图）；每个 world 可看 3D 场景与
   参考预览；不再出现空下拉/死条目。支撑图世界保留地图能力，参考预览明确标注“非规划底图”。
2. **测试建图**：Console 可启停 Gazebo world + 建图栈；faster_lio 与 super_lio 均可选；`mapping_save` 的存图/导入
   链路归属清楚，不再留 dead save 交互。
3. **测试定位**：Console 提供至少一条可启动的仿真定位测试栈（基于现有 HDL 入口与可用 PCD；起后 `/hdl_odom`
   有消息/频率读数；如实标注 HDL 发散已知阻塞、不代表定位通过）。
4. **测试导航**：现有 `scan_flat` / `scan_ramp` 保留，增加 `estimator:=super_lio` 透传变体；导航链可发目标、有到达读数。
5. **录制 bag**：页面可直接启停 `bag_record`，停止产出可被 `rosbag info` 读出的 bag，话题覆盖当前建图/定位/导航。
6. **清理**：删 2D MBF UI/逻辑、删无用地图编辑/旧地图库残留、修旧路径与旧文案；不保留“看着能点实际无消费者”的控件。

## 2. Card T-20261215-05：Console 可用化（后端栈 / launch / agent / 录包）

- Scope：`navigation/robots/bringup/`、`subprojects/simulation/ws/src/gazebo_sim/`、`subprojects/console/console/{stacks.json,agent.py,paths.py,task_executor.py,voxel_stream.py,README.md,test_*.py,check_console.sh}`、`scripts/ops/`、`note/04_配置改动diff.md`、`note/进度/00_专题/`，以及必要的活文档。
- 必须完成：
  1. `scan_nav_sim.launch` 增 `arg name="estimator" default="faster_lio"` 并传给 `m2_mapping.launch` 的同名 arg；
     `m1_mapping.launch` / `m2_mapping.launch` / `lio_sim.launch` 已有参数保持默认不动。
  2. `stacks.json` 增加清晰命名的建图/导航/定位/录包栈（不自造假 PASS）：
     - 建图：保留 `mapping_m1`（faster_lio）；新增 `mapping_m1_super`（`estimator:=super_lio`）；`mapping_save`
       （faster_lio 存图；super_lio 无 `save_map` 能力，不给假存图栈）。
     - 导航：`scan_flat` / `scan_ramp` 默认 faster_lio 保持；新增 `scan_flat_super` / `scan_ramp_super`
       传 `estimator:=super_lio`；实际跑一条（至少节点/话题读数；能跑 stageB 给 stageB 读数）。
     - 场景：核对 world 选择覆盖当前可启动且登记的 world；补 `nist_stairs_120_s020x170` 的启动栈（现有
       `nist_stairs_120_s020x170.launch`），不加不存在的 world/launch。
     - 定位：新增仿真定位测试栈（命名如 `loc_sim_hdl`），用当前可用 PCD/地图或最小正确参数启动 HDL 链；
       实测 `/hdl_odom` 频率/消息数并如实记录；若因 HDL 已知阻塞只能起链不能稳定，明确写阻塞，不伪称 PASS；
       不新增/不修改正式地图 `data/maps/registry.json` 条目。
  3. 录包：`bag_record` 保留并从页面启动/停止验证；话题扩展覆盖建图/定位/导航所需（至少
     `/rslidar_points`、`/livox/imu`、`/tf`、`/tf_static`、`/Odometry`、`/hdl_odom`（或 gated）、`/nav/local/pose`、
     `/planning/bspline`、`/global_path`、`/cmd_vel`、`/nav/bt/status`，按实际存在话题列清单；大云 `/cloud_registered`
     默认是否录制在 README 写明）；停后 `rosbag info` 有读数。
  4. 修陈旧路径/接口：`agent.py` 的 `build_maps_index.py`/`regrid` 调用指向现行文件或删除无消费调用；
     `voxel_stream` 栈命令指向现行脚本；`save_map`/`finalize_saved_map` 与当前地图目录一致或如实删除假入口；
     `start_agent.sh`/README/`check_console.sh` 路径同步。
  5. `world_registry.py --check` / world 相关测试通过；修改面只在 scope；`note/04` 追加登记。
- 非目标：不改 2D 已有退役事实、不复活 2D 栈；不改导航/定位判据、不改默认 estimator 语义；不做真机/ARM 实载；不改 `note/进度` 历史证据；不 push。

## 3. Card T-20261215-06：Console 页面清理与 Gazebo 参考地图/世界全覆盖

- Scope：`subprojects/console/console/ui/`、`subprojects/console/console/ops/`、`subprojects/console/console/world_registry.json`、`subprojects/console/console/stacks.json`、`subprojects/console/console/{README.md,test_*.py,check_console.sh}`、`subprojects/console/README.md`、`note/开发避坑指南/`、`note/04_配置改动diff.md`、`note/进度/00_专题/`。
- 必须完成：
  1. **删 2D MBF**：移除“后端”下拉的 `2D MBF` 项及其全部 JS 分支（`/move_base_simple/goal`、`/move_base/cancel`、
     `/move_base/status`、`/move_base/*costmap` 监听、2D mission/取消/文案/测试）；目标接口只保留 3D 全链 `/nav/bt/goal`
     （标签改为“目标接口”一类不误导的名字）；页面/JS/README 活面 `move_base` 零命中。
  2. **删废弃地图编辑与旧地图库**：移除重栅格 m/px、重栅格化、画笔/编辑/保存/清空、隐藏/恢复等 Console 旧控件与死
     endpoint/旧 PCD 生成规则（若有非 Console 消费者，按消费者保留脚本但从页面删除并在 README 说明）；页面不出现无用控件。
  3. **参考世界/地图全覆盖**：以 `world_registry.json` 为主源，核对并处置当前 `gazebo_sim` 全部 `.world`：
     登记 17 个 + 未登记的 3 个逐项归类（在用补登记或明确遗留不展示，不留坏选项）；页面世界/参考地图选择覆盖所有
     当前登记 world（不再只有 2 张）。每个 world 能显示 3D scene（现有 `worlds.json` 生成链）与参考预览；
     `open`/`nist_stairs_120_s020x170` 的支撑图继续绑定；无支撑图的 world 从场景几何生成**只读参考预览**并明确
     标注“参考预览，非规划底图”，不冒充可导航底图。
  4. **目标交互口径**：目标仍只走 `/nav/bt/goal`（3D）；地图 guard 仅对真实支撑图/匹配 world 生效，参考预览禁用
     或明确标注只读；无死按钮（点了一定有消费者或明确拒绝原因）。
  5. **生成器与测试**：更新 `ops/build_maps_index.py` / `build_world_scenes.py` / `world_registry.py` 与
     `ui/assets/data/maps.json`/`worlds/*.json`：去掉已删 PCD/YAML 死规则，生成/校验数量与 registry 对齐；
     更新 `test_world_registry.py`、Console 相关 Python/JS 测试；记录前后计数。
  6. **可用性**：更新 Console README/页面指南（启动路径、分组说明：建图 faster/super、定位、导航 faster/super、录包、场景）；
     启 agent 做页面/接口 smoke（`/api/health`、`/api/stacks`、maps/worlds 数据条数），留证据。
- 非目标：不改底层算法/判据、不恢复 2D、不动历史 note 证据、不做真机、不 push。

## 4. 收口要求（两卡共同）

- 每卡验收逐条勾选；证据落 `note/进度/00_专题/`（命令、rc、前后计数、读数）；`note/04` 追加；L1 独立复核；
  只 commit 不 push 报数。遇 L2（真机/安全授权/判据变更）静默停手报主理人。
