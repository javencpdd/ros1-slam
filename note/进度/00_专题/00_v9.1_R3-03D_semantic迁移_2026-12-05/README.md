# R3-03D 语义地图与桥接迁入 navigation/algorithms/perception/semantic

> 2026-12-05 CST。卡片 T-20261205-13（gen=1，qoder）。基线 HEAD `18b5724002c6f5be9e84c7236b441a33d11bb7c1`。
> 三态口径：本目录读数均为实跑留存；未执行的项一律写明「未做」，不冒充 PASS。

## 1. 范围与授权

- 目标归属：语义感知及支撑、障碍转换（semantic_map / obstacle bridge / support bridge 及其 ROS 节点）
  迁入 `navigation/algorithms/perception/semantic/`。地图版本、查询、缓存、增量服务仍归 `navigation/maps/`（R3-03C 已收口）。
- 依据：用户 2026-12-05 目标第 3 条；`note/09` 第 9 节常设授权；纯路径迁移扩围授权（T-20261205-05）。
- 本次为纯路径迁移 + 构建引用/测试入口同步。唯一实现体改动是 `semantic_support_bridge.py`
  的仓根回退路径（`parents[4]` → `parents[3]`，随迁后目录深度变化），不涉算法语义。

## 2. 迁移明细（6 模块 git mv）

| 模块 | 迁移前 sha256（HEAD 旧路径） | 迁移后 | 结论 |
| --- | --- | --- | --- |
| semantic_map.py | a3d485d5…e4c618 | 同左 | 字节一致 |
| semantic_map_node.py | 02f5eaa5…bde6f7 | 同左 | 字节一致 |
| semantic_obstacle_bridge.py | 7cf633d1…7b59df | 同左 | 字节一致 |
| semantic_obstacle_bridge_node.py | 08f64da8…cc373d | 同左 | 字节一致 |
| semantic_support_bridge.py | ad28c616…d3eddec | 918d07a2…f7af97 | 仅回退路径 1 行（见 module_diff_support_bridge.diff） |
| semantic_support_bridge_node.py | 0d4e0e2f…5da992 | 同左 | 字节一致 |

完整 64 位十六进制见 `sha256_inventory.txt`。

## 3. 测试与冒烟随迁

6 个测试/冒烟文件从 `representation/tests/` 迁入 `semantic/tests/`。逐文件 unified diff 见
`test_body_equiv.diff` 与 `smoke_equiv.diff`：全部差异仅为新增 R3-03D 注释行与仓根相对路径改写
（`parents[5]`），断言与测试体未动。

- 语义单元测试（host，纯 Python）：`Ran 14 tests … OK`，见 `semantic_unittests_after.log`。
- 源码树导入链探针：三模块均解析到新目录；`semantic_support_bridge.support_map` 解析到
  `navigation/algorithms/common/geometry/support_map.py`，见 `source_probes.txt`。

## 4. 包与构建接入

- 新 Catkin 包 `navigation_semantic`（`package.xml` + `CMakeLists.txt`）：
  - `catkin_install_python` 安装三个顶层入口（F4：type 不得带子目录）；
  - `install(DIRECTORY .)` 负责兄弟模块闭包（semantic_map / 两桥接），排除 tests/入口脚本等；
  - 入口脚本必须从 DIRECTORY 复制中排除——否则 0644 副本覆盖 catkin_install_python 的 0755，
    `roslib.packages.find_node` 的可执行过滤会返回空（首轮构建实证，见 `build1_find_node_diagnosis.txt`）。
- 纯 Python 发行：`pyproject.toml`（dist 名 `navigation_semantic`，py-modules 三件），
  `tooling/build/profiles.json` 的 `python_packages` 键 `semantic_map` → 新目录；
  `targets.x86_sim.roots` 追加 `navigation_semantic`。
- 分发验证（host）：`target_workspace.py plan --target x86_sim` 显示 pkg `navigation_semantic: True`、
  python 包 `semantic_map` 已映射、`cache_conflicts: []`（`r303d_plan.json`）。

## 5. 消费者改写

- 验证目录：`ws/src/navigation/verification/verification/catalog.py` 的 `mapping.semantic` 套件 cwd 改指新 tests/。
- 装配清单：4 份 manifests 的 `package` 改 `navigation_semantic`、type 改顶层文件名；
  `framework/fixtures/package_index.json` 移除 v8_algorithm 下三个语义可执行、新增 navigation_semantic 段。
- 框架测试：`test_preflight.py` / `test_runtime.py` / `test_framework.py` 的期望值同步。
- 旧目录说明：`representation/README.md` 语义行改为「已由 R3-03D 迁入」并链接新 README；
  其余旧行（map_service/support_map/elevation 等）为既有 E 类文档债，不在本卡范围，未动。

## 6. 回归读数（host）

- mapping 九套：基线与迁移后**逐套一致**——8 PASS + `mapping.map_bundle` FAIL（既有红态，由后续
  map_bundle 切片承接），`DIFF: NONE`，见 `mapping_diff.txt`、`r303d_mapping_baseline.json`、`r303d_mapping_after.json`。
