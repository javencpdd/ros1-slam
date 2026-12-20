# 2026-12-20 · 更新 docker/README.md 到 v9.1 当前口径

> 最新更新时间：2026-12-20 CST。任务 `T-20261220-11`。基线 HEAD `641db14c25cd1434ea6a5183265433416a4d5842`。

## 改动

- 顶部更新时间 `2026-11-30 → 2026-12-20`，说明改为 v9.1 当前仿真操作口径。
- 去除 `note/进度/v8/M5/26-10-29/R1120.md`、`R1121.md` 及 `note/进度/v8/M5/26-11-03/R1122–R1126` 的旧 v8 链接与「原命令/证据」链接，改为 R1120–R1126 历史记录文字；现行状态统一指 `../note/进度/README.md`。
- 修复服务表 `rosbridge` 行重复粘贴的一段说明。
- 保留 `Lite3` 真实机型名、Docker/镜像命令与 `v9.1` 当前入口链接；不改 Dockerfile/Compose/脚本与配置。

## 验证读数

- `git grep -nE 'v8|V8' -- docker/README.md` 零命中（rc=1）。
- `python3 -B scripts/dev/dev.py docs --check` → `[check] 一致`（43 页、断链 0），rc=0。
- `python3 -B scripts/dev/dev.py lint` → rc=0（断链 0；孤儿/戳失真为既有提示）。
- `git diff --check` rc=0。

## 边界

- 只 commit 不 push；未进真机、未跑 ARM（真机/ARM NOT_RUN）；未启动 Gazebo/容器。
- `note/` 仅本文档与 L1 报告，无代码/脚本副本；`/home/ysc` 只读未写。
