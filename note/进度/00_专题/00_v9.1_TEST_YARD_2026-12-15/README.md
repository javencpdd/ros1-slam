# T-20261215-07 · Gazebo 单资产测试场统一与 NIST 世界收敛（2026-12-15）

> 来源：用户预览 Gazebo 地图后确认方案——单资产世界合并为一个统一测试场，NIST 只保留缩放件，
> 需要时再放大倍数；单变量世界留离线预检夹具。前卡 T-20261215-05/06 已收口。

## 0. 结论

- **统一测试场**：`subprojects/simulation/ws/src/gazebo_sim/stairstudy/fixtures.py` 新增
  `test_yard.world` 统一测试场（8 个非空单资产同场 2 列 × 4 行，模型名唯一、AABB 两两不重叠，
  716 links、213,782 B、sha256 `385b57319a15a34fafdb6e51875152e5c7c632a96a34f900573bfed3d638fabd`），
  空控 `blank` 不入场。`emit_worlds()` 仍同时生成 8 个单变量夹具（与仓库字节全同）。
- **默认切统一场**：`stairstudy.launch` 的 `world_file` 默认改 `test_yard.world`（`stairstudy_visual.launch`
  同步）；9 个 `stair_lab_*` 世界保留在 `stairstudy/worlds/` 作为离线预检/回归夹具，不再作为
  Console 页面选项（`stair_lab_stairs_easy` 的 9 选择 → `test_yard.world` 1 选择）。
- **NIST 收敛**：Console/栈面只留缩放件 `nist_stairs_120_s020x170`（world-only 栈 `sim_nist_s020x170`
  保留）；删除 `sim_nist` 栈（总栈 17→16）；原始 `nist_stairs_120.world` 降为 `legacy_worlds`
  （文件保留可复算；`nist_stairs_120.launch` 头注 2026-12-15 起为遗留按需对照件，不接入 Console/栈）。
- **registry 三分类**：`world_registry.json` worlds 8 / `fixture_worlds` 9 / `legacy_worlds` 4，
  21 个 `.world` 全部归类且两两不交；`world_registry.py --check` → `PASS  world registry:
  8 worlds, 2 maps, 11 stack bindings (+ 9 fixtures, 4 legacy)`；`--update-shas` 同步 fixtures。
- **生成物对齐**：`worlds.json` 8、`maps.json` 8（2 support_map + 6 reference_preview）、
  scene JSON 8、预览 PNG 6；删除 10 个旧 scene JSON（原始 NIST + 9 个 stair_lab_*）与 10 张旧
  preview PNG（`ref_nist_stairs_120.png` + 9 个 `ref_stair_lab_*.png`），新增 `test_yard.json`、
  `ref_test_yard.png`；`ui/assets/maps` tracked 19→10。
- **测试**：ops 7 passed（world_registry 5 + world_scenes 2）；Console 宿主 43 passed
  （agent_contract 19 + deploy_guard 3 + maps_guard 2 + runs_api 4 + tasks_api 10 + voxel_stream 5）；
  `test_mission_events.js` ALL PASS；`test_sim_scene.py` 6 OK、`sim_scene.py --list` 仍为 9 个单变量场景；
  `check_console.sh` 除既有 `BT config profile keys` 基线红外全 PASS/SKIP。
- **运行取证**：宿主 agent 重启后 smoke `/api/health` `{\"ok\": true, \"stacks\": 16}`、`/api/stacks`
  无 `sim_nist` 且 `stairstudy` 仅 `test_yard.world`；经 agent 真启停 `stairstudy`，容器内
  `world_load_assert` PASS（声明 8 模型 + `ground_plane` 全部在位），`/world_load_assert/ok=true`、
  `/tf_frame_assert/ok=true`；停栈后进程/端口清场（`smoke.txt`、`world_load.txt`）。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| fixtures.py 生成统一 test_yard.world（8 件无重叠布局），stairstudy 栈/launch 默认切 test_yard.world，9 个 stair_lab_* 仅文档化离线夹具 | `fixtures_check.txt`：items=8 2×4、layout pairwise overlaps=[]、sdf collision AABB pairwise overlaps=[]、links=716、models=8、sha 385b57…；emitted=9（8 个 `stair_lab_*` + `test_yard.world`）逐件 `same_as_repo=True`、`emitted_diff=[]`；`stair_lab_blank.world` 原样保留（`blank_file_present=True`、`blank_emitted=False`，提交 `1d5bb031` 未改，见 `checks.txt` `stair_lab_blank.world changed in 1d5bb031 = NO`）；`checks.txt`/`counts.txt`：stairstudy world `stair_lab_stairs_easy`→`test_yard.world`、choices 9→1；`stairstudy.launch`/`stairstudy_visual.launch` 默认值 |
