# two_floor 离线路径修复收口（T-20261210-12，2026-12-10）

> 最新更新时间：2026-12-10。只收口**离线**部分：五例离线检查与场景工件自洽；运行级 two_floor 仍
> **NOT_RUN**（容器内 E_EXEC_BACKEND 未解），另见 `../../TWO_FLOOR_RUNTIME_PLAN_2026-12-10.md`（待裁定）。
> 原卡 `T-20261208-25` 保持 human/blocked 不动。

## 0. 结论

- **离线收口 PASS**：默认 / upstairs / downstairs / upper_detour / blocked 五例，在宿主
  **无 `PYTHONPATH`/`V8_*` 覆盖**下全部 `rc=0`、输出 `ok:true`（blocked 含
  `expected_refusal=E_PLAN_NO_ROUTE`）；`test_scene.py` **Ran 15 tests / OK**（rc=0）。
- **工件重生成自洽**：`scene.py --write` 输出 `{"ok": true, "changed_or_missing": []}`（生成器与已落工件
  逐字节一致）；`worlds/maps/geometry/tasks/configs` 与基线 **逐字节不变**；apps/graphs/registry 仅
  `sim_ws` → `subprojects/simulation/ws` 前缀替换（31/31 行配对、0 例外）；manifest 仅相应 sha 更新。
- **边界**：不改平台路径解析（`navigation/` 零改动）、不新增 alias、不改运行级入口（`--execute` 路径未动）；
  运行级仍 NOT_RUN，不得把离线五例 rc0 写成运行级通过。

## 1. 环境与入口

- 宿主：`jack`、Python 3.10.12；基线 `fbb8839a`。
- 环境实读：`env | grep -E '^(V8_|PYTHONPATH=|NAV_ASSET_ROOT=)'` **零命中**
  （`env_overrides_before.txt` 为 0 字节）；所有跑次另用
  `env -u PYTHONPATH -u V8_SIM_ROOT -u V8_SIM_RELATIVE -u V8_SIM_RELATIVE_ROOT -u V8_REPO_ROOT
  -u V8_PLATFORM_ROOT -u V8_FORMAL_ALIAS_ROOT -u NAV_ASSET_ROOT` 显式剥离覆盖。
- 入口：`python3 scripts/sim/two_floor_nav.py [--case <case>]`（规划/检查模式，不启 ROS/Gazebo）。

## 2. 改动（落回 attempt_host_path_fix.patch 的有效部分）

| 文件 | 改动 |
| --- | --- |
| `scripts/sim/two_floor_nav.py` | +2 行导入路径：`navigation/maps/nav_maps`、`framework/nodes`（修复 `app_runner_prepare`/`nav_maps`/`nodes` 导入回归）；`--execute` 运行级路径未动 |
| `scenarios/two_floor_nav/scene.py` | `RELATIVE`/`SIM_REL` 动态生成：宿主取 `subprojects/simulation/ws` 逻辑视图，容器回落 `HERE.parents[3]`（sim_ws 视图）；不再硬编码 `sim_ws` |
| `scenarios/two_floor_nav/{apps/*.yaml,graphs/navigation.yaml,registry.json}` | 路径元数据 `sim_ws` → `subprojects/simulation/ws`（生成器产物） |
| `scenarios/two_floor_nav/scene_manifest.json` | 仅上述工件 sha 更新（几何/地图/任务 sha 原样） |
| `v8_simulation/config/sim_backends.yaml` | `world_launch_allowlist` 增补 host 视图一行（数据，不改解析） |

- 补丁原文：`../attempt_host_path_fix.patch`；本次实际 diff：`applied.diff`（10 文件 +52/−40）。
- 平台代码零改动：`git status` 不含 `navigation/`。

## 3. 读数

### 3.1 五例 + 测试（`rc.txt`、`*.out`、`test_scene.out`）

| 跑次 | rc | 关键输出 |
| --- | --- | --- |
| default（无 `--case`，缺省 upstairs） | 0 | `ok:true, case=upstairs` |
| upstairs | 0 | `ok:true, case=upstairs` |
| downstairs | 0 | `ok:true, case=downstairs` |
| upper_detour | 0 | `ok:true, case=upper_detour` |
| blocked | 0 | `ok:true, case=blocked, expected_refusal=E_PLAN_NO_ROUTE` |
| test_scene.py（verbosity=2） | 0 | `Ran 15 tests in 27.819s / OK` |

### 3.2 工件重生成与内容不变（`regen.log`、`content_unchanged.txt`、`artifact_prefix_only.txt`）

- 重生成：`python3 …/scene.py --write` → `{"ok": true, "changed_or_missing": []}`（rc=0）。
- **内容件逐字节不变**（HEAD blob sha == 工作区 sha）：`worlds/open.world`、`worlds/blocked.world`、
  `maps/open.json`、`maps/blocked.json`、`geometry/{open,blocked}.json`、`tasks/{upstairs,downstairs,upper_detour,blocked,inspection}.json`、
  `configs/local.yaml`、`README.md`、`test_scene.py`、`validation.py` 共 15 件全部 `SAME`。
- **路径元数据仅前缀替换**：apps×4 + graphs/navigation.yaml + registry.json 的删除/新增行
  31/31 配对，把旧行的 `sim_ws` 换成 `subprojects/simulation/ws` 后与新行**逐字相等**（0 例外）。

## 4. 运行级现状（只登记，不修）

- 运行级 two_floor **仍 NOT_RUN**；2026-12-08 尝试在容器内报 `E_EXEC_BACKEND`（T-20261208-25 交接，
  原 traceback 未归档）。
- 只读取证（供规划件）：容器内 `/opt/ros1-slam/sim_ws` 是宿主 `subprojects/simulation/ws` 的
  **bind mount（同 inode）**；容器 `python3` 解析 `nav_platform` 落在安装代际
  `c2e0fac6…/install/lib/python3/dist-packages/nav_platform`（基础 env），而平台
  `app_config._path` 对 `sim_ws/…` 有 `V8_SIM_ROOT` 特例、对 `subprojects/…` 按 `app_config.ROOT` 解析。
- 规划与候选方向见 `TWO_FLOOR_RUNTIME_PLAN_2026-12-10.md`；等主理人另行裁定后再开运行级卡。

## 5. 边界

- 不重跑运行级、不启 Gazebo；不改判据/生产件；不改平台路径解析、不加 alias、不改运行级入口。
- 原卡 `T-20261208-25` 保持 `human/blocked`；本卡不复活该卡。
- `subprojects/simulation/ws/install/` 的已安装副本未手工改动（安装面由构建重生成，不属本卡）。

## 6. 目录

```
applied.diff                本次实际改动（10 文件 +52/−40）
diffstat.txt                git diff --stat
regen.log                   scene.py --write（changed_or_missing=[]）
env_overrides_before.txt    环境探针（0 字节=无覆盖）
rc.txt                      五例 + test_scene 的退出码
{default,upstairs,downstairs,upper_detour,blocked}.out   五例输出
test_scene.out              Ran 15 tests / OK
content_unchanged.txt       worlds/maps/geometry/tasks/configs 等 15 件 sha 对照（全 SAME）
artifact_prefix_only.txt    路径元数据替换 31/31、bad=0
```