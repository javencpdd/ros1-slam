# 82af112fc0f7 · 增量 L1 复核（N1 闭合）：`verify_bundle.sh` 迁出 `note/` 至 `scripts/verify`

- 复核身份：unit=`qoder-l1-n1delta`，session=`l1-n1delta-20261205`，形态=同工具独立审查单元（只读，未参与本提交施工，不修改源码与 `.ai/` 黑板）。
- 被复核提交：`82af112fc0f72dbbb22872c51068e6051f2c8a4f`
  - 标题：`chore(verify): 证据脚本迁出 note/ 至 scripts/verify（L1-N1）`
  - 作者/时间：jack，2026-12-05 04:06:40 +0800；审查时 HEAD==被复核提交，工作树仅主报告未跟踪。
- 基线提交：`3f29bbaa1b9a8b48defa1d32ec464ec9560df500`（主 L1 被审提交）。
- 主报告（相对路径，同目录）：`L1_review_3f29bbaa.md`（九项 PASS、无阻断；N1 指出 `note/` 下存在可执行 .sh 违反 `note/09` 第 10 条）。
- 复核范围：仅判 N1 是否闭合、原九项结论是否继续有效、修复是否引入新问题；不重审九项本体。
- 日期：2026-12-05 CST。

## 1. 变更面恰为 R100 + README 一行

```
$ git show --stat 82af112f
 .../install_sim_profile_b099dbd1/README.md                        | 2 +-
 .../verify_bundle.sh => scripts/verify/install_sim_profile_bundle.sh | 0
 2 files changed, 1 insertion(+), 1 deletion(-)

$ git diff 3f29bbaa..82af112f --name-status
M    note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/install_sim_profile_b099dbd1/README.md
R100 note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/install_sim_profile_b099dbd1/verify_bundle.sh    scripts/verify/install_sim_profile_bundle.sh
```

结论：**PASS**。变更恰为一条 R100 重命名（相似度 100%）与证据目录 README.md 单行修改（±1），无其他文件。

## 2. 字节一致性：旧 blob 与新文件 sha256 全等

```
$ git show 3f29bbaa:note/进度/…/install_sim_profile_b099dbd1/verify_bundle.sh | sha256sum
60b895bbb91b06da840cfb52ce30fc8819bc048270319539c3b85f9319063fd2  -
$ sha256sum scripts/verify/install_sim_profile_bundle.sh
60b895bbb91b06da840cfb52ce30fc8819bc048270319539c3b85f9319063fd2  scripts/verify/install_sim_profile_bundle.sh
$ bash -n scripts/verify/install_sim_profile_bundle.sh → OK（rc=0）
```

- git 对象层佐证：新旧两路均指向同一 blob `44b64baf274cccc8b7f1d8d363ba7baef8752bad`（`git ls-tree` 两处读数相同），模式均为 `100644`（与原文件一致，调用方式不变，仍经 `bash` 执行）。
- 结论：**PASS**，字节一致，语法完好。

## 3. 内容未变：无任何语义修改

- `git diff` 判 R100（100% 相似）即行级内容零差异；叠加 §2 的 sha256 全等与同一 blob id，可判定除路径与文件名外无任何语义修改。
- 结论：**PASS**。

## 4. `note/` 下残留可执行脚本清单

- 本证据目录 `install_sim_profile_b099dbd1/` 现存文件：`generation_identity.json`、`generation_install_ready.json`、`L1_review_3f29bbaa.md`、`nine_items_check.txt`、`README.md`、`regression_tests.txt`、`robot_extrinsics.installed.json`、`run_sim_profile/`（目录）、`verify_bundle.txt` —— **已无 .sh**（`verify_bundle.sh` 已迁出）。
- 全仓 `note/` 现存跟踪代码文件：`git ls-files 'note/**/*.sh'` = **53** 个、`git ls-files 'note/**/*.py'` = **85** 个，全部为 v7/v8/p2 等历史证据快照（如 `v8_map_loc_2026-11-24/*.sh`、`v7/S1/…/证据/scripts/*.py`）。
- 判定：按 `note/09:117-121` 第 10 条「历史目录里既有的代码快照按旧证据不回改、不追溯删除，只做清单、不新增（先例 R828）」，上述存量不构成本提交问题；本提交**未在 `note/` 新增**任何 .sh/.py。N1 所指的本代际违规文件已出清。
- 结论：**PASS**（N1 直接对象闭合；存量历史快照按纪律只做清单）。

