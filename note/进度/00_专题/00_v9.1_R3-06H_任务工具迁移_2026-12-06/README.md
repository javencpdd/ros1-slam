# R3-06H pipeline_tracking → lite3_task_tools 迁移（T-20261206-04）

> 基线：`98ee6bf4e2d0dedc6390684173d6558f91981ace`（2026-12-06）。
> 口径：纯路径/字节等价迁移＋正式命名＋空目录退役；实现体不动，仅 `package.xml`/`CMakeLists.txt` 名称与元信息锚点。
> 归属依据：`note/进度/00_专题/00_v9.1_R3-06_归属盘点_2026-12-05/README.md` G8（→ `navigation/platform`，action 类型纳入构建，旧目录退役）。

## 1. 处置决定与命名裁定

| 项 | 决定 |
|---|---|
| 目标目录/包名 | `navigation/platform/lite3_task_tools`，包名 `lite3_task_tools`（替换 vendor 名 `pipeline`） |
| 命名依据 | 内容为 Lite3 专用步态码/底盘 UDP 指令与位点录制工具；沿用 `lite3_*` 组件前缀（lite3_tracking/lite3_scan/lite3_calibration 同例），不冒充通用平台能力 |
| G8 前提变化 | 盘点时 13 件；`Task.py`/`TaskTransfer.py`（2D/MBF 任务加载与转移）已随 R3-06F 2D 退役在 `8f575c06` 删除，本切片迁现存 11 件 |
| action 类型 | `MoveBase.action` 随迁并按新包名生成（`lite3_task_tools/MoveBaseAction*`）；改名前后均无任何消费者（见 §7） |
| 旧目录 | `ws/src/50_task`（含 `pipeline_tracking`）整目录退役 |

## 2. 迁移集合与字节对照

- 13 件闭合：2 件已由 R3-06F 退役（sha256 与 `r306f_deleted_manifest.tsv` L353/354 一致），11 件本切片迁移。
  清单：`r306h_file_inventory.txt`。
- 11 件中 9 件迁移前后 sha256 全同（README/png/action/三脚本/两工具/.gitignore）；
  `CMakeLists.txt`（94%）仅 `project(pipeline)`→`project(lite3_task_tools)`；
  `package.xml`（82%）仅 name/version/description/license 四处名称与元信息锚点。
  前后读数：`r306h_sha_before.txt`、`r306h_sha_after.txt`；锚点 diff：`r306h_name_anchor.diff`。
- 新包说明文档 `navigation/platform/lite3_task_tools/README.md`（新增，不参与字节对照）。

## 3. 构建闭包

- `tooling/build/profiles.json` 三处 `pipeline` → `lite3_task_tools`（local_packages、lite3 roots、x86_sim roots）。
- Host plan 双目标 rc=0：lite3 roots=21/packages=30；x86_sim roots=31/packages=43；两份 JSON 均含新名、无 `pipeline`。
  证据：`r306h_plan_lite3.json`、`r306h_plan_x86_sim.json`（err 均为空）。

## 4. 双代际构建

同一环境口径 `environment_sha256=3ea6015f…`、`builder_sha256=b2f42a4b…`、`profiles_sha256=f14a2a33…`
（与工作树 `tooling/build/profiles.json` 实算一致）；两目标均一遍 rc=0（外层包装回显：
`LITE3_BUILD_RC=0`、`X86_SIM_BUILD_RC=0`，`r306h_build_rc.txt`）。

- lite3：build_key `811c6b0ab7fa9574356e0d83a036803279571e8f02c21e3ab16c8e5b4da407d8`，
  identity sha256 `161b60ee…`，ready sha256 `c95786d9…`，roots 21/packages 30。
- x86_sim：build_key `83b72905df4567d6c428bfe0a629bf84bd2c11bcf4aab502fb320bf3d577c2dd`，
  identity sha256 `33fb28ef…`，ready sha256 `4ccf1f42…`，roots 31/packages 43。
- 两代际 identity 中 `lite3_task_tools` 的包路径均为 `/opt/ros1-slam/navigation/platform/lite3_task_tools`
  （目标源码，manifest sha256 `4b125829…`）；构建视图与安装树由该源码生成 7 条 MoveBase 消息
  （`r306h_build_traces.txt`：`Generating .msg files …/src/lite3_task_tools/action/MoveBase.action`）。
- 日志与元数据：`r306h_build_lite3.log`、`r306h_build_x86_sim.log`、
  `r306h_gen_meta_lite3.txt`、`r306h_gen_meta_x86_sim.txt`。三枚构建输入哈希取自两代
  `identity.json` 的 `generation` 字段（工作树 profiles 实算同值）；日志尾部截断于第二次
  `make install` 抬头（既有口径），完成性由外层 rc 回显、`install.ready` 与安装树/探针互证（L1 D1）。

## 5. 无源码安装态探针

方法同既有切片：代际只读挂回同绝对路径 `/opt/ros1-slam/workspaces`；空卷遮蔽
`/opt/ros1-slam/ws` 与 `/opt/ros1-slam/navigation`；source 代际 `install/setup.bash` 后剔除
`PYTHONPATH`/`ROS_PACKAGE_PATH`/`CMAKE_PREFIX_PATH` 中 `/opt/ros1-slam/ws/` 前缀项。

