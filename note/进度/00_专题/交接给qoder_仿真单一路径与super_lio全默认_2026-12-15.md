# 交接给 qoder：仿真单一路径收敛（C）与 super_lio 全默认（2026-12-15）

> 主理人裁定（2026-12-15，用户确认）：
> 1. **two_floor 选 C**：把仿真路径收敛为单一权威 `subprojects/simulation/ws`，彻底退役 `sim_ws` 别名与旧版本环境变量；不怕工程量，一次做净。
> 2. **默认 estimator 全部切 super_lio**：不再分“在线建图/导航/demo/存图栈”多套默认；所有默认入口与 Console 主栈统一 super_lio，存图由 super_lio 适配层补齐。
> 3. **不得再引入含 `v8` 的新命名**：新卡名、目录、文件、脚本、变量、话题、组件 ID 一律不带 `v8`；现有历史 `V8_SIM_ROOT` 变量在卡内退役，不新增同类命名。
> 施工顺序：`T-20261215-08`（C 单一路径 + two_floor 运行级）→ `T-20261215-09`（super_lio 全默认 + 存图适配）。后卡 `blocked_by` 前卡。

## 0. 现读事实（本文件撰写时）

- Bridge：`epoch=3001`，施工权空；唯一未结束卡为 `T-20261208-25`（human blocked，two_floor 离线路径修复；其 scope 仍写旧目录 `lite3_gazebo_sim`，已过时，不复活）。
- 仿真路径双视图：
  - `docker/docker-compose.yml` 同时挂 `../subprojects/simulation/ws:/opt/ros1-slam/sim_ws` 与 `/opt/ros1-slam/subprojects/simulation/ws`；
  - `navigation/platform/nav_platform/src/nav_platform/assembly/app_config.py` 的 `_path()` 有 `NAV_INSTALL_PREFIX`、`V8_SIM_ROOT`（`sim_ws` 前缀）与仓根分支；
  - 现读活面约 77 处 `sim_ws` 引用（`navigation/`、`subprojects/simulation/ws/src/`、`scripts/`、`docker/`、`tooling/`、`configs/` 等；不含历史 `note/`）。
  - `docker/runtime_env.sh`、`docker/Dockerfile`、`docker/docker-compose.yml` 仍以 `sim_ws` 作为开发/运行路径。
- 安装代际：容器默认 `NAV_INSTALL_PREFIX=…/workspaces/navigation/x86_sim/x86_64/c2e0fac6…/install` 的 `share/v8_simulation/config/sim_backends.yaml` 仍是旧副本（old allowlist）；仓内 `subprojects/simulation/ws/src/simulation/config/sim_backends.yaml` 已有 canonical 路径与当前 `gazebo_sim` allowlist。
- estimator 现状：`m1_mapping.launch`、`m2_mapping.launch`、`lio_sim.launch`、`scan_nav_sim.launch` 默认均 `faster_lio`；真机 `lio_mapping.launch`/`mode_mapping.launch` 直接 include `faster_lio_adapter`；Console 主栈 `mapping_m1`/`scan_flat`/`scan_ramp` 沿默认；另有 `*_super` 重复栈。`mapping_save` 当前是 faster_lio 专用 `pcd_save` 链（Console 自有目录）。
- super_lio 存图边界：上游 `save_map` 路径由编译期 ROOT 拼接、机器不可控，两 yaml 均 `save_map:false`；T-02 已披露。全默认 super_lio 时必须在 `super_lio_adapter` 项目侧实现 PCD 导出/归档，不改上游 `save_map` 依赖。
- 命名边界：`note/` 历史证据可保留旧名；活面不得新引入 `v8_*` 命名。现有 `V8_SIM_ROOT` 作为待退役旧变量处理。

## 1. Card `T-20261215-08`：仿真单一路径收敛（C）与 two_floor 运行级

- Scope：`navigation/`、`subprojects/`、`scripts/`、`tooling/`、`configs/`、`docker/`、`README.md`、`note/04_配置改动diff.md`、`note/进度/00_专题/`，以及必要的活文档（`note/开发避坑指南/`、`note/架构/`、`tooling/build/README.md`、`docker/README.md`）。
- 目标口径：
  - **唯一权威路径**：宿主机仓库相对 `subprojects/simulation/ws`；容器内 `/opt/ros1-slam/subprojects/simulation/ws`。
  - 退役 `sim_ws` 别名与 `V8_SIM_ROOT` 特殊分支；`app_config._path()` 只保留「安装前缀 map 的包重定向 → 仓根/权威路径」。
  - `sim_backends.yaml` allowlist 只留 canonical 路径（`subprojects/simulation/ws/src/gazebo_sim/launch/app_world.launch`）；旧 `sim_ws/...` 项删除。
  - 更新 two_floor 场景 `apps/`、`graphs/`、`registry.json`、`scene.py`、`scene_manifest.json` 及生成工件（世界/地图/几何/任务内容字节不变，仅路径元数据与 manifest sha 变）。