| NIST 只剩缩放件在 Console/栈面，sim_nist 栈删除，原 nist_stairs_120 在 legacy_worlds 且文件保留可复算 | `counts.txt`：stacks 17→16、pre sim_nist=True→post False；`checks.txt`：`worlds (8)` 含 `nist_stairs_120_s020x170`、`legacy_worlds (4)` 含 `ws/src/gazebo_sim/worlds/nist_stairs_120.world`；`smoke.txt`：API stacks 16 无 `sim_nist`（has_sim_nist=False、has_scaled=True），旧 `nist_stairs_120.json`/`ref_nist_stairs_120.png` → 404，`/assets/data/worlds/nist_stairs_120_s020x170.json` 与 `/assets/maps/nist_stairs.png` → 200；`nist_stairs_120.launch` 头注更新 |
| world_registry.json 分 worlds 8 / fixture_worlds 9 / legacy_worlds 4，21 个 .world 分类无遗漏，--check PASS | `checks.txt`：world files total=21、worlds/fixtures/legacy=8 9 4、overlap 0 0 0、unclassified=[]、missing paths=[]；`PASS world registry: 8 worlds, 2 maps, 11 stack bindings (+ 9 fixtures, 4 legacy)`；`tests_ops.txt`（含 `test_all_world_files_classified`）7 passed |
| 重生成 worlds/maps/预览并对齐：worlds.json 8、maps.json 8（2 support+6 ref）、清理降级旧场景与旧预览 | `checks.txt`/`counts.txt`：worlds.json 17→8、maps.json 17→8（2 support + 6 ref，world_ids=8）、scene JSON 17→8、preview PNG 15→6、ui/assets/maps 19→10；`smoke.txt`：`test_yard.json`/`ref_test_yard.png` 200，20 个旧资源（10 scene JSON + 10 preview PNG）全部 404；`regen_check.txt`：`/tmp` 副本重跑 `build_world_scenes.py` 得 8 scene + worlds.json 与仓库一致（忽略 `generated`），`build_maps_index.py` 得 8 maps 与仓库一致（忽略 `generated_at`/`git_head` 与临时 UI 前缀），10 个 map 资产（8 PNG + 2 points）sha256 全同；`fixtures_check.txt` 覆盖 fixtures/test_yard 字节一致 |
| Console 宿主/JS/ops 测试全过（含更新后的 world_registry/world_scenes/agent_contract 断言） | `tests_ops.txt` 7 passed；`tests_console.txt` 43 passed；`tests_js.txt` ALL PASS（含 16 栈/无 sim_nist/test_yard/scaled NIST 断言）；`tests_sim_scene.txt` 6 OK；`sim_scene_list.txt` 9 场景；`pitfall validate` ok |
| UI/HTML/Console README/gazebo_sim README/data/maps README 同步 16 栈与统一场口径；agent smoke 留证 | `smoke.txt`：health stacks=16、/api/stacks 16、maps 8、worlds 8、无 sim_nist、console.html 含「16 栈」/`test_yard`/`sim_nist_s020x170`、无 `17 栈`/`<code>sim_nist</code>`；`console/README.md`/`subprojects/console/README.md`/`gazebo_sim/README.md`/`data/maps/README.md` 已同步 |
| 统一 world 加载验证（world_load_assert 8 模型）或如实披露限制 | `world_load.txt`：经宿主 agent `POST /api/stacks/stairstudy/start`（`world_file:=test_yard.world`）→ running；容器日志 `world_load_assert PASS —— 声明模型 8 枚全部在位、代理模型 1 枚全部在位`；`/world_load_assert/ok=true`；`/gazebo/get_world_properties` 含 `ground_plane` + 8 模型 + `lite3_planar`；`/tf_frame_assert/ok=true`；`POST stop` → stopped，清场确认 |
| note/04 追加；证据落盘；只 commit 不 push；L1 独立复核 | `note/04_配置改动diff.md` T-07 段；本目录证据；任务 commit 只 commit 不 push；独立 L1 报告另存 |

