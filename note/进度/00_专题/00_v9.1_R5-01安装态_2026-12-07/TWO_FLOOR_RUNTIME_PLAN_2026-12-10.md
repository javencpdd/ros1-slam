# two_floor 运行级修复规划件（2026-12-10，待裁定）

> 最新更新时间：2026-12-10。**规划件，不实施**：运行级 two_floor 仍 NOT_RUN；原卡 `T-20261208-25`
> 保持 `human/blocked`。离线部分已由 `T-20261210-12` 收口（五例 rc0、test_scene 15/15，证据
> `evidence_two_floor_offline/closure_2026-12-10/`）。本件只列事实、候选方向与待裁定问题，
> 等主理人裁定后另开运行级卡。

## 0. 已收口的离线面（供对照）

- 宿主无 `PYTHONPATH`/`V8_*` 覆盖：默认 / upstairs / downstairs / upper_detour / blocked 五例
  `rc=0`、`ok:true`（blocked `expected_refusal=E_PLAN_NO_ROUTE`）；`test_scene.py` 15/15。
- 场景工件重生成：`worlds/maps/geometry/tasks/configs` 逐字节不变；apps/graphs/registry 仅
  `sim_ws` → `subprojects/simulation/ws` 前缀替换；manifest 仅相应 sha 更新。
- 约束保持：平台路径解析零改动、不新增 alias、运行级入口（`--execute`）零改动。

## 1. 运行级现状（事实）

- 运行级 two_floor **仍 NOT_RUN**；2026-12-08 尝试（`T-20261208-25` 交接）在容器内报
  `E_EXEC_BACKEND`，**原 traceback 未归档**，抛错点未定位。
- 只读取证（2026-12-10，`ros1-slam-sim` 容器）：
  - `/opt/ros1-slam/sim_ws` 是宿主 `subprojects/simulation/ws` 的 **bind mount**（同 inode，
    `findmnt` 显示源为 ext4 同名目录）——两套路径指向**同一内容**，但字符串视图不同。
  - 容器内 `python3` 解析 `nav_platform` 落在安装代际基础 env
    （`c2e0fac6…/install/lib/python3/dist-packages/nav_platform`），**非本仓源码视图**。
  - 平台 `app_config._path`（源码视图）：相对路径按 `app_config.ROOT`（`paths.repo_root(..., allow_git=False)`）
    拼接；仅当路径首段为 `sim_ws` 且设置 `V8_SIM_ROOT` 时改按 `$V8_SIM_ROOT/ws/…` 解析。
  - `resolve_sim_launch` 用同一 `_path` 校验 `world_launch` 与 allowlist（`sim_backends.yaml`）命中。

## 2. 问题陈述（标注假设）

1. 工件路径是**字符串视图相关**的：host 视图 = `subprojects/simulation/ws/…`；容器运行链历史按
   `sim_ws/…` + `V8_SIM_ROOT` 特例解析。同一验收面在两视图下的相对路径不通用。
2. 容器内平台版本不受本仓控制（安装代际 c2e0fac6 的基础 PYTHONPATH），`_path` 语义可能落后于
   本仓源码；`E_EXEC_BACKEND` 的触发点可能在 `simulation_declaration` 缺失、allowlist 未命中或
   `world_launch` 解析三条路径之一（**未归档 traceback，属待复现项**）。
3. 2026-12-08 尝试曾验证：只改工件前缀 + allowlist 能让宿主离线通过，但容器运行级仍失败；
   在不改平台解析、不加 alias 的前提下**同时**满足两视图不可行——这是本次分拆「离线收口 /
   运行级另案」的直接原因。

## 3. 候选方向（均未实施，供裁定）

| 方向 | 内容 | 影响面 | 风险/前置 |
| --- | --- | --- | --- |
| A. 平台路径解析统一 | 让 `_path` 对相对路径在两视图下等价（例如统一以仓库根为基准、`sim_ws` 视为逻辑别名） | 平台代码（`nav_platform`） | 判据/生产件面，需设计评审；本卡禁改 |
| B. 运行级入口显式视图 | 运行级启动前显式设 `V8_SIM_ROOT` 并按 `sim_ws/…` 工件视图运行（或生成第二套运行期工件） | 运行入口/文档 | 需定义“哪套工件为准”，避免双清单漂移 |
| C. 仓库布局收敛 | 把 `sim_ws` 与 `subprojects/simulation/ws` 收敛为单一权威路径（符号链接/挂载策略） | 架构/构建/容器 | 影响面最大，需专项设计 |
| D. 验收面分工 | 离线验收固定 host 视图；运行级只认容器 `sim_ws` 视图，运行前用生成器按其视图再生工件 | 流程约定 | 需裁定“两视图工件是否允许并存”与再生成责任 |

## 4. 待裁定问题

1. 运行级 two_floor 是否值得单独立项？若是，A/B/C/D 选哪一个（或组合）作为设计起点？
2. 容器运行级采用哪个平台版本作为权威（安装代际 or 源码视图）？`E_EXEC_BACKEND` 复现与抛错点
   归档是否作为运行级卡的第一交付？
3. 两套路径视图（bind mount 同 inode）是否接受“同内容、双字符串视图”的长期共存？
4. 运行级修复是否允许触及 `nav_platform` 路径解析（A 方向）？若否，只能在 B/D 内解。
5. 运行级验收的判据与证据目录（是否沿用 `evidence_two_floor_offline` 或另立）？

## 5. 边界

- 本件不实施任何代码/配置变更；不启 Gazebo、不跑运行级、不改判据。
- 原卡 `T-20261208-25` 保持 `human/blocked`，不复活；运行级卡待裁定后另建。
- 与 `R5-01_EXIT_ASSESSMENT.md` 的关系：two_floor 运行级仍 NOT_RUN，不构成出口项变化。