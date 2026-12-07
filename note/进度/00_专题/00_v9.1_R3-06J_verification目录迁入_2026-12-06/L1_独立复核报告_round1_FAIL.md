# L1 独立复核报告 · R3-06J verification 统一验证入口迁入 navigation/verification（首轮）

- 被审提交：`66f14e40cde3b3b46ec4bede77ceea66aa21cb0b`（父 `654477ebaf6d39e8aeb8d4964c098667337e8df6`；`git rev-parse HEAD` 实得，`origin/main` 同指该提交）
- 复核单元：`l1-r306j-r1`
- session UUID：`4d6a166c-710e-4e4b-bcc1-1f8cad74f7bb`
- 复核时间：2026-12-06 00:55–01:05 CST
- 口径：以提交树 `66f14e40` 为准；证据 README 结论一律用提交内 blob、原始日志与独立复跑核验，不采信转述；`/tmp` 仅用于临时复跑（干净检出、输出比对）。只读复核：未改代码/配置/证据，未 commit，未运行 `bridge.py` 写命令；唯一写入为本报告（保持未跟踪）。工作区另有 4 个既存未跟踪 L1 报告（R3-06F 两份、R3-06G 两份）与本目录 `r306j_code_diffstat.txt`，均不计入提交内容。
- 协作范围：任务卡 `.ai/tasks/T-20261206-02.md` 作用域与工作笔记扩围登记（两份 README）；证据目录 `note/进度/00_专题/00_v9.1_R3-06J_verification目录迁入_2026-12-06/`（提交内 12 件 + 工作区未跟踪 1 件）。

## 一、逐项判定表