## 5. 旧路径引用已无活引用；README 指针已更新

- 全仓检索 `verify_bundle.sh`（排除 .git）仅 1 处命中：`L1_review_3f29bbaa.md:161` —— 主报告 N1 段对违规文件的历史陈述，属复核留档原文，**不是**活引用，无需回改。
- 证据目录 `README.md` §8 文件清单（`:112`）已更新：删除旧 `verify_bundle.sh` 条目，改为「`verify_bundle.txt`：安装包清点与宿主侧 verify_install 留档（rc=2，路径语义预期）；对应脚本按 L1-N1 已自本目录迁至 `scripts/verify/install_sim_profile_bundle.sh`（内容字节一致，sha `60b895bb…`）」——新路径正确、字节一致的说明与 §2 实测 sha 前缀吻合。
- 结论：**PASS**，无指向旧路径的活引用。

## 6. 安装代际 `b099dbd1` 身份不受影响

- `generation_identity.json`：`build_key=b099dbd16742…`；`roots`/`packages` 全部位于 `ws/src`、`navigation/`、`subprojects/simulation/ws/src` 与 `/opt/ros1-slam/workspaces/…/b099dbd1…/` 安装空间，**无任何 `note/` 或 `scripts/verify` 路径**。
- `profiles_sha256=4e8bada8…` 与实物 `sha256sum tooling/build/profiles.json` = `4e8bada8f748c93fa1598fe275a0432c7138eb68ec3c47e6963c5ab8645bf529` **完全一致**，且 `profiles.json` 内无 `note/`、`scripts/verify` 字样。
- 构建配置面检索（`*.json`/`CMakeLists.txt`/`*.cmake`/`Makefile` 中 `scripts/verify`）：仅命中 `.ai/state.json` 的任务作用域清单（非构建输入），**无构建输入引用 `scripts/verify`**。
- 被迁移文件是宿主侧 verify_install 证据运行脚本（产出 `verify_bundle.txt` 留档），不参与代际构建；移动不触及安装物、`build_key`、`package_sources_sha256`、`builder_sha256`、`environment_sha256` 及九项验收的任何读数。
- 结论：**PASS**。

## 7. 作用域边界：未动源码/导航/子项目/黑板

```
$ git show --name-only --format="" 82af112f
note/进度/…/install_sim_profile_b099dbd1/README.md
scripts/verify/install_sim_profile_bundle.sh
```

- 未触及 `ws/src`、`navigation/`、`subprojects/`、`.ai/` 任何文件；`scripts/verify/` 是既有验证脚本集合（本提交仅在其中新增迁入的 1 个文件）。
- 结论：**PASS**。

## 8. 最终结论

**N1 闭合；原九项 PASS 结论继续有效；未引入新问题；无阻断项。**

1. N1 闭合：违规 .sh 已按主报告建议迁至 `scripts/verify/install_sim_profile_bundle.sh`，内容字节一致（sha256 `60b895b…fd2` 全等、同一 blob `44b64ba…`、`bash -n` 通过）；证据目录已无 .sh；README §8 指针更新且注明字节一致；全仓无活引用残留。
2. 九项结论不受影响：修复仅动一个证据运行脚本的路径与 README 一行文字，未触及源码、构建输入、安装代际身份与任何读数；§6 的代际身份互锁（`profiles.json` sha = `profiles_sha256`）不变。
3. 无新问题：README 新措辞与实测 sha 前缀吻合，路径指向真实存在的文件；历史报告中的旧路径陈述属留档原文，符合「旧证据不回改」。
4. `note/` 存量 53 个 .sh + 85 个 .py 为历史证据快照，按第 10 条先例只做清单、不追溯删除；本提交未新增。

**剩余义务**：主报告 N2–N8（extrinsics 顶层未知键白名单、identity body 的仿真域硬约束、`t2_status` 必填对齐、`nine_items_check.txt` 措辞、证据溯源限定、负控命令留档、检索口径限定）不因本修复消失，仍作为剩余义务由施工方后续处置。

## 声明

本次复核为只读：未修改任何源码、配置或 `.ai/` 黑板文件，未执行构建、ROS 运行、网络访问或 commit；唯一新建文件即本报告 `install_sim_profile_b099dbd1/L1_addendum_82af112f.md`。全部结论来自只读 git 命令、文件阅读与 sha256/语法检查，证据可按上文命令复算。
