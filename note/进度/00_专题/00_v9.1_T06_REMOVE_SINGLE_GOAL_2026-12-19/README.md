# T-20261219-06 · 清除 navigate_single_goal.xml 旧简化 BT 树及全部残留

> 最新更新时间：2026-12-19；负责人：qoder；边界：x86 仿真/宿主 Console；真机/ARM **NOT_RUN**；旧证据不回改；只 commit 不 push。

## 1. 清理内容

- 删除旧简化树 `navigation/platform/nav_bt/trees/navigate_single_goal.xml`，只保留 `navigate_with_planner.xml` 完整 Nav2 风格编排树。
- 后端 `navigation/platform/nav_bt/src/bt_console.cpp` 删除 `SendGoal` 兼容别名注册（`FollowPath` 唯一节点名）；`test_tree_load.cpp` 与 `scripts/verify/check_bt.sh` 同步去掉旧树和别名。
- `scripts/sim/two_floor_nav.py` 将 `--bt-tree` 白名单收敛为 `navigate_with_planner.xml`，旧树名/未知树名直接 `ValueError` 拒绝。
- Console 目录与后端同步：`test_tasks.py` 的 `BT_TREES`、`scenarios.json` two_floor 的 `bt_trees` 只保留 `navigate_with_planner.xml`；固定/自由任务请求中的 `navigate_single_goal.xml` 均被拒绝；`/api/bt/trees` 仅列出该树，旧树查询 404。
- 测试与夹具同步：`test_bt_tree.py`、`test_console_features_api.py`、`test_console_tasks_api.py`、`test_scenarios_api.py`、`two_floor_nav/test_scene.py` 改为唯一树并增加旧树拒绝负控；`navigation/platform/nav_platform/framework/fixtures/package_index.json` 去掉旧树条目。
- 当前文档同步：`subprojects/console/console/README.md`、`navigation/platform/nav_bt/README.md`、`subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/README.md`、`note/04_配置改动diff.md`。历史证据目录与旧账本记录不回改。

## 2. 验证

见 `verification.txt`：

- `bash scripts/verify/check_bt.sh`：ALL PASS，`TREE OK .../navigate_with_planner.xml (15 nodes)`。
- `python3 -B subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/test_scene.py`：17 tests OK（含 `navigate_single_goal.xml` 拒绝）。
- Console 单测 68 tests OK；契约/地图 pytest 21 passed、ops pytest 7 passed；`check_console.sh`、`node --check`、`test_mission_events.js` 全过。
- 框架相关单测 54 tests OK（`test_framework` 含 `package_index` 全量对表、`test_verification`、`test_bt_swap_contract`、`test_mission`、`test_bt_graph_assembly`）。
- 生产 Console 重启后 `/api/tasks/catalog` 固定/自由目录、`/api/scenarios` two_floor、`/api/bt/trees` 均只返回 `navigate_with_planner.xml`；旧树 API 查询返回 404。
- `compile_notes.py --check`、`dev.py docs --check`、`dev.py lint` rc=0（lint 既有孤儿/戳失真与此改动无关）。
- 真机/ARM NOT_RUN；未改任何阈值/判据。
