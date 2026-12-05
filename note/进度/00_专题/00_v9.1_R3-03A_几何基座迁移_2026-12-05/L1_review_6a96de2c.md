# R3-03A 独立 L1 复核（被审提交 f4a9ae63 + 6a96de2c）

- 复核方式：独立 L1，只读；未改动任何跟踪文件，唯一落盘为本报告
- 复核时间：2026-12-05 12:30 CST
- 被审 HEAD：`6a96de2c002663e5ae036d637891b5d4683f26b8`
- 任务卡：`.ai/tasks/T-20261205-10.md`（基线标注 `cc996b52`）
- 证据目录：`note/进度/00_专题/00_v9.1_R3-03A_几何基座迁移_2026-12-05/`

## 〇、起始状态

```
$ git rev-parse HEAD
6a96de2c002663e5ae036d637891b5d4683f26b8
$ git status --porcelain
（空）
$ git log --oneline -3
6a96de2c fix(verify): 补入 R3-03A catalog 路径同步，登记 local/tracking/geometry 复跑读数
f4a9ae63 refactor(R3-03A): support_map/v8_grid 迁入 navigation/algorithms/common/geometry
cc996b52 docs(verify): T-20261205-09 独立 L1 复核 7d489e45
```

判定：PASS（HEAD 与审计目标一致，工作树干净）。

## 一、验收标准与证据阅读

- 卡片唯一验收项：受影响的 planning/local/tracking/geometry 单测复跑读数入证据。
- 已通读证据 README 一–六节；§三 复跑读数、§四 代际读数逐项复验见下文。

## 二、两提交内容核查

命令：`git show --stat f4a9ae63`、`git show --stat 6a96de2c`、`git show --name-status -M f4a9ae63`

- f4a9ae63：76 文件，+1258/−108；name-status 分项 **7 R + 2 D + 56 M + 11 A**（11 项新增均为证据文件）。
  - 删除：`ws/src/80_algorithm/v8_grid/CMakeLists.txt`、`ws/src/80_algorithm/v8_grid/package.xml`（catkin 包拆除）。
  - 迁移目标 `navigation/algorithms/common/geometry/` 实物：`support_map.py`、`v8_grid/{__init__,indexing}.py`、`tests/{__init__,test_differential,test_support_map,test_support_assoc_s5}.py`、`pyproject.toml`、`navigation_geometry/__init__.py`。
  - `pyproject.toml`：`packages = ["navigation_geometry", "v8_grid"]`，`py-modules = ["support_map"]`，与声明一致。
  - 7 项重命名中 5 项实现体 0 行变更（R100），2 个测试文件仅 `2 +-`（路径插入行）。
- 6a96de2c：5 文件，+213/−2。`catalog.py` 将 `mapping.support_map` 套件 cwd 由 `ws/src/80_algorithm/v8_algorithm/representation/tests` 改为 `navigation/algorithms/common/geometry/tests`，PYTHONPATH 增加 geometry 目录；其余 4 项为证据补录（README、local/tracking 复跑 JSON、geometry 单测日志）。

判定：PASS。

## 三、旧路径残留检索

命令：`git grep -n "80_algorithm/v8_grid\|v8_grid/v8_grid\|representation/support_map" -- ws navigation scripts subprojects tooling docker`

读数：恰好 4 处，与 README §二登记一致，均为注释/文档，无功能性残留：

1. `navigation/algorithms/common/geometry/navigation_geometry/__init__.py:12` — 冻结来源注记
2. `navigation/algorithms/common/geometry/tests/test_differential.py:33` — 差分金标来源注记
3. `navigation/platform/nav_platform/contracts/README.md:30` — 历史陈述
4. `ws/src/80_algorithm/v8_algorithm/scripts/run_cmd3d_mux.py:20` — 过期防御式注释（`lib/v8_grid/...`）

补充检索 `git grep -n "v8_grid" -- '*.xml' '*.txt' '*.cmake'`：活跃构建文件中无 catkin `exec_depend` 残留（仅 `archive/` 历史与 policy 常量）。旧实现 `representation/support_map.py` 已不存在（`ls` 报 No such file，`git ls-files` 为空）。

判定：PASS。

## 四、验证计划复跑（vs 基线 `baseline_suites_cc996b52.json`）

命令（四条各执行一次，输出存 `/tmp/l1_{mapping,global,local,tracking}.json`）：

```
PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify mapping
PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify global_planning
PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify local_planning
PYTHONPATH=ws/src/navigation/verification python3 -B -m verification verify tracking
```

基线 JSON 共 37 套件（22 PASS / 14 FAIL / 1 NOT_RUN）。本片复跑 18 套件逐项比对（status+rc）：

| 计划 | 复跑 counts | 逐套件读数 | 对比基线 |
|---|---|---|---|
| mapping（9） | PASS 8 / FAIL 1，verdict FAIL | 8 项 PASS rc=0；`mapping.map_bundle` FAIL rc=1 | 9/9 SAME |
| global_planning（6） | PASS 5 / FAIL 1，verdict FAIL | 5 项 PASS rc=0；`global.support_planner` FAIL rc=1 | 6/6 SAME |
| local_planning（6） | PASS 1 / FAIL 5，verdict FAIL，命令 rc=1 | `local.native`/`contracts`/`execution_known_red`/`dynamic`/`pose_mux` FAIL rc=1；`local.trajectory_validation` PASS rc=0 | 6/6 SAME |
| tracking（1） | FAIL 1，verdict FAIL，命令 rc=1 | `tracking.monitor` FAIL rc=1 | 1/1 SAME |

