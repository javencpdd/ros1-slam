# NIST 支撑图归位 generated/（T-20261211-07，2026-12-11，纯路径迁移）

> 最新更新时间：2026-12-11。动因：用户发现 `data/maps/nist_stairs_120_s020x170_support.json`
> 孤立在根级（其派生导航图 `nist_stairs_120_nav_v1` 在 `generated/`，场景模型在
> `worlds/nist_stairs_120_s020x170/`，旧变体在 `legacy/`），选「移入 generated/」。
> 只做路径迁移与消费者同步；零行为/判据改动；只 commit 不 push。

## 1. 迁移

- `git mv data/maps/nist_stairs_120_s020x170_support.json data/maps/generated/`（tracked，R100）。
- sha 前/后同为 `bd0cc6c4…e366`（`moves_and_residual.txt`）。

## 2. 消费者同步（全仓非 note 代码/数据面旧路径 0）

| 文件 | 行 | 改动 |
| --- | --- | --- |
| `data/maps/registry.json` | 25 | path → `data/maps/generated/…` |
| `data/maps/registry.template.json` | 25 | 同上 |
| `navigation/platform/nav_platform/regression/a1_3d_combo_matrix.py` | 20 | NIST 常量 |
| `…/regression/a3d_algorithm_matrix.py` | 34 | NIST 常量 |
| `…/regression/a5_v8x1_replay.py` | 109 | `--map` 默认 |
| `…/regression/gazebo3d_mapping.py` | 693 | `--truth` 默认 |
| `subprojects/console/console/ops/build_maps_index.py` | 328 | support_paths |
| `subprojects/console/console/ui/assets/data/maps.json` | 383 | 静态清单 |
| `data/maps/README.md` | §1/§2/§7 | 根级行移入 §2、registry 对照路径 |

- 迁移后引用扫描：`refs_after.txt`（新路径 9 处；旧路径仅剩作用域外 tracked 3 处
  （archive 1＋web 2）＋ignored 1 处（.ai 指引），见 §5）。
- registry 解析校验：`registry_resolution.txt`——`registry.json` 5/5、模板 5/5
  路径在盘且 sha 与条目一致。

## 3. 验证读数

- `navigation.app` 套件：默认环境 FAIL（`resources.repo_root()` 返回 None——`ws/` 已 R4-07I
  退役，需 `ROS1_SLAM_ROOT`；import 阶段失败，未触及本轮文件）；带
  `ROS1_SLAM_ROOT=<repo>` 复跑 **PASS**（`suite_navigation_app_with_env.json`；
  直跑 `Ran 20 tests OK`）。归因记录 `navigation_app_env.txt`。
- `test_asset_paths` 直跑：2 处 FAIL（tree_file `$(find nav_bt)` 重写）——基线 worktree
  `42211cf4` 同环境**同样 2 FAIL**（`Ran 12 tests, FAILED (failures=2)`），与本轮路径迁移无关。
- `global.far` PASS、`local.native` PASS（`suite_global_far.json`/`suite_local_native.json`）。
- py_compile（5 个改动 py）/ json.tool（3 个 json）：`py_compile_json.txt` OK。

## 4. 文档门

- `dev.py docs --check`：rc=9，`04 段数 548 ≠ 期望 537`——**既有基线**（既往卡同读数）。
- `dev.py lint`：rc=5，断链 40／孤儿 495／戳失真等为提示项，与上轮同量级（`lint.txt`）。
  L1 复跑为 648 份 md／孤儿 496（+1 md/+1 孤儿＝本文件自身），属提交时点口径差。

## 5. 旧路径残余（作用域外，已知）

- `archive/architecture/evidence.md:23`：历史快照（2026-11-13 期），不改。
- `web/index.html:1165,1322`：tracked 静态演示页旧路径（inflate 命令与 a5 运行 `--map`）；
  非运行时/测试消费者，且该页自 2026-12-07 起整体陈旧（含 12 处 `ws/src/90_platform` 退役路径），
  `web/` 不在本卡作用域，登记为已知残余，留待 Web/文档卡统一刷新（L1 N1）。
- `.ai/REAL_BAG_RECORD_GUIDE_2026-12-08.md:36`：ignored 操作指引（真机 bag 基线 sha 命令），
  不在本卡作用域，登记为已知残余；再跑真机基线时按新路径用。
- `data/maps/real_lite3_20261103/nist_stairs_120_s020x170_support.json`：real 包内同名副本，
  不同文件、未动（sha 同 `bd0cc6c4…`；窗口后 mtime 命中 0）。

## 6. 边界

- 未改判据/阈值/launch/行为；未动 real 包、worlds、legacy；未复活 T-20261208-25；
  R5-01 出口仍「未达」。

## 7. 目录

```
00_READING.md                 本文件
refs_before.txt               迁移前阳性对照（22 行：代码/配置面＋.ai/archive）
refs_after.txt                迁移后旧/新路径引用面
moves_and_residual.txt        迁移日志、残余登记、real 副本未动
registry_resolution.txt       registry×2 5/5 路径+sha 校验
py_compile_json.txt           编译/JSON 校验
navigation_app_env.txt        默认环境失败归因
suite_navigation_app.json     默认环境 FAIL（既有环境要求）
suite_navigation_app_with_env.json  带 ROS1_SLAM_ROOT PASS
suite_global_far.json / suite_local_native.json  PASS
docs_check.txt / lint.txt     文档门读数
L1_独立复核报告.md             独立 L1 PASS（23252770；N1–N4 已勘误）
```