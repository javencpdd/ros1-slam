# R3-06E · v8_msgs 并入 navigation/interfaces

- 任务卡：`T-20261205-22`（代次 1）
- 基线：`074b2d35`（R3-06D L1 复核 docs(verify) 提交）
- 结论：v8_msgs 源码 git mv（7 件全 R100 字节一致）、旧目录退役、容器 plan 单一条目无重复；一次性 builder 构建（`BUILD_RC=0`）生成代际 `3156a994…`；无源码安装态 import/序列化往返 PASS；SYN/PYST 门禁与 interfaces 66 项测试全绿；framework 子集 47 过 7 红全部归因 R3-06C 遗留（同 R3-06D L1 D9）。等独立 L1 复核后绑定被审提交。
- 本卡只迁消息载体，不改 R3-05/CAP/Safety/0.15 m/停稳等既有验收义务状态。

## 1. 源码迁移与消费面

- `git mv`（全部 `R100`，逐字节不变；sha256 见 §6）：
  - `ws/src/90_platform/v8_msgs/CMakeLists.txt` → `navigation/interfaces/CMakeLists.txt`
  - `ws/src/90_platform/v8_msgs/package.xml` → `navigation/interfaces/package.xml`（包名仍 `v8_msgs`，manifest sha256 `8e93cb20…` 与迁移前一致）
  - `ws/src/90_platform/v8_msgs/msg/` 5 件 → `navigation/interfaces/msg/`（MapDelta、MapOp、SupportMap、SupportSurface、SurfaceEdge）
- `navigation/interfaces` 为“纯 Python 契约包 `navigation_interfaces` + catkin 消息载体 `v8_msgs`”共存的同目录双包；CMakeLists 本就以 `project(v8_msgs)` 生成消息，无需改内容。README 增补归属说明（含“R3-06E 自 ws/src/90_platform/v8_msgs 迁入，包名保留”溯源一行）。
- 旧目录退役：`ws/src/90_platform/` 现仅余 `v8_ndt_odom`；`ws/README.md` 平台目录表与链接改指 `navigation/interfaces/`。
- 构建规划（容器侧，`r306e_plan.json` / `r306e_plan_raw.log`）：
  - `v8_msgs` 唯一条目：path `/opt/ros1-slam/navigation/interfaces`，manifest sha256 `8e93cb20…`；`src/v8_msgs` 符号链接同址。
  - 全 plan 45 个包，包名无重复。
- fixtures 消费面：`package_index.json` 的 `v8_msgs` 条目只有空 launches/files/executables、不含路径，迁移无需改；`type_registry` 类型面由 `navigation/interfaces/tests`（66 项）与安装态 md5 覆盖。

## 2. 构建与安装代际

- 构建入口：一次性 builder 容器 `ros1-slam:noetic-sim-builder`，仓库挂载 `/opt/ros1-slam`，规范包裹脚本 `bash docker/build.sh …`（干净 `env -i` 环境）。
- 代际：`3156a994da1750619114352e70c7aa2c51474066b9df65b742e3bb3360d5bc10`，`BUILD_RC=0`，`install.ready.json` 已落盘。见 `r306e_build.log` / `r306e_build_rc.txt`。
- 指纹（可复算）：`identity.json` sha256=`52b7625d…`；`install.ready.json` sha256=`ac811596…`，其中 `identity_sha256=52b7625d…` 同值、`setup_sha256=42e35f97…`、`python_inventory_sha256=1c242967…`。见 `r306e_generation_sha256.txt`。
- 安装树（`r306e_install_tree.txt`，含权限位）：
  - `install/share/v8_msgs/`：`package.xml`、`msg/` 5 件、cmake 配置 4 件，全部 `0644`；
  - `install/lib/python3/dist-packages/v8_msgs/`：`__init__.py`、`msg/` 生成模块，全部 `0644`（无入口程序，不涉及 0755）。
- 安装的 5 个 `.msg` 与源码 sha256 逐件相同（`r306e_install_msg_sha.txt`）。