- 比对结果：**18 项全部 SAME（状态与 rc 一致），DIFFS: none**；无新增红、无 PASS/FAIL 漂移。
- 与提交内 after-migration JSON（`mapping_plan_after_migration.json` 等 4 件）再比对：逐套件全同，all-same=True ×4，verdict 亦一致。
- mapping/global 命令退出码为 0（计划内只含既有红，JSON verdict=FAIL）；local/tracking 命令 rc=1 属既有红态，与基线记录相同。

判定：PASS。

## 五、geometry 单测直跑

```
$ cd navigation/algorithms/common/geometry && PYTHONPATH="$PWD" python3 -m unittest discover -s tests -t .
Ran 28 tests in 0.929s
OK  (rc=0)
```

与证据日志 `geometry_unittests_after_migration.log`（Ran 28 tests in 0.730s, OK）读数一致。判定：PASS。

## 六、安装代际抽查

目录：`workspaces/navigation/x86_sim/x86_64/9b70296b7c798dd9596a474e651ff224ca943c498fb75e9150b645e9bd2eb78e/`

- `install.ready.json`：`identity_sha256=01f6cfa36c3006d566fedd085603511427d345f355251d7d6f68d6f2f06b40c2`、`python_inventory_sha256=ec8e2b8796872fd18bd61569a3d3c980c848db977267681f9891da0fb21fc80f`、`setup_sha256=42e35f97…`。
- `identity.json`（generation 段）：`build_key=9b70296b7c798dd9596a474e651ff224ca943c498fb75e9150b645e9bd2eb78e`、`environment_sha256=3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86`、`package_sources_sha256=02c5246e…`、`profiles_sha256=35eb1914…`、python 3.8.10 / noetic。
- 证据目录 `generation_identity.json` 与工作区 `identity.json` 的 sha256 相同（`01f6cfa3…`），与 install.ready 的 identity_sha256 自洽。
- 上述四项与 README §四声明的 `9b70296b… / 3ea6015f… / 01f6cfa3… / ec8e2b87…` 逐项一致。
- 安装字节 vs 源码字节（宿主可读，无需容器）：

```
$ sha256sum <prefix>/install/lib/python3/dist-packages/support_map.py navigation/algorithms/common/geometry/support_map.py
7def8f04ba206f05f55fdb8a2d762d32ae043810d51f3f8585123533e176fbb3  （两侧相同）
$ sha256sum <prefix>/install/lib/python3/dist-packages/v8_grid/indexing.py navigation/algorithms/common/geometry/v8_grid/indexing.py
2cd51c7731023cb2c99b40bd4cf27f038c1861fe6ea62525d92459e27e4582ba  （两侧相同）
```

附核：`v8_grid/__init__.py` 两侧同为 `c1f7ec2c…`，`navigation_geometry/__init__.py` 两侧同为 `e7111ef1…`。`installed_import_probe.log` 与 `build_log_excerpt.txt`（`BUILD_SH_RC=0 / VERIFY_RC=0 / R303A_BUILD_OK`）已读，与声明一致。

判定：PASS（宿主可读全部文件，未触发 INVALID 分支）。

## 七、结束状态

`git status --porcelain` 复核：仅本报告文件未跟踪（`?? note/进度/00_专题/00_v9.1_R3-03A_几何基座迁移_2026-12-05/L1_review_6a96de2c.md`），无其他改动，未提交。

## 残余风险与观察项（均不构成本片 FAIL）

1. README 头部“基线提交：`2d9421dd`（会话开工时 main HEAD）”与卡片/基线 JSON 名（`cc996b52`）表述不一致。`2d9421dd` 为 `cc996b52` 祖先（中间隔 5 个提交，含代码提交 fb6927e8）。基线 JSON 内容与 `cc996b52` 实物相符（`git show cc996b52:…/catalog.py` 第 64–67 行仍指旧路径 `representation/tests`），故以 JSON 为准；README 头部措辞建议随文修正（E 切片）。
2. README §二清单计数与实际提交有描述性偏差：`migration_inventory.txt` 67 行 = 5 R + 2 RM + 2 D + 57 M + 1 `??`（证据目录，折叠一行），“66 项”成立；但分项“8 项重命名”对应提交实为 7 R（重命名 8 → 7），M 实为 56。功能无影响。
3. 磁盘残留空目录 `ws/src/80_algorithm/v8_grid/tests/`（未跟踪、无文件，git 不可见；跟踪态已拆除）。建议 E 切片顺带 `rmdir`。
4. R4（`run_cmd3d_mux.py:20` 过期注释、`contracts/README.md:30` 复核）与 R5 已登记后续切片，本片不改，符合登记。
5. 代际构建在 builder 容器内完成，`/opt/ros1-slam` 为容器挂载路径（宿主不存在）；本次抽查基于宿主 `workspaces/` 同路径文件完成且 hash 与源码一致，但构建日志为摘录（`build_log_excerpt.txt`），完整构建输出未入证据，代际可复现性依赖后续重建。
6. `local_planning`/`tracking` 计划 verdict=FAIL（rc=1）属既有红态，与基线一致，不入串；本片未清账，归属 README §五 R1–R3。
7. 任务卡验收复选框与工作笔记未更新（簿记项，留 builder 侧处理，不影响读数核验）。

总评：PASS
