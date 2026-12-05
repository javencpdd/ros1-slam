# R3-06E · v8_msgs 迁入 navigation/interfaces 并按正式名 nav_msgs_ext 接入

- 任务卡：`T-20261205-22`（代次 1）
- 卡基线：`074b2d35`（R3-06D L1 复核 docs(verify) 提交）
- 迁入提交：`21f1c1fb`（7 件 `git mv` 全 `R100`，字节不变）
- 更名接续：2026-12-05 13:30 指令将“正式命名”并入同一卡验收；消息包按正式名 `nav_msgs_ext` 接入构建与全部消费面，绑定本卡提交 `24616cb8`
- 结论：迁入 + 全消费面更名完成；一次性 builder 重建（`BUILD_RC=0`）生成代际 `8f402a6a…`；无源码安装态用真实发布端/订阅端与安装的 `map_delta_relay.py` 消费者验证 `nav_msgs_ext/SupportMap`、`nav_msgs_ext/MapDelta` 通信 PASS，五个消息 MD5 与更名前一致，安装空间内 `v8_msgs` 不可解析；SYN/PYST 门禁、interfaces 66 项全绿；framework 子集 47 过 7 红与更名前同因（R3-06C 遗留）。等独立 L1 复核后绑定被审提交（`bridge done --l1-commit` 同值）。
- 本卡只迁消息载体与正式命名，不改 R3-05/CAP/Safety/0.15 m/停稳等既有验收义务状态。

## 1. 源码迁移与命名

- `git mv`（全部 `R100`，逐字节不变；sha256 见 `r306e_source_sha256.txt`）：
  - `ws/src/90_platform/v8_msgs/CMakeLists.txt` → `navigation/interfaces/CMakeLists.txt`
  - `ws/src/90_platform/v8_msgs/package.xml` → `navigation/interfaces/package.xml`
  - `ws/src/90_platform/v8_msgs/msg/` 5 件 → `navigation/interfaces/msg/`（MapDelta、MapOp、SupportMap、SupportSurface、SurfaceEdge）
- `navigation/interfaces` 为“纯 Python 契约包 `navigation_interfaces` + catkin 消息载体 `nav_msgs_ext`”共存的同目录双包。
- 正式命名（更名提交）：
  - `package.xml` `<name>v8_msgs</name>` → `<name>nav_msgs_ext</name>`；`CMakeLists.txt` `project(v8_msgs)` → `project(nav_msgs_ext)`；ROS 完整类型名随之变为 `nav_msgs_ext/SupportMap` 等。
  - 消费面同步：`navigation_interfaces/type_registry.json` 的 `ros_type`；`navigation/maps/navigation_maps_service/` 全部 Python 导入（`map_merge_node.py`、`map_cache_node.py`、`ros_map_codec.py`、`map_delta_relay.py`、`tests/map_cache_smoke.py`）与 `package.xml`；framework fixtures（`package_index.json`、9 份 manifests、4 份 graphs、`test_preflight.py`、3 个 smokes）；`tooling/build/profiles.json` 的 `local_packages`；`lite3_tracking` / `support` / `local_native` / `v8_algorithm` 的 `package.xml` 依赖；`docs/contracts/README.md`、`ws/README.md`、framework/README。
  - 历史与协议保留：`archive/`、`note/`、`data/maps/real_lite3_20261103/env_inventory.txt` 保留旧名；带版本协议串 `v8.support_map.v1`、`map_delta/v1` 不变；历史提交不改写。
  - 外部旧名消费者：无（构建白名单、launch、manifest、代码导入均已按正式名核对；见 §5）。
- 旧目录退役：`ws/src/90_platform/` 现仅余 `v8_ndt_odom`；`ws/README.md` 平台目录表与链接改指 `navigation/interfaces/`。

## 2. 构建与安装代际

- 构建入口：一次性 builder 容器 `ros1-slam:noetic-sim-builder`，仓库挂载 `/opt/ros1-slam`，规范包裹脚本 `bash docker/build.sh …`（干净 `env -i` 环境）。
- 更名后代际：`8f402a6a87045816b9681418a1fc6b1e32dea400e3a6a80353db864e035ce456`，`BUILD_RC=0`，`install.ready.json` 已落盘。见 `r306e2_build.log` / `r306e2_build_rc.txt`。
- 指纹（可复算）：`identity.json` sha256=`1a9793a6…`；`install.ready.json` sha256=`a7c7ba8d…`，其中 `identity_sha256=1a9793a6…` 同值、`setup_sha256=42e35f97…`、`python_inventory_sha256=f222650e…`。见 `r306e2_generation_sha256.txt`。
- 构建规划核对（`r306e2_plan_checks.txt`）：CATKIN 白名单 45 个包，含 `nav_msgs_ext`、不含 `v8_msgs`；`src/nav_msgs_ext` 符号链接指向 `navigation/interfaces`。
- 安装树（`r306e2_install_tree.txt`，含权限位）：
  - `install/share/nav_msgs_ext/`：`package.xml`、`msg/` 5 件、cmake 配置 4 件，全部 `0644`；
  - `install/lib/python3/dist-packages/nav_msgs_ext/`：`__init__.py`、`msg/` 生成模块，全部 `0644`（无入口程序，不涉及 0755）。
- 安装的 5 个 `.msg` 与源码 sha256 逐件相同（`r306e2_install_msg_sha.txt`）。
- 迁入阶段代际 `3156a994…`（旧名仍为 v8_msgs）保留原证据 `r306e_build.log` 等，仅作迁入阶段记录，不再作为正式命名验收依据。

## 3. 无源码安装态验证（真实发布/订阅）

