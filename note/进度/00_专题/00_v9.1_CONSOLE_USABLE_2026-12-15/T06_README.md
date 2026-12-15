# T-20261215-06 · Console 页面清理与 Gazebo 参考地图/世界全覆盖（2026-12-15）

> 交接：`note/进度/00_专题/交接给qoder_Console按当前需求清理与可用化_2026-12-15.md` §3。
> 前卡 T-20261215-05 已收口（栈/launch/agent/录包）。

## 0. 结论

- **2D MBF 清零**：页面后端下拉/2D 分支/`/move_base*` 监听与发布/2D cancel/`/initialpose`/MBF 状态
  全删；目标接口只剩 3D `3D 全链（/nav/bt/goal）`（静态标签 `#target-interface`）。活面
  move_base 命中 18→**0**（`t06_counts.txt`）。
- **旧地图编辑/重栅格/隐藏/库残留清零**：页面去掉重栅格 m/px、重栅格化、隐藏/恢复、画笔/编辑/
  保存/清空 10 个控件；agent 去掉 `/api/maps/edit`、`/api/maps/regrid`（各返回 404）与 regrid
  锁/调用；`build_maps_index.py` 去掉 2D 栅格/根 PCD/regrid/imported 死规则；删除旧地图资产
  12 件，新增 15 张参考预览。
- **世界/参考地图全覆盖**：`world_registry.json` 17 登记 world + 3 个未登记 `.world` 归类进
  `legacy_worlds`（遗留不展示，含理由），共 20 个 `.world` 全部有归属（测试强校验）；`maps.json`
  由 2 条→**17 条**（2 support_map + 15 reference_preview，world_id 一一覆盖 17 world）；`worlds.json`
  17 条不变。
- **参考预览只读**：支撑图世界（open→two_floor_nav、nist_stairs_120_s020x170→nist_stairs）保留
  可导航与“地图与运行 world 一致”人工 guard；其余 15 世界由场景几何（`worlds/<id>.json`）生成
  只读参考预览（`kind=reference_preview`、`navigable=false`、页面标注“参考预览，非规划底图”），
  加目标/设起点/发送/交给行为树/guard 控件全部禁用并给出拒绝原因。
- **测试**：Console 宿主 42 项 + JS ALL PASS（含新增零 move_base/目标接口/只读 guard/旧选择器
  移除断言）；ops 7 passed（world_registry 5 + world_scenes 2，修掉基线红 boxes 8→9）；
  `check_console.sh` 仅剩 BT 配置基线红（HEAD 同红）；agent 页面 smoke（health/stacks/maps/worlds、
  404 端点）通过（`t06_smoke.txt`）。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| 删 2D MBF 全部 UI/JS/监控/发布/取消/文案/测试；只剩 /nav/bt/goal；move_base 零命中 | `t06_counts.txt`：move_base 18→0，旧控件 id 10→0；`test_mission_events.js` 新增四条断言 ALL PASS；`ui/console.html` 目标接口静态标签 |
| 删旧地图编辑/旧地图库控件与死端点/旧生成规则；页面无无用控件 | 10 控件移除；agent `/api/maps/edit|regrid`→404，无 `regrid_map.py`/`acquire_regrid` 引用；`ops/build_maps_index.py` 仅留支撑图+场景参考预览；12 个旧资产删除 |
| world_registry 主源覆盖 17 登记 world，20 个 .world 未登记 3 项归类；下拉 2→17 无死项 | `world_registry.json` worlds=17 legacy_worlds=3；`test_all_world_files_classified` 校验 20=17+3；`maps.json` 17 条、world_id 17 唯一；`t06_counts.txt` |
| 每 world 有 3D scene 与参考预览；支撑图沿用并保留 guard；无支撑图只读预览标注非规划底图 | `worlds.json` 17；`maps.json` 2 support + 15 reference；`ui/assets/maps/ref_*.png` 15 张；`navigable=false/read_only=true/notes=非规划底图`；UI `isReferenceMap`/`updateTargetControls`/`checkMapGuard` 禁用与文案；`test_world_registry` 断言 preview 文件存在与字段 |
| 生成器与数据重生成、数量对齐、单测/JS 通过、前后计数 | `ops/build_world_scenes.py` 17 scenes；`ops/build_maps_index.py` 17 条 maps；generator 死规则清零；t06_counts 记录 pre/post；测试见 §2 |
| 文档/指南同步；agent 页面 smoke 留证 | `ui/console.html`/`console.js`/`config.json`/`README.md`/`subprojects/console/README.md` 同步；`t06_smoke.txt`（health:17 stacks；maps 17；worlds 17；regrid/edit 404；html move_base=0） |
| note/04 追加；证据落盘；只 commit 不 push | note/04 T-06 段；本目录证据；只 commit |

## 2. 测试读数

- Console 宿主：`test_agent_contract` 18、`test_deploy_guard` 3、`test_maps_guard` 2（重写：旧端点
  404 + refresh 活跃任务 409）、`test_runs_api` 4、`test_tasks_api` 10、`test_voxel_stream` 5；
  JS `test_mission_events.js` ALL PASS；`node new Function(console.js)` ok；74 个 JS `$('id')` 与
  HTML 全部对齐（missing=[]）。
- ops：`test_world_registry` 5 passed、`test_world_scenes` 2 passed（m1 boxes 断言 8→9 对齐现世界）。
- `check_console.sh`（`t06_check_console.txt`）：除 `BT config profile keys`（HEAD 既有红，前卡已
  立基线）外全 PASS。
- 数据重生成：`build_world_scenes.py` → 17 scenes + worlds.json；`build_maps_index.py` →
  2 support_map + 15 reference_preview + 15 张 ref PNG。

## 3. 披露

- 旧地图资产：删除 12 件 tracked 旧图（`console_*`、`imported_*`、`lite3.png`、`mapped_*`、
  `m1_world_synth_v1.*`）；新增 15 张 `ref_*.png`；`ui/assets/maps` tracked 16→19。
- `scripts/ops/regrid_map.py` 保留为既有离线 CLI（不在 T-06 scope，且无页面/agent 消费者；
  README 已注明其归属）；页面与 agent 不再暴露重栅格。
- 3 个未登记 `.world` 文件在 `subprojects/simulation/`（非 T-06 scope）未移动/删除，仅在
  `world_registry.json` 的 `legacy_worlds` 归类并在测试中强校验 20 文件全覆盖。
- 未做真实浏览器 GUI 走查（环境无桌面浏览器自动化）；以 JS/HTML 静态断言 + DOM id 对齐 +
  node 语法 + agent HTTP/静态数据 smoke 替代，页面交互逻辑（参考预览禁用、guard、目标接口）
  在 `test_mission_events.js` 与 `t06_smoke.txt` 留证。
- `check_console` 仍显示 `BT config profile keys` FAIL：HEAD 基线既有红（nav_bt 未动，T-05 已附
  `test_bt_config_baseline_HEAD.txt`）。
- `lite3_console_mission/v1` payload schema 名保留（协议 schema 不改；见 T-04 白名单）；mission
  export 将 `mode` 字段改为 `target_interface: '3d'`、note 去 MBF 字样。

## 4. 证据

`t06_counts.txt`、`t06_smoke.txt`、`t06_check_console.txt`、`tests_console.txt`（T-05 同目录旧跑）
及本轮重跑结果（见 §2）；数据文件 `ui/assets/data/maps.json`、`ui/assets/data/worlds/*.json`、
`ui/assets/maps/ref_*.png`。
