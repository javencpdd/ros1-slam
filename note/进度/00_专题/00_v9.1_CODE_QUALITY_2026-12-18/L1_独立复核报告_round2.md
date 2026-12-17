# L1 独立复核报告（round2）· T-20261218-06（PASS）

- 复核身份：独立只读复核子会话（未参与 T-20261218-06 施工；只读审计，除本报告外未修改任何仓库文件，未 commit/push）
- 日期：2026-12-18（CST）
- 被审提交：`cf6b54863433ab2d307a838b4b6d10742b8d8978`（`fix(T-20261218-06): 按 L1 低项补齐有效源码覆盖与报告读数`），复核范围 `d6e4c3941347332dfc7daaf39f51fadad1396e2d..cf6b5486`
- 基线提交：`5d6e8e29048c5a5c51b059b8b598e46ec57495ab`
- 首轮报告：`note/进度/00_专题/00_v9.1_CODE_QUALITY_2026-12-18/L1_独立复核报告.md`（已于 `cf6b5486` 入库）
- 任务卡：`.ai/tasks/T-20261218-06.md`（代次 1；作用域：`navigation/platform/task_tools`、`navigation/algorithms/planning/local/spatial/scan/verify`、`subprojects/console/console`、`subprojects/simulation/ws/src/gazebo_sim/scripts`、`scripts/ops`、`note/进度/00_专题`、`note/04_配置改动diff.md`、`note/索引`、`note/编译`）
- 仓库状态：分支 `main`，工作树干净（复核前后 `git status --porcelain` 均空）；`git branch -vv` 为 `[origin/main: 领先 8]`，`git ls-remote --heads origin` 远端 main=`8e424707b47e45d45521ddb5a53197baff38ba9a`，`git merge-base --is-ancestor cf6b5486 origin/main` rc=1，未 push
- 复核方式：`git show/diff/numstat/check` 全文审读；`importlib` 加载 `code_metrics.py` 做轻量 `collect()`/分类/零 token 枚举核对（未重跑 ~100 秒全量 `find_clones`）；`/tmp` 临时 git 仓 `report()` 端到端冒烟；README/note04/JSON 逐项脚本比对；`getfacl` 检查；文档/基线/规范测试门禁复跑；未启动真实 ROS/MuJoCo/ONNX/GUI、真机/ARM 与构建

## 1. 复核范围

仅复核 `d6e4c394..cf6b5486`（1 个提交，9 文件，+158/-72，A1/M8：`scripts/ops/code_metrics.py`、`note/04_配置改动diff.md`、`note/进度/00_专题/00_v9.1_CODE_QUALITY_2026-12-18/` 下 README、docs_lint.txt、L1 复核报告、4 份 metrics json/txt）以及首轮报告 4 个低项（L1–L4）的处置。不修改被审内容，不重跑全量克隆扫描、真实运行时或镜像构建。

## 2. 检查表