- 受影响的 nav_platform 模块：`test_preflight` / `test_runtime` / `test_framework` / `test_node_entrypoints`
  全部 rc=0（before/after 日志入档）。
- 全量 discover（host）：468 tests，仅 `test_localization_contract` 因宿主无 ROS（缺 `nav_msgs`）
  加载失败，属环境限制，与本迁移无关，见 `r303d_framework_full_after3.log`。

## 7. 代际构建与安装验证

- 首轮代际 `682f68c4…`：构建安装通过，但 `FIND_NODE []`（入口被 DIRECTORY 复制成 0644）。
  该代际保留作对照，**不作为交付代际**；根因与修复见 `build1_find_node_diagnosis.txt`。
- 修复后重建代际（交付口径）：

| 项 | 读数 |
| --- | --- |
| build_key | `646f42b8fe9583d8d065c7febeb8ec3fc50ba74c0fb00adbed24f3d346628b93` |
| environment_sha256 | `3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86` |
| package_sources_sha256 | `f7fa6ff542ae46ebe68d4262d9612401845780e4eae41ab8f12a06285e05a189` |
| profiles_sha256 | `39947f0a6552078218ce5b524f8c877acedca4032dd25935e752eebee7d01212` |
| install.ready.identity_sha256 | `35829c429d41074f564032efeed88e117a1ee5331683128275e4bed2b0e5e1bc` |
| install.ready.setup_sha256 | `42e35f97c20127488ca0b80af92e9711e37a5cadcd381e5a8b7968dba58864a9` |
| install.ready.python_inventory_sha256 | `1fb33f8e700a42de1214065b7da37e682e9f99971704d96d81e89eeca9c3c6c2` |
| BUILD_SH_RC / VERIFY_RC / IMPORT_CHAIN_RC | 0 / 0 / 0 |
| 独立导入（`env -u PYTHONPATH` + 仅 dist-packages） | semantic_map 等四模块 OK，`semantic_map.__file__` = `…/646f42b8…/install/lib/python3/dist-packages/semantic_map.py` |
| roslib.packages.find_node('navigation_semantic','semantic_map_node.py') | 命中 `…/install/lib/navigation_semantic/semantic_map_node.py`（FINDNODE_RC=0） |
| rospack find navigation_semantic | `…/646f42b8…/install/share/navigation_semantic` |
| 入口执行位 | EXEC_OK ×3（semantic_map_node / obstacle_bridge_node / support_bridge_node） |
| 字节一致 | semantic_map / obstacle_bridge / support_bridge 的 src=lib=dist sha256 三者一致（见 `build2_markers.txt`） |

原始日志：`build2_full.log`、`build2_markers.txt`。

## 8. 范围与扩围登记

- 卡片作用域白名单：`navigation/algorithms/perception/semantic`、`ws/src/80_algorithm/v8_algorithm/representation`、
  `ws/src/80_algorithm/v8_algorithm/CMakeLists.txt`（无实际改动——旧包未引用语义脚本）、
  `navigation/platform/nav_platform`、`ws/src/navigation/verification/verification`、
  `tooling/build/profiles.json`、`scripts/verify`、`subprojects/simulation/ws/src`、`note/进度/00_专题`。
- 扩围类型：纯路径迁移的构建引用与测试入口同步，按常设授权自主执行并在此登记精确范围。
- `subprojects/simulation/ws/src` 与本卡无引用改动（现有 semantic 字样均为算法数据字段），未改。

## 9. 遗留与边界

- 未做真机、未做 A3；不新增验收结论。CAP 在线禁用、`/home/ysc` 只读等红线未触碰。
- 观察到的既有债（不在本卡范围，仅登记）：`lite3_local_planning` 的 `path_goal_node.py`/`ros_node.py`
  与 `lite3_global_planning` 的 `topic_node.py`/`ros_node.py` 在 install 空间同样被 DIRECTORY 复制为 0644
  （框架引用的入口恰好来自 scripts/ 或 RENAME 副本而未暴露）；`representation/README.md` 旧行；
  `navigation/README.md` 组件表未更新。
- 宿主无 ROS：凡需 rospy/消息包的项目只在容器代际内验证。

## 10. 证据文件清单

| 文件 | 内容 |
| --- | --- |
| sha256_inventory.txt | 12 文件 pre/post sha256 |
| module_diff_support_bridge.diff | 唯一实现体差异 |
| test_body_equiv.diff / smoke_equiv.diff | 测试/冒烟逐文件 diff |
| source_probes.txt | 源码树导入链探针 |
| semantic_unittests_after.log | 14 项单元测试 |
| r303d_mapping_{baseline,after}.json + mapping_diff.txt | 九套基线与迁移后逐套比较 |
| r303d_{preflight,runtime,framework,nodeentry}_baseline.log 等 | nav_platform 4 模块 before/after |
| r303d_framework_full_after3.log | 全量 discover |
| r303d_plan.json | x86_sim 分发计划核验 |
| build1_full.log / build1_markers.txt / build1_find_node_diagnosis.txt | 首轮构建与 FIND_NODE 根因 |
| build2_full.log / build2_markers.txt | 修复后重建原始日志（回填后） |
