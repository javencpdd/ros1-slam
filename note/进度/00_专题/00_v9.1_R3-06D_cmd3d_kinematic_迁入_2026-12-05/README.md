# R3-06D · cmd3d_mux / kinematic3d 迁入 local_motion 与 lite3_tracking

- 任务卡：`T-20261205-21`（代次 1）
- 基线：`a5096360`（R3-06C 收口 docs(verify) 提交）
- 结论：源码 git mv、消费面同步、一次性 builder 构建（`BUILD_RC=0`）、无源码安装态双节点探针（P1–P4）、framework 受影响套件与门禁全绿；等独立 L1 复核后绑定被审提交。
- SCAN 取消/撤权后的载体实际停稳仍按 R3-06B 口径标记待验（本卡不改变该结论）。

## 1. 源码迁移与消费面

- `git mv`：
  - `ws/src/80_algorithm/v8_algorithm/local_planner/cmd3d_mux_node.py` → `navigation/algorithms/common/local_motion/scripts/cmd3d_mux_node.py`（内容未改，仅路径；sha256 见 §8）。
  - `ws/src/80_algorithm/v8_algorithm/local_planner/kinematic3d_node.py` → `navigation/algorithms/tracking/lite3_tracking/kinematic3d_node.py`（内容未改；sha256 见 §8）。
  - `ws/src/80_algorithm/v8_algorithm/local_planner/tests/test_cmd3d_arbiter.py` → `navigation/algorithms/common/local_motion/tests/test_cmd3d_arbiter.py`；仅改 `HERE = parents[1]/'scripts'`，并拆出 carrier 用例（见 §2）。
- 新载体：
  - `navigation/algorithms/common/local_motion/package.xml` + `CMakeLists.txt`（catkin 包名仍 `local_motion`；原 pip 模块 `local_motion` 保留）。`catkin_install_python` 安装 `run_cmd3d_mux.py`、`cmd3d_mux_node.py` 到 `lib/local_motion`。`run_cmd3d_mux.py` 为顶层 shim（roslaunch 只认顶层可执行名），实现仍在 `cmd3d_mux_node.py`。
  - `navigation/algorithms/tracking/lite3_tracking/tests/test_kinematic3d.py`：3 个纯函数用例（integrate 非零/零、snap_support 夹层）。
- 旧入口退役：`ws/src/80_algorithm/v8_algorithm/scripts/run_cmd3d_mux.py` 删除；`v8_algorithm` CMakeLists 缩为仅 `catkin_package()`，不再安装运行入口；`local_planner/` 旧目录删除（仅余 calibration 资产与表示层测试保留在 `v8_algorithm`）。
- 消费面同步：
  - `registry/fixtures` 两 manifest：`manifest_cmd3d_mux.json` → package `local_motion`；`manifest_carrier3d.json` → package `lite3_tracking`、type `kinematic3d_node.py`（去子目录）。
  - `package_index.json`：`v8_algorithm` executables 清空；`lite3_tracking` 增 `kinematic3d_node.py`；新增 `local_motion` 条目。
  - `framework/tests/test_node_entrypoints.py`：`run_cmd3d_mux.py` 定位改到 `navigation/algorithms/common/local_motion/scripts`。
  - `tooling/build/profiles.json`：lite3 与 x86_sim 的 roots 都加入 `local_motion`。
  - `scripts/verify/pyst_face.txt`：新增 5 件（cmd3d_mux_node、run_cmd3d_mux、test_cmd3d_arbiter、kinematic3d_node、test_kinematic3d），PYST 面 68→73。
- 扩围登记（纯路径迁移授权，已 `bridge.py note`）：`local_native/README.md`（cmd3d 链接与测试命令）、`verification/catalog.py`（`local.pose_mux` 套件路径）、`nav_platform/configs/lite3` 三件（cmd3d/kinematic3d 引用路径）。
- 旧路径扫描（排除 note/workspaces/.git/archive/web/.workbuddy/.ai）：本卡直接引用清零；剩余 **26 处 / 22 文件** 全部指向 R3-02 已迁走的 `local_native/ros_node.py`、`path_goal_node.py`、`evaluate.py` 等旧目录（`scripts/verify` 6 件、`nav_platform/regression` 13 件、`nav_platform/README.md`、`ws/README.md`、以及 `local_native/package.xml` 的溯源描述 1 处有意保留）。见 `r306d_stale_grep.txt`；该批 R3-02 消费面债务转后续专项，不在本卡处置。

