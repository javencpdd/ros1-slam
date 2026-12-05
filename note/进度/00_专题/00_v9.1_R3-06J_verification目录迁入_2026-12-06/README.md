# R3-06J 证据 · verification 统一验证入口迁入目标树

> 2026-12-06 CST。任务卡 T-20261206-02；基线 `654477eb`（R3-06G docs 收口后）。
> `ws/src/navigation/verification` → `navigation/verification`（14 文件 git mv；py/toml 逐字节不变，README 仅 PYTHONPATH 行改指）。

## 1. 目标与范围

- 按 v9.1 归属把纯 Python 验证包迁入 `navigation/verification`，同步 `scripts/dev/dev.py` 与包 README，
  并从新路径实跑自测、mapping 套件与 dev 入口。
- 非目标：不改 catalog 编目/判据/超时；不迁移 `ws/src/navigation/safety` 等其他包；
  不重建 ROS 代际（本包为独立 pyproject，迁前迁后均不在任何构建闭包）。

## 2. 迁移与引用

- 14 个文件 `git mv`。迁移前后 sha256 对照：仅 `README.md` 变化（PYTHONPATH 行）；
  其余 `.py`/`.toml` 逐字节相同（`r306j_source_sha256_before.txt`、`r306j_source_sha256_after.txt`）。
- 活跃引用仅两处：`scripts/dev/dev.py:152` 与包 `README.md:9`，均改指新路径；
  定向扫描 scripts/navigation/docker/tooling/ws/subprojects/web/docs/.qoder 旧路径命中 0
  （`r306j_migration_check.txt`；旧目录 `OLD_PATH=ABSENT`）。
- 文档扩围（纯路径迁移授权，已登记卡内工作笔记）：`navigation/README.md` 导语与组件表增 Verification 行；
  `ws/src/navigation/README.md` 说明验证入口去向。

## 3. 实际运行（以新路径）

| 项 | 命令 | 读数 |
| --- | --- | --- |
| 自测（33 项） | `cd navigation/verification/tests && python3 -B -m unittest -v test_verification` | `Ran 33 tests`、OK、rc=0（`r306j_tests.log`） |
| mapping 套件 | `PYTHONPATH=navigation/verification python3 -B -m verification run mapping` | `verdict: PASS`、rc=0（`r306j_mapping.log`；迁移前旧路径同命令 PASS 留档 `r306j_mapping_before.log`） |
| catalog | `PYTHONPATH=navigation/verification python3 -B -m verification catalog` | rc=0，12 方案清单输出（`r306j_catalog.log`） |
| dev 入口 | `python3 -B scripts/dev/dev.py verify mapping --quick` | `verdict: PASS`、rc=0（`r306j_dev_verify.log`） |
| 仓库根发现 | 自 `/tmp` 以绝对 PYTHONPATH 运行 `verification plan mapping` | rc=0（`r306j_plan_from_tmp.log`），`catalog._find_repo_root` 从新位置向上定位成立 |

口径注：`tests/` 无 `__init__.py`，`python3 -m unittest discover -p 'test_*.py'` 实测 `Ran 0 tests`
（空跑，留档 `r306j_tests_discover_vacuous.log`）；上表模块模式为有效调用。

## 4. 备注

- 本包不在 `tooling/build/profiles.json`、任何 catkin 闭包或安装代际中（迁前亦如此），
  故本片以源码态 CLI 实跑为验收，不产生新代际。
- L1 复核：待独立复核后回填。
