# T-20261217-05 · SCAN 上游五包内迁 planning/local 与构建闭包同步

> 日期：2026-12-17；负责人：qoder；基线：`503fda73508cbcf9e296d79ab1313c2c5d95107f`。
> 边界：仅仿真 / 仓内静态与镜像验证；真机 / ARM **NOT_RUN**；只 commit 不 push；旧证据不回改。

## 1. 内迁范围与字节基线

- 仓外 `/home/jack/ros1-slam-archive/third_party/navigation/vendored/30_3rd/{bspline_opt,path_searching,plan_env,plan_manage,traj_utils}`
  整体同字节迁入 `navigation/algorithms/planning/local/spatial/scan_planner/`；各包 `PROVENANCE.md`
  追加内迁登记行（仅新增登记文本，不改上游 49 件内容）。
- 迁前/迁后 54 文件清单逐字节一致：`scan_files_pre_move.sha256` == `scan_files_post_move.sha256`
  （随后仅 5 个 `PROVENANCE.md` 追加登记行，基线 49 件不含它们）。
- 基线 49 件 `LC_ALL=C sha256sum -c note/进度/v7/S1/SCAN集成/证据/scan_src_baseline_49.sha256`
  = 49/49（`baseline49_check.txt`）。
- 仓外 `30_3rd/` 现仅剩 `elevation_mapping`、`message_logger` 与 README；`third_party_coverage.py`
  输出 `未纳入=2[elevation_mapping,message_logger] 登记=2[...] 多登记=无` rc=0（`coverage_check.txt`）。
- 仓外归档独立 git 仓已提交迁出记录（不 push）：`47aa785`（55 files，删除 SCAN 五包 +
  README 更新），`git -C ... status --porcelain` 行数 0（`external_archive_move.txt`）。

## 2. 目标闭包与路径解析

- `python3 -B scripts/build/target_workspace.py plan --target robot` rc=0：39 包，名称去重后 39
  （dups=[]）；`bspline_opt/path_searching/plan_env/scan_planner/traj_utils` 均解析到
  `navigation/algorithms/planning/local/spatial/scan_planner/<pkg>`（`scan_planner` 包在 `plan_manage`），
  `scan` 壳包解析到 `navigation/algorithms/planning/local/spatial/scan`；全计划 `30_3rd` 引用 0
  处。完整输出 `plan_robot.json`。
- `target_workspace.py plan --target x86_sim` rc=0：52 包，名称去重后 52（dups=[]）；SCAN 五包
  同样解析仓内路径；`30_3rd` 引用仅 4 处，全为可选依赖
  `/home/jack/ros1-slam-archive/third_party/navigation/vendored/30_3rd/{elevation_mapping,message_logger}`
  及其 `package.xml`。完整输出 `plan_x86_sim.json`。
- `docker/Dockerfile`：注释指向仓内 `scan_planner`；构建自检包清单加入 `scan_planner`。

## 3. 隔离守卫、P8 与静态门禁

- P8 回写：`note/07_判据载体代际对照表.md` §十一登记三件守卫新旧 sha256 对照与正反控：
  - `scripts/verify/v3_isolation.sh` `ba04d433…` → `a10717d8…`（[9] planning 算法源码扫描
    prune `local/spatial/scan_planner`；[6] `cmd_vel` 扫描 prune 上游原件目录，壳包 `scan` 仍在扫描面）；
  - `scripts/verify/nav_isolation.py` `bf6c0dc…` → `e350586…`（`PACKAGES` 7→12，`THIRD_PARTY_SOURCES`
    追加 `local/spatial/scan_planner/`，`LEGACY_SHA` 同步新 v3）；
  - `scripts/verify/test_nav_isolation.py` `f1691674…` → `b1e0522…`（approved hash 常量更新）。
- `static_gates.txt`：
  - `v_scan_relay_equiv.sh`：`RELAY EQUIV VERDICT: PASS` rc=0（arg 5 项、共同节点 4 个逐字同、
    唯一差异 body_to_base_link、基线计数 49 不含 PROVENANCE、接线在位）；
  - `v_tf_edge_conflict.sh`：`PASS=7 FAIL=0` rc=0（C1 阳性对照认出仓内 `scan_planner/lio_relay.launch`
    body→base_link 1 条；C2 仅名册内 1 条；C3 反向 0；C4 壳包 0；C6a/b 关节 34 块 child=base_link 0；
    C5 基线 49）；
  - `v3_isolation.sh --selftest`：`PASS=10/10` rc=0（T0/T1a-b/T2/T2b/T3/T4/T5-b/T6）；
  - `test_nav_isolation.py`：`Ran 39 tests ... OK`；`test_third_party_coverage.py`：`Ran 5 tests ... OK`；
    `nav_isolation.py --navigation <repo>`：`approved packages=12 sources=0` rc=0；
    `third_party_coverage.py` rc=0；基线 `OK=49 TOTAL=49 (LC_ALL=C)`。
