# R3-06C · lite3_safety / lite3_supervisor 适配层并入 navigation/safety

- 任务卡：`T-20261205-20`（代次 1）
- 基线：`ce62d1322b2a608bb02439b4e179250f7091f7fb`
- 结论：源码迁移、消费面清零、一次性 builder 构建、无源码安装态 mux+supervisor 探针、门禁与单测均完成；等独立 L1 复核后绑定被审提交。
- 待验：SCAN 取消/撤权后的载体实际停稳仍按 R3-06B 口径标记待验（本卡不改变该结论）。

## 1. 源码迁移与消费面

- `git mv` 迁入 `ws/src/navigation/safety/`：`scripts/{safe_cmd_vel_mux,velocity_limit,health_monitor}.py`、`config/{cmd_vel_mux,cmd_vel_mux_demo,health_watch}.yaml`、`launch/{60_safety,console_demo_mux,90_supervisor}.launch`、`tests/test_velocity_limit.py`、`verify/v_mux_sources.sh`、`README_MUX.md`、`README_SUPERVISOR.md`；旧 `ws/src/60_safety`、`ws/src/90_supervisor` 的 CMakeLists/package.xml 一并删除，目录退役。
- ROS 包名保留为 `navigation_safety`（`package.xml`），节点名保留 `safe_cmd_vel_mux` / `lite3_supervisor`。
- 安装规则（`CMakeLists.txt`）：`catkin_install_python` 安装三个入口；`velocity_limit.py` 以 `install(PROGRAMS)` 安装（非 catkin_install_python，避开 setuptools 61 的 `--install-layout=deb` 缺陷）；`launch/`、`config/` 进 `share/navigation_safety`。
- 消费面同步（扩围已按纯路径迁移授权在卡面登记）：`lite3_bringup` 8 个 `mode_*.launch`/`scan_nav_*.launch`、registry manifests（safety arbiter / scan_planner）、framework fixtures（4 manifest + package_index + smoke/tests/runtime_lab）、configs/lite3 三件、`tooling/build/profiles.json`、scan `v_scan_*.sh` 8 件、console `stacks.json`、verification `catalog.py`、`scripts/gen_shell_pkgs.sh`、`preflight_navigation.sh`、`scripts/verify/{syn_face,pyst_face,v3_isolation}`。
- 旧名清零（代码面，不含 `note/`）：路径引用 count=0，`lite3_safety` count=0；`lite3_supervisor` 仅剩节点名（代码 1 + launch 1）与文档标题注记（1），属保留项。见 `r306c_stale_grep.txt`。
- 迁移后 `health_monitor`/mux 功能代码未改，仅 `get_path('lite3_safety')`→`get_path('navigation_safety')`、头注释路径、launch `pkg/find` 与 test sys.path 修正。

## 2. 等价性核验

- `velocity_limit` 单测：`pytest ws/src/navigation/safety/tests` → **200 passed, 1 skipped**（含 `test_velocity_limit`，rc=0），见 `r306c_pytest.log`。单测内容迁移前后未改（仅 sys.path 由 `parent/'scripts'` 修正为 `parents[1]/'scripts'`）。
- mux 行为对照（同一探针工装、旧代际 56bcc757 `lite3_safety` vs 新代际 55682481 `navigation_safety`）：
  - P1（心跳正常、`/cmd_vel_raw` x=0.3、无 speed_cap）：旧 `0.1/0.1/0.1`（32→34 样本），新 `0.1/0.1/0.1`（32 样本）——盲区限速 0.1 m/s 下的输出一致。见 `r306c_oldgen_probe/old_probe.json`、`r306c_newgen_probe/new_probe.json`。
  - 源切换：旧日志 `源 navigation 超时（0.50s 无数据），淘汰` → `活跃源切换: navigation -> NONE`；新日志同一序列之外另有 `HOLD -> navigation` 与 `navigation -> NONE`（hold 链由 supervisor 驱动），格式与超时阈值一致。
