# L1 独立复核报告 · T-20261215-05（Console 可用化）

- 复核员：`l1-t20261215-05-console-r1`（未参与施工，只读取证）
- 被审提交：`cf21a77d`（父 `bdfd86a9`），分支 `main`，工作树干净（`git status --porcelain` = 0 行）
- 被审卡：`.ai/tasks/T-20261215-05.md`
- 证据目录：`note/进度/00_专题/00_v9.1_CONSOLE_USABLE_2026-12-15/`
- 复核日期：2026-12-15 CST
- 复跑批数：24 次 shell 批（独立复跑 console 6 套、ops 2 套、JS、lint、BT 基线、world_registry `--check`、regrid `--help`、独立静态世界/栈校验、容器抽验 2 次）

## 一、检查表

| # | 检查项 | 独立复跑读数 | 结果 |
| --- | --- | --- | --- |
| 1 | 提交面 | `git show --stat cf21a77d \| tail -3`：26 files changed, 4267 insertions(+), 59 deletions(-)；`--name-only` 26 件逐件落在 T-05 作用域（`navigation/robots/bringup/launch/scan_nav_sim.launch`、`subprojects/simulation/ws/src/gazebo_sim/launch/m2_mapping.launch`、`subprojects/console/console/{agent.py,stacks.json,world_registry.json,test_agent_contract.py,README.md,check_console.sh}`、`scripts/ops/regrid_map.py`、`note/04_配置改动diff.md`、`note/进度/00_专题/00_v9.1_CONSOLE_USABLE_2026-12-15/*` 15 件），越界 0（外域过滤结果 `NONE_OUT_OF_SCOPE`）；`.ai/` 入库 0 件；`git diff bdfd86a9 cf21a77d -- data/ \| wc -l` = **0**；note 新增全为 `.md/.txt/.log` 文档/证据，无 `.py/.sh/.launch` 可执行件 | PASS |
| 2 | 验收① estimator 透传 | `scan_nav_sim.launch:13` `<arg name="estimator" default="faster_lio"/>`，`:54-56` `<include ...m2_mapping.launch><arg name="estimator" value="$(arg estimator)"/></include>`；`m2_mapping.launch:11` estimator 默认仍 `faster_lio`，`:10` 新增 `pcd_save_path` 默认 `/home/ros1-slam/data/maps/lite3.pcd`，`:50` 仅 `pcd_save=true` 时写 `pcd_save/path`；`static_expand.txt` 三态与文件逐字一致（默认/faster_lio = `/faster_lio_online`；super_lio = `/velodyne_relay /super_lio_online /super_lio_output`；ramp super = `/velodyne_relay /super_lio_online`）。容器抽验未能在本机复现，见 N3 | PASS（容器抽验见 N3） |
| 3 | 验收② 栈面/世界绑定 | `stacks.json` 17 栈（基线 12，增 5：`mapping_m1_super`/`scan_flat_super`/`scan_ramp_super`/`sim_nist_s020x170`/`loc_sim_hdl`）；super 三栈 cmd 均含 `estimator:=super_lio`；`mapping_m1`/`scan_flat`/`scan_ramp` cmd 不含 `estimator:=`；`mapping_save` cmd `pcd_save:=true pcd_save_path:=/opt/ros1-slam/data/console/saved_maps/mapping_save.pcd` 且 `save_map=data/console/saved_maps/mapping_save.pcd`；`loc_sim_hdl` cmd `roslaunch bringup mode_sim_hdl.launch map_name:=collections/m1_world_20261211_175756/scan_fasterlio`；`world_registry.json` +4 绑定（scan_flat_super/loc_sim_hdl/sim_nist_s020x170/scan_ramp_super），`python3 subprojects/console/console/ops/world_registry.py --check` → `PASS  world registry: 17 worlds, 2 maps, 20 stack bindings`（rc=0）；`stacks_world_check.txt` bad=0 自洽，独立静态复核：17 栈、15 条 roslaunch 引用全部解析到实物、world/choice 缺失 0、registry 绑定 20 且栈名全存在 | PASS |
| 4 | 验收③ 定位如实披露 | `stacks.json:316` loc_sim_hdl notes 含「R5-01 已知 HDL 仿真发散阻塞在册未解除…本栈不代表定位通过」；README `:30/:79-80`、note/04 `:9678` 均为否定式（「不宣称定位 PASS」「不代表定位精度/通过」），全树 grep 未发现肯定式「定位 PASS/通过」宣称（命中的其余 `note/04` 行为历史无关段）；`hdl_odom_reading.txt`：`/hdl_odom` 10.127/10.230/10.156 Hz、gated 9.975/10.067 Hz（~10 Hz）、frame `map→base_link`、节点 hdl_localization_nodelet/hdl_gate/hdl_status_adapter；底图 `data/maps/collections/m1_world_20261211_175756/scan_fasterlio.pcd` 在位（8,967,227 B）；`data/maps/registry.json` 未改（`-- data/` diff=0） | PASS |
| 5 | 验收④ 录包 | `bag_info_nav.txt`：rosbag info 头部（version 2.0 / 4.3 s / 1818 msgs / lz4），含 `/Odometry` `/LIO/odom_vehicle` `/rslidar_points` `/livox/imu` `/nav/local/pose` `/scan_planner/cmd_vel` `/nav/bt/status` `/tf` `/tf_static`；`bag_info_loc.txt`：4.3 s / 1250 msgs，含 `/hdl_odom` `/hdl_odom_gated` 各 43 条及 `/livox/imu` `/rslidar_points` `/tf` `/tf_static`；`stacks.json:338-347` bag_record cmd 含 README 列 15 个话题且不含 `/cloud_registered`，notes 说明未发布话题仅等待；启停链路未破坏（`test_agent_contract` 18、`test_tasks_api` 10、`test_runs_api` 4 全过） | PASS |
| 6 | 验收⑤ 路径/save | `grep -rn "scripts/ops/build_maps_index\|scripts/console"` 于 `agent.py/stacks.json/README.md/check_console.sh` → 无命中（rc=1）；`regrid_map.py:26-28` 导入 `ROOT/subprojects/console/console/ops`，`python3 scripts/ops/regrid_map.py --help` rc=0；agent `finalize_saved_map`（`agent.py:560-577`）归档至 `sample.parent/archive/map_*.pcd`，不再写 `data/maps`；`ensure_dirs`（`:517-523`）与 build_maps_index 三处调用（`:946/:1005/:1064`）、regrid 调用（`:1050`）均为现行路径；`mapping_save_reading.txt` 622,969 B PCD 头与实物 `data/console/saved_maps/archive/map_20261215_174800.pcd` 一致（实测 622,969 B，`.PCD v0.7`、`WIDTH 19460`），`data/maps` 根 PCD 数 0；`voxel_stream` cmd 指 `/opt/ros1-slam/subprojects/console/console/voxel_stream.py` | PASS |
| 7 | 测试与依赖门禁 | 宿主重跑（`PYTHONPATH=subprojects/console/console`，pytest）：`test_agent_contract` 18、`test_deploy_guard` 3、`test_maps_guard` 3、`test_runs_api` 4、`test_tasks_api` 10、`test_voxel_stream` 5（合计 43，与 README §4 一致）；`ops/test_world_registry.py` = **4 passed**（见 F1）；`ops/test_world_scenes.py` = 1 failed (m1 boxes 8≠9) + 1 passed，属已知基线红；`node test_mission_events.js` → `ALL PASS (0 failures)`；`x86_build.log` `BUILD_RC=0` 且 `Built target` 计数 544；`check_console2.txt` 仅 `FAIL BT config profile keys`，`V8_REPO_ROOT=/home/jack/t05base python3 .../test_bt_config.py` 复现 HEAD 同 2 FAIL（与 `test_bt_config_baseline_HEAD.txt` 自洽）；`test_executor_ros.txt` `Ran 1 test ... OK` | 6 套/JS/构建/BT 基线 PASS；**ops 计数记录不符（F1）** |
| 8 | 文档自洽 | note/04 `:9659-9685` 与 README 孪生句：17 栈、20 bindings、Hz 读数（9.99–10.19 / 10.07–10.31 / 10.13–10.23、gated ~10.0）、622,969 B、1818/1250 条、PASS 措辞（不宣称定位 PASS）、基线红披露均同口径；**唯 test 计数「ops test_world_registry 5 过」在两处同错（F1）**。`lint_notes.py` 现跑 41（基线 40）：独立复算 41 条断链，T-05 新增 README 的 markdown 链接数为 0、note/04 追加段无链接；唯一与近两提交相关的断链为 T-04 归档 `00_v9.1_TOPIC_ID_RENAME_2026-12-15/L1_独立复核报告_round1_FAIL.md → note/进度/00_专题/nav_map_loc_2026-11-24/README.md`，即 41 = 40 + T-04 归档自引，T-05 贡献 0 | 记录不符（F1） |