- `unit_tests.txt`：`test_nav_isolation.py` 39 OK、`test_third_party_coverage.py` 5 OK、
  `test_target_workspace.py` 44 OK、`docker/test_build_entrypoints.py` 12 OK、`docker/lint.sh` rc=0、
  registry `test_registry.py` 21 OK / `test_manifest_versions.py` 4 OK / `test_registry_service.py` 4 OK。
- `shell_tests_host.txt`：宿主无 ROS 套件 `test_fsm_log.py` rc=0、`test_real_preflight.py` 5 OK、
  `test_scan_cancel_trace.py` 5 OK、`test_scan_cloud_ground_segment.py` ALL PASS；
  `test_p4_traj_ident.py` / `test_scan_bt_bridge.py` 宿主报无 `rospy`（ROS-only，容器内补跑）。
- `navigation/algorithms/localization/localization/verify/v_fd_h_name_contract.sh`：同步基线到仓内
  `scan_planner`；并将 N6 拆为主仓 `git status` + 仓外归档独立仓 `git -C` 两段（修掉外部路径
  在主仓 `git status` rc=128 被吞而恒报 0 的空洞）。负控 `fdh_n6_precommit_negctl.txt`：主仓未提交
  时 N6 报 `主仓改动=1、归档改动=55` FAIL，证明检查有分辨力；提交后终态见 §5。
- `w3_contract_post.txt`：修改的 W6 基线段通过（`可验 49＝计数 49＝49`）；整体仍 rc=1 的 W5/W7
  为此前已存在的 `ws/src` 旧路径 stale 判据（`w3_contract_head_before.txt` 同样 FAIL，且旧脚本
  因外部 30_3rd 已迁出还多红一条 W6），非本卡引入。

## 4. 构建与安装验证

- 构建参数与 T-04 相同：`--build-context thirdparty=/home/jack/ros1-slam-archive/third_party`，
  `ROS_BASE_IMAGE=fishros2/ros`、`ROS_BASE_TAG=noetic-desktop-full`、`PROFILE=sim`、`WITH_RVIZ=1`、
  `JOBS=8`、`SLIM=0`、`HOST_UID=1000`、`HOST_GID=1000`，`--progress=plain --load`。
- 最终 builder 镜像 `ros1-slam:noetic-sim-builder-t05`
  `sha256:7710cd13c1f5ce0b6f0238e639da6d53b70af3b8211c052172ee17dc653f5d10`（7637442874 B ≈7.64 GB）；
  最终 runtime 镜像 `ros1-slam:noetic-sim-t05`
  `sha256:ed0083b301dec5b34ba99dc6142b60af4087acb07d13ca7fdc55543f84958b7f`（9629432725 B ≈9.63 GB）。
  构建日志摘要见 `image_build_builder.txt` / `image_build_runtime.txt`：
  - runtime 构建 `#30 target-build DONE 866.7s`、`#31 [builder 10/10]` 自检八包全 `[OK]`
    （含 `scan_planner`）、三件产物库/节点在位、`#50 exporting DONE 132.5s`，
    `exporting manifest list sha256:ed0083b3…` 与镜像 ID 一致；
  - builder 镜像在 runtime 构建后从缓存刷新（`#8`–`#31` 全 `CACHED`，`#32 DONE 87.7s`，
    manifest list `sha256:7710cd13…`），对应最终树；runtime 构建日志中的
    `[target-build] --jobs 8 exceeds hard limit 4; using 4` 来自构建上下文里其他负责人未提交的
    `scripts/build/target_workspace.py`（仅并发钳制/锁，不改变包闭包；该文件不在本卡提交内，
    见 §5）。