- mux 源表静态防线：`v_mux_sources.sh` → **PASS=8 FAIL=0**（七源优先级 1..7、`/cmd_vel` 唯一写者、SUP 零速度发布、SCAN 话题对账）。见 `r306c_v_mux_sources.log`。
- supervisor 旧代际未安装（`install/lib/lite3_safety` 只有 mux 与 velocity_limit；`rosrun lite3_safety health_monitor.py` 报找不到）——这正是本卡修复的安装缺口；故 supervisor 等价性取源码级（功能代码零改动）＋新代际行为读数，不做旧代际运行对照。

## 3. 构建与安装代际

- 一次性 builder 容器（`ros1-slam:noetic-sim-builder`），仓库挂载 `/opt/ros1-slam`，命令：
  `python3 -B scripts/build/target_workspace.py build --target x86_sim --install --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f… --jobs 8`
- 最终代际：`556824811ff854e7053fe41596e1f398fd0e754b92785795a9c2218e64f05099`，`BUILD_RC=0`，`install.ready.json` 已落盘（见 `r306c_build_rc.txt` / `r306c_build.log`）。
- 指纹（可复算）：identity.json sha256=`6e6a28f8b3dd37f07c01916e004f2ad749779fe74a7ca4443684f9763ac203bd`；install.ready.json sha256=`770d49039e554707c9a33d26539436eaf07e5a577241d72cc4c911086f410248`；`identity_sha256` 同值；`setup_sha256=42e35f97…`、`python_inventory_sha256=1c242967…`；builder `b2f42a4b…`、environment `3ea6015f…`、profiles `146bc483…`、package_sources `be7c02ea…`。见 `r306c_generation_sha256.txt`、`r306c_generation_identity.json`。
- 构建过程说明：中间键 `0abcd60f…`（package_sources `308201e7…`）在 pytest 运行后未再复用，且无 `install.ready.json`，属中止态、不作验收依据；最终验收只认 `55682481…`。另：首轮误用 `--abi linux-amd64-noetic` 已当场停止并删除其生成目录，代际链保持 `x86_64`。

## 4. 安装树（`r306c_install_tree.txt`，256 行）

- `install/lib/navigation_safety/`：`safe_cmd_vel_mux.py`、`health_monitor.py`、`safety_core_node.py`、`velocity_limit.py`，均 `-rwxr-xr-x`。
- `install/share/navigation_safety/`：`launch/{60_safety,90_supervisor,console_demo_mux,safety_core_sim}.launch`、`config/{cmd_vel_mux,cmd_vel_mux_demo,health_watch}.yaml`、`package.xml`、cmake 配置。
- 安装树旧名计数 = 0；launch 中 `pkg="navigation_safety"`（含 `90_supervisor.launch` 的 `type=health_monitor.py`）。见 `r306c_install_refs.txt`。

## 5. 无源码安装态探针（`r306c_newgen_probe/`）

- 容器仅挂载 `workspaces`（只读）与 `/tmp`，不挂源码；`source <gen>/install/setup.bash`，`rosrun navigation_safety safe_cmd_vel_mux.py` 与 `health_monitor.py _mode:=mode_reg_hold`，探针以 10 Hz 发布 `/cmd_vel_raw` x=0.3、以 1 Hz 发布 `/lite3/liveness/m6_safety`。
- 加载路径：两进程命令行均为 `…/55682481…/install/lib/navigation_safety/…`；`velocity_limit.__file__ = …/install/lib/navigation_safety/velocity_limit.py`（`new_procs.txt`、`new_pyenv.txt`）。
- 读数（`new_probe.json`）：P1 0–3 s 心跳正常 → `/cmd_vel` 恒 0.1（盲区限速）；P2 3–8 s 心跳停发 → 6.37 s `hold=true`，`/cmd_vel` 最小 0.0（均值 0.0644，含 latch 前 0.1 段）；P3 8–14 s 心跳恢复 → 10.38 s `hold=false`（连续 3 拍 recover），输出恢复 0.1（均值 0.0655）。`PROBE_RC=0`。
- supervisor 日志：`心跳失联: M6_safety —— hold=true`、`[RECOVER] 心跳恢复: M6_safety 连续 3 拍稳定 —— hold=false`（`new_sup.log`）；mux 日志含 `HOLD -> navigation`、`navigation -> NONE`（`new_mux.log`）。
- 旧代际对照（同上工装）：`r306c_oldgen_probe/`，mux P1 与新代际一致；旧代际无 supervisor 安装件（见 §2）。