## 2. 等价性与单测

- `pytest navigation/algorithms/common/local_motion/tests navigation/algorithms/tracking/lite3_tracking/tests` → **21 passed**（arbiter 逻辑用例未改，仅导入路径；carrier 3 例拆到 tracking 包）。见 `r306d_pytest.log`。
- `pyflakes` 对 5 个新 `.py` 入口/测试 → 0 告警。见 `r306d_pyflakes.log`。
- `cmd3d_mux_node.py` 与 `kinematic3d_node.py` 迁移前后唯 diff 为 git 重命名（内容逐字节一致，sha256 见 `r306d_source_sha256.txt`）。

## 3. 构建与安装代际

- 构建入口：一次性 builder 容器 `ros1-slam:noetic-sim-builder`，仓库挂载 `/opt/ros1-slam`，规范包裹脚本（干净环境 `env -i`）：
  `bash docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f…`（`JOBS=8`）。
- 最终代际：`c73cc3bbf10aaf14c2c39957896ab39b562a09edc35de4347fb0256cad90e61e`，`BUILD_RC=0`，`install.ready.json` 已落盘。见 `r306d_build2.log` / `r306d_build2_rc.txt`。
- 指纹（可复算）：`identity.json` sha256=`dbdeaf44e9e24c5175050ee93f6d7576e374b5682cd5eee8746272af8c8b37b6`；`install.ready.json` sha256=`9d4b2198f8f23d246cf06b4681a87070e3dd7ed5be968922d2d7a965e30e220f`；`identity_sha256` 同值；`setup_sha256=42e35f97…`、`python_inventory_sha256=1c242967…`；容器侧 plan：`package_sources=076dfa13…`、`profiles=8bb2679a…`、`builder=b2f42a4b…`、`environment=3ea6015f…`、python 3.8.10。见 `r306d_generation_sha256.txt`、`r306d_plan_container.json`。
- 代际键口径：`build_key` 含 `python_version` 与 `package_sources_sha256`；本卡证据中 `r306d_plan.json`（首轮，874e）与 `r306d_plan_container.json`（终轮，c73cc3bb）的差异即源指纹由 `ad7597b8…` 变为 `076dfa13…`（CMake 顺序修复）；两者均为容器 3.8.10 口径，验收只认终轮 `c73cc3bb…`。
- 中止/废弃说明：首个代际 `874e156d…` 构建 `BUILD_RC=0` 且 ready 落盘，但 `lite3_tracking/CMakeLists.txt` 的 `install(DIRECTORY .)` 排在 `catkin_install_python` 之后，把 `kinematic3d_node.py`/`pose_mux_node.py` 权限覆盖为 0644，rosrun 报 “Couldn't find executable”；该代际保留在盘作对照，不作验收依据。修正为“先 DIRECTORY 后 catkin_install_python”（含注释说明），重建得 `c73cc3bb…`（见 §4 权限读数）。期间一次直接 `python3 scripts/build/target_workspace.py`（绕开 `docker/build.sh`）被 entrypoint 注入的 `${WS_ROOT}/navigation` 触发 “foreign ROS_PACKAGE_PATH overlay” 拒绝，随即改回规范入口；该失败尝试不产生代际。

## 4. 安装树与权限（`r306d_install_tree.txt`、`r306d_install_perms.txt`）