- 镜像内路径/重复包/可选依赖校验（`image_probe_builder.txt`、`image_probe_runtime.txt`）：
  builder/runtime 两镜像内 `scan_planner` → `.profiles/x86_sim/src/scan_planner` →
  `readlink -f` `/opt/ros1-slam/navigation/algorithms/planning/local/spatial/scan_planner/plan_manage`；
  `bspline_opt`/`path_searching`/`plan_env`/`traj_utils` 分别落到同目录同名包，`scan` 壳包落到
  `/opt/ros1-slam/navigation/algorithms/planning/local/spatial/scan`；`rospack list` 六包各恰 1 条；
  `/opt/ros1-slam/thirdparty/navigation/vendored/30_3rd` 只有 `README.md`、`elevation_mapping`、
  `message_logger`；镜像内 `navigation/.../scan_planner` 54 文件，基线逐文件校验
  `OK=49 TOTAL=49`（`LC_ALL=C`）。
- 安装态校验（`image_probe_install.txt`）：runtime 镜像内 `source /opt/ros1-slam/ws/install/setup.bash`
  后六包均解析到 `/opt/ros1-slam/ws/install/share/<pkg>`（且 `ws/install/setup.bash` 与
  `ws/devel/setup.bash` 均在位）。
- 容器 ROS-only 测试（runtime 镜像 `ros1-slam:noetic-sim-t05`，`container_tests.txt`）：
  - `v_scan_launch_expand.sh`：`SLE VERDICT: PASS=8 FAIL=0`，rc=0；
  - `test_p4_traj_ident.py`：`P4_TRAJ_IDENT SELFTEST: 18/18`，rc=0；
  - `test_scan_bt_bridge.py`：`ALL PASS`，rc=0；
  - `v_scan_o1.sh`（挂载主仓/归档只读，容器内 `git config --global --add safe.directory /hostrepo`）：
    `SCAN O1 VERDICT: PASS`，`PASS=37 FAIL=0`，rc=0，退净残留 `[]`、端口 11311/11312/11313 均 0；
    首次容器调用未加 safe.directory 时脚本 `ROOT` 回退 `/home/ros1-slam` 致 B-6b/C-7 两条静态项
    为调用环境失败（P-107），加 safe.directory 后同一镜像重跑 37/0 通过。
- 既有 canonical 镜像/运行态未动（`residual_docker_state.txt`）：`ros1-slam:noetic-sim`
  （`09e40bd2…`）、`ros1-slam:noetic-sim-builder`（`17f2ebb4…`）与 5 个运行容器仍为 T-04 旧代际；
  `docker/.env:42` 的 `NAV_INSTALL_PREFIX` 仍指旧 `/data/ros1-slam/workspaces/.../a1916d7a…/install`。
  本卡只产出并验证独立 `-t05` tag，不替换 canonical tag、不重建 5 容器、不重建 `/data` 旧代际
  （见 §5 残留）。

## 5. 边界与残留

- 真机 / ARM **NOT_RUN**；旧失败证据不回改；只 commit 不 push。
- `note/架构/运行链路与接口_2026-11-23.md` 为带日期的历史快照（HEAD 7989c859 口径），本卡未改；
  权威架构文档 `note/架构/项目架构与目录.md` 已同步 SCAN 行。
- 注册表 manifest/provenance 的 `license` 字段保留既有 `TODO（R616 G2）`，不在本卡扩围裁定。
- 新镜像只以 `ros1-slam:noetic-sim-t05` / `ros1-slam:noetic-sim-builder-t05` 落地验证，未升为
  canonical tag；运行中的 5 容器、`/data/ros1-slam/workspaces` 既有生成代际与 `.env` 的
  `NAV_INSTALL_PREFIX` 仍指向旧镜像/旧布局（旧布局含仓外 `30_3rd` 五包），切换到新代际需后续
  独立重建工作空间/容器步骤，本卡不宣称为已验证。`residual_docker_state.txt` 留底。
- 构建上下文含其他负责人未提交的 `scripts/build/target_workspace.py`（`--jobs` 上限 4/全局锁）、
  `docker/README.md`、`tooling/build/README.md`；builder/runtime 镜像内 `target_workspace.py`
  与 `tooling/build/README.md` 为该工作树版本，本卡提交不包含这些文件，且其改动不影响包闭包
  （仅并发钳制/锁/文档），已披露为构建环境残留。
- `docs_checks.txt` 两个文档检查基线红非本卡引入：`dev.py docs --check` rc=9
  `[fail] 04 段数 573 ≠ 期望 537`；`dev.py lint` rc=5（41 断链 / 604 孤儿 / 25 过期戳 / 14 同名组），
  命中清单无本卡新增文件。W3 静态对账 `w3_contract_post.txt` 整体 rc=1 的两个 FAIL 为既有 W5/W7
  陈旧项（HEAD 对照 `w3_contract_head_before.txt` 同红），本卡只修正 W6 路径并验证 W6 段通过。
