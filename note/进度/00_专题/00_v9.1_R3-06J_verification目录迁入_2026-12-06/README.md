# R3-06J 证据 · verification 统一验证入口迁入目标树

> 2026-12-06 CST。任务卡 T-20261206-02；基线 `654477eb`（R3-06G docs 收口后）；
> 迁移提交 `66f14e40`（29 文件，+866/−4）；其后修复提交补齐首轮 L1 阻断（CI 路径/环境与证据封存），
> 验证包本体未再变动。
> `ws/src/navigation/verification` → `navigation/verification`（14 文件 git mv；py/toml 逐字节不变，README 仅 PYTHONPATH 行改指）。

## 1. 目标与范围

- 按 v9.1 归属把纯 Python 验证包迁入 `navigation/verification`，同步 `scripts/dev/dev.py`、包 README
  与活动 CI 引用，并从新路径实跑自测、mapping 套件与 dev 入口。
- 非目标：不改 catalog 编目/判据/超时；不迁移 `ws/src/navigation/safety` 等其他包；
  不重建 ROS 代际（本包为独立 pyproject，迁前迁后均不在任何构建闭包）。

## 2. 迁移与引用

- 14 个文件 `git mv`。迁移前后 sha256 对照：仅 `README.md` 变化（PYTHONPATH 行）；
  其余 `.py`/`.toml` 逐字节相同（`r306j_source_sha256_before.txt`、`r306j_source_sha256_after.txt`）。
- 活跃引用三处：`scripts/dev/dev.py:152`、包 `README.md:9`、`.github/workflows/ci.yml:84/:89`，均改指新路径。
  定向扫描九个活动目录旧路径命中 0（`r306j_migration_check.txt`）；补扫含 `.github` 的全仓活动面
  命中 0、旧目录 `OLD_PATH=ABSENT`（`r306j_old_path_grep.txt`）。
- CI 两处改指之外的等价性修正：integration 步骤原为覆盖式 `PYTHONPATH="$PWD/…/verification"`，
  会丢弃 job 级 `navigation/platform/nav_platform/src`、`navigation/interfaces`、`navigation/maps/nav_maps`；
  改为 `PYTHONPATH="$PWD/navigation/verification:$PYTHONPATH"`，与 `scripts/dev/dev.py` 的
  `env['PYTHONPATH'] = pkg + 原值` 同构（`dev.py:156-157`）。
- 文档扩围（纯路径迁移授权，已登记卡内）：`navigation/README.md` 导语与组件表增 Verification 行；
  `ws/src/navigation/README.md` 说明验证入口去向；`.github/workflows/ci.yml` 两处路径与一步环境
  （登记于任务卡工作笔记）。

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

## 4. CI 等价复核（首轮 L1 B1 修复）

| 步 | 命令（与 `.github/workflows/ci.yml` 同） | 读数 |
| --- | --- | --- |
| 验证入口自测 | `cd navigation/verification/tests && PYTHONPATH=.. python3 -m unittest test_verification` | `Ran 33 tests`、OK、rc=0（`r306j_ci_steps.log`） |
| integration quick | `PYTHONPATH="$PWD/navigation/verification:$PYTHONPATH" python3 -m verification run integration --quick` | `PASS=5 / FAIL=2 / actual=7`；失败 `integration.build_entrypoints`、`integration.framework`，rc=1（`r306j_ci_steps.log`、`r306j_int_quick_head.log`） |

- 两项失败均为基线既存：同命令在 `00fb3bd3` 工作树复跑得到完全相同的失败集合
  （`r306j_int_quick_baseline.log`），且 `docker/` 与 framework fixtures 在 `00fb3bd3..66f14e40`
  间零改动（`r306j_ci_pre_existing_debt.txt`）。
- 迁移自身路径/环境类失败已清零：自测通过；framework 在 job env 保留时不再停在
  `ModuleNotFoundError: navigation_interfaces`（修复前覆盖式 PYTHONPATH 的确定性失败），
  而是进入其既存 fixture 债 `E_LAUNCH_TYPE: v8.fw.mux: navigation_safety/safe_cmd_vel_mux.py not in index`
  （R3-06C 遗留；R3-06D L1 D9、R3-06E D7、R3-06F 均已登记），基线工作树同样 2 failure/5 error。
  其余 5 套件全部 PASS（`r306j_ci_fail_detail.log`）。
- CI job 整体在基线即红（`static-and-unit` 首步「设计基线漂移」先于验证步骤失败；`docker-config`
  同因 739ff89d 后测试未同步），本片不改变该事实、亦未新增红；预存债明细与提交考古见
  `r306j_ci_pre_existing_debt.txt`。

## 5. 首轮 L1 阻断修复对照

- **B1（活动 CI 仍指旧路径）**：`ci.yml:84/:89` 改指 `navigation/verification`；同一步补
  `:$PYTHONPATH` 保留 job env。修复后含 `.github` 的活动面扫描旧路径 0（`r306j_old_path_grep.txt`）；
  CI 等价两步读数见 §4（迁移类失败清零，残留两项基线既存且已登记）。
- **B2（证据自索引封入未提交/过期 diffstat）**：`r306j_code_diffstat.txt` 按
  `git diff --stat 654477eb 66f14e40` 重生成（29 文件，+866/−4）并入提交；
  `r306j_sha256.txt` 在全部跟踪证据与本 README 定稿后重封，排除自身、`sha256sum -c` 全过，
  可从被审提交干净检出复现。

## 6. 备注

- 本包不在 `tooling/build/profiles.json`、任何 catkin 闭包或安装代际中（迁前亦如此），
  故本片以源码态 CLI 实跑为验收，不产生新代际。
- 三项预存债（设计基线漂移、build_entrypoints 测试未随 739ff89d 同步、framework package_index
  快照债）均非本片引入，已在 `r306j_ci_pre_existing_debt.txt` 登记并附基线复现；修复不在本卡作用域。
- 证据目录不含可执行件（规则⑨）；首轮 L1 报告为未跟踪 FAIL 记录，不入提交与本索引。
- L1 复核：首轮 FAIL（B1/B2）已按上节修复；第二轮 `l1-r306j-r2`（会话 `ad9a47ef-43c5-5aa0-ae96-99cbf7f84e1a`）对
  `2b11ab2f` 总评 **PASS、0 阻断**，D1–D4 为非阻断记录。D1 订正：设计漂移首漂为 `8f575c06`
  （`384933df` 为第二次未同步）；D2 第 1 步 `python`/`python3` 属既有写法、语义等价。