## 2. 改动文件

- **simulation**：`subprojects/simulation/ws/src/gazebo_sim/stairstudy/fixtures.py`（`yard_layout`/`yard_world`/
  `YARD_TMPL`、`emit_worlds` 写出 `test_yard.world`）；`launch/stairstudy.launch`（默认 world 与注释）；
  `launch/stairstudy_visual.launch`（默认 world）；`launch/nist_stairs_120.launch`（头注降遗留）；
  新文件 `stairstudy/worlds/test_yard.world`；`gazebo_sim/README.md`。
- **console 后端/数据**：`subprojects/console/console/world_registry.json`（三分类）；
  `ops/world_registry.py`（fixture 校验/更新/输出）；`stacks.json`（stairstudy 统一场 1 选择、
  删 sim_nist、sim_nist_s020x170 notes）；`agent.py`（仅注释 17 栈→全部栈）；
  `ui/console.html`（16 栈与统一场指南）；`ui/assets/console/console.js`（fallback 映射与启动路径）；
  `ui/assets/data/maps.json`、`ui/assets/data/worlds/worlds.json` 与 7 个保留 scene JSON 重生成、
  新增 `worlds/test_yard.json`/`maps/ref_test_yard.png`，删 10 个旧 scene JSON/10 张旧 preview PNG。
- **测试**：`ops/test_world_registry.py`、`ops/test_world_scenes.py`、`test_agent_contract.py`（+1 断言测试）、
  `test_mission_events.js`（+2 wiring 断言）。
- **文档/证据**：`subprojects/console/README.md`、`subprojects/console/console/README.md`、
  `data/maps/README.md`、`note/04_配置改动diff.md` 追加段、本目录证据。

## 3. 测试与门禁读数

- `world_registry.py --check`：`PASS world registry: 8 worlds, 2 maps, 11 stack bindings (+ 9 fixtures, 4 legacy)`。
- ops 目录：`7 passed`（`test_world_registry` 5 + `test_world_scenes` 2）；Console 宿主六套：`43 passed`
  （agent_contract 19、deploy_guard 3、maps_guard 2、runs_api 4、tasks_api 10、voxel_stream 5）。
- `node test_mission_events.js`：`ALL PASS (0 failures)`。
- `test_sim_scene.py -v`：`Ran 6 tests ... OK`；`sim_scene.py --list` 仍只列 9 个单变量场景
  （`test_yard.world` 因无 `stair_lab_` 前缀不被当离线 scene）。
- `check_console.sh`：仅 `FAIL BT config profile keys`（HEAD 既有基线红，见 T-05 目录
  `test_bt_config_baseline_HEAD.txt`，nav_bt 未动），rc=1，其余 PASS/SKIP。
- 坑位预检：`pitfall_preflight.py validate --task T-20261215-07 --require-reviewed` → `[ok] 坑位预检通过`。
- 夹具确定性：临时目录 `emit_worlds()` 对 9 个产物（8 个 `stair_lab_*` + `test_yard.world`）与仓库逐件 sha256 相同；`stair_lab_blank.world` 不参与 `emit_worlds()`，仓库原文件保留且提交未改（`fixtures_check.txt`）。

## 4. 披露

- **`web/index.html` 未同步**：R4-05 静态站点世界表仍列旧 9 个 `stair_lab_*` 与两个 NIST 世界
  （`web/` 不在 T-07 scope，未改动）；Console 页面/Console README/`gazebo_sim` README/`data/maps` README
  已按 16 栈与统一场口径同步。后续如需同步静态站点另开卡。