| # | 验收项 | 判定 | 实跑要点 |
|---|--------|------|----------|
| 1 | 提交面（stat/name-status/旧路径消失/证据无代码/作用域） | PASS（附注 D1/D2） | `git show --stat 66f14e40`：29 件、+866/−4；`git diff --name-status -M 654477eb 66f14e40` 恰为 13 个 R100＋1 个 R097（README）＋3 个 M（`navigation/README.md`、`scripts/dev/dev.py`、`ws/src/navigation/README.md`）＋12 个证据 A，与预期集合逐一相符；`git ls-tree -r HEAD | grep -c '^ws/src/navigation/verification/'` → 0（旧路径在 HEAD 树与工作区均不存在）；证据目录 `.py/.sh/.launch` 命中 0（规则⑨）；全部改动落在卡作用域四项内，外加卡内「交接记录·施工记录」已登记的 `navigation/README.md`、`ws/src/navigation/README.md` 两份扩围。附注：`r306j_code_diffstat.txt` 未入提交（见 B2） |
| 2 | 字节等价（13 个 R100 + 两处单行 diff） | PASS | 逐个 `git cat-file blob` + `sha256sum`：13 个 R100 文件 HEAD 新路径与父提交旧路径 blob sha256 全等（清单见第四节）；`git diff -M 654477eb 66f14e40` 中 `navigation/verification/README.md` 仅 1 行变化（`PYTHONPATH=ws/src/navigation/verification` → `navigation/verification`），`scripts/dev/dev.py` 仅 1 行变化（`pkg` 的 `'ws/src/navigation/verification'` → `'navigation/verification'`），无其他 hunk |
| 3 | 引用面（活动旧路径清零/改指/README 链接） | FAIL（阻断 B1） | 卡内列举九目录（scripts/navigation/docker/tooling/ws/subprojects/web/docs/.qoder）实扫旧路径 0 命中；包 README:9 与 dev.py:152 已改指；`navigation/README.md:21` 新增 Verification 行且 `verification/README.md` 真实存在；`ws/src/navigation/README.md:5` 链接 `../../../navigation/verification/README.md` 解析成功。但 `.github/workflows/ci.yml:84/:89` 仍指旧路径（活动 CI，`on: push [main]`），违反卡「全仓无活动旧路径引用（排除 note/ 与 .ai 历史）」与证据 README「活跃引用仅两处」 |
| 4 | 自测（33 项） | PASS | `cd navigation/verification/tests && python3 -B -m unittest -v test_verification` → `Ran 33 tests`、`OK`、rc=0；用例名集合与 `r306j_tests.log` 逐名相同（33/33）；从包根复跑 `python3 -B -m unittest discover -p 'test_*.py'` → `Ran 0 tests`、`OK`、rc=0，与 `r306j_tests_discover_vacuous.log` 的空跑口径一致，不构成验收失败 |
| 5 | mapping 套件 | PASS | `PYTHONPATH=navigation/verification python3 -B -m verification run mapping` → counts `{PASS:9, FAIL:0, INVALID:0, NOT_RUN:0, actual:9, expected:9}`、`verdict: PASS`、rc=0；去掉 `duration_s` 后 JSON 与 `r306j_mapping.log`、`r306j_mapping_before.log` 均逐键相等（三份 run_spec `mapping:host_full:58d65eb4ab56` 相同） |
| 6 | CLI/dev 入口 | PASS | `… -m verification catalog` → rc=0，12 方案/61 套件/3 场景，JSON 与 `r306j_catalog.log` 相等；`python3 -B scripts/dev/dev.py verify mapping --quick` → `verdict: PASS`、rc=0，JSON 与 `r306j_dev_verify.log` 相等（host_quick，9/9）；自 `/tmp` 以绝对 `PYTHONPATH` 运行 `-m verification plan mapping` → rc=0，JSON 与 `r306j_plan_from_tmp.log` 相等；另从 `/tmp` 打印 `catalog.REPO_ROOT` = `/home/jack/ysc-code/ros1-slam`，`_find_repo_root` 从新位置向上定位成立 |
| 7 | 证据自索引 | FAIL（阻断 B2） | 工作区：`r306j_sha256.txt` 12 条 = 7 日志＋4 清单/哈希件＋README，未含自身，覆盖目录内全部 12 个非自身文件；逐条重算一致，`sha256sum -c` → 12 成功、rc=0。但索引封入的 `r306j_code_diffstat.txt` 未入提交且为提交前快照（28 文件/854 插入 vs 终提交 29/866，缺 `r306j_sha256.txt` 12 行）；`git archive HEAD` 干净检出后该目录仅 12 件，`sha256sum -c` → `r306j_code_diffstat.txt: 没有那个文件或目录`、1 件失败、rc=1。索引不能从被审提交独立复现 |
| 8 | 消费者/构建闭包语义 | PASS | `tooling/build/profiles.json` 全文无 `verification`（rc=1），且与父提交逐字节相同（diff 为空）；`grep -rn 'verification' --include=package.xml --include=CMakeLists.txt --include='*.cmake' ws/src navigation` → 0；`ws/install`、`ws/devel`、`ws/build`、`workspaces/navigation` 各代际树中均无该包安装物（`*/verification/verification/catalog.py`、`dist-packages/verification`、`verification-*.dist-info` 命中 0）；docker 未引用该包，且 `docker/docker-compose.yml` 以 `../navigation:/opt/ros1-slam/navigation:ro` 挂载，`dev.py` 容器侧 `CONT_DIR/navigation/verification` 可达。迁前（父提交无 package.xml/CMakeLists，仅在 ws/src 下作 pyproject 包）迁后一致，无代际重建要求；证据 README §4 该口径属实 |
| 9 | 非阻断项 | — | 见第三节 D1–D5 |

## 二、阻断项