## 二、Findings

### F1（阻断，记录与实物不符）：ops 测试计数「5」与实物「4」不符，README/note/04 孪生同错

- 位置：
  - `note/进度/00_专题/00_v9.1_CONSOLE_USABLE_2026-12-15/README.md:62`：「`test_voxel_stream` 5；ops `test_world_registry` 5 过」
  - `note/04_配置改动diff.md:9682`：「Console 宿主套件 43 项 + ops world_registry 5 + JS ALL PASS」
- 独立读数：`python3 -m pytest -q subprojects/console/console/ops/test_world_registry.py` → `4 passed in 0.03s`；`grep -c "def test_"` = 4；直接运行亦输出 `Ran 4 tests ... OK`。
- 根因：证据 `tests_console.txt` 的 `== ops` 行 `1 failed, 5 passed` 是 ops 目录合计（`test_world_registry` 4 + `test_world_scenes` 2 中 1 过 = 5 passed），README/note/04 将其误记为 `test_world_registry` 单套 5 过。
- 处置建议：两处改为「ops `test_world_registry` 4 过；`test_world_scenes` 1F 基线红」，或写「ops 目录 5 passed（registry 4 + scenes 1）／1 failed（scenes 基线红）」。仅文档改字，不改代码与判据。
- 依据复核规则「无『记录与实物不符…』⇒ 否则 FAIL」，本项构成 FAIL 触发；验收判据本身（测试通过）不受影响。