- 必须完成：
  1. Docker/compose/runtime_env/Dockerfile/entrypoint/sim 脚本全部只走 canonical 路径；不再挂 `/opt/ros1-slam/sim_ws` 活别名（历史注释可按需留注，但活代码路径清零）。
  2. 平台 `app_config._path()` 去掉 `V8_SIM_ROOT`/`sim_ws` 分支（路径测试同步），`nav_maps.registry`、`two_floor_nav.py`、`scripts/verify/*`、Console/测试/活文档引用同步到 canonical 路径；活面 `sim_ws` 与旧环境变量引用清零（历史 note 除外，逐条白名单）。
  3. 重建 x86_sim 安装代际：使容器运行用的 `NAV_INSTALL_PREFIX/share/simulation/config/sim_backends.yaml`（当前包名）与源一致，不再落旧 c2e0 副本；记录新代际 identity。
  4. `two_floor` 五例运行级 `--execute`（`default` / `upstairs` / `downstairs` / `upper_detour` / `blocked`）有真实结果、窗口回执/日志、Gazebo/节点读数、到达/拒绝判据；`blocked` 应为预期拒绝；任何一例跑不起来须如实写阻塞与已做检查，**不得拿 plan rc=0 当运行级 PASS**。
  5. 回归：`test_scene.py 15/15`、场景 `sim_scene`、Console 相关测试、agent smoke、受影响单测通过；`R5-01_RESULT_MATRIX.md` / `R5-01_EXIT_ASSESSMENT.md` 以新增节更新（旧节不回改）。
  6. 不新增任何 `v8_*` 新命名；`note/04` 追加；证据落 `note/进度/00_专题/00_v9.1_SIM_PATH_CANONICAL_2026-12-15/`；独立 L1；只 commit 不 push 报数。
- 备注：旧卡 `T-20261208-25` 不 claim、不手改；本卡完成 two_floor 运行级后由主理人另行处置旧卡。

## 2. Card `T-20261215-09`：默认 estimator 全量切 super_lio 与存图适配

- Scope：`navigation/`、`subprojects/`、`scripts/`、`tooling/`、`docker/`、`README.md`、`note/04_配置改动diff.md`、`note/进度/00_专题/`、`note/开发避坑指南/`（必要活文档）。
- 目标口径：**所有默认 estimator 入口统一 `super_lio`**；`faster_lio` 仅作为显式对比入口（若保留），不得再作为任何默认；不再分“在线建图/导航/demo/存图栈”多套默认。
- 必须完成：
  1. 默认全部切 `super_lio`：
     - 仿真 `m1_mapping.launch`、`m2_mapping.launch`、`lio_sim.launch`、`scan_nav_sim.launch` 的 `estimator` 默认改 `super_lio`；
     - 真机 `lio_mapping.launch`、`mode_mapping.launch` 默认也走 `super_lio_adapter` + `bringup/config/mapping/super_lio.yaml`（真机/ARM 实载仍 NOT_RUN，不得宣称已验证；安全授权边界不变）；
     - 所有其他活面默认 estimator 参数按同一口径切净，不留 `default="faster_lio"`。
  2. Console 主栈统一 `super_lio`：`mapping_m1`、`scan_flat`、`scan_ramp`、`mapping_save` 默认走 `super_lio`；删除/合并同义 `*_super` 重复栈；若保留 faster_lio 对照，显式命名 `*_faster_lio` 并标非默认；UI/README 文案去掉“faster-lio 主默认”表述。
  3. `super_lio` 存图：在 `super_lio_adapter` 项目侧实现 PCD 导出并接入 `mapping_save` 停止归档（写入 Console 自有 `data/console/saved_maps/archive/`，不写受管 `data/maps/` 正式面）；不得依赖上游 `save_map` 编译期 ROOT；若必须改上游源码，逐条回填 `super_lio/PROVENANCE.md §2`。
  4. 回归实跑（工具有限则如实记录阻塞）：m2 stageA/stageB、`scan_flat`/`scan_ramp` 默认 super_lio、`mapping_m1`、`mapping_save`（默认 super_lio 产出 PCD 并在 Console 可见）、`bag_record`、`loc_sim_hdl` 等受影响项；确认默认启动节点为 super_lio（无 `faster_lio_online`）；保留的显式 faster_lio 路径可跑。
  5. 不新增 `v8_*` 命名；所有变更遵守 T-08 单一路径；`note/04` 追加；证据落 `note/进度/00_专题/00_v9.1_SUPERLIO_DEFAULT_2026-12-15/`；独立 L1；只 commit 不 push 报数。

## 3. 共同红线

- `/home/ysc` 单向只读；`.ai/` 状态迁移只走 `scripts/agent/bridge.py`；收工 `note → handoff --status todo / done`，不手改 state/TASKS/HANDOFF。
- 历史 note 证据与旧 R 段不回改；`note/04` 只追加。
- 真机/ARM 实载、安全授权、判据/容差变更仍属另行授权项；不得用仿真 PASS 代替真机许可。
- 所有新命名不得含 `v8` 版本号；现有 `V8_SIM_ROOT` 在 T-08 中退役，不新增同类变量。