- **B1（第 3 项）活动 CI 仍引用已迁走的旧路径，本提交已推送到 `origin/main`，CI 验证步骤将确定性失败。**
  - `HEAD:.github/workflows/ci.yml:84` 为 `cd ws/src/navigation/verification/tests`，`:89` 为 `PYTHONPATH="$PWD/ws/src/navigation/verification"`；该 workflow 触发条件为 `push [main]`、`pull_request`、`workflow_dispatch`，`origin/main` 与 HEAD 同为 `66f14e40`。
  - 实跑模拟：`cd ws/src/navigation/verification/tests` → `没有那个文件或目录`、rc=1；`PYTHONPATH="$PWD/ws/src/navigation/verification" python3 -B -c 'import verification'` → `ModuleNotFoundError`、rc=1；改指新路径后 `import verification` 成功（`navigation/verification/verification/__init__.py`）。即 CI 的「验证入口自测」「统一验证入口（integration quick）」两步会在下一次 push/PR 直接红。
  - 与卡/证据不符：卡验收第 2 条要求「改指新路径后全仓无活动旧路径引用（排除 note/ 与 .ai 历史）」；证据 README §2 称「活跃引用仅两处：`scripts/dev/dev.py:152` 与包 `README.md:9`」，实测为 3 文件 4 处（另 2 处在 ci.yml）。`r306j_migration_check.txt` 的扫描面仅九个目录、未含 `.github`，属扫描面自证绿。
  - 影响面：迁移实质（字节等价、自测、mapping、catalog、dev verify、plan）全部复现通过，不受影响；但 CI 静态-单测 job 中新旧两个验证步骤是既有红线，本提交使其回归。修复：将 ci.yml 两处改指 `navigation/verification`（相对仓根路径），按两份 README 同例在卡内登记作用域扩围或另开后续卡；随后在 CI 等价的 ubuntu 环境重跑该 job 两步取绿（宿主等价调用已验 33 OK）。
- **B2（第 7 项）证据自索引封入未提交且过期的 `r306j_code_diffstat.txt`，提交内证据包不能独立复现。**
  - 提交内证据目录 12 件（README＋11 日志/清单）；工作区 13 件，多出未跟踪、未被 `.gitignore` 忽略的 `r306j_code_diffstat.txt`。兄弟目录先例（`r306c/r306d/r306e2/r306g_code_diffstat.txt`）均为跟踪件。
  - `r306j_sha256.txt` 第 8 条 `47c46a2e…  r306j_code_diffstat.txt` 在工作区校验通过（实算同值），故工作区 `sha256sum -c` rc=0；但 `git archive HEAD` 干净检出后 `sha256sum -c` → 该件缺失、rc=1。索引把「变更清单」绑定到了一个不在被审提交里的文件。
  - 该清单内容亦为提交前快照：`28 files changed, 854 insertions(+), 4 deletions(-)`，终提交为 `29 files changed, 866 insertions(+), 4 deletions(-)`，差额恰为 `r306j_sha256.txt` 的 12 行 A；清单未反映终态，无法作为终提交变更面证据。
  - 与卡不符：卡验收第 6 条「证据目录落盘（日志+变更清单）并完成独立 L1、bridge done 绑定被审提交」中的变更清单未随提交落盘。修复：按 `66f14e40` 重新生成 diffstat（29/866），`git add` 后重算并重封 `r306j_sha256.txt`（若 README 回填 L1 结果亦须重封），再提交；或在索引中删除该行并说明变更清单另存。迁移结论不受影响，仅证据封存面不成立。

## 三、非阻断清单（D）

