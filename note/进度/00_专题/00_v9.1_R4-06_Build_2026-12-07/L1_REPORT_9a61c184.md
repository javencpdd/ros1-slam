# L1 独立复核 · R4-06C · 9a61c184

- 提交：`9a61c184cceebf080c0768a6a9d6268b834089af`（docs，note-only 14 文件 +1448）
- 任务卡：T-20261207-41；基线 fc3189ab。只读复核，未改源码。

## 复跑结果

| 项 | 命令 | 实测 | 结论 |
|---|---|---|---|
| 错 env sha | `--plan --workspaces-root ... --abi x86_64 --environment-sha256 abc` | rc=2，`generated workspace layout requires a pinned environment SHA-256` | 与 neg_env 一致 |
| PROFILE=core | `PROFILE=core bash docker/build.sh --plan` | rc=2，原文一致 | 过 |
| SLIM=1 | `SLIM=1 bash docker/build.sh --plan` | rc=2，原文一致 | 过 |
| 正常 plan | `--plan` | rc=0，JSON `packages`=43 | 与 plan.summary 一致 |
| 缺根 plan | `--workspaces-root /tmp/l1_mr_$$`（pre-absent） | rc=0，post-absent，创建 0 文件 | 只读无副作用成立 |
| arm64 plan | `--plan --workspaces-root ... --abi arm64 --environment-sha256 <64hex>` | rc=0，计划不写 ABI 拒绝 | README 明示"拒绝须在构建/加载层验证，BLD-T06 NOT_RUN"，无夸称 |

README_F 亦明示 BLD-T03/T07/T08 保持 NOT_RUN。

## 安装态反向导入负控

`evidence_f/ws_src_imports.count` = `ws_src_imports=0`。复跑：

- `/opt/ros1-slam/` 仅存空目录 `workspaces/`（mtime 12月5日），代际 `44cfd73e` 安装树已不在本机，无法对该树重放同一 grep。
- 现存三处 `dist-packages`（far_overlay/devel、simulation/ws/devel、simulation/ws/install）引用 `/opt/ros1-slam/ws/src` 的 .py 计数均 = **0**，与记录数字相符。

## 判定

**PASS（附残留）**：四项证据均可复现；负控 rc/文案、43 包、缺根 0 文件、arm64 无夸称全部成立。残留：44cfd73e 代际树缺失，其 0 计数由现存安装树佐证而非原树重放；T03/T06/T07/T08 维持 NOT_RUN。

复核 SHA：`9a61c184cceebf080c0768a6a9d6268b834089af`（HEAD 同提交，工作区 clean）