## 6. 门禁与测试

- `GATE_ONLY=SYN,PYST scripts/verify/run_gate_chain.sh`：SYN rc=0（91 件、40 段内嵌 python）、PYST rc=0（68 件）。见 `r306c_gate_syn_pyst.log`。
- `pytest`：200 passed, 1 skipped（`r306c_pytest.log`）。
- 构建规划：`target_workspace.py plan --target lite3` RC=0，roots=22，含 `navigation_safety`，无旧包名（`r306c_plan_lite3.json`）。

## 7. 缺口与后续

- SCAN 取消/撤权后的实际停稳：沿用 R3-06B 待验口径，需平台 `graph safety_bridge` 停稳证据。
- `0abcd60f…` 中止键未删（无 install.ready，占用磁盘）；后续代际清理时一并处理。
- 本卡提交后按 R3-06 矩阵接续 G3（R3-06D cmd3d/kinematic3d）与 G5（R3-06E v8_msgs）。

## 8. 证据清单

本目录文件与 sha256 见 `r306c_sha256.txt`（含本 README 之外的证据件；本 README 以提交内容为准）。

## 9. L1 复核后订正记录（D1–D9，均非阻断）

独立复核报告见 `L1_复核_T-20261205-20.md`（被审 SHA `c1c06f84`，总评 PASS）。本节为复核后处置与口径订正，不改动前文原始读数。

- **D1 已消除**：中止代际目录 `workspaces/navigation/x86_sim/linux-amd64-noetic/`（含 `f0408a49…`，install 空、无 ready）已于 2026-12-05 用容器内 root 删除；现 `workspaces/navigation/x86_sim/` 仅存 `x86_64`。§3「已删除」声明自此属实。
- **D2 口径订正**：§5 的 `PROBE_RC=0` 仅为终端读数，未随证据落盘；可留存证据为 `new_probe.json` 的 `PROBE_OK` 与 `new_probe.log` 完整 P1–P3 记录。探针工装源码未入证据（临时工装），该读数以证据文件为准。
- **D3 口径订正**：§4 的 256 行为过滤子集（lib 4 + share 10 + dist-packages 241，剔除 pyc 与 15 个 nav_platform 文件），全量 install 为 1486 文件；子集未含 `install/lib/pkgconfig/navigation_safety.pc`。旧名 0 的结论经 L1 全量复核对账仍成立。
- **D4 说明**：`r306c_build.log` 尾部截于 `make install -j8` 命令头，install 成功由 `install.ready.json`（工具仅在 install 成功后写入）＋哈希绑定独立证明；`r306c_build_rc.txt` 为手工记录文本。
- **D5 扩围订正**：fixtures 实际改 4 件 manifest（非 3 件）；另含 `registry/data/provenance_core.json`、`registry/data/manifests/manifest_local_planner_scan_planner.json` 的同包路径同步，均无语义变化。
- **D6 已修复**：提交 `5829c9fc` 为 `scripts/gen_shell_pkgs.sh` 增加 `PKG_NAMES` 显式包名映射（`navigation/safety→navigation_safety`），消除脚手架以 basename 覆写真实包 CMakeLists/package.xml 的隐患。
- **D7 措辞订正**：§2 P1 样本应为新 32 / 旧 34；`navigation -> NONE` 两代皆有，新增边实为 `navigation -> HOLD`（supervisor hold 链驱动）。
- **D8 注释补正**：`old_pyenv.txt` 的 `No module named 'velocity_limit'` 系探针 sys.path 取路径差异（旧 `install/lib/lite3_safety/velocity_limit.py` 存在且旧 mux P1 运行正常可证），非旧包装缺件；旧代际 `share/lite3_supervisor` 有 cmake 配置，「无 supervisor 安装件」应读作「无执行件/launch/config」。
- **D9 登记后续**：`ws/README.md` 与 `archive/`、`data/maps/.../env_inventory.txt` 的旧名属文档/归档面，在本卡作用域外，转后续文档清理专项。