| # | 检查项 | 实际读数/依据 | 结论 |
| --- | --- | --- | --- |
| 1 | 作用域合规 / diff 仅修 L1 低项 | `git diff --name-status d6e4c394..cf6b5486`：9 文件全部在任务卡白名单（`scripts/ops` 1、`note/进度/00_专题` 7、`note/04` 1）；改动内容限 `code_metrics.py` 部署前缀/输出字段、README/note/04 读数同步、metrics json/txt 重算、docs_lint 重采、首轮 L1 报告入库；`git diff --check` rc=0 | 成立 |
| 2 | 未 push / 工作树干净 | 本地领先 `origin/main` 8；远端 main=`8e424707`；`cf6b5486` 不在 `origin/main`；复核前后 `git status --porcelain` 均空 | 成立 |
| 3 | 旧失败证据/判据/阈值/安全链/真机路径未改 | 9 文件均在任务卡白名单与 `note/`（仅 md/txt/json，无新增代码）；diff 无既有证据目录、Safety/阈值/判据/真机/镜像路径变更；`note/04` 仅在本卡自有段（第 10266 行起）内原位更新 3 行（3/3），未动其他段 | 成立 |
| 4 | `code_metrics.py` 逻辑修改最小且未破坏 clone 算法 | diff 仅 3 处：`DEPLOY_PREFIXES` 增 `subprojects/simulation/tools/`；`collect()` 返回 `(files, zero_token_skipped, sorted(unclassified))` 并计数；`report()` 解包并写入 `zero_token_skipped`/`unclassified_code_files`、`emit_text` 打印。逐函数比对 `find_clones`/`python_tokens`/`generic_tokens`/`tokens_for`/`is_test`/`is_excluded`/`summarize` 与 `d6e4c394` 完全一致；`report()` 仅 3 行差异；内存编译通过；文件 401 行（README/note/04 一致）；`/tmp` 最小 git 仓 `report()` 冒烟返回正确（2 有效文件/1 零 token/`unclassified=['misc/u.py']`/精确重复组正常） | 成立 |
| 5 | 轻量 collect / 分类复核 | 当前工作树 `collect()`：有效文件 1593、`zero_token_skipped=40`、`unclassified=[]`、类别 `core=346 deploy=67 tests=616 vendor=564`；`subprojects/simulation/tools/passability/passability.py` 归 `deploy`（`backend=False`）；`tooling/skill/` 仍被排除；40 个零 token 文件含各空 `__init__.py`、GLM 头文件、`scripts/verify/multi_layer_probe.py`、`same_xy_query_probe.py`，与 README 说明吻合；8 个口径的 `files/raw_lines/lines/tokens` 由独立 collect 重算与 `metrics_after.json` 逐项相等 | 成立 |
| 6 | README 指标表 vs 最新 JSON | 脚本逐行解析 README §2 表 8 行：文件/原始行/有效行/token 前后值、token 重复率与行重复率前后值及 pp 差全部与 `metrics_before.json`/`metrics_after.json` 一致（17.48%→17.06%、18.16%→17.69%；一方自有 13.06%→12.38%、13.80%→13.02%；核心 8.57%→7.76%、8.53%→7.72%；测试 16.75%→16.15%、18.39%→17.62%；部署 3.54%→3.48%、3.23%→3.20%；后端 8.77%→7.78%、8.54%→7.60%；公共 6.77%→6.77%、6.95%→6.95%）；类别计数和 before 1589 / after 1593；README §3 公共模块 5 组（16/2/2/64/3 文件，1513/647/112/6697/825 行，15918/7093/977/65293/9419 token，1303/95/0/4767/517 dup，8.19/1.34/0.00/7.30/5.49%）与 JSON `common_files` 汇总一致；精确重复组前后各 3 组且成分一致；before top 首项 882/839/839 与 after top 首项 572/556/510 与 README 叙述吻合 | 成立 |
| 7 | README 口径补充 | README §1 已写明：`tooling/skill/`（技能夹具前缀）在排除清单；零 token 文件口径（空 `__init__.py`、纯注释头等被跳过，基线/优化后各 40，未分类 0）；`subprojects/simulation/tools/`（含 `passability.py`）归部署辅助；工具 401 行；输出同时记录 `zero_token_skipped` 与 `unclassified_code_files` | 成立（附 N2 文档小瑕） |
| 8 | note/04 数字同步 | note/04 本卡段更新为 1,589/1,593（零 token 40、未分类 0）、部署 3.54%→3.48%/3.23%→3.20%、全部 17.48%→17.06%/18.16%→17.69%、一方自有 13.06%→12.38%/13.80%→13.02%、测试 16.75%→16.15%/18.39%→17.62%、后端 8.77%→7.78%/8.54%→7.60%、公共 6.77%→6.77%/6.95%→6.95%（87 文件）、3 精确组、工具 401 行，与最新 JSON/README 逐项一致；`grep -c '^## ' note/04`=578，`compile_notes.py:44` `EXPECT['sec04']=578`，段头位于第 10266 行且未变 | 成立 |
| 9 | ACL（L3） | `getfacl -p` 核对 4 个新增源码文件（`scripts/ops/code_metrics.py`、`v_scan_p4_probe_common.sh`、`console_http_test_support.py`、`mj_bridge_core.py`）均已含 `user:ros1-slam:rwx`；证据文件（README、metrics json、docs_lint.txt、首轮 L1 报告）均含 `user:ros1-slam:rwx`；证据目录含 `user:ros1-slam:rwx` 与 `default:user:ros1-slam:rwx` | 成立 |
| 10 | `docs_lint.txt` 时点与内容（L2） | 记录时点 `2026-12-18T04:29:49+08:00`；读数 769 份 md、孤儿 611、戳失真 28、空件 0、同名 14 组（`README.md ×131`、`L1_独立复核报告.md ×74`）；独立复跑 `dev.py lint` 与记录逐字一致，且已包含 `cf6b5486` 入库的首轮 L1 报告（769=上轮 768+1；同名 L1 报告 74=73+1），**接受**；docs --check/compile_notes --check/baseline/docker lint 各段与复跑一致 | 成立 |
| 11 | 门禁复跑 | `dev.py docs --check` rc=0（43 页｜缺失/过期 0｜多余 0｜断链 0）；`compile_notes.py --check` rc=0（同上）；`verify_design_baseline.py` rc=0（15 页/32 原包及 AND 前置/AR 11、X 14、OPN 9）；`dev.py lint` rc=0（769/断链 0/孤儿 611/戳失真 28/空件 0/同名 14 组）；`bash docker/lint.sh` rc=0 | 成立 |
| 12 | `test_project_standards.py` 复跑 | Ran 77 tests，76 pass，1 fail：`test_real_documents_and_historical_contrast_are_valid` 断言 `25 != 24`，与首轮及 README 备注一致（既有红，非本提交引入；本提交未触及该脚本与标准正文） | 成立（既有红） |
| 13 | L4 CMake 增量安装缺口 | diff 未含任何 `CMakeLists.txt`（任务卡作用域亦不含），`gazebo_sim/CMakeLists.txt` 保持原 `file(GLOB ...)` 无 `CONFIGURE_DEPENDS`；本轮未做真实构建（NOT_RUN） | 保留风险（不判阻断） |
| 14 | 无未声明副作用 | 所有变更均在 9 文件内且属于本卡；`note/` 新增仅 `L1_独立复核报告.md`（md）；未写配置/阈值/判据/安全链/镜像；复核后工作树仍干净 | 成立 |

