# T-20261218-03 · 工程残留清理（canonical 镜像换代与文档台账基线）

> 最新更新时间：2026-12-18；负责人：qoder；基线：`8e424707b47e45d45521ddb5a53197baff38ba9a`。
> 边界：仅本机 x86 仿真与仓内文档；真机 / ARM **NOT_RUN**；只 commit 不 push；旧失败证据结论不回改。

## 1. 文档检查与现行面断链

初始基线（HEAD `8e424707`）：

- `python3 -B scripts/dev/dev.py docs --check` → rc=9：`04 段数 574 ≠ 期望 537`。
- `python3 -B scripts/dev/dev.py lint` → rc=5：现行面 762 份 md，断链 41、孤儿 606、戳失真 25、空件 0、同名 14 组。

修改：

- `scripts/ops/lint_notes.py`：新增 `strip_code()`，断链/引用解析前剔除围栏代码块与行内代码，避免把文档里引用的
  `` `[x](...)` `` 示例当链接；仅检查相对路径，带 URI scheme 的 URL（如 `file://`、`http(s):`）不按相对文件判。
- 现行面 18 处实际相对断链按现行内容修复（10 个文件：OPN-02、OPN-05-07、OPN-06、Platform 依赖核查、R3-01、
  R3-03 标定配置域、R4-02 三件、R4-03 README）；仅修链接深度/目标或去掉伪行号后缀，不改结论、判据、阈值与
  历史失败原文；`CODEX_SHA256SUMS.txt` 实际件名为 `SHA256SUMS.txt`，dynamics README 现行路径为
  `subprojects/locomotion_lab/dynamics/README.md`，05 安全架构现行件位于 `note/计划书v9.1/`。
- `scripts/ops/compile_notes.py`：`EXPECT['sec04']` 随合法台账增长更新为 575，并重建编译/索引层
  （`note/索引/04_配置改动diff_主题速查.md`、`note/索引/计划书代际对照.md`、`note/编译/索引.md` 同步）。
- 最终读数（`docs_lint_after.txt`，含本卡新增 README 暂存后）：`dev.py docs --check` rc=0（43 页，
  缺失/过期 0、多余 0、断链 0）；`dev.py lint` rc=0（范围 763 份 md，断链 0、空件 0；孤儿 607
  （初始 606+本卡节点 README）、戳失真 25、同名 14 组为存量提示项，不参与退出码）；
  `lint_notes.py --all` rc=0（历史区断链仅普查）。
- 测试/边界：`python3 -B docker/test_build_entrypoints.py` 12 项 OK、`bash docker/lint.sh` rc=0、
  `git diff --check` rc=0；未改判据、阈值、结论与历史失败原文；真机/ARM NOT_RUN；只 commit 不 push。

## 2. Canonical 镜像与目标安装代际换代

- 基线：canonical runtime `ros1-slam:noetic-sim` = `09e40bd2d6bd…`（构建于 T-04，尚无仓内
  `scan_planner`/`mcl_3dl`）；builder = `17f2ebb4da3f…`；5 个运行容器均用旧 runtime；
  `docker/.env` `NAV_INSTALL_PREFIX` 指旧代际 `a1916d7a…`（`docker_before_state.txt`）。
- 计划：用当前 HEAD 构建候选 runtime/builder，保留旧 tag 备份后提升 canonical；并在 builder 中按
  `target_workspace.py` 生成 x86_sim 目标安装代际（`generation_plan.json`：52 包、38 roots、
  build_key `d76385a555375dfd40fa94a9c3d32df0eb149d1beb0e832bd9a5c95f2873fb5a`），更新
  `docker/.env` 的 `NAV_INSTALL_PREFIX` 并重建 5 容器。
- 构建/切换/回读读数：
  - runtime 候选 `ros1-slam:noetic-sim-cand-20261218` → `sha256:5fb6bb85aff0754e8a9f3af7af1a7e45c1efac1419d9bdc75cf55146a3efe69b`
    （9,629,518,796 B）；`image_build_runtime.log`：`#30 DONE 1211.4s`、`#31` 八包全 `[OK]` 含
    `scan_planner`、`#50 exporting manifest list` 同 ID、`BUILD_RC=0`。
  - builder 候选 `ros1-slam:noetic-sim-builder-cand-20261218` → `sha256:626beb92d82a21d6f3f09b204e33a908d3f85c1f8b174cf0a82e61ce78e85b9a`
    （7,637,481,898 B）；`image_build_builder.log`：`#31 CACHED`、`#32 DONE 117.1s`、manifest 同 ID、`BUILD_RC=0`。
  - 目标代际 `build_key=d76385a555375dfd40fa94a9c3d32df0eb149d1beb0e832bd9a5c95f2873fb5a`：
    52 packages / 38 roots；`identity.json` sha256 `1aedb30b88d76703713dd2b1946e80f2e34b04a0d09819d0283465a905f93f1d`；
    `install.ready.json` setup `42e35f97…`、python inventory `e4be182d…`；`generation_build.log` `BUILD_RC=0`；
    `verify_install.py` 在候选 runtime/新容器内 rc=0（`generation_artifacts.txt`、`generation_identity.json`）。
  - 备份/提升：旧 canonical 保留为 `ros1-slam:noetic-sim-backup-pre-residual-20261218`
    （`09e40bd2…`）与 `ros1-slam:noetic-sim-builder-backup-pre-residual-20261218`（`17f2ebb4…`）；
    新 canonical `ros1-slam:noetic-sim`/`ros1-slam:noetic-sim-builder` 已指向上述新 ID。
  - 容器重建：`docker compose --env-file .env --profile sim --profile extras --profile viz up -d
    --force-recreate --no-build roscore slam sim rosbridge sim-viz` rc=0；5 容器 ImageID 均为
    `sha256:5fb6bb85…`，`roscore`/`rosbridge` healthy；dev/sim/sim-viz/rosbridge 的
    `NAV_INSTALL_PREFIX` 指向新代际、roscore 为空；`docker/.env` 已更新（ignored）；`/data` bind
    挂载保持（`docker_after_state.txt`、`container_probe.txt`）。
  - 镜像/容器内回读：`scan_planner`/`bspline_opt`/`path_searching`/`plan_env`/`traj_utils`/`scan`
    六包在 `rospack list` 各 1 条、`rospack find` 全落新代际 `install/share/*`（mcl_3dl/mcl_3dl_msgs/
    mcl_3dl_adapter/global_pct/global_far 同）；镜像内 `scan_planner` 54 文件、基线 49/49、`30_3rd`
    仅 `README.md`+`elevation_mapping`+`message_logger`；`GAZEBO_MODEL_PATH` 含 `assets/maps/worlds`，
    新代际安装树含 `gazebo_sim/assets/maps/worlds`（`image_probe_runtime.txt`/`image_probe_builder.txt`/
    `container_probe.txt`）。
- 边界：真机/ARM NOT_RUN；只 commit 不 push；旧代际/备份 tag 与旧 `/data` 代际保留可回滚；
  未改生产代码与判据。
