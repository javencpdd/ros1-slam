# v9.1 设计同步与 CI 漂移修复（2026-12-03）

> 任务 `T-20261202-03` 的 P0 治理切片；不改业务架构、不删弱校验器。

## 1. 漂移定位

| 项 | 事实 |
|---|---|
| 失败项 | `设计核验失败：Git 正文漂移 docs/architecture/13_总体架构整合与冻结审查.md` |
| 根因提交 | `f907ffd6`（2026-12-01，主理人批准"正式复核改由未参与提交的独立审查单元执行"） |
| 受影响正文 | `13_总体架构整合与冻结审查.md`（1 行）、`施工计划.md`（4 行） |
| 未同步处 | `docs/architecture/版本映射.json` 的 `content_sha256` 仍是签发时旧值 |
| 性质 | **已批准流程调整未同步元数据**，不是未授权业务架构变更 |

## 2. 修复

1. 版本映射仅更新两条 `content_sha256`：
   - `13`：`926bab53…` → `d26ad56a…`
   - `plan`：`866a9bf6…` → `ec3f7669…`
   - `source_sha256`（Notion 原文）保持不变——Git 侧已变、Notion 侧未变。
2. CI 暴露的另外两处既有治理漂移：
   - R2-06 外置 Safety 的三个组件未登记：`v8.fw.safety_core`、`v8.fw.safety_candidate_adapter`、`v8.fw.permit_keeper` 补入 `contracts/expected_components.txt`（runtime 类）。
   - `scripts/console` 空目录与 P3 归属守卫冲突，已删除（无文件，git 无内容变更）。
3. 未改：正文、判据、校验器、冻结阈值、历史裁决。

## 3. CI 本地结果（原始输出在本目录）

| 步骤 | rc | 文件 |
|---|---|---|
| 设计基线 | 0 | `design.txt` |
| 工程标准 + selftest | 0 / 0 | `standards*.txt` |
| SYN / PYST | 0 / 0 | `syn.txt` / `pyst.txt` |
| 契约层 32 项 | 0 | `contracts.txt` |
| 注册表层 29 项 | 0 | `registry.txt` |
| 组合 / 适配 / 编排 | 0 / 0 / 0 | 同名 |
| 解耦守卫 9 项 | 0 | `decoupling.txt` |
| 验证入口自测 | 0 | `verification_selftest.txt` |
| integration quick | 0 | `integration_quick.txt` |
| `dev.py status` | 0 | `dev_status.txt` |
| 协作层 5 套 | 全 0 | `test_bridge_*.txt` / `test_crosshost.txt` |
| compose 语法 | 0 | `compose.txt` |
| Docker 入口 11 项 | 0 | `docker_entrypoints.txt` |

> 云端 GitHub CI 未运行（无 push），不得声明云端通过；以上仅为本地复现。

## 4. Notion 待同步清单（无权限，交主理人）

1. `13｜总体架构整合与冻结审查`：同步 `f907ffd6` 的复核机制段落（同工具独立子代理可承担正式 L1）。
2. `施工计划`：同步对应 4 行流程表述。
3. 同步后需按流程回填 `source_sha256` 并重跑带 `--notion-snapshot` 的校验。