- **D1（第 1/4 项备注）** 卡验收第 3 条字面命令 `cd navigation/verification && python3 -B -m unittest discover -p 'test_*.py'` 实测 `Ran 0 tests`（`tests/` 无 `__init__.py`），与 `r306j_tests_discover_vacuous.log` 一致；有效调用为 tests 目录模块模式（33 项）。卡文表述与有效调用存在差异，README §3 已作口径注，不构成失败，建议后续卡文直接写模块模式。
- **D2（第 1 项备注）** 两份 README 的扩围登记写在卡内「交接记录·施工记录（qoder）」段，而非「工作笔记（按时间追加）」段；内容明确、可追溯，仅格式位置提示。
- **D3（第 3 项备注）** `navigation/verification/README.md:22` 称「12 个方案、49 个套件」，实测 catalog 为 12 方案/61 套件/3 场景。该文本在父提交中逐字节相同，非本提交引入（迁移要求 R100/R097），建议后续文档 pass 订正。
- **D4（第 4/6 项备注）** 新路径包内存在未跟踪 `__pycache__`（cpython-38/310/313 `.pyc`，含 tests 与 verification 子目录），git 已忽略、不入提交、不影响按要求排除 `__pycache__` 的扫描；提示实跑曾在包内生成字节码，后续可在验收命令统一 `-B`（runner 已设 `PYTHONDONTWRITEBYTECODE=1`）。
- **D5（第 6 项备注）** `navigation/verification/verification/catalog.py:8` docstring 仍写「even when this package is installed outside ws/src」；字节不变迁移的必然残留，纯注释措辞，建议下次触碰该文件时顺手更新。

## 四、实跑命令与关键输出摘录

1. 提交面：
   - `git rev-parse HEAD` → `66f14e40cde3b3b46ec4bede77ceea66aa21cb0b`；`git rev-parse origin/main` → 同值。
   - `git show --stat 66f14e40` → 29 files changed, 866 insertions(+), 4 deletions(-)。
   - `git diff --name-status -M 654477eb 66f14e40 | awk '{print $1}' | sort | uniq -c` → `12 A / 3 M / 1 R097 / 13 R100`。
   - `git ls-tree -r --name-only HEAD | grep -c '^ws/src/navigation/verification/'` → `0`；工作区 `ws/src/navigation/` 仅 `README.md`、`safety`。
   - `find <证据目录> -name '*.py' -o -name '*.sh' -o -name '*.launch' | wc -l` → `0`；目录构成 7 `.log`＋5 `.txt`＋1 `.md`。
   - `git ls-tree -r HEAD -- <证据目录> | wc -l` → 12；`git ls-files --error-unmatch <证据目录>/r306j_code_diffstat.txt` → 未匹配（未跟踪）。
2. 字节等价（`git cat-file blob <rev>:<path> | sha256sum`，新旧同值）：
   - `criteria/README.md` 19df87e1…；`plans/README.md` 44eb2c1d…；`pyproject.toml` b063ffde…；`tests/test_verification.py` ed1c7b44…；`verification/__init__.py` 6957dfe4…；`__main__.py` 13a1a5b3…；`catalog.py` 3bbfe7fc…；`cli.py` 70fe7772…；`criteria.py` 225cc469…；`evaluator.py` 2f74cd04…；`models.py` 7378c429…；`runner.py` 2041bf1a…；`spec.py` 4d478d8e…（13/13 SAME）。
   - `README.md` 旧 `386cdcca…` → 新 `2ca8de19…`；`git diff -M 654477eb 66f14e40 -- <README>` → 仅 `-export PYTHONPATH=ws/src/navigation/verification` / `+export PYTHONPATH=navigation/verification`。
   - `git diff 654477eb 66f14e40 -- scripts/dev/dev.py` → 仅 `pkg = … / 'ws/src/navigation/verification'` → `… / 'navigation/verification'`。
3. 引用面：
   - `grep -rn --exclude-dir=__pycache__ 'ws/src/navigation/verification' scripts navigation docker tooling ws subprojects web docs .qoder` → 无输出（rc=1）。
   - `git grep -n 'ws/src/navigation/verification' HEAD -- . ':!note' ':!.ai'` → `.github/workflows/ci.yml:84`、`:89`（仅此两处）。
   - `bash -c 'cd ws/src/navigation/verification/tests'` → `没有那个文件或目录`，rc=1；旧 PYTHONPATH `import verification` → `ModuleNotFoundError`，rc=1；新路径 import 成功。
   - `grep -n Verification navigation/README.md` → `:3` 导语、`:21` 组件行 `[Verification](verification/README.md)`，目标文件存在；`test -f` 两处链接目标均存在。