- lite3（`r306h_probe_lite3.log`）：源码遮蔽生效（NAV_SRC_ENTRIES=0、WS_SRC_EXISTS=NO）；
  既有 8 模块＋`lite3_task_tools.msg` 全部 `INSIDE_GEN=True`；`import pipeline` 失败
  （`NOSRC_OLD_PACKAGE_IMPORT_ABSENT_OK`）；`rospack find v8_algorithm/pipeline` 均
  ResourceNotFound，`rospack find lite3_task_tools` 指向该代际 install；旧包安装路径 0 命中；
  identity 无旧名；`MSG_TYPE_ACTUAL=lite3_task_tools/MoveBaseActionGoal`、
  `rosmsg show lite3_task_tools/MoveBaseAction` rc=0；入口烟测
  `SHIM_ALIVE_OK node=/v8_support_planner_topic pubs_ok=True`；`PROBE_FAIL_COUNT=0`。
- x86_sim（`r306h_probe_x86_sim.log`）：同上全过，另 `map_cache_node.py` 实跑
  `/v8/cache/status` 读数正常（`map_id=r306i_probe`）、`ROS_PROBE_RC=0`、`PROBE_FAIL_COUNT=0`。
- 口径订正（如实登记）：首跑 x86 探针的旧包检测用 `find -iname '*pipeline*'`，
  误命中 vendor 头文件 `elevation_mapping/…/PostprocessingPipelineFunctor.hpp`（`PROBE_FAIL_COUNT=1`；
  首跑原文未留档，误报源已由 L1 实物复核证实）；改为按旧包实际安装路径（share/include/dist-packages/
  gennodejs/roseus/common-lisp 下的 `pipeline`）精确检测后重跑两目标，`PROBE_FAIL_COUNT=0`。
  v8_algorithm 仍按文件名检测（0 命中）。

## 6. 目标源码实跑

在 `ros1-slam:noetic-sim` 容器内挂载仓库、source Noetic 并起 roscore，直接以
`navigation/platform/lite3_task_tools/{scripts,tools}` 为运行根（`r306h_src_smoke.log`）：

- `RobotCommander(local_port=0, ctrl_ip='127.0.0.1')` 构造、心跳/零速指令发送与线程退净：
  `COMMANDER_SMOKE_OK`（回环地址，未向真机发送）。
- `TaskPoint` 建点/位姿/步态选项/距离：`TASKPOINT_SMOKE_OK distance=2.236068 yaw=0.000000`。
- 两个 PyQt5 工具在 `QT_QPA_PLATFORM=offscreen` 下模块加载与类定义通过
  （`GUI_IMPORT_SMOKE_OK`；未打开窗口、未录制/写盘）：`SRC_SMOKE_RC=0`。
- 另：迁移件 `py_compile` 全过；`package.xml` XML 解析通过、包名实读 `lite3_task_tools`。

## 7. 消费者/旧名核验与文档改指

- 消费者面为空：无 launch/manifest/graph/`package.xml` 依赖/`pipeline/MoveBaseAction` 导入消费者（迁移前后一致）；
  原任务加载/转移消费者已于 R3-06F 移除。审计：`r306h_consumer_audit.txt`。
- 文档改指：`ws/README.md`（50_task 退役行）、`data/waypoints/README.md`（录制工具/位点模型新路径，删除已退役
  Task/TaskTransfer 行）、`navigation/README.md`（Platform · 任务工具行）。
- 既有债（非本卡引入）：`scripts/gen_shell_pkgs.sh:8` 与
  `subprojects/simulation/ws/src/lite3_gazebo_sim/verify/v_w3_terrain_design_contract.sh:137` 仍引用早已退役的
  `ws/src/50_task/lite3_task`（R3-06F 之前即失效）；本卡不改，登记待 R4-07 收敛。

## 8. Host 复验与门禁

- SYN/PYST：88 件 / 70 件，双 rc=0（`r306h_gate_syn.log`、`r306h_gate_pyst.log`）。
- 迁移件 `py_compile` 全过；`package.xml` XML 解析通过、包名实读 `lite3_task_tools`。

## 9. 作用域与授权

- 任务卡作用域：`ws/src/50_task/pipeline_tracking`、`navigation/platform/lite3_task_tools`、
  `tooling/build/profiles.json`、`data/waypoints/README.md`、`ws/README.md`、`navigation/README.md`、本证据目录。
- 未改冻结判据/组件表；未改机器人外参；未引入 ROS2；未在未授权环境对真机发送 UDP（源码实跑用 `127.0.0.1` 回环）。

## 10. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`；终版 22 条
  （含 §11 的 PASS 报告）。

## 11. 独立 L1 复核

- 复核单元 `l1-r306h-r1`，session `d62bcb75-6a2f-5609-a80d-6d3039ec98f1`；
  被审提交 `65eb9087dbb7eed609da7d29e0137761fddea55b`；报告
  `L1_独立复核报告_65eb9087.md`（本轮收口提交入库）。
- 总评：PASS（0 阻断，5 项非阻断 D）。九必核项全部独立复跑：38 文件 0 越界、
  9 件 sha256 全同＋2 件仅锚点、双目标 plan 21/30 与 31/43、两代 identity/ready
  sha 实算一致、build_key 按本提交源码独立复算精确命中目录名、两代无源码探针
  `PROBE_FAIL_COUNT=0`、源码实跑读数复现、SYN 88/PYST 70、证据索引 21/21。
- 接受 D1–D5 处置：D1（安装日志尾部截断）已在 §4 注明既有口径与互证；D2（工作树
  root 属主 `__pycache__`）收口前已清理且未入提交；D3（构建输入哈希仅 identity 回显）
  已在 §4 注明出处；D4（首跑误报原文未留档）已在 §5 如实登记；D5（`archive/` 历史
  快照旧路径）属归档，不处理。
