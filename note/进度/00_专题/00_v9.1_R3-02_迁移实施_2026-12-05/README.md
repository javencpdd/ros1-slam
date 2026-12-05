# v9.1 R3-02 迁移安装态实跑证据（代际 `c0c006b9`）

> 2026-12-05 CST，卡 `T-20261205-05`（qoder），基线 `fa7a5c8d`。本记录与实现同提交入库，被审提交号以 Bridge 收口绑定为准；切片正文见 [R3-02 迁移切片](../00_v9.1_R3-02_迁移切片_2026-12-05.md)。所有读数可从本目录原始文件复算，清单见文末与 `SHA256SUMS.txt`。

## 一、构建与安装身份

resident 容器的 `workspaces` 为只读挂载（生成产物目录），构建用一次性容器执行 `docker/build.sh`，先 `--plan` 预演、再构建、再 `verify_install.py`，原件存于 `build-c0c006b9/`：`private.plan.json`（代际计划与包清单）、`container.log`（构建日志，末行 `BUILD_EXIT=0`）、`private.prefix`（安装前缀）。

生成代际 `c0c006b9a9fb739d119a8c5f3930b07941f6d8131f1f5a64615da55e78154439`：

| 项 | 值 |
| --- | --- |
| system / target / abi | `navigation` / `x86_sim` / `x86_64` |
| ros_distro / python | `noetic` / `3.8.10` |
| package_sources_sha256 | `0071daebc8d17b546d89af2fb4241d2edce66aa309c7373b171ece2c64a864a2` |
| environment_sha256 | `3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86` |
| profiles_sha256 | `fbbb6c64590bd949c1c61209bdb5cf36202a69453ded49daeb26081ae0722731` |
| builder_sha256 | `8ecdf7ba6cf0b811e960dd4f4a799baa26651ad6a5fc3add2bbb0de017f07985` |
| identity_sha256 | `00923d7ef41c8c72c4bc2e5692bbd9518328571325fe7c592630ea387045a8f1` |
| install.ready.json（`ready_sha256`） | `122b49f0d99998fa562d818099f150162356bdf113c8ff2bd966b43e9559a579` |
| setup.bash | `42e35f97c20127488ca0b80af92e9711e37a5cadcd381e5a8b7968dba58864a9` |
| python 清单（80 行） | `b18dbbc828437ab6d7be4c452853506212467feabe34b5ca41f3f8760dcc314a` |

`verify_install.py` 构建时执行一次（`verify_install.txt` 为空即静默成功），实跑后再执行一次（`verify_install_postrun.txt`，`VERIFY_RC=0`）。上表 identity/setup/python 三项摘要已在主机侧对安装树重新计算，与 `install.ready.json` 一致。代际参数含 workspace `/opt/ros1-slam/ws`、extra_sources `subprojects/simulation/ws/src`、`lite3_local_planning`/`lite3_tracking`/`local_motion` 入列（`private.plan.json`）。

安装树核读（与迁移切片一致）：`install/lib/lite3_local_planning/`（含 `run_local_ros_node`、`local_native`、`planner_core`、`route_execution` 等）、`install/lib/lite3_tracking/`、`install/lib/python3/dist-packages/local_motion/`；`install/lib/v8_algorithm/` 下已无旧 `run_local_ros_node.py`，旧 `local_planner/` 仅余 `cmd3d_mux_node.py`、`kinematic3d_node.py` 暂留件。

## 二、运行一：参考拒绝负控（安装入口）

容器 `ros1-slam-dev`，source Noetic 与安装 `setup.bash` 后：

```
python3 /opt/ros1-slam/scripts/verify/r3_02_reference_negative_probe.py \
  --node-script "$PREFIX/lib/lite3_local_planning/run_local_ros_node.py" \
  --out /tmp/r302-negative/result.json --log-dir /tmp/r302-negative/logs
```

`result.json` 记录 `ok: true`，八类非法参考逐项命中（`cases` 全部 `ok: true`）：