- 容器只挂 `workspaces`（只读）与 `/tmp→/hosttmp`，不挂源码；命令见 `r306e2_run_console.log` 首行（代际路径 `8f402a6a…`）。
- 环境核对（`r306e2_env.txt`，`r306e2_env_sanitized.txt`）：
  - 探针脚本 `source <gen>/install/setup.bash` 后：`rospack find nav_msgs_ext` = `…/8f402a6a…/install/share/nav_msgs_ext`；`rospack find v8_msgs` 报 not found；`rosmsg md5 nav_msgs_ext/SupportMap|MapDelta` 与更名前一致。
  - 镜像基座自带旧 `/opt/ros1-slam/ws/devel` 残留在 `PYTHONPATH`（非本次挂载内容），为排除其干扰，`r306e2_env_sanitized.txt` 从 `PYTHONPATH`/`ROS_PACKAGE_PATH` 剔除该前缀后复核：`nav_msgs_ext.__file__` 仍指向 `…/8f402a6a…/install/lib/python3/dist-packages/nav_msgs_ext/__init__.py`，`import v8_msgs` 为 `ABSENT`。
- 消息 MD5（与更名前一致，`r306e2_probe_out.json`）：SupportMap `5850c995…`、MapDelta `588bc239…`、SupportSurface `6c65ad40…`、SurfaceEdge `00f1c1f0…`、MapOp `5694f7c6…`。
- 真实通信（`r306e2_probe_out.json`、`r306e2_probe.log`、`PROBE_RC=0`）：
  - 发布端 `/probe/support_map`（latched SupportMap，schema `v8.support_map.v1`，map_version 4，surface `s1` z=0.6，edge→`s2`）与 `/probe/map_delta`（5 条 MapDelta，seq 1–5，`upsert_surface`）。
  - 订阅端：探针本地订阅收到 SupportMap 1 条（type `nav_msgs_ext/SupportMap`，md5 不变，字段回读一致）；MapDelta 5 条；发布端连接数 `support_map=1`、`map_delta=2`（含真实消费者）。
  - 真实消费者：安装空间 `rosrun navigation_maps_service map_delta_relay.py`（源码已改为 `import nav_msgs_ext.msg` 并随本代际安装），订阅 `/probe/map_delta`、转发 `/probe/map_delta_json`；探针收到 5 条 JSON，内容与发布字段一致（含 schema_version/map_id/base_version/delta_id/source/ops/surface 边）。
  - 序列化：SupportMap 352 B，sha256 `18a2abeb…`（本探针字段集）。

## 4. 门禁与测试

- 门禁：`GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → SYN rc=0（91 件、40 段内嵌 python）、PYST rc=0（73 件）、`GATE_RC=0`。见 `r306e2_gate_syn_pyst.log`。
- interfaces 套件（新代际 dist-packages）：`pytest navigation/interfaces/tests` → **66 passed**。见 `r306e2_interfaces_tests.log`。
- framework 主机安全子集（`test_node_entrypoints` / `test_paths` / `test_asset_paths` / `test_platform_dependency_policy` / `test_framework`）：**47 passed, 7 failed**；7 红全部止于 `E_LAUNCH_TYPE: v8.fw.mux: navigation_safety/safe_cmd_vel_mux.py not in index`，与更名前同因（R3-06C 遗留，R3-06D L1 D9 已登记父提交同因），非本卡引入。见 `r306e2_fw_tests.log`。

## 5. 旧名扫描

- `grep -rn "v8_msgs"`（排除 `.git/workspaces/note/.ai/.workbuddy/.ros/__pycache__/archive/subprojects`）→ 仅迁移溯源说明：`navigation/interfaces/README.md:5`、`ws/README.md:22/70`；另有历史数据 `data/maps/real_lite3_20261103/env_inventory.txt`（历史证据，保留）。代码/配置/构建面清零。见 `r306e2_stale_grep.txt`。
- `nav_msgs_ext` 已覆盖包身份、类型注册、maps 服务、fixtures/graphs/manifests、profiles 与文档，共 39 处文件（同上证据文件）。

## 6. 证据清单

- 迁入阶段（旧名 `v8_msgs`，保留）：`r306e_build.log` / `r306e_build_rc.txt` / `r306e_generation_sha256.txt` / `r306e_install_tree.txt` / `r306e_install_msg_sha.txt` / `r306e_install_msgs.txt` / `r306e_msg_probe_*` / `r306e_run_console.log` / `r306e_plan.json` / `r306e_plan_raw.log` / `r306e_gate_syn_pyst.log` / `r306e_interfaces_tests.log` / `r306e_fw_tests.log` / `r306e_stale_grep.txt` / `r306e_source_sha256.txt` / `r306e_git_status_porcelain.txt` / `r306e_code_diffstat.txt` / `r306e_sha256.txt`
- 更名阶段（正式名 `nav_msgs_ext`）：`r306e2_build.log` / `r306e2_build_rc.txt` / `r306e2_generation_sha256.txt` / `r306e2_plan_checks.txt` / `r306e2_install_tree.txt` / `r306e2_install_msg_sha.txt` / `r306e2_env.txt` / `r306e2_env_sanitized.txt` / `r306e2_run_console.log` / `r306e2_probe_out.json` / `r306e2_probe.log` / `r306e2_probe_rc.txt` / `r306e2_relay.log` / `r306e2_gate_syn_pyst.log` / `r306e2_interfaces_tests.log` / `r306e2_fw_tests.log` / `r306e2_stale_grep.txt` / `r306e2_source_sha256.txt` / `r306e2_git_status_porcelain.txt` / `r306e2_code_diffstat.txt` / `r306e2_sha256.txt`（自索引，docs(evidence) 提交时刷新）
- 说明：探针/运行脚本按 note 禁代码规则不入 `note/`；代码真身见仓库路径与提交。