- **原始 NIST 留存**：`worlds/nist_stairs_120.world` 与 `nist_stairs_120.launch` 保留（legacy/按需对照），
  文件未删不改几何；`scripts/verify/stair_slide_geometry.py` 等既有离线复算仍可使用；
  Console 页面/栈/资源表不再展示。
- **离线夹具**：9 个 `stair_lab_*`（含 `stair_lab_blank.world`）文件原样保留在 `stairstudy/worlds/`，
  `sim_scene.py --list` 仍列 9 个单变量场景；`test_yard.world` 仅供统一场/Console，不是离线 scene 名。
- **运行 smoke 环境**：宿主 `ros1-slam-sim-viz` 为默认 bridge 网络（`/etc/hosts` 中 `roscore`→127.0.0.1）
  且无 `/opt/ros1-slam/sim_ws`；本轮 smoke 在容器内临时启动本地 `roscore -p 11312`（结束已 kill 清理），
  agent 源 `/opt/ros1-slam/ws/devel/setup.bash` 后 `ROS_PACKAGE_PATH=/outws/.profiles/x86_sim/src`
  可找到 `gazebo_sim`；宿主 `/tmp/v8-console-agent.pid` 已重启加载 16 栈配置并留在 127.0.0.1:8780。
  统一场 sim 载入时仿真时间较慢（716 links 于软件渲染），仅作加载断言验证，不作性能/导航判据。
- **其它**：`agent.py` 仅改注释，默认 estimator 仍 `faster_lio`；未改 `data/maps/registry.json`、
  未改真机/安全授权/判据；未重建 x86（本卡无编译源码改动）。
- **既有基线**：`dev.py docs --check` 报 `04 段数 558 ≠ 期望 537`（本卡追加 note/04 后为 558，
  `scripts/ops/compile_notes.py` 未在本卡 scope 内，不修改）；`dev.py lint` 本轮前基线（T-06 done）为
  719 份 md、断链 41/孤儿 563/戳失真 26/空件 0，本卡入库证据目录与 round1 FAIL 报告后为 721 份 md、
  断链 41/孤儿 565/戳失真 26/空件 0（新增 md 均计为孤儿，断链/戳失真/空件不变）；后续归档 round2 PASS
  报告会使 md/孤儿各 +1；见 `docs_lint.txt`。

## 5. 证据清单

`README.md`、`checks.txt`、`counts.txt`、`fixtures_check.txt`、`regen_check.txt`、`tests_ops.txt`、
`tests_console.txt`、`tests_js.txt`、`tests_sim_scene.txt`、`sim_scene_list.txt`、`check_console.txt`、
`smoke.txt`、`world_load.txt`、`docs_lint.txt`、`pitfall_validate.txt`、
`L1_独立复核报告_T07_r1.md`（round1 FAIL 原始记录）。

## 6. L1 round1 复核与订正

- round1 独立复核（`L1_独立复核报告_T07_r1.md`）对首提交 `1d5bb031` 判 **FAIL**：核心实物/测试/运行读数
  均通过且可复算，但记录与实物不符 3 项——(1) `data/maps/README.md` 消费者路径误写为
  `subprojects/.../worlds/nist_stairs_120_s020x170/model.sdf`（实际为
  `data/maps/worlds/nist_stairs_120_s020x170/model.sdf`）；(2) 本 README 验收表引用 `checks.txt`/`smoke.txt`/
  `fixtures_check.txt` 时超出文件实际内容（缺 world/legacy 列表、缩放件 200 探针、全量旧资源 404、生成器重跑、
  blank 不参与 emit）；(3) `docs_lint.txt` 的 719/563 快照早于证据 README 入库。
- 订正：修正 `data/maps/README.md` 路径；重生成 `fixtures_check.txt`（layout 与 SDF AABB 分列、blank 不参与
  emit 且提交未改）、`checks.txt`（world/fixture/legacy 全列表、21 文件分类、生成物 ids、blank 提交未改）、
  `smoke.txt`（20 个旧资源全探 404 + 缩放 NIST/统一场 4 项新资源 200）、新增 `regen_check.txt`（`/tmp` 副本
  重跑两生成器与仓库对齐）；提交前重跑 `docs_lint` 并更新本 README 引用与 `note/04` 夹具/披露措辞。