4. 自测：`cd navigation/verification/tests && python3 -B -m unittest -v test_verification` → `Ran 33 tests in 0.205s`、`OK`、rc=0；与留档 33 个用例名逐名相同；包根 discover → `Ran 0 tests in 0.000s`、`OK`、rc=0（＝`r306j_tests_discover_vacuous.log`）。
5. mapping：`PYTHONPATH=navigation/verification python3 -B -m verification run mapping` → `MAPPING_RC=0`，`counts {PASS:9, FAIL:0, INVALID:0, NOT_RUN:0, actual:9, expected:9}`，`verdict: PASS`；去耗时后与 `r306j_mapping.log`、`r306j_mapping_before.log` JSON 相等。
6. CLI/dev：
   - `… -m verification catalog` → rc=0，`plans:12 suites:61 scenarios:3`，与 `r306j_catalog.log` JSON 相等。
   - `python3 -B scripts/dev/dev.py verify mapping --quick` → rc=0，`verdict PASS`、quick=true、actual/expected=9/9，与 `r306j_dev_verify.log` JSON 相等。
   - `cd /tmp && PYTHONPATH=/home/jack/ysc-code/ros1-slam/navigation/verification python3 -B -m verification plan mapping` → rc=0，9 套件，与 `r306j_plan_from_tmp.log` JSON 相等；`catalog.REPO_ROOT` 打印 `/home/jack/ysc-code/ros1-slam`。
7. 证据自索引：
   - 工作区 `sha256sum -c r306j_sha256.txt` → 12 项全部 `成功`、rc=0；12 条＝7 日志＋4 清单/哈希件＋README，不含自身。
   - `rm -rf /tmp/r306j_l1_clean && git archive HEAD <证据目录> | tar -x -C /tmp/r306j_l1_clean` → 目录 12 件；`sha256sum -c` → `r306j_code_diffstat.txt: 没有那个文件或目录`，1 件失败，rc=1。
   - `wc -l r306j_code_diffstat.txt` → 29 行，摘要 `28 files changed, 854 insertions(+), 4 deletions(-)`；`git show --stat 66f14e40` 为 29/866。
8. 消费者语义：
   - `grep -n 'verification' tooling/build/profiles.json` → 无匹配（rc=1）；`git diff --stat 654477eb 66f14e40 -- tooling/build/profiles.json` → 空。
   - `grep -rn --include=package.xml --include=CMakeLists.txt --include='*.cmake' 'verification' ws/src navigation` → 0。
   - `find ws/install ws/devel ws/build workspaces/navigation -path '*/verification/verification/catalog.py' -o -path '*/dist-packages/verification' -o -name 'verification-*.dist-info'` → 0。
   - `docker/docker-compose.yml:106` → `../navigation:/opt/ros1-slam/navigation:ro`；`docker/` 内 `verification` 引用 0。

## 五、总评

**FAIL（阻断 2 项：B1、B2）。** 功能面证据全部独立复现通过：13 个 R100 文件逐字节相同、README/dev.py 各仅一行改指、33 项自测 OK、mapping 9/9 PASS、catalog 12 方案 rc=0、dev verify PASS、`/tmp` 下 plan rc=0 且仓库根发现成立；旧路径在九个指定活动目录与 HEAD 树中清零，构建闭包/代际安装树无关性也成立。阻断集中在两处：(1) 活动 GitHub Actions CI 仍引用旧路径，提交已推送 `origin/main`，下一次 push/PR 的验证入口两步将确定性失败，违反卡「全仓无活动旧路径引用」与证据 README「活跃引用仅两处」；(2) 证据自索引封入未提交且过期的 `r306j_code_diffstat.txt`，干净检出 `sha256sum -c` rc=1，且清单未反映终提交 29/866 的变更面。两项修复量均小：ci.yml 两处改指并在卡内登记扩围，diffstat 按终提交重生成入提交并重封索引（README 回填后同封），随后按本报告第四节命令复跑即可复审。
