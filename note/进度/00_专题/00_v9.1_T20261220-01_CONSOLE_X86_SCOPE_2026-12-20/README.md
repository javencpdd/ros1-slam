# T-20261220-01 · Console 收窄为 x86 仿真测试：作业栈能力并入任务、移除真机栈

> 最新更新时间：2026-12-20；负责人：qoder；边界：仅 x86 仿真/宿主 Console；真机/ARM **NOT_RUN**；旧证据不回改；只 commit 不 push。

## 1. 收敛内容

- **移除公开作业栈与真机入口**：
  - `ui/console.html` 删除⑤作业栈按钮与 `panel-stacks` 卡片，页签收敛为 6 个（①固定测试任务、②自由场景测试、③Gazebo与遥控、④MuJoCo/ONNX、⑤监控/指南、⑥路网风险规划）；`console.js` 删除 `bindStacks`/`refreshStacks`/`renderStacks`/`stackAction` 与 `/api/stacks` 调用，`agent-url` 输入与 `stack-list` 样式移除。
  - `agent.py` 删除 `/api/stacks` GET/log 与 `/api/stacks/<name>/start|stop` POST 路由、`public_stack`、`goal_authority_conflict`、`local_only` 分支；`ALLOWED_CONTAINERS` 仅保留 `ros1-slam-sim-viz`；`/api/health` 返回 `sim_tools=7`。
  - `stacks.json` 从 13 项裁剪为 7 个内部 x86 仿真配置：`sim_m1`、`mapping_save`、`stairstudy`、`sim_nist_s020x170`、`voxel_stream`、`loc_sim_hdl`、`bag_record`。`scan_real`（真机装配 L2）、`scan_flat`/`scan_ramp`、`mapping_m1`、`safety_mux`、`bt_console` 退出 Console；真机 launch/作业单仍留在仓库 CLI 面。`world_registry.json` 同步清理已移除栈绑定。
- **作业栈能力并入①固定任务**：
  - 新增 `sim_tools.py` 与固定任务 `sim_world_test_yard`（`stairstudy` / test_yard）、`sim_world_nist_s020x170`（NIST 世界，world-only）、`loc_sim_hdl`（HDL 仿真定位观察，R5-01 发散阻塞在册，不代表定位通过）。
  - 参数支持 `duration_s`（5..300 s）、按能力提供 `record_bag` / `voxel_stream`；任务到期按启动反序 `stop_stack` 并落 `scenario_runs/<run>/result.json` 与日志；固定任务列表、前端数字参数控件、后端 `sim_tool` 分支同步。
- **作业栈能力并入②自由场景**：
  - 新增「自由仿真工具任务」卡片（`task_type=tool`）：`mapping_save` 启动 `sim_m1 + mapping_save`（super_lio），停机自动归档原始 PCD 到 `data/console/saved_maps/archive/`；可勾选 `record_bag`（`data/bags/`）与 `voxel_stream`（`data/console/voxels/`，供③点云源）；任务到期自动停止/清理并落 run 状态/日志/结果。
- **运行环境修正**：容器内旧 `subprojects/simulation/ws/devel/setup.bash` 指向不存在的 `/opt/simrepo`；`start_stack` 现优先 source `V8_SIM_INSTALL_PREFIX` / `V8_P4_HDL_INSTALL_PREFIX` / `V8_FAR_SCAN_INSTALL_PREFIX` 或 `V8_R5_WORKSPACES_ROOT` 最新有效代际的 `install/setup.bash`，旧 fallback 保留；受管任务允许清理 stale pidfile，避免失败启动后遗留锁死。
- **stairstudy 话题修正**：`stairstudy` ready topic 改为 `/livox/lidar`（实际发布话题），`bag_record` 增加 `/livox/lidar`，`sim_world_test_yard` 不提供服务器体素（`supports_voxel=false`）。

## 2. 验证与证据

见 `verification.txt`：
- Console unittest 75 tests OK；pytest 契约/地图/部署守卫 26 passed；ops pytest 7 passed；`check_console.sh` ALL PASS；`node --check`、`test_mission_events.js` ALL PASS；Python py_compile 通过。
- 真实容器任务（x86，生产 Console 环境）：
  - `sim_world_nist_s020x170`：`run-20261220-033114-d6c96a`，`done rc=0`，`sim_nist_s020x170` start/stop ok。
  - 自由工具 `mapping_save` + `voxel_stream`：`run-20261220-033137-167b68`，`done rc=0`，`sim_m1 → mapping_save → voxel_stream` 启动、逆序停止，保存 `data/console/saved_maps/archive/map_20261220_033210.pcd`。
  - `sim_world_test_yard` + `record_bag`：`run-20261220-033356-71bac0`，`done rc=0`，`stairstudy → bag_record` 启动并停止，生成 `data/bags/nav_2026-12-19-19-34-20_0.bag`。
  - `loc_sim_hdl`：`run-20261220-033503-e5897b`，`done rc=0`，启停成功。
  - 旧公开接口 `/api/stacks`、`/api/stacks/sim_m1/log`、POST start 均返回 404；任务后容器无 `roslaunch/rosmaster/gazebo/voxel_stream/rosbag record` 残留（逐次核对）。
- 浏览器（内置 Browser）核对：页签 6 个，无作业栈；①任务列表含 `sim_world_test_yard`/`sim_world_nist_s020x170`/`loc_sim_hdl`；②自由场景含「自由仿真工具任务」`mapping_save`、时长、bag/voxel 勾选，并显示最近 run 日志。
- 首轮实跑排障（如实记录，未作为最终证据）：`run-20261220-032924-cd75c1` 启动失败因容器旧 `simulation/ws/devel/setup.bash` 指向不存在的 `/opt/simrepo`；改为优先 source 安装代际 setup 后，`run-20261220-033056-b83f34` 因前次失败遗留 stale pidfile 被拒（随后加入受管任务 stale 清理/存活检查）；`run-20261220-033235-70c913` 因 stairstudy ready topic 误写 `/rslidar_points` 超时（改为实际 `/livox/lidar`）。最终成功读数如下。
- 首轮独立 L1 复核（commit `a57000cd`）结论 PASS（0 blocker / 3 medium / 4 low），3 个 medium 已修复：地图卡改为只读预览（隐藏目标/发送控件并加全局 `[hidden]{display:none!important}`，画布点击仅提示在任务卡下发；相关文案清除可点选/点击添加表述）；`start_stack(allow_stale=True)` 先探测 stale pid 进程组，仍存活时拒绝自动清理；Console README 明确 test_yard 不支持服务端体素。补充幂等重复键与 stale 存活负控单测；二轮复核（`51bac3df`）指出 CSS hidden 未生效后已补全局规则并用浏览器 computed style 复核（`.buttons display=none`、`#send width=0`、guard toolbar `display=none`）；三轮复核见 `L1_独立复核报告_round3.md`。
- 真机/ARM NOT_RUN；未改阈值/判据；旧失败证据与旧账本条目不改；只 commit 不 push。

## 3. 证据文件

- `fixed_nist_state.json` / `fixed_nist.log` / `fixed_nist_result.json`
- `free_mapping_state.json` / `free_mapping.log` / `free_mapping_result.json`
- `fixed_yard_bag_state.json` / `fixed_yard_bag.log` / `fixed_yard_bag_result.json`
- `fixed_loc_hdl_state.json` / `fixed_loc_hdl.log` / `fixed_loc_hdl_result.json`
- `ui_browser.txt`、`verification.txt`