### N1（非阻断，记录级）：`check_console.txt` 为中间跑次，保留 FAIL 行

- `check_console.txt` 含 `FAIL agent /api/stacks`（当时 3 s 超时）与 `FAIL python syntax`（`__pycache__` 权限）。README §5（`:84-85`）已披露「超时 3 s→8 s / 并行取状态」「镜像内 root 属主 `__pycache__` 已清理」，最终读数以 `check_console2.txt` 为准（仅 BT 基线红）。建议后续在证据清单处标注 check_console.txt 为中间跑次，现状不构成隐瞒。

### N2（非阻断，口径注）：单次 bag 非自包含

- `bag_info_nav.txt` 不含 `/hdl_odom*`、`bag_info_loc.txt` 不含 `/nav/local/pose` `/Odometry`（当栈未发布）；stacks bag_record cmd 已列全 15 个话题，且 README §5（`:86-87`）与 bag_record notes（`stacks.json:347`）明确「未发布话题静默等待、实测只含已发布者」。两跑合并覆盖判据列出的 `/hdl_odom` `/hdl_odom_gated` `/nav/local/pose` `/Odometry` `/rslidar_points` `/livox/imu` `/tf` `/tf_static`，可接受，仅作口径注。

### N3（非阻断，环境限制）：容器静态展开未能独立复现

- 按任务给的同挂载命令抽验 `roslaunch --nodes bringup scan_nav_sim.launch profile:=flat [estimator:=...]`，在本机 `/home/jack/sl03_ws` 覆盖下均因 `scan_planner/launch/advanced_param.xml` 缺失而失败：
  - `source /outws/install/setup.bash`：`Invalid roslaunch XML syntax: [Errno 2] No such file or directory: '/outws/install/share/scan_planner/launch/advanced_param.xml'`（宿主 `/home/jack/sl03_ws/install/share/scan_planner/` 下无 `launch/` 目录）；
  - 仅 source `/outws/devel/setup.bash`：`Resource not found: ... scan_planner`（`ROS_PACKAGE_PATH=/outws/.profiles/x86_sim/src`）。
- 属复核宿主 workspace 缺件，非 `cf21a77d` 改动面问题（提交未触碰 `scan_planner`/`sl03_ws`）。替代核验：`scan_nav_sim.launch:13/:54-56` 与 `m2_mapping.launch:10-21` XML 静态审读显示 estimator 两分支与 include 透传正确，与 `static_expand.txt` 一致；仅在 `profile:=ramp` 侧证据只展开了 `estimator:=super_lio`（无 ramp 默认/faster 行），README `:28` 「flat/ramp 均验」措辞略宽于证据，建议下一触点补 ramp 默认/faster 两行或改措辞。

### N4（非阻断，说明）：lint 断链 41 vs 40 归因

- 现跑 `python3 scripts/ops/lint_notes.py`：范围 715 份 md，断链 41、孤儿 559、戳失真 26、空件 0。按同口径独立复算 41 条；T-05 仅新增 `00_v9.1_CONSOLE_USABLE_2026-12-15/README.md`（markdown 链接 0 条）并追加 note/04 纯文本段，贡献 0。多出 1 条来自 T-04 归档 `note/进度/00_专题/00_v9.1_TOPIC_ID_RENAME_2026-12-15/L1_独立复核报告_round1_FAIL.md → note/进度/00_专题/nav_map_loc_2026-11-24/README.md`（行内代码引用死链，lint 计入）。非本卡引入。

## 三、Verdict

**FAIL（round1）**。阻断项仅 F1：README `:62` 与 note/04 `:9682` 将 ops 测试数记为 `test_world_registry 5 过`，实物为 4 tests passed（`tests_console.txt` 的 `5 passed` 是 ops 目录合计：registry 4 + scenes 1），属「记录与实物不符」，按复核判据判 FAIL。除 F1 外，提交面 26 件全在 T-05 白名单、`data/` 与 `.ai/` 零改动、estimator 透传与 pcd_save_path 默认不变、17 栈/20 绑定/`--check` PASS、世界静态校验 bad=0、定位披露如实且不宣称 PASS、双跑 bag 读数可读、旧路径清零且 regrid `--help` rc=0、归档 PCD 622,969 B 与 data/maps 洁净自洽、宿主 6 套 + JS + world_registry(4) 全过、构建 BUILD_RC=0/544 targets、BT 2 FAIL 与 world_scenes 1F 均为已披露基线红；N1—N4 为记录级/环境观察，不阻断。修复 F1 两处计数（可顺带补 N3 的 ramp 两行展开）即可复核收口。
