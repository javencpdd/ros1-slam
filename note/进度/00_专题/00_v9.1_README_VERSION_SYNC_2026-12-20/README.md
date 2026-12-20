# 2026-12-20 · 更新项目 README 的 v8 遗留措辞

> 最新更新时间：2026-12-20 CST。任务 `T-20261220-09`。基线 HEAD `9984a8561d819be95ff7b7fb3f9b08b17c1ab2b0`（建卡命令基线值未入卡，已在任务工作笔记订正）。

## 范围与改动

共 36 个 README 文件，均为文档措辞/链接更新，不改代码/配置/行为：

- 旧预检措辞：`docker/README.md:142` 的「通过原v8预检」改为「通过窗口预检」（与 `scripts/verify/nav_window_preflight.sh` 一致）。
- 当前进度链接：活跃 README 中指向 `note/进度/v8/README.md` 的当前状态/进度入口改为 `note/进度/README.md`；按各 README 实际目录层级修正相对路径（含 `ndt_odom_monitor`、support、local_native、adapters、orchestrator、probe_mode3、registry、scenarios、validator、boundary 等 13 个文件的坏链）。
- 当前平台/应用称谓：导航平台、app、仿真入口、manifest 等去掉 `v8` 修饰；`registry/data/manifests` 与 `framework/fixtures/manifests` README 的 `v8.*` 前缀按实际清单改为 `nav.*`，并订正计数为 registry 13 件、framework 54 件（52 `nav.fw.*` + 2 其他 `nav.*`）、现读交集 4 件（`nav.fw.carrier`、`nav.fw.global3d_topic`、`nav.fw.local_native`、`nav.fw.map_file`）。
- 旧路径/历史链接：`docs/contracts`、`navigation`、`web`、`ndt_odom_monitor` 等 README 中引用旧 `v8_platform`/`v8_algorithm`/`v8_msgs`/`v8_ndt_odom` 的当前说明改为中性表述；仍存在且可复现的历史证据/R1120–R1126/历史专题链接保留，不虚构「已清理」。
- 版本口径：`note/进度/README.md` 去掉「v8 现行」，改为 v9.1 当前入口与 v8 及更早已冻结；`tooling/standards/README.md` 示例改为 v9.1 当前规划版本；`web/README.md` 历史文案说明去掉 v8.1 现行措辞。
- 保留边界：`a5_v8x1_*` 脚本/资产文件名（`regression/README.md`、`locomotion_lab/dynamics/README.md`）、`V8BD`/`V8TM` 协议 magic、Lite3 真实机型/资产名（`Lite3.urdf`、`lite3_robot_v2.json` 等）、历史 `note/进度/v8` 证据链接与 `data/maps` 中真实文件名保留。

## 验证读数

- 活跃 README 扫描（排除 note/data/archive/third_party/thirdparty）残余仅为：`a5_v8x1_*` 文件名 8 行、`V8BD`/`V8TM` magic 2 行，以及仍有效的历史证据/历史计划书链接（root P4、docker R1120–R1126、docker/foxglove、scan、nav_bt、framework、gazebo_sim）行；无当前口径 v8 残留。
- `python3 -B scripts/dev/dev.py docs --check` → `[check] 一致`（43 页、缺失/过期 0、多余 0、断链 0），rc=0。
- `git diff --check` rc=0；改动 36 个 README 全部在任务卡作用域白名单内，越界 0；改动 README 中指向 `note/` 的相对链接全部可解析（0 坏链）。
- `scripts/dev/dev.py lint` rc=5：3 条断链均为 `note/进度/00_专题` 中 T-06/T-08 归档 L1 报告内嵌相对链接（既有；本卡未触碰）；孤儿/戳失真为既有提示。

## 独立 L1 复核与低项处置

- 首轮独立 L1（`L1_独立复核报告.md`，被审提交 `d006392daba63d4d4015bd27ce03dd8700f79750`）：结论 FAIL，blocker 1 / medium 1 / low 1 / info 2。
- B-01（历史链接与「已清理」不实表述）：已恢复仍存在的历史证据/R1120–R1126/历史专题链接与原文，删除「已从工作树清理」的错误表述。
- M-01（进度链接相对层级错误）：已按 13 个 README 所在目录修正 `note/进度/README.md` 等相对路径；抽查本卡触碰 README 的 `note/` 链接 0 坏链。
- L-01（manifest 计数存量失真）：已按实物订正 registry 13 件、framework 54 件（52 `nav.fw.*` + 2 其他 `nav.*`）、交集 4 件。

## 边界

- 只 commit 不 push；未进真机、未跑 ARM（真机/ARM NOT_RUN）；未启动 Gazebo/容器。
- 旧失败证据与历史面不回改；`/home/ysc` 只读未写；`note/` 仅本文档，无可执行代码。