- `install/lib/local_motion/`：`cmd3d_mux_node.py`、`run_cmd3d_mux.py`，均 `-rwxr-xr-x`。
- `install/lib/lite3_tracking/`：`kinematic3d_node.py`、`pose_mux_node.py` 为 `-rwxr-xr-x`；模块闭包 `gait_switch.py`、`lite3_track.py`、`pose_mux.py`、`repo_paths.py` 为 `-rw-r--r--`。
- `install/share/local_motion/`（package.xml + cmake 配置）、`install/share/lite3_tracking/`（package.xml）在树。
- 权限位见 `r306d_install_perms.txt`（`ls -l` 原件）；废弃代际 `874e` 的 `kinematic3d_node.py`/`pose_mux_node.py` 仍为 0644，作为顺序修复的对照反证。
- 安装树内旧路径命中 5 处，全部为文档/溯源：`lite3_local_planning/package.xml`（“R3-02 自 v8_algorithm/local_planner 迁入”）、`nav_platform` 安装文档 3 件、`nav_platform/README.md`；无代码消费面引用。

## 5. 无源码安装态探针（`r306d_probe/`）

- 容器只挂 `workspaces`（只读）与 `/tmp→/hosttmp`，不挂源码；启动命令：
  `docker run --rm -v "$PWD/workspaces:/opt/ros1-slam/workspaces:ro" -v /tmp:/hosttmp ros1-slam:noetic-sim bash /hosttmp/r306d_run.sh /opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/c73cc3bb…`；`source <gen>/install/setup.bash` 后：
  - `rospack find local_motion` / `lite3_tracking` 均解析到 `c73cc3bb…/install/share/…`。
  - `local_motion.__file__ = …/c73cc3bb…/install/lib/python3/dist-packages/local_motion/__init__.py`（pip 模块与 catkin 载体共存，取 dist-packages 产物）。见 `r306d_pyenv.txt`。
  - 进程命令行：`python3 …/install/lib/local_motion/run_cmd3d_mux.py`、`python3 …/install/lib/lite3_tracking/kinematic3d_node.py`；两进程均存活。见 `r306d_procs.txt`。
- 探针以 10 Hz 发布 `/v8/local/cmd_vel_3d`（vx=0.2, vy=-0.1, vz=0.05）、latch 发布 `/v8_support_map`（z=0.6 大 footprint）、按相发 `/lite3/supervisor/hold`；`PROBE_RC=0`，`PROBE_OK`，样本以 JSON 为准：cmd_vel=579 / pose=577 / mux_status=579 / carrier_status=578（`r306d_probe.log` 的 580/579 为写盘后回调仍在追加的日志时点差）。见 `r306d_probe_out.json`、`r306d_probe.log`。

| 相位 | 时间窗 (s) | /cmd_vel vx 均值 [min,max] | /v8/local/pose x→x′，y→y′，z |
| --- | --- | --- | --- |
| P1_track | 1.0–4.5 | 0.199 [0.000,0.200] | 3.000→3.695，2.000→1.652，恒 0.600 |
| P2_stale | 4.5–7.0 | 0.024 [0.000,0.200]（0.4 s 超时后归零） | 3.700→3.757，1.650→1.622（滑行后停） |
| P3_resume | 7.0–10.0 | 0.200 [0.200,0.200] | 3.757→4.353，1.622→1.323 |
| P4_hold | 10.0–12.0 | 0.000 [0.000,0.000] | 4.353 恒定，1.323 恒定 |

- `mux_status` reason 计数：`track=332`、`E_CMD3D_STALE=147`、`hold=100`；末帧 `hold=True`、`velocity=[0,0,0,0]`。
- `carrier_status` 首帧 `xyz=[3.0,2.0,0.6]`、`snapped_z=0.6`、`mode=kinematic3d`；末帧 `xyz=[4.353,1.323,0.6]`。z 恒 0.6 证明支撑面 snap 生效；P2 停、P4 冻结合计证明 mux 零速/超时语义直达载体。

## 6. Framework 回归与门禁

- 受影响 framework 套件（宿主 Python 3.10 + 源码 `nav_platform` 优先、安装态 `navigation_interfaces`/其余 dist-packages 兜底）：`test_node_entrypoints`、`test_graph_wiring`、`test_app_carrier_mode`、`test_graph_3d_assembly` → **35 passed**。见 `r306d_fw_tests.log`。
  - 说明：sim/builder 镜像均无 pytest；本组用例在宿主以仓库源码跑，安装产物只经 PYTHONPATH 提供纯 Python 模块。
