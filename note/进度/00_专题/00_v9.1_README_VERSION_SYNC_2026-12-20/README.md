# 2026-12-20 · 更新项目 README 的 v8 遗留措辞

> 最新更新时间：2026-12-20 CST。任务 `T-20261220-09`。基线 HEAD `9984a8561d819be95ff7b7fb3f9b08b17c1ab2b0`（建卡命令基线值未入卡，已在任务工作笔记订正）。

## 范围与改动

共 36 个 README 文件（+60/−62），均为文档措辞更新，不改代码/配置/行为：

- 旧预检措辞：`docker/README.md:142` 的「通过原v8预检」改为「通过窗口预检」（与 `scripts/verify/nav_window_preflight.sh` 一致）。
- 当前进度链接：活跃 README 中指向 `note/进度/v8/README.md` 的当前状态/进度入口改为 `note/进度/README.md`（含 `ndt_odom_monitor`、support、local_native、adapters、orchestrator、probe_mode3、registry、scenarios、validator、boundary 等 14 处）。
- 当前平台/应用称谓：导航平台、app、仿真入口、manifest 等去掉 `v8` 修饰；`registry/data/manifests` 与 `framework/fixtures/manifests` README 的 `v8.*` 前缀按实际 14 件 manifest 改为 `nav.*`。
- 旧路径/历史链接：`docs/contracts`、`navigation`、`web`、`docker`、`docker/foxglove`、`gazebo_sim`、`scan`、`ndt_odom_monitor` 等 README 中引用旧 `v8_platform`/`v8_algorithm`/`v8_msgs`/`v8_ndt_odom` 与 v8 历史证据路径的当前说明改为中性表述或「历史记录/git 历史可查」，避免 active README 继续以 v8 为现行口径。
- 版本口径：`note/进度/README.md` 去掉「v8 现行」，改为 v9.1 当前入口与 v8 及更早已冻结；`tooling/standards/README.md` 示例改为 v9.1 当前规划版本；`web/README.md` 历史文案说明去掉 v8.1 现行措辞。
- 保留边界：`a5_v8x1_*` 脚本/资产文件名（`regression/README.md`、`locomotion_lab/dynamics/README.md`）、`V8BD`/`V8TM` 协议 magic、Lite3 真实机型/资产名（`Lite3.urdf`、`lite3_robot_v2.json` 等）与 `data/maps` 中真实文件名保留；历史 `note/进度/v8` 路径与资产引用未重命名。

## 验证读数

- 活跃 README 扫描（排除 note/data/archive/third_party/thirdparty）仅剩：`a5_v8x1_*` 文件名 8 行（regression 6、locomotion_lab 2）与 `V8BD`/`V8TM` magic 2 行；无当前口径 v8 残留。
- `python3 -B scripts/dev/dev.py docs --check` → `[check] 一致`（43 页、缺失/过期 0、多余 0、断链 0），rc=0。
- `git diff --check` rc=0；改动文件 36 个全部在任务卡作用域白名单内，越界 0。
- `scripts/dev/dev.py lint` rc=5：3 条断链均为 `note/进度/00_专题` 中 T-06/T-08 归档 L1 报告内嵌相对链接（既有；本卡未触碰）；孤儿/戳失真为既有提示。

## 边界

- 只 commit 不 push；未进真机、未跑 ARM（真机/ARM NOT_RUN）；未启动 Gazebo/容器。
- 旧失败证据与历史面不回改；`/home/ysc` 只读未写；`note/` 仅本文档，无可执行代码。