## 3. 无源码安装态探针

- 容器只挂 `workspaces`（只读）与 `/tmp→/hosttmp`，不挂源码；命令：
  `docker run --rm -v "$PWD/workspaces:/opt/ros1-slam/workspaces:ro" -v /tmp:/hosttmp ros1-slam:noetic-sim bash /hosttmp/r306e_run.sh /opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/3156a994…`
- `source <gen>/install/setup.bash` 后 `rospack find v8_msgs` = `…/3156a994…/install/share/v8_msgs`（`r306e_run_console.log`）。
- `import v8_msgs`：`v8_msgs.__file__ = …/3156a994…/install/lib/python3/dist-packages/v8_msgs/__init__.py`，无源码路径回退。见 `r306e_msg_probe_out.json`、`r306e_msg_probe.log`。
- 消息 md5：SupportMap `5850c995…`、MapDelta `588bc239…`、SupportSurface `6c65ad40…`、SurfaceEdge `00f1c1f0…`、MapOp `5694f7c6…`。
- 序列化往返（`PROBE_RC=0`、`PROBE_OK`）：
  - `MapDelta` 构建含 `MapOp(upsert_surface)` + 嵌套 `SupportSurface`/`SurfaceEdge`：274 B，`delta.serialize(buf)`→`MapDelta().deserialize` 回读 header.seq=7、stamp=123.456、map_id=map1、base_version=3、op/surface_id/nested surface_id/edge.to/edge.bidirectional 全部一致，sha256 `d0be0cdc…`。
  - `SupportMap` 构建 hybrid 地图（4×3、resolution 0.05、cell_states `[supported,unknown]`）：352 B，回读 schema/map_version/frame/resolution/origin/width/height/cell_states/multiple_surfaces_per_xy/surface_ids/surface_xy/edge_count 全部一致，sha256 `886a19ba…`。

## 4. 门禁与测试

- 门禁：`GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → SYN rc=0（91 件、40 段内嵌 python）、PYST rc=0（73 件）、`GATE_RC=0`。见 `r306e_gate_syn_pyst.log`。
- interfaces 套件（新代际 dist-packages）：`pytest navigation/interfaces/tests` → **66 passed**。见 `r306e_interfaces_tests.log`。
- framework 主机安全子集（`test_node_entrypoints` / `test_paths` / `test_asset_paths` / `test_platform_dependency_policy` / `test_framework`）：**47 passed, 7 failed**；7 红全部止于 `E_LAUNCH_TYPE: v8.fw.mux: navigation_safety/safe_cmd_vel_mux.py not in index`，即 R3-06C 遗留的 package_index 既有红（R3-06D L1 D9 已登记父提交同因），非本卡引入。见 `r306e_fw_tests.log`。
- 本卡无新增/改动 `.py`，PYST 面无增减。

## 5. 旧路径扫描

- `grep -rn "90_platform/v8_msgs"`（排除 `note/workspaces/.git/__pycache__/.ai/.workbuddy/.ros`）→ 仅 1 处：`navigation/interfaces/README.md` 的迁移溯源说明（有意保留）。代码/配置面清零。见 `r306e_stale_grep.txt`。

## 6. 证据清单

- `r306e_build.log` / `r306e_build_rc.txt` / `r306e_generation_sha256.txt` / `r306e_plan.json` / `r306e_plan_raw.log`
- `r306e_install_tree.txt` / `r306e_install_msg_sha.txt` / `r306e_install_msgs.txt`
- `r306e_run_console.log` / `r306e_msg_probe_out.json` / `r306e_msg_probe.log` / `r306e_msg_probe_rc.txt`
- `r306e_gate_syn_pyst.log` / `r306e_interfaces_tests.log` / `r306e_fw_tests.log`
- `r306e_stale_grep.txt` / `r306e_source_sha256.txt` / `r306e_git_status_porcelain.txt` / `r306e_code_diffstat.txt` / `r306e_sha256.txt`（自索引）