- 门禁：`GATE_ONLY=SYN,PYST` → SYN rc=0（91 件、40 段内嵌 python）、PYST rc=0（73 件）、`GATE_RC=0`。见 `r306d_gate_syn_pyst.log`。

## 7. 缺口与后续

- 26 处 / 22 文件 R3-02 旧路径消费面债务（`scripts/verify`、`nav_platform/regression`、`nav_platform/README.md`、`ws/README.md`）未在本卡处置，转后续专项；其中 `local_native/package.xml` 溯源描述有意保留。
- `configs/lite3/check_gait_contract_template.py` 现跑仍红（注入点按 `nav_platform` 基路径解析，模板已用仓根相对路径；父提交同因），属 R3-02/包改名遗留，转后续统一基路径并纳入门禁。
- `verification/catalog.py` 的 `local.pose_mux` 套件描述/计数未随 carrier 3 例拆分更新（该套件本就 known_red），新例由 PYST 面与手跑 pytest 覆盖；转后续套件登记专项。
- `test_framework.py::test_package_index_covers_all_manifests` 全量现跑因 R3-06C 遗留（navigation_safety 缺 `safe_cmd_vel_mux.py` 对表项）整体红，父提交同因；本卡三组件定向对表通过，转后续专项。
- 首个代际 `874e156d…` 保留在 `workspaces/…/874e…/`（含 ready），属废弃对照，后续清理专项一并处理。
- SCAN 取消/撤权后的实际停稳：沿用 R3-06B 待验口径，需平台 `graph safety_bridge` 停稳证据。
- 本卡提交后按 R3-06 矩阵接续 R3-06E（v8_msgs→interfaces）。

## 8. 证据清单

本目录文件与 sha256 见 `r306d_sha256.txt`（含本 README）。

## 9. L1 复核后订正记录（D1–D9，均非阻断）

独立复核报告见 `L1_复核_T-20261205-21.md`（被审 SHA `5ed5692b`，总评 PASS）。本节为复核后处置与口径订正，不改前文原始读数。

- **D1 已订正**：§1/§7「22 处」改为「26 处 / 22 文件」；`r306d_stale_grep.txt` 末行 `STALE_COUNT=22` 为去重文件数，行数 26 为其明细。
- **D2 登记**：`check_gait_contract_template.py` 现跑红为父提交同因（R3-02/包改名遗留的基路径问题），转后续统一基路径并纳入门禁；本卡不改该检查逻辑。
- **D3 登记**：`local.pose_mux` 套件描述/计数未随 carrier 3 例拆分更新（该套件 known_red）；新例已入 PYST 面并有 pytest 21 项手跑证据，套件登记转后续专项。
- **D4 已订正**：`r306d_code_diffstat.txt` 与 `r306d_git_status_porcelain.txt` 重采为提交后口径（`git show --stat 5ed5692b` 与提交后 clean 工作树），原暂存中途快照不再作为验收依据。
- **D5 已补强**：§5 补记容器挂载/启动命令；样本数改以 JSON 为准（579/577/579/578），并说明日志 580/579 的时点差。
- **D6 已补强**：新增 `r306d_install_perms.txt`（`ls -l` 原件，含 dist-packages `local_motion` 与废弃代际 874e 的 0644 反证）。
- **D7 已订正**：§3 代际键口径改为两轮 plan 源指纹差异（ad7597b8→076dfa13）解释，两者均容器 3.8.10；删除无证据支撑的宿主 3.10.12 表述。
- **D8 登记**：`ws/README.md` 目录级描述过期已并入 §7 的 R3-02 债务清单。
- **D9 登记**：`test_package_index_covers_all_manifests` 全量红为 R3-06C 遗留（父提交同因），本卡三组件定向对表通过；转后续专项。

订正后证据 26 件 + 新增 2 件（perms、本报告）重算哈希见 `r306d_sha256.txt`（本文件自身不入自索引）。
