# R4-07 目录收敛清单（2026-12-07 首扫）

- 任务卡 `T-20261207-34`；基线 `e303a542`。本件只读扫描，不改源码，不删证据。
- 扫描命令均在仓库根执行，原始计数可复算（`git ls-files`/`git grep`）。

## 1. 包与目录

- `ws/src` 现存 `package.xml`：**28**；`navigation/**`：**18**；`subprojects/simulation/ws/src` 另行计。
- `ws/src` 顶层：`00_drivers 10_slam 20_localization 30_3rd 30_perception 70_bringup 90_platform navigation`；`90_platform` 为空目录（无文件）。
- **特例（待裁）**：`ws/src/navigation/safety`（navigation_safety 源码）仍位于 `ws/src`，目标归属未定；`ws/src/70_bringup/lite3_bringup` 同理。二者不在本片迁移。

## 2. 内容级重复（blob 相同且分别位于 ws/src 与 navigation/subprojects）

| blob | 路径对 | 判定 |
| --- | --- | --- |
| `e69de29b…` | 空文件（`__init__.py`、`.gitignore` 等） | 噪声，不计重复源 |
| `91f044b2…` | `ws/src/00_drivers/livox_ros_driver2/msg/CustomMsg.msg` ↔ `subprojects/simulation/ws/src/Mid360_simulation_plugin/livox_laser_simulation/msg/CustomMsg.msg` | 第三方消息定义双份；需决定插件是否复用驱动包（不影响运行） |
| `34719b2e…` | `livox_ros_driver2/msg/CustomPoint.msg`（另含 faster_lio thirdparty） ↔ 同上插件 | 同上 |

## 3. 旧路径硬引用（活动面，排除 note/archive/*.md）

- 计数：`docker` 1、`navigation` 14、`scripts` 14、`web` 1、`ws` 1 个文件（共 31 文件）。
- **功能性债（优先）**：`navigation/platform/nav_platform/regression/` 中 13 个脚本 + 3 个 test 仍 `sys.path.insert(... 'ws/src/80_algorithm/v8_algorithm/local_planner')`，该目录已不存在（顶层无 `80_algorithm`），对应回归将导入失败；`scripts/verify/` 另有 `collision_regression.py`、`multi_layer_probe.py`、`r3_02_*`、`same_xy_query_probe.py`、`test_task_chain_ros.py` 等同类引用。
- 说明性/历史：`docker/entrypoint.sh:43` 注释、`web/index.html` v8.1 历史命令、`scripts/verify/pyst_face.txt` 清单、`SIM_TO_REAL_PARAM_SHEET.yaml.template` 信号源记录。
- `sha1` 结论：以上 31 文件均需在 R4-07 后续片逐件改为目标路径或标注"历史/不做+理由"。

## 4. 待裁与后继片建议

1. **S1 路径同步（功能性）**：修正 13+3 回归脚本与 5 个 verify 脚本的 `local_planner`/`representation` 引用到 `navigation/algorithms/...`；每脚本至少一次导入/空跑证据。
2. **S2 归属裁定**：`navigation_safety` 与 `lite3_bringup` 是否迁入 `navigation/platform/`（需用户/计划裁定；本片不擅动）。
3. **S3 第三方消息双份**：决定复用或声明"分离分发、内容对齐"，登记不做理由。
4. **S4 旧入口退出**：`docker`/`web`/`ws` 中历史说明改注释或保留；29 项债 O 清单逐项映射（本片未覆盖全部 29 项，只给可复算扫描基线）。