| 用例 | 期望与实测错误码 |
| --- | --- |
| malformed | `E_LOCAL_REFERENCE_MALFORMED` |
| unknown_type | `E_LOCAL_REFERENCE_TYPE` |
| wrong_channel | `E_LOCAL_REFERENCE_CHANNEL` |
| identity | `E_LOCAL_REFERENCE_IDENTITY` |
| expired | `E_LOCAL_REFERENCE_EXPIRED` |
| empty | `E_LOCAL_REFERENCE_EMPTY` |
| index | `E_LOCAL_REFERENCE_INDEX` |
| seq_regress | `E_LOCAL_REFERENCE_SEQ` |

探针脚本 sha256 `dccbc47436abe510f0530596701513a32028821825d2c35d2a91579553d7000e`。节点与 roscore 日志在 `negative/logs/`。

## 三、运行二：Route v1 线探针（安装入口，正向）

探针在仓库内的版本硬编码旧 `ws/src/.../scripts/run_local_ros_node.py` 路径（该入口已删），故按字节同份拷贝运行：`/tmp/r302-wire-root` 内为探针副本与符号链接（清单见 `wire/tree.txt`），`run_topic_node.py`、`run_local_ros_node.py` 链接到安装树，数据与图链接到仓库原件。探针副本 sha256 `5b6845981e9cd9fbcc19d449946daaa9ae199261667e689507c050613142153d`，与仓库 `scripts/verify/r3_02_route_v1_wire_probe.py` 相同（`wire/probe_sha.txt`）。

```
cd /tmp/r302-wire-root
python3 -B scripts/verify/r3_02_route_v1_wire_probe.py \
  --bt "$PREFIX/lib/nav_bt/bt_console" --port 11392
```

`WIRE_RC=0`，输出（`wire/run.log`）：

```
{"type_id": "v9.route/1", "mission_id": "operator", "profile": {"robot_id": "robot_b_tested",
 "capability_version": "sha256:6829e3b18b9a5cb96e7e6f814aa8996ad3f80088e8e6940a595707dcdad0112d"},
 "points": 10, "transitions": 4, "route_revision": 1, "selected_waypoint": 1,
 "unique_route": true, "capability_negative": "E_LOCAL_REFERENCE_CAPABILITY"}
```

判据含义：Route v1 校验通过且 `identity == reference_identity`、`mission_id=operator`、能力绑定 `robot_b_tested`、路径首末与起终点一致、4 条 `step` 转移；Local Native 接受 Route 后游标推进到 waypoint 1（identity/revision 与 Route 一致）；重复起点采样不产生第二条 Route（去重）；错误 capability 被 `E_LOCAL_REFERENCE_CAPABILITY` 拒绝；全程进程存活。`navigation_interfaces` 解析自安装树 `install/lib/python3/dist-packages/`（`wire/iface.txt`），入口经 rospkg 解析到安装 share。

## 四、运行三：第一层装配探针（运动输出与停止读数）

```
python3 scripts/verify/layer1_assembly_probe.py --app nist_sensor_3d.yaml \
  --out /tmp/r302-assembly/assembly.json --port 11537
```

夹具 app 取自安装树 `share/nav_platform/framework/fixtures/apps/nist_sensor_3d.yaml`，探针 `assembly_passed: true`、`runner_returncode: 0`、`probe_error: null`；六项装配检查全 true（`assembly_ready`、`map_configured`、`global_path`、`local_arrived`、`carrier_at_local_goal`、`markers_published`）；trace `capture_ok: true`，2834 事件（sha256 `3e396b0b3f72ccfcb2a2d0e0972cd8d12c8b76acd49f19c632d9a97a5a3ab1a0`）。

**到达读数**（`assembly.json` 与 `runner.json`）：任务目标 `[0, 1.34, 0.888142]`（容差 0.15 m，source `operator`），局部目标 `[0.15, 1.35, 0.888142]`，`carrier_final [0.28893, 1.26152, 0.888142]`；局部目标距离 0.15246 m，任务目标距离 0.29940 m，`task_position_within_tolerance: false`，`formal_task_acceptance: not_evaluated`。与指令所述第一层历史 0.29–0.31 m 一致，正式任务验收不在本片。

