# 2026-12-20 · 除统一测试场外自建 Gazebo 场景楼梯统一为单级 11cm

> 最新更新时间：2026-12-20 CST。任务 T-20261220-03。基线 HEAD `178c1c0d`（T-20261220-02）。

## 范围与改动

- `subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/scene.py`：新增 `STEP_RISE=0.11`、`STEP_COUNT=10`、`UPPER_Z=1.1`；10 级楼梯级高由 0.16 m 改为 0.11 m，上层平台顶面及其他上层物件随之下移到 1.1 m；`blocked` 第 5 踏面堵头起点改到 0.55 m，step 边 `max_step_height_m` 改为 0.110001。
- `scene.py --write` 重建并提交 `maps/open.json`、`maps/blocked.json`、`geometry/*.json`、`worlds/*.world`、`tasks/*.json`、`registry.json`、`scene_manifest.json`；任务起点/目标上层 z 由 1.6 改为 1.1。
- `validation.py` 与 `test_scene.py`：台阶高度遍历按 `STEP_RISE/UPPER_Z` 计算；上层碰撞/自定义位姿测试同步 1.1 m。
- `subprojects/simulation/ws/src/gazebo_sim/assets/maps/worlds/demo_two_floor.world`：10 级楼梯改为 0.11 m，夹层顶面改为 1.1 m；上层护栏/家具同步下移，夹层下的 `gf_cab2` 缩短为 0.8 m 高以避开新楼板底（0.9 m）。
- Console：`test_tasks.py` / `test_console_tasks_api.py` 默认 z 改 1.1，`ui/console.html` 目标占位符改 `-5.9,1.1,1.1,0`；`world_registry.json` 更新 `demo_two_floor`/`open`/`blocked` SHA256；重生成 `ui/assets/data/worlds/*`、`maps.json`、`ui/assets/maps/two_floor_nav.points.json`。
- 文档：`subprojects/simulation/ws/src/gazebo_sim/README.md`、`scenarios/two_floor_nav/README.md`、`subprojects/console/console/README.md` 注明单级 0.11 m、上层 1.1 m；`note/04_配置改动diff.md` 追加本节，`scripts/ops/compile_notes.py` `sec04` 592→593。

## 范围边界

- 统一测试场 `test_yard.world` 及其同源 `stairstudy` 单变量离线夹具 `stair_lab_*.world` 不改（保留多级高预检设计）。
- NIST 缩放夹具 `nist_stairs_120_s020x170` 为外部标准网格资产（P4/定位/集成对照），未改模型/级高；其几何由外部 DAE 决定。
- 只在宿主做离线/单测验证；新几何未在真实 Gazebo 重跑，真机/ARM NOT_RUN；旧失败/历史证据不回改；只 commit 不 push。

## 验证读数

- `python3 -B subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/test_scene.py`：`Ran 17 tests ... OK`。
- `python3 -B scripts/sim/two_floor_nav.py` 四例（默认 upstairs、downstairs、upper_detour、blocked）：均 `ok: true`，blocked `expected_refusal: E_PLAN_NO_ROUTE`。
- `python3 -B subprojects/console/console/ops/world_registry.py --check`：`PASS world registry: 8 worlds, 2 maps, 7 stack bindings (+ 9 fixtures, 4 legacy)`。
- Console 宿主 unittest（排除需 ROS 的 `test_executor_ros.py`）：`Ran 106 tests ... OK`；Console 任务/场景/工具 API 定向：`Ran 41 tests ... OK`。
- `PYTHONPATH=subprojects/console/console python3 -B -m pytest test_agent_contract.py test_maps_guard.py test_deploy_guard.py -q`：`26 passed`；ops pytest：`7 passed`。
- `bash subprojects/console/console/check_console.sh`：`ALL PASS`。
- `python3 -B scripts/ops/compile_notes.py` 重建索引；`dev.py docs --check`：`一致`；`dev.py lint`：`rc=0`（既有孤儿/戳提示见输出）。