## 3. 首轮 4 个低项状态

| 项 | 首轮问题 | 本轮核验 | 状态 |
| --- | --- | --- | --- |
| L1 | 度量口径覆盖/表述偏差：`passability.py` 未分类被跳过；`tooling/skill/` 排除未写；40 个零 token 文件被静默丢弃导致“1,588 文件”表述不精确 | `subprojects/simulation/tools/` 纳入 `DEPLOY_PREFIXES`，`passability.py` 归 `deploy`；输出与 JSON/README/note04 均记录 `zero_token_skipped=40`、`unclassified_code_files=[]`；README 写明 `tooling/skill/` 排除与零 token 口径；before/after 全量读数与表/公共汇总/精确组同步且独立 collect 复算吻合 | **已修复** |
| L2 | `docs_lint.txt` 采集时点早于最终树（767/609/130） | 已重采为 769/611/131，并含首轮 L1 报告（74）与证据目录 README（131）；独立复跑逐字一致，rc=0；接受当前统计 | **已修复（已接受）** |
| L3 | 4 个新增源码文件无 `ros1-slam` ACL | 4 个新增源码文件与证据文件均经 `getfacl` 确认含 `user:ros1-slam:rwx`，目录含 default ACL | **已修复** |
| L4 | CMake `file(GLOB)` 无 `CONFIGURE_DEPENDS`，既有 build/devel 增量可能漏装 `mj_bridge_core.py` | 任务卡作用域不含 `CMakeLists.txt`，`cf6b5486` 未改动；真实构建/启动仍 NOT_RUN | **保留风险** |

## 4. 发现

### 阻断（0）
无。

### 中（0）
无。