**运动输出**（`trace.json` 的 `local_status`/`command` 序列）：591 帧局部状态速度，峰值 0.6 m/s；`/v8/local/cmd_vel_3d` 末个非零帧在 ros_time 14.787 s（线速度 0.6 m/s），最终 `/cmd_vel` 自 14.808 s 至 trace 结束（15.293 s）全零；Gazebo 模型位置自 14.818 s 起不变，载体稳定在终点姿态，位姿 trace 至 15.223 s。`gazebo_model.linear` 全零（夹具以位姿设定移动），故运动读数以 `local_status`/`command` 序列为准。`local_status` 的 stop 标记共 129 帧，分布于启动与中途（`E_LOCAL_NOT_READY`/`E_LOCAL_NO_TRAJECTORY`/`E_LOCAL_OBSTACLES_STALE`/`E_LOCAL_CLOCK`/`hold`），末帧 14.949 s 为 `track`（局部速度意图 0.6 m/s）；局部意图与最终零命令之间的差异属 legacy mux 门控面，本片不对此下判据。

**停止与清理**：`stop_reason: null`（正常完成，非探针中断）、`stop_error: null`、无 `cleanup_timeout`；残留会话进程 `[]`、残留监听端口 `[]`；探针结束时 runner 已退出、master 已回收。本读数覆盖正常完成后的最终零命令、模型静止与进程级静默；supervisor `hold`、取消停稳、换步态前停稳三条路径见剩余义务。

## 五、离线回归（源码树，与本次提交同一工作树）

- 规划包（`lite3_local_planning`）：`Ran 243 tests ... FAILED (errors=3)`，3 项均为既有裁决错误 `E_LOCAL_SUPPORT: start requires a matching z support | z=0.0073/0.0074 z_tol=1e-06`，留待 R3-03/R3-04 接触与载体等价复验。
- 跟踪包（`lite3_tracking`）：`Ran 15 tests ... OK`。
- framework：宿主（仅 ROS2）`Ran 468 tests ... FAILED (errors=1)`（`test_localization_contract` 无法导入 `nav_msgs`）；Noetic 容器内补齐 `nav_maps`/`navigation`（interfaces）/`localization` PYTHONPATH 并清除陈旧 `NAV_INSTALL_PREFIX`/`NAV_ASSET_ROOT` 后 `Ran 498 tests ... OK`。
- 仿真 pilot 导入：`mj_navigation_stop.local` 解析到新规划包，`plan` 来源 `planner_core`。

日志：`offline_tests/planning_tests.full.log`、`tracking_tests.log`、`framework_tests.log`、`framework_tests_noetic.log`、`interfaces_gate.log`、`interfaces_suite.log`。

## 六、结论与边界

已证：代际可重建且安装身份校验通过；两包与共享基座进入安装面，旧局部入口不在安装树；安装入口可独立加载（含 `navigation_interfaces` 等 Python 依赖）；参考拒绝语义八项全部命中；Route v1 从安装入口完成接受、游标推进、去重与能力负控；第一层装配夹具从安装 app 跑通六项检查，运动输出与正常完成停稳、进程清理有原始序列可复算。

未证（不并入结论）：WaypointStream 正向推进与到达（装配图仍为 legacy mux3d，无 Route/WaypointStream 生产者接线）；supervisor `hold`/取消/换步态三条停止路径；正式到达 0.15 m 验收；FAR 跨层（保持待裁）。

