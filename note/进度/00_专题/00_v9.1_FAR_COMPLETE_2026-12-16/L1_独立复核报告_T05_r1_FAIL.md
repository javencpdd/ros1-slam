# L1 独立复核报告 · T-20261216-05 · round1（FAIL）

- 复核员：独立只读 L1 审计子会话；日期：2026-12-16（CST）
- 复核对象：`cef4f4ad`（FAR 上游内迁前半 + T-04 hotfix）、`1e747497`（实现主体）、`33d07109`（证据/文档）；HEAD=`33d07109`，基线 `ae34ee8b`
- 证据目录：`note/进度/00_专题/00_v9.1_FAR_COMPLETE_2026-12-16/`
- 仓库状态：`git status` 干净；`origin/main..main` = 8（未 push）；复核未改文件/git

## 1. 检查表

| # | 检查项 | 结果 | 读数 |
|---|---|---|---|
| 1 | 作用域/卫生 | **FAIL** | `1e747497` 改 `docker/docker-compose.yml`，不在任务卡初始白名单；其余 81 路径在白名单内；未 push |
| 2 | 内迁/构建闭包 | PASS | 38+4 件 R100 迁入 `global/spatial/{far_planner,visibility_graph_msg}`；旧 tracked build.sh/env.sh/src/CMakeLists 删除；profiles/exec_depend/CMake config 安装齐；plan x86=48/robot=35 均含 far 三包 |
| 3 | 构建代际证据 | PASS | 重算 generation 得 `0da3e4ae…`；identity/ready sha 与容器一致；verify_install rc=0；far_planner 二进制 `f5ba7430…`；config/launch/msg 齐；源/install far_node/far_stack 同哈希；rospack/roslaunch --nodes 正常 |
| 4 | 适配器与测试 | PASS（1 处边角） | `complete_task_identity`、默认 `reference_frame`、删死 `on_waypoint(seq=)`；FAR 套件 79 OK（1 skip）；显式身份/负控仍通过 |
| 5 | Overlay/隔离守卫 | PASS | active 代码无 source/mount far_overlay；test_nav_isolation 39 OK、v3 selftest 10/10（T3 仍红）；白名单仅 `far_planner/`；note/07 §九 hash 相符 |
| 6 | T-04 hotfix | PASS | package_index map2d_test_double + 计数 43/10；framework 31 OK |
| 7 | 文档/诚实性 | PASS（1 处证据失准） | 文档与实物一致；真机/ARM NOT_RUN；code_checks 仍留 9bc 草稿行与 568/569 口径差 |

## 2. 阻塞问题

1. `1e747497` 修改 `docker/docker-compose.yml` 越出任务卡初始白名单（协作红线 2），需扩大作用域后重登记或拆卡。
2. `code_checks.txt` 声称 all paths within card scope，与实际改动的 `docker/docker-compose.yml` 矛盾。

## 3. 非阻塞

- `code_checks.txt` 留 `generation key candidate: 9bc0467b… (fill after completion)` 草稿行，`568 != 537` 与 docs_lint 569 口径不一致。
- `complete_task_identity` 对显式但非 dict 的 `reference_identity` 会补造身份（现有负控不受影响）。
- 任务卡状态尚未收口（工作笔记/交接）。

## 4. Verdict

**FAIL（round1）** — 功能、构建闭包、安装代际、适配器/测试、隔离窄例外与 T-04 hotfix 实测与证据相符；唯一阻塞为 `docker-compose.yml` 越出任务卡初始白名单及 `code_checks.txt` 范围声明失实。