### 低（2）
- **N1（新增）README §4 净行数说明仍留旧工具行数**：`README.md:61` 写“不含度量工具 392 行”，而工具实际为 401 行、README §1 与 `note/04` 均已更新为 401 行（首提交 392 + 本次净增 9 = 401）。仅文档内一处旧数字，不影响任何指标读数、表格数值与门禁；建议后续顺手改为 401。
- **L4（保留）CMake 增量构建自动安装缺口（NOT_RUN）**：同首轮，`gazebo_sim/CMakeLists.txt` 的 `file(GLOB ...)` 无 `CONFIGURE_DEPENDS`，既有已配置 build/devel 树直接增量 `make` 可能漏装 `mj_bridge_core.py`；因作用域不含 CMakeLists，如实列为保留风险，不判阻断，留待含 CMake 的切片或仿真镜像真实构建验证。

### 信息（3）
- **I1 首轮 L1 报告已入库**：`L1_独立复核报告.md` 作为新增文件随 `cf6b5486` 提交，文件名与内容未改；`docs_lint.txt` 的 769 份 md、孤儿 611、`L1_独立复核报告.md ×74`、`README.md ×131` 即含该报告与证据目录 README 的当前真实统计。
- **I2 README 分类条目未重复列出新前缀**：README §1“范围”段已明确 `subprojects/simulation/tools/`（含 `passability.py`）归部署辅助，但紧随其后的 `deploy_and_support` 分类条目只列 `docker/`、`scripts/`、`tooling/`、`web/...`、子项目 `scripts/`，未再列出该前缀；属表述冗余瑕疵，口径无歧义。
- **I3 `note/04` 本卡段为原位更新**：`cf6b5486` 对 `note/04` 的 3/3 改动全部落在本卡自有段（第 10266 行起）内，用于同步重算后的读数与工具行数，未触及任何历史段与旧记录。

## 5. Verdict

**PASS** — `d6e4c394..cf6b5486` 仅包含 9 个白名单内文件（+158/-72），工作树干净、本地领先 8 未 push、旧失败证据/判据/阈值/安全链/真机路径未改、`note/` 无新增代码。`code_metrics.py` 仅增部署前缀与 `zero_token_skipped`/`unclassified_code_files` 字段，clone 算法与全部辅助函数逐字未变，轻量 `collect()` 与 `/tmp` 冒烟验证通过；README §2 表、§3 公共模块汇总、精确重复组、残留高重复项、note/04 数字均与最新 JSON 逐项一致（before 1589 / after 1593、零 token 40、未分类 0）；ACL 已补齐 4 个新增源码与证据文件；`docs_lint.txt` 重采读数与独立复跑一致且包含已入库 L1 报告，接受；docs/compile_notes/baseline/lint/docker lint 复跑均为 rc=0，`test_project_standards.py` 维持既有 76/77（`25 != 24`）。首轮低项 L1/L2/L3 已修复，L4 作为作用域外保留风险如实记录。本轮发现 0 阻断 / 0 中 / 2 低（1 新增文档旧数字 + 1 保留 L4）/ 3 信息，不影响 PASS 结论。

## 6. 局限

- 按授权未重跑约 100 秒的全量 `find_clones`，未在 `5d6e8e29` worktree 重算 `metrics_before.json`；以独立 `collect()` 复算 after 的结构指标（文件/原始行/有效行/token）与 JSON 逐项吻合、JSON 内部 dup 率/精确组/top 列表一致、`/tmp` 最小仓 `report()` 冒烟通过作为交叉证据；克隆重复率数值取自归档 JSON 的一致性核对。
- `docs_lint.txt` 的 lint 统计经独立复跑与当前树一致（769 份 md），`test_project_standards.py` 维持既有红且未在基线 worktree 复验其历史存在性。
- 未启动真实 ROS1/ROS2、MuJoCo、ONNX、GUI、真机与 ARM，未做容器/镜像重建；CMake 增量安装结论仍为静态判断（NOT_RUN）。
- 本报告新建于 `note/进度/00_专题/00_v9.1_CODE_QUALITY_2026-12-18/L1_独立复核报告_round2.md`，除此之外未修改任何文件、未 commit/push。