**L1 阻断项与裁示（2026-12-05，审 `33d0f40b`）：** `navigation/interfaces/tests/test_reference_type_ids.py` 的 `TARGETS` 首项仍指已迁走的旧 `local_planner/ros_node.py`，HEAD 实测 2 errors（基线 `fa7a5c8d` 为绿）。主理人先裁不扩围、后于同日正式授权最小扩围至该文件：扫描目标与路径说明改指 `navigation/algorithms/planning/local/lite3_local_planning/ros_node.py`，断言、参考类型标识与门禁语义不变，无旧路径回退。修复后门禁 2 passed、interfaces 全量 66 passed（`offline_tests/interfaces_gate.log`、`interfaces_suite.log`，后者需 PYTHONPATH 前置 `navigation/interfaces`）。主理人并授权：后续同类纯路径迁移、构建引用及测试入口同步问题，登记精确扩围后自主修复；公共契约语义、安全判据、机器人能力边界与真机权限仍单独裁定。其余 L1 记录项：到达距离取 `carrier_status` 位姿，与 `carrier_final` 快照存在基线既有竞态（`app_runner_execute.py` 不在本片 diff 内）；构建时 `verify_install.py` 无 stdout，rc 记于 `verify_install_postrun.txt`；framework 498 OK 依赖仓库 `navigation_interfaces` 等在 PYTHONPATH 前置（否则被旧代际遮蔽）；`assembly/.../ros_logs/latest` 已改为相对软链（指向证据树内真实目录）。

## 七、剩余义务

1. WaypointStream 正向推进、到达推进与取消/停稳读数 → 完整 3D 任务切片（施工指令第四项）。
2. 正式到达按 0.15 m 容差验收，同时记录局部目标、任务目标、终态速度、停止原因、任务身份。
3. FAR 跨层保持待裁。
4. `scripts/verify`、`nav_platform/regression/*.py`、`catalog.py` 等 28 处旧 `local_planner` 路径引用（本卡作用域外）→ 后续卡清理。`navigation/interfaces/tests/test_reference_type_ids.py` 已按主理人授权最小扩围在本卡修复并跑绿，不在此列。
5. 旧 `cmd3d_mux_node.py`/`kinematic3d_node.py` 暂留件 → Safety 切片退出条件（唯一 `/cmd_vel` 出口接管 + 运动学载体迁移）。
6. 部署侧旧 `ws/src` 挂载迁离后，R3-06 核查旧入口无活引用。

## 八、证据清单

```
build-c0c006b9/   private.plan.json、private.prefix、container.log、verify_install(.postrun).txt
negative/         result.json、logs/{node,roscore}.log
wire/             run.log、tree.txt、probe_sha.txt、iface.txt
assembly/         assembly.json、layer1-frb2t4f7/{runner.json,runner.log,trace.json,trace.json.runtime/…}
offline_tests/    planning_tests.log、planning_tests.full.log、tracking_tests.log、
                  framework_tests.log、framework_tests_noetic.log、interfaces_gate.log、interfaces_suite.log
SHA256SUMS.txt    本目录全部文件的 sha256（48 项；README 修订后同步更新其摘要，原始运行文件未改动）
```

关键哈希：本切片探针来源 `layer1_assembly_probe.py` `dee76aa5d175fca32fef827a7a0cf77afdf9491197b3191c219d3a3e109172d0`（与 `assembly.json` 的 `probe_sha256` 一致）、`r3_02_route_v1_wire_probe.py` `5b684598…142153d`、`r3_02_reference_negative_probe.py` `dccbc474…53d7000e`、trace `3e396b0b…5a3ab1a0`。

## 九、复算

```
cd note/进度/00_专题/00_v9.1_R3-02_迁移实施_2026-12-05
sha256sum -c SHA256SUMS.txt
python3 - <<'EOF'
import json, math
p = json.load(open('assembly/assembly.json'))
r = p['runner']; g = r['task_resolved']['goal']
print('task', math.dist(r['carrier_final'], g['xyz']), g['tolerance']['position_m'])
t = json.load(open('assembly/layer1-frb2t4f7/trace.json'))
sts = [e for e in t['events'] if e['kind'] == 'local_status']
sp = [sum(v*v for v in e['payload']['velocity'])**.5 for e in sts if e['payload'].get('velocity')]
cmds = [e for e in t['events'] if e['kind'] == 'command']
print('samples', len(sp), 'max', max(sp), 'last_cmd', cmds[-1]['payload'], cmds[-1]['ros_time'])
EOF
```
