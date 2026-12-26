# 自治代码质量体检计划

> 本文件是本轮唯一计划与阶段记录，按证据滚动更新。计划不扩大项目授权，也不覆盖仓库现行协作契约。

## 目标

在当前工作区完成体检、基线测试、真实缺陷修复、重复实现审查和回归验证。只把能由当前源码和测试证明的问题列为缺陷。发现问题后按 Bridge 精确文件作用域施工，不把一次绿灯解释成全仓或真机通过。

## 当前基线

- 起始 HEAD：`0c326f40`（`架构初稿`）。本轮开始时跟踪工作树无修改，之前未跟踪的 `docs/architecture/` 已由该提交纳入仓库。
- 近两项迁移提交仍在历史中：`d7773464`、`998478fa`。
- 初步发现仓内 308 个 Python/JavaScript 测试文件。此数字是文件计数，不代表可执行测试数或覆盖率。
- 项目统一入口为 `python3 scripts/dev/dev.py`。其默认 `test` 只覆盖 `nav_platform`，后续须列出并分别核对其他包/子项目入口。
- 已有仓外归档路径扫描和五支验证脚本路径修复在当前 HEAD 中，需纳入体检回归。
- 当前真机状态不属于本轮可执行范围。仓内记录仍要求独立 L2 作业窗和目标机验证。

## 执行阶段

### 1. 只读体检

- 盘点仓库状态、测试入口、构建目标、静态检查、生成物与源文件关系。
- 检查新增架构页面的生成脚本、SVG/HTML 对应关系、相对链接和重建说明。
- 扫描语法错误、失效路径、危险执行入口、临时路径泄漏、重复实现候选和测试分布。
- 将每项发现标成确定缺陷、已知基线、设计取舍或待验证线索，保留文件和命令证据。

### 2. 基线测试

- 先运行统一入口和与当前环境相符的静态检查。
- 再按包/子项目发现各自的真实测试入口，逐组运行并记录实际测试数、跳过数、退出码和前置缺失。
- 运行结果区分 PASS、FAIL、INVALID、NOT_RUN。缺 ROS、Gazebo、硬件或专用容器时如实登记，不以模拟测试代替。

### 3. 修复与去重

- 只修可复现、根因清楚且属于仓内维护范围的缺陷。
- 每个修复切片先登记精确 scope 和相关坑位预检，再实现最小改动。
- 去重仅在确认单一权威实现、调用关系和行为等价后进行。保留历史证据、兼容入口和第三方来源信息，不做批量删除或纯审美重排。
- 新增/修改第三方源码时按包内 `PROVENANCE.md` 记录提交、文件和原因。

### 4. 回归与收口

- 对每个修复运行定向测试、相邻组件测试和适用的统一门禁。
- 复核最终 diff、ACL、工作区、提交边界和 Bridge 状态。
- 只本地提交，不 push。报告仍未解决的风险和因环境原因未运行的项目。

## 明确边界

- 不连接或驱动 Lite3，不启动真实运动，不向机器人/设备端口写入数据。
- 不改安全阈值、冻结判据、设备标定或运动许可。
- 不删除或覆盖历史证据、用户数据、现有未跟踪内容，不使用 `git clean`、硬重置或强推。
- 不以压低测试范围、放宽断言、隐藏失败或批量快照更新来获得绿色结果。
- 仿真、离线、目标架构编译和真机结论分开记录。

## 阶段结果

### 计划和初始核对

- Bridge 当前无既有 holder。本计划任务 `T-20261225-03` 已认领，generation 1。
- 工作区在本轮启动时干净。`docs/architecture/` 已是 HEAD `0c326f40` 内容，作为正式输入审查，不做清理。
- 首轮统一平台、Console、仿真、文档命令在 T-03 完成、下一张测试卡认领之前执行，未按单战线契约先拿测试施工权。这是本轮流程偏差，测试未驱动真机或 Gazebo 服务；后续测试均在逐项认领的 Bridge 卡下进行，不隐去这次偏差。
- 初始基线：`dev.py test` 发现 531 项，4 failures / 5 errors；Console 16 项 Python 测试通过，BT 配置自检因 2 个必需参数未落入 profile 报红；仿真发现 20 项并有 5 项数值断言失败；`docs --check` 只报计划书索引过期 1 项；`lint` 报断链 51、孤儿 100、戳失真 33、空件 0、同名组 5。

### 仿真载体测试基线修正

- Bridge 任务 `T-20261225-04`，generation 1，scope 仅 `subprojects/simulation/ws/src/simulation/test/test_gazebo_carrier3d.py` 和本计划。
- 五个红项以及另外四个原本绿但没有命中支撑面的例子曾引用旧踏面高度。地图在 `76f8a087` 已切成 11 cm 级差，测试仍使用旧的 16 cm 高度。测试输入现从 `open.json` 对应 surface 读取高度，并对边界两侧、上/下行 snap 和同高跨面保持原语义断言。P 级复核指出其中两例尚未改到有效支撑面，已按该意见补正并增加高度保持断言。
- 未改载体算法、仿真场景或任何通过条件。补正后定向仿真测试 `Ran 20 tests ... OK`，`git diff --check` 通过；独立 P 级二次复核通过，确认两处起点唯一命中 `step06`，其余地图踏面相关用例无旧高度空测。此结果只证明当前仿真测试行为，不是 Lite3 真机证据。
- 本卡将按 Bridge 单战线规程提交并记回执。

### M2 LIO 图夹具标定身份修正

- Bridge 任务 `T-20261225-05`，generation 1，scope 为四个 `graph_3d_m2_lio*.yaml` 组合图夹具和本计划。
- 失败复现：`python3 scripts/dev/dev.py test navigation/platform/nav_platform/framework/tests/test_execution.py` 在容器内执行 35 项，1 error。`test_calibration_profile_is_selected_from_context_and_fails_closed` 报 `E_EXTRINSIC_NO_PROFILE`，请求身份为 `simulation/lite3/mid360/faster_lio`。外参权威 `robot_extrinsics.json` 的 simulation 与 real_robot profile 均声明 `robot_model: robot`；四个图夹具仍用历史值 `lite3`，与 `fabf98a0` / `ca2fefba` 的命名迁移不一致。
- 修复只把四个夹具声明改为 `robot`，没有增加 profile、改外参数值或放宽选择逻辑。修复后通过 `test_execution.py` 35 项、`test_graph_3d_assembly.py` 5 项、`test_graph_wiring.py` 11 项，合计 51 项。独立 P 级复核确认四个图均选择现有仿真 profile `lite3-m2-mid360-sim-zero-20261205`，生产 profile 未改。

### 源码树与无文档运行镜像仓根发现

- Bridge 任务 `T-20261225-06`，generation 1，scope 为 `assembly/paths.py`、`test_paths.py` 和本计划。
- 失败复现：容器内 `python3 scripts/dev/dev.py test navigation/platform/nav_platform/framework/tests/test_paths.py` 发现 6 项，其中 2 项失败。当前路径实现要求 `note/`、源码标记和两个 build 工具目录同时存在，拒绝了测试中的源码/worktree 与无文档运行镜像布局。`docker/Dockerfile` runtime 阶段复制 `navigation/`、`scripts/build/`、`tooling/build/`，没有复制 note 内容；把 `note/` 当必需标记会使 `allow_git=False` 的运行镜像回退到历史默认路径。
- 处置：将仓根标记改为 `ws/src` 或 `navigation` 与（`note/` 或两个 build 工具目录齐备）的组合；运行镜像测试夹具使用实际复制的 `navigation/` 路径。`allow_git=False` 的无标记 fallback 语义保持。修复后 `test_paths.py` 6 项和 `test_execution.py` 35 项通过，合计 41 项。独立 P 级复核确认 Dockerfile runtime 布局与标记匹配、git/fallback 行为未变。

### 重复 ROS 包路径下的运行命令断言

- Bridge 任务 `T-20261225-07`，generation 1，scope 为 `navigation/platform/nav_platform/framework/tests/test_runtime.py` 和本计划。
- 失败复现：`python3 scripts/dev/dev.py test navigation/platform/nav_platform/framework/tests/test_runtime.py` 收集 12 项，其中 map-cache 和 semantic provider 两项失败。`runtime._resolve_node()` 在 ROS 包路径中有多个同名可执行文件时选用绝对路径，测试却只允许 `rosrun <package> <node>`。map-cache 的实际命令还暴露了原断言漏验的 `_base_version`、`_map_id`、`_ops_topic` 和 `_status_topic` 参数。
- 处置：测试增加统一的命令断言助手，分别精确检查 `rosrun` 与绝对路径形式。绝对路径分支校验绝对性、包名/节点文件名后缀、文件存在且可执行，并按顺序核对节点名、namespace 和所有参数；未改运行时行为。现有 map2d rosrun 断言继续覆盖 rosrun 形态。
- 回归：`test_runtime.py` 12 项、`test_execution.py` 35 项均通过，`git diff --check` 通过。独立 P 级复核通过。复核记录的剩余边界是绝对路径没有约束更前缀必须处于 catkin `lib/<package>`，但当前断言已拦截不存在或不可执行路径，且要求包名、节点类型和完整 argv 一致。

### BT Console profile 参数覆盖补齐

- Bridge 任务 `T-20261225-08`，generation 1，scope 为两份 BT profile 和本计划。
- 失败复现：`python3 -B subprojects/console/console/test_bt_config.py` 显示 C++ 读取 39 个参数，只有 `planner_start_topic` 和 `stop_on_terminal_failure` 未由 profile 或 launch 提供。源码现有默认分别是 `/nav/3d/global/start` 与 `false`，并注释说明 `false` 保留既有 `recovery_mode=skip` 行为。
- 处置：在 demo profile 和 real profile template 中显式添加这两个当前默认值。没有更改 C++、启动器、真实 profile 落地状态或安全数值。two_floor 的 `mission_graph()` 生成配置仍显式设置 `stop_on_terminal_failure: true`，现有测试仍断言该值。
- 回归：profile 检查 `ALL PASS`；`make -C subprojects/console test` 通过，其中 agent contract 16 项、mission events `ALL PASS`、world registry 5 项、world scenes 2 项，且 real template 无数值物理参数。`docs --check` rc=5，只报本轮开始时已存在的计划书代际索引过期 1 项；`lint` rc=5，断链 51、孤儿 100、戳失真 33、空件 0、同名 5 组，计数与初始基线一致。

### nav_platform 全量回归

- Bridge 任务 `T-20261225-09`，generation 1，范围是全量回归并将结果记入本计划。
- 在 T04–T07 修复落地后运行默认入口 `python3 scripts/dev/dev.py test`，实际执行 `navigation/platform/nav_platform` 的 unittest discover，`Ran 531 tests in 24.731s`，结果 `OK`，入口 rc=0。初始平台基线的 4 failures / 5 errors 已在对应切片清零。
- 测试输出还报告两条来自 `navigation/platform/nav_platform/framework/tests/test_capability_selection.py` 的 `ResourceWarning`，都由测试源码直接 `io.open(...).read()` 触发。它们没有导致测试失败，作为单独测试资源清理事项跟进，不与 531 项通过结果混记。

### capability_selection 测试资源告警清理

- Bridge 任务 `T-20261225-10`，generation 1。局部复现收集 22 项并通过，但在两处源码检查上各出现一条 `ResourceWarning`，原因是 `io.open(...).read()` 未关闭句柄。
- 将这两处改为 `Path.read_text(encoding='utf-8')`。`io` 保留给同文件中使用上下文管理器的 `_graph_files()` 读取逻辑。
- 局部回归 `python3 scripts/dev/dev.py test navigation/platform/nav_platform/framework/tests/test_capability_selection.py` 收集 22 项，`OK`，rc=0 且无警告；默认全量 `python3 scripts/dev/dev.py test` 收集 531 项，`OK`，rc=0 且无 `ResourceWarning`。
- `git diff --check` rc=0。`docs --check` rc=5，仍只有既有过期索引 `note/索引/计划书代际对照.md`；`lint` rc=5，断链 51、孤儿 100、戳失真 33、空件 0、同名 5 组，与先前记录的仓库基线一致。

### simulation 仓库单测入口复验

- Bridge 任务 `T-20261225-11`，generation 1。按 `subprojects/simulation/Makefile` 的两个 `test` 目标，经容器入口 `python3 scripts/dev/dev.py test` 分别运行 `subprojects/simulation/ws/src/simulation/test` 与 `subprojects/simulation/ws/src/gazebo_sim/test`。
- 第一组收集 20 项，`OK`，rc=0；第二组收集 2 项，`OK`，rc=0。两组分别启动 unittest 进程，结果只说明静态单测通过，不构成 Gazebo 运行或 Lite3 真机放行证据。
- 该 Makefile 入口没有涵盖 `gazebo_sim/scenarios/`、`gazebo_sim/verify/` 与 `gazebo_sim/scripts/` 下的其他测试文件，需另行辨明这些入口是否为可运行测试或场景冒烟工具。

### Makefile 未覆盖的仿真测试文件复验

- Bridge 任务 `T-20261225-12`，generation 1。未覆盖的 5 个文件逐项通过容器入口运行：`subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/test_scene.py` 26 项、`test_traversability_view.py` 4 项、`subprojects/simulation/ws/src/gazebo_sim/verify/test_m2_relay_clock_guard.py` 13 项、`subprojects/simulation/ws/src/gazebo_sim/scripts/test_sim_pose.py` 4 项、`test_sim_scene.py` 6 项。均为 `OK`、各自 rc=0、无 skip。
- 再按源码树实存的 9 个 `test_*.py` 文件逐文件运行完整仿真单测回归，各文件分别收集 17、2、1、2、26、4、13、4、6 项，总计 75 项，全部 `OK`，各自 rc=0，无 skip。
- `test_scene.py` 使用合成 trace 和离线检查；其他文件为离线地图/场景/纯函数或零节点逻辑测试。以上 75 项不等价于 Gazebo 运行态场景验证，也不构成 Lite3 真机适配或上机放行。
- `git diff --check` rc=0。`docs --check` rc=5，唯一提示仍是既有过期索引 `note/索引/计划书代际对照.md`；`lint` rc=5，断链 51、孤儿 100、戳失真 33、空件 0、同名 5 组，与此前回归记录的基线计数一致。

### simulation Makefile 单测覆盖补齐

- Bridge 任务 `T-20261225-13`，generation 1。根据 T11/T12 复验，在 `subprojects/simulation/Makefile` 的 `test` 目标中增加 `gazebo_sim/scenarios/two_floor_nav`、`gazebo_sim/verify`、`gazebo_sim/scripts` 三个独立 unittest discover 调用，保留每目录独立 Python 进程。
- 在 sim-viz 容器内执行 `make -C subprojects/simulation test`，五个测试目录分别收集 20、2、30、13、10 项，总计 75 项，全部 `OK`，make rc=0，无 skip。该命令仅为静态/离线测试，不代表 Gazebo 运行态场景验证或 Lite3 真机放行。
- `git diff --check` rc=0。`docs --check` rc=5，唯一提示为既有过期索引 `note/索引/计划书代际对照.md`；`lint` rc=5，断链 51、孤儿 100、戳失真 33、空件 0、同名 5 组，与本轮前既有记录一致。

### 计划书代际索引刷新

- Bridge 任务 `T-20261225-14`，generation 1。运行 `python3 scripts/dev/dev.py docs`，确定性生成器只更新 `note/索引/计划书代际对照.md` 的 1 行过期数据。
- `python3 scripts/dev/dev.py docs --check` rc=0，一致；`git diff --check` rc=0。该任务解决先前唯一 docs check 红项。
- `python3 scripts/dev/dev.py lint` 仍 rc=5，断链 51、孤儿 100、戳失真 33、空件 0、同名文件 5 组，与索引刷新前统计一致。

### 文档断链修复（T-20261225-15）

- Bridge 任务 `T-20261225-15`，generation 1。逐项复核 lint 的 51 个断链，未删历史事实。两份通行能力地图评审中的 10 条旧源码路径分别绑定其记录的源码基线 `4e5fa50a…` / `480fe26c…`；两份 L1 FAIL 报告的 39 条路径与行号在被审提交 `31a32a5c…` / `ecba0739…` 中逐一存在且行号有效，改成对应 SHA 的 GitHub 固定链接。L1 复核日期、结论和检查读数未改；架构与需求复审页的维护时间更新为 2026-12-25，并注明本次只校正历史源码链接。
- 架构目录页将 FAR 描述更新为当前仓内仅保留 Support，并把被删除的 FAR graph 指向清理提交前的固定历史版本；删除提交为 `06ad7450`。嵌套 Docker L1 报告的进度入口修正为 `../../README.md`。
- 验收：`python3 scripts/dev/dev.py lint` 断链 0、空件 0，rc=0；剩余孤儿 100、戳失真 32、同名文件 5 组均为提示项。`python3 scripts/dev/dev.py docs --check` 一致，rc=0；`git diff --check` rc=0。

### 文档时间戳巡检误报修复（T-20261225-16）

- Bridge 任务 `T-20261225-16`，generation 1，作用域为 `scripts/ops/lint_notes.py`、`scripts/ops/test_lint_notes.py` 与本计划。根因是旧规则在整篇文档中搜索 `最新更新时间`，把 Docker L1 报告表格中引用的 README 时间当成本报告自有时间。
- `lint_notes.py` 只从文档顶部解析更新时间，支持 `最新更新时间`、`文档最新更新时间`、`索引最新更新时间` 和“为”写法，并验证日期边界及日历有效性。普通文档要求标题后紧邻元数据行。10 份保留特殊旧版头部的文档以路径、固定行位和完整前言行 SHA-256 指纹识别，任一前言变动会停止提取，避免引用句扩写后继续命中。
- 独立 P 复审前六轮发现宽泛及固定前缀前言仍可被扩写成引用。第七轮前新增精确行指纹、单一标题直读规则和负例，覆盖扩写前言、任意路径归档引用、重复 H1，以及维护入口、裁定单、批次台账和旧版归档实文件。定向测试 27 项 `OK`；全仓 954 份 Markdown 中，90 个顶端时间戳全部识别，遗漏 0。
- 验收回归 `python3 scripts/dev/dev.py test scripts/ops/test_lint_notes.py` 27 项 `OK`；`python3 scripts/dev/dev.py lint` rc=0，断链 0、空件 0、戳失真 32，孤儿 100、跨目录同名组 5 如实保留。`python3 scripts/dev/dev.py docs --check` 一致，`python3 scripts/ops/lint_notes.py --all` rc=0（历史区断链 196、孤儿 152、戳失真 47 仅普查），`git diff --check` 与坑位预检通过。第七轮独立 P 复核 PASS，复核者独立复跑上述检查并确认 90/90 时间戳及误报负例。维护风险已登记：10 份特例文档若身份前导行合法变更，需同步更新行指纹与回归测试，否则时间戳会 fail-closed 地停止读取。

### 地图查询探针语法与 CLI 回归（T-20261225-17）

- Bridge 任务 `T-20261225-17`，generation 1。全仓 Python AST 扫描 1029 个 tracked `.py` 发现三处语法错误，其中两个一方脚本 `scripts/verify/multi_layer_probe.py` 与 `scripts/verify/same_xy_query_probe.py` 的导入路径 tuple 被删掉起始 `for entry in (`，导致脚本无法解析。第三处是 vendored Eigen Python 2 工具 `navigation/vendored/20_localization/fast_gicp/thirdparty/Eigen/scripts/relicense.py`，保留其上游 Python 2 语法，不在本次修复范围。
- 两个地图探针恢复基于仓库根的依赖路径插入。新增 `scripts/verify/test_map_query_probes.py`，以 ROS-free 契约夹具走真实子进程 CLI，覆盖同 XY 两层结果、多层自选高度、合法 JSON 和 `--out` 文件一致性。
- `PYTHONPYCACHEPREFIX=/tmp/ros1-slam-pycache python3 -m py_compile` 三个脚本通过；`python3 scripts/dev/dev.py test scripts/verify/test_map_query_probes.py` 3 项 `OK`。补充全量平台回归 `python3 scripts/dev/dev.py test` 收集 531 项，`OK`、rc=0。`docs --check` 一致、现行 lint 断链 0 / 空件 0 / 戳失真 32、坑位预检通过。T16 与 T17 P 复核报告已落入同任务专题目录。T17 首轮复核提出 tracked `.py` 数量误写为 1028，已按 git 两种计数复核修正为 1029，最终独立 P 复核 PASS。

### 几何差分测试兼容 Python 3.8（T-20261225-18）

- Bridge 任务 `T-20261225-18`，generation 1，范围为 `navigation/algorithms/common/geometry/tests/test_differential.py` 与本计划。该包 `pyproject.toml` 声明 `requires-python >=3.8`，Noetic 仿真容器实测 Python 3.8.10、NumPy 1.19.4。基线几何差分测试中 4 项报 `AttributeError: module 'math' has no attribute 'nextafter'`，原因是 Python 3.8 不提供该接口。
- 测试样本改由 `float(np.nextafter(base, ±inf))` 生成，NumPy 1.19.4 与当前宿主 NumPy 均支持。此处仍逐项产生一个 IEEE 可表示数邻值，历史 oracle 和断言口径不变。
- 修复后经统一容器入口运行 `test_differential.py` 为 11 项 `OK`、rc=0；宿主 Python 3.13.13 同文件 11 项 `OK`。独立 P 复核对 505 个 `k * res` 基值逐项验证双侧邻值均能反向一步精确回到基值。之后几何包测试目录 35 项全通过，`py_compile`、`docs --check`、`lint`、`git diff --check` 与坑位预检均通过。P 报告见 `note/进度/00_专题/00_T-20261225-18_几何差分测试Python38兼容_2026-12-25/P_T18_独立复核报告.md`，结论 PASS。

### local_native 台阶测试夹具同步两层地图（T-20261225-19）

- 扩展回归确认场景地图 `open.json` 已按 T-20261220-03 改成每级 11 cm，`local_native/tests/test_contact_egress.py` 与 `test_execution.py` 的双层地图样本仍使用旧的 16 cm 高度。两份测试增加 `scene_z(value, surface_id)`，从被测的 `open.json` 查找表面高程并构造台阶轨迹、反馈位姿及目标，保留原有 XY、时间、误差量和错误层反例；没有改 planner 算法。
- sim-viz 容器 `test_contact_egress.py` 10 项全部通过。完整 `test_execution.py` 收集 27 项，其中双层场景地图相关用例全部通过，另有 3 项 `layers()` 合成地图用例报 `E_LOCAL_SUPPORT`：`test_continuous_feedback_replans_only_after_segment_completion`、`test_delayed_feedback_terminal_controller_settles_with_replan`、`test_jittered_transport_completes_without_crossing_contact`。它们的夹具由 `fixtures.layers()` 构造，与 `open.json` 无关，首次修复前已同样失败，故另开独立任务跟踪，不混报为本次台阶夹具回归。
- 独立 P 复核结论 PASS，确认场景高度动态取值、错误层与约 1.34 mm 偏差断言保留，且三项 synthetic `layers()` 错误未被本次改动触碰。完整复核记录：`note/进度/00_专题/00_T-20261225-19_local_native测试台阶高度夹具同步_2026-12-25/P_T19_独立复核报告.md`。完整执行测试仍是 24 项通过、3 项合成地图错误，不作为全绿报告。
- 正式 L1 对提交 `bc62e41a945f2014b4fa872440ff3508003a5daf` 复核 PASS、零代码 findings。独立单元 `/root/l1_vendored_review`，会话 `codex-l1-t19-bc62e41a-20261225-02`，审查源码差异、计划、P 报告、坑位条目与测试证据。L1 明确不把整文件称为全绿，也不授权修改支撑关联判据。完整记录仍为上一条所列单文件报告。

### 公共 map.v3 schema 注册摘要同步（T-20261225-20）

- 基线导航接口测试 66 项中 65 项通过、1 项失败。失败定位到 `v9.map/3` 注册条目的 `schema_sha256` 过期：注册表为 `8af376d...`，当前 schema 实际摘要为 `f2fa6177...`。两处 `map.v3.json` 副本字节一致。该 schema 在 2026-12-20 的历史提交只改标题文字，注册表的 map.v3 摘要未同步。
- 仅更新 `navigation/interfaces/navigation_interfaces/type_registry.json` 对应摘要，没有改 schema 版本、类型 ID、ROS 类型、schema 内容或校验行为。
- 宿主及 sim-viz 容器的导航接口 unittest 均为 66/66 通过；全注册表 20/20 个 schema 摘要与字节匹配。正式 L1 对提交 `937b824268ec0fdbc15194bf38222ef623891b75` 复核 PASS、代码 findings 为零。独立单元 `/root/l1_vendored_review`，会话 `codex-l1-t20-937b8242-20261225-01`；核对完整三文件差异、任务卡、协作契约、P-101/P-201/P-305、20 个 schema 及宿主/容器测试。完整单文件报告见 `note/进度/00_专题/00_T-20261225-20_mapv3注册哈希同步_2026-12-25/P_T20_独立复核报告.md`。

### tracking gait-switch 单测导入路径修复（T-20261225-21）

- 基线直接运行 `navigation/algorithms/tracking/tracking/tests/test_gait_switch.py` 在宿主和 sim-viz 均因只把 `tests/` 自身加入 `sys.path` 而无法导入父目录的 `gait_switch.py`。完整 tracking `test_*.py` discovery 当时为 6 项通过、1 项模块导入错误。
- 将测试搜索目录改为测试文件的父目录的父目录，未改被测模块和状态机逻辑。修复后 gait-switch 测试宿主 12/12，tracking 完整测试集宿主与 sim-viz 均 18/18 通过；`py_compile`、docs/lint、diff 和预检通过。正式 L1 对提交 `7938eeb92a9113233d61296d9dd8525389be334d` 复核实现 PASS、零代码 findings。独立单元 `/root/l1_vendored_review`，会话 `codex-l1-t21-7938eeb9-20261225-final01`；审完整三文件差异、任务卡、P-101/P-201/P-305、测试定义与已记录结果。L1 未重跑测试，核对本任务此前实际宿主和容器运行记录。完整单文件报告：`note/进度/00_专题/00_T-20261225-21_gait-switch测试导入路径_2026-12-25/P_T21_独立复核报告.md`。

### dev test 对 tests 包的发现根修正（T-20261226-01）

- 基线 `python3 scripts/dev/dev.py test navigation/platform/navigation_safety/tests` 只收集 74 项并报 5 个 `safety_core` 导入错误。统一入口先 `cd tests/` 再 `unittest discover`，跳过了 `tests/__init__.py` 的包根导入上下文；按 README 从包根执行 `discover -s tests -t .` 实际可收集 201 项并通过。
- `scripts/dev/dev.py` 的 `_test_cmd()` 现对名为 `tests` 且含 `__init__.py` 的目标从父目录运行 `unittest discover -s tests -t .`。单文件和普通目录分支未改，安全核心与测试文件均未改。
- 修复后 safety tests 201 项 `OK`，adapters 48 项、framework 499 项、geometry 35 项均经统一入口通过；默认 `dev.py test` 仍为 531 项 `OK`。单文件 `test_localization_status.py` 30 项与普通目录 `perception/tests` 5 项也保持通过，`py_compile` 通过。正式 L1 对提交 `7c499e36b9bc6df69d0598d21a130a35bcb921e4` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_dev_runner_review`，会话 `codex-l1-t22-7c499e36-20261226-01`，复跑 safety 201、adapters 48、framework 499、geometry 35、单文件 30、普通目录 5、默认 531 及文档门禁。完整单文件报告：`note/进度/00_专题/00_T-20261225-22_dev-test发现根修正_2026-12-25/P_T22_独立复核报告.md`。

### SCAN 桥 6000 格测试输入刷新时序（T-20261226-02）

- 基线单用例 `test_6000_cells_100_heartbeats_do_not_rescan_route_or_bspline` 报 `E_LOCAL_LOCALIZATION`，traversability 目录 132 项仅此 1 项失败。探针测得 6000 格快照、地图、路线与 live 初始化累计约 1.03 s，超过既有 `input_max_age_s=1.0`，live 回调按设计锁存陈旧输入。
- 仅在可能耗时的 `_send_live_protocol()` 前增加一次 `_fresh_inputs(ros)`；未改 `input_max_age_s`、`scan_local_bridge.py` 或任何断言。单用例 `OK`，目录 132/132 `OK`，缓存计数仍为 `evaluate_calls=0 route_live_calls=0 view_path_calls=0`。正式 L1 对提交 `47178e01009cec74326ee4ed5eee660bd67023a6` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_scan_bridge_review`，会话 `codex-l1-t23-47178e01-20261226-01`，实际复跑 1/1 与 132/132 并核对三项缓存计数为零。L1 记录了墙钟 1 秒敏感性残余风险；完整单文件报告：`note/进度/00_专题/00_T-20261226-02_scan桥6000格测试输入刷新_2026-12-26/P_T23_独立复核报告.md`。

### 项目标准自检覆盖总数同步（T-20261226-03）

- 基线 `v_project_standards.py --selftest` 77 项中 1 项失败，期望总数仍为 25，而现行标准目录已因 `ws/README.md` 清退变为 24（12 skill + 5 entry + 2 reference + 2 scoped_rules + 3 个单例）。
- 仅将 `test_project_standards.py` 的期望总数更新为 24 并增加 `entry=5` 断言；未改检查器或标准配置。自检 77/77 `OK`，实际 `--json` 扫描 rc=0 且覆盖 24 项。正式 L1 对提交 `2db7b4aea79bac88e429849197f8920dcf31e935` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_project_standards_review`，会话 `codex-l1-t24-2db7b4ae-20261226-01`，实际复跑 77 项与 24 项覆盖核对。完整单文件报告：`note/进度/00_专题/00_T-20261226-03_项目标准自检覆盖总数_2026-12-26/P_T24_独立复核报告.md`。

### support ros_node 测试直接入口导入修复（T-20261226-04）

- 基线按 support README 从仓根直跑 `test_ros_node.py` 报 `ModuleNotFoundError: No module named 'ros_node'`。测试只把 `tests/` 加入 `sys.path`，缺少 support 包父目录及 `navigation/interfaces`；仅用 `from tests` 也会与 geometry 的 `tests` 包碰撞。
- 测试顶部现同时加入 support 包目录、其 `tests/` 目录与公共接口目录，未改 `ros_node.py` 或 `support_planner.py`。README 直跑在宿主与 sim-viz 容器均 6/6 `OK`，support 统一入口 76/76 `OK`，`py_compile` 通过。正式 L1 对提交 `aa89263c49ff7380bc676747c1c49dad8c16264f` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_support_import_review`，会话 `codex-l1-t25-aa89263c-20261226-01`，实际复跑宿主/容器直跑与 76 项全量。L1 同时记录 support 全量仍存在 `scene_map.py` 未关闭文件告警。完整单文件报告：`note/进度/00_专题/00_T-20261226-04_support测试直接入口导入_2026-12-26/P_T25_独立复核报告.md`。

### scene_map 文件句柄资源告警清理（T-20261226-05）

- 基线 `test_scene_map.py` 在 `-W always` 下每次 `scene_map.build()` 都产生 world 与 scene 两条 `ResourceWarning`，原因是裸 `open()` 返回值未关闭。
- 将两处读取改为 `with open(...)` 上下文管理器，未改编码、解析和输出结构。修复后 3 项单测在 `-W always` 下无告警，support 全量 76/76 `OK` 且无告警；`scene_map.build()` 输出 SHA256 前后均为 `07984341...`，逐字节一致。正式 L1 对提交 `56a7bf350b4cf812b6e595b201a44f0eb159b1dc` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_scene_map_warning_review`，会话 `codex-l1-t26-56a7bf35-20261226-01`，实际复跑 3 项、76 项与输出摘要。完整单文件报告：`note/进度/00_专题/00_T-20261226-05_scene-map文件句柄告警_2026-12-26/P_T26_独立复核报告.md`。

### nav_platform README 测试路径修正（T-20261226-06）

- adapters、registry 与 boundary 三份活跃 README 共 7 条测试路径已过期：实际测试分别迁入 `adapters/tests/`、对应入口为 `registry/test_registry_service.py`、boundary 测试位于 `src/nav_platform/adapters/boundary/`。
- 仅更新三份 README 的路径与顶部更新时间，未改代码或测试。修正后的 11 条 README 命令在 sim-viz 容器合计 79 项测试全部 `OK`（adapters 36、registry 29、boundary 14）。正式 L1 对提交 `11b1d8a35743ad79b8d4c9a42d65c2418a816416` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_docs_paths_review`，会话 `codex-l1-t27-11b1d8a3-20261226-01`，实际逐条复跑 11 条命令。L1 另发现非测试 CLI 示例仍指向迁移前路径，留待单开卡。完整单文件报告：`note/进度/00_专题/00_T-20261226-06_nav-platform测试路径修正_2026-12-26/P_T27_独立复核报告.md`。

### nav_platform README 迁移后 CLI 与 boundary 模块路径修正（T-20261226-07）

- 8 份活跃 README 中有 10 处 CLI 文件路径与 5 条 boundary 模块命令仍使用迁入 `src/nav_platform/` 之前的路径。已更新到 `src/nav_platform/assembly`、`src/nav_platform/adapters`、`src/nav_platform/contracts` 以及 `nav_platform.adapters.boundary.*` 正式模块路径；未改代码或测试。
- 路径扫描仅剩 `configs/robot/README.md` 明确声明的机器本机 `robot_real_3d.local.app.yaml` 示例。sim-viz 容器复验 CLI check/validate/registry/io_match 均 rc=0，composer 按文档预期 rc=5；boundary 四模块可导入，三个参数入口 `--help` rc=0。正式 L1 对提交 `c12571f28b76bf06f2fc1db42a2c9f9a2f9bc604` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_cli_paths_review`，会话 `codex-l1-t28-c12571f2-20261226-01`，复跑路径扫描与全部安全 CLI 命令。完整单文件报告：`note/进度/00_专题/00_T-20261226-07_nav-platform-CLI路径修正_2026-12-26/P_T28_独立复核报告.md`。

### nav_platform README 相对链接修复（T-20261226-08）

- 源码迁入 `src/nav_platform/` 后，10 份 README 仍有 43 条 Markdown 相对链接指向旧路径、旧文件名或错误父目录层级。已按当前源码树逐一更新到 `src/nav_platform/...`、`nav_maps/registry.py` 及正确的仓库相对层级，未改代码或测试。
- 对 `navigation/platform/nav_platform` 下全部 Markdown 扫描：修复前 43 条本地链接缺失，修复后 0 条缺失。正式 L1 对提交 `cc0344d16ead3d906b6ab3a2cc31b2cbac1db90f` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_relative_links_review`，会话 `codex-l1-t29-cc0344d1-20261226-01`，独立扫描 153 条本地链接为 0 缺失并复跑文档门禁。完整单文件报告：`note/进度/00_专题/00_T-20261226-08_nav-platform-README相对链接_2026-12-26/P_T29_独立复核报告.md`。

### local_native README 直接测试入口与相对链接修复（T-20261226-09）

- README 中 `test_ros_node_policy.py` 与 `test_pose_command_adapter.py` 直接入口原先无法导入父目录的 `ros_node`；两测试现加入 `local_native` 包目录，未改生产算法。宿主与 sim-viz 容器分别复跑 17/17 与 53/53 `OK`。
- 同页 `pose_mux_node.py` 与 `pose_safety.py` 两条迁移后失效链接已修正，README 本地相对链接缺失为 0。已知 `test_execution.py` 三项 `layers()` 错误维持范围外记录。正式 L1 对提交 `a2ea2164a7b002b9565cf414978add83d290c15c` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_local_native_entry_review`，会话 `codex-l1-t30-a2ea2164-20261226-01`，宿主/容器复跑 17/17、53/53 及包根 70/70。完整单文件报告：`note/进度/00_专题/00_T-20261226-09_local-native测试入口与README路径_2026-12-26/P_T30_独立复核报告.md`。

### locomotion_lab lab_matrix 测试文件句柄告警清理（T-20261226-10）

- 基线 `test_lab_matrix.py` 在 `-W always` 下 4 项通过但产生 4 条 `ResourceWarning`：`sha()` 两次裸读、夹具两次裸写均未关闭句柄。
- 改用 `Path.read_bytes()` 与 `Path.write_bytes()`；未改 `lab_matrix.py` 或断言。宿主与 sim-viz 容器均 4/4 `OK` 且无告警；`py_compile` 通过（为避免写 root 属主 `__pycache__`，使用临时 PYTHONPYCACHEPREFIX）。正式 L1 对提交 `9f034225e213472da020724065c31487ad335dbc` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_lab_matrix_review`，会话 `codex-l1-t31-9f034225-20261226-01`，复跑宿主/容器 4 项与告警检查。完整单文件报告：`note/进度/00_专题/00_T-20261226-10_lab-matrix测试句柄告警_2026-12-26/P_T31_独立复核报告.md`。

### data/waypoints README 的 task_tools 迁移路径修正（T-20261226-11）

- `lite3_task_tools` 已重命名为 `task_tools`，README 的三处链接与一处目录文字仍保留旧名。已更新到 `navigation/platform/task_tools/tools/location_record.py`、`scripts/TaskPoint.py` 与 `task_tools/data/`；未改代码或数据。
- 链接扫描 0 缺失，正文不再含 `lite3_task_tools`。正式 L1 对提交 `76d82ce44e666f159d60b4181354431c4daf9a17` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_waypoints_docs_review`，会话 `codex-l1-t32-76d82ce4-20261226-01`，复跑目标存在性与 0 缺失链接扫描。完整单文件报告：`note/进度/00_专题/00_T-20261226-11_waypoints-README-task-tools路径_2026-12-26/P_T32_独立复核报告.md`。

### 非 unittest 测试文件接入统一发现（T-20261226-12）

- `test_pitfall_preflight.py` 原有 12 条自检用顶层函数和自定义累加器直跑，`dev.py test scripts/agent` 只收集 23 项并漏掉该文件；现增加 `PitfallPreflightTests` 三个发现方法，统一入口变为 26/26 `OK`，直跑仍输出 12 条全绿。
- `test_replay_jsonl.py` 原有 3 个顶层函数，使 `dev.py test subprojects/visualization/tests` 显示 `Ran 0 tests, OK`；现转换为 `ReplayJsonlTests`，统一入口与 sim-viz 直跑均为 3/3 `OK`。未改生产代码。
- 新发现同时暴露 `pitfall_preflight.py` 两处裸读与本测试一处裸读告警，留待独立任务。正式 L1 对提交 `c4d6d61f215c0819e6e8593772b4d9a95f84841e` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_discoverable_tests_review`，会话 `codex-l1-t33-c4d6d61f-20261226-01`，复跑 12 条直检、26/26 与 3/3。完整单文件报告：`note/进度/00_专题/00_T-20261226-12_非unittest测试入口补齐_2026-12-26/P_T33_独立复核报告.md`。

### pitfall_preflight 文件句柄告警清理（T-20261226-13）

- 基线自检在 `-W always` 下输出 30 条 `ResourceWarning`：`pitfall_preflight.py` 的 `parse_entries()`、`validate_guide()`、CLI init 分支与测试读取各有一处裸 `open`。现全部改为 `with open(...)`，未改判据、候选、输出或退出码。
- 修复后直接自检 12 条全绿且告警 0，`dev.py test scripts/agent` 26/26 `OK` 且告警 0；两个文件 `py_compile` 通过。正式 L1 对提交 `9afc70b6d3d182e808c02bf93fa2a4d50fc3d43f` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_pitfall_handles_review`，会话 `codex-l1-t34-9afc70b6-20261226-01`，复跑自检、26 项、CLI init 与告警检查。完整单文件报告：`note/进度/00_专题/00_T-20261226-13_pitfall-preflight句柄告警_2026-12-26/P_T34_独立复核报告.md`。

### 跨子系统 README 本地断链修复（T-20261226-14）

- support、navigation_safety 三份 README、locomotion dynamics 与 gazebo_sim 共六份 README 残留 8 条迁移/层级错误链接；已分别更新到 `src/nav_platform/assembly/surface_resolver.py`、`note/` 正确层级和 `subprojects/locomotion_lab/dynamics/README.md`，未改代码或测试。
- 六份 README 本地 Markdown 链接扫描均为 0 缺失，目标文件均存在。正式 L1 对提交 `4903926d796e93ef516ac24f1ff76dc307615747` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_cross_links_review`，会话 `codex-l1-t35-4903926d-20261226-01`，确认实际为 8 条链接、6 份 README，并指出初稿数量口径误写为 6，已在本计划和报告更正。完整单文件报告：`note/进度/00_专题/00_T-20261226-14_跨子系统README断链_2026-12-26/P_T35_独立复核报告.md`。

### validator 测试运动学夹具可用标记同步（T-20261226-15）

- 直接运行 `validator/test_enforcement.py` 出现 1 failure / 4 errors；夹具把能力改为 `tested` 却保留 `composition_use=prohibited`，被现行铁则拒绝。现将三项能力与 brake 同步为 `composition_use=allowed`，原 `ROBOT` 的 declared+prohibited 负控保持不变。
- `test_enforcement.py` 14/14 `OK`，validator 目录 32/32 `OK`，未改生产代码。另确认默认 `dev.py test nav_platform` 未递归发现无 `__init__.py` 的 validator 等目录，留作后续统一入口覆盖任务。正式 L1 对提交 `e98daa427ee7def56813d4d31aa5c071ea266102` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_validator_fixture_review`，会话 `codex-l1-t36-e98daa42-20261226-01`，复跑 14/14、32/32 与原铁则负控。完整单文件报告：`note/进度/00_专题/00_T-20261226-15_validator测试夹具可用标记_2026-12-26/P_T36_独立复核报告.md`。

### console read-only 守卫扫描范围修正（T-20261226-16）

- `test_console_agent_is_read_only` 原先把独立 ROS 执行器 `task_executor.py` 与 `test_executor_ros.py` 一并扫描，误把允许的发布接口判为 agent 违规。现已排除测试文件与独立 executor，保留 agent 生产源的 `rospy.Publisher`/`advertise(`/`rostopic pub` 禁令，未改生产代码。
- 该守卫在宿主与 sim-viz 容器均 1/1 `OK`；`verify` 其余 `scripts/console` 旧目录断言与 `port_truth.json` 快照仍未处理，属于既有基线。正式 L1 对提交 `308cc0281fe7921269122d1743bbd290ddc77154` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_console_guard_review`，会话 `codex-l1-t37-308cc028-20261226-01`，复跑宿主/容器守卫并做正向对照。完整单文件报告：`note/进度/00_专题/00_T-20261226-16_console只读守卫范围_2026-12-26/P_T37_独立复核报告.md`。

### R4-04B dynamics 迁移路径修正（T-20261226-17）

- R4-04B 将 dynamics 迁至 `subprojects/locomotion_lab/dynamics` 后，两个 regression 测试与两个 runtime/smoke 脚本仍指向旧 `gazebo_sim/dynamics`，导致 2 个导入 error。另 `boundary_endpoint.py` 的 `PLATFORM_SRC` 仍用旧 `parents[5]`。
- 已更新 4 个 DYNAMICS 路径与 `boundary_endpoint.py` 平台源码定位，未改行为算法。test_a5_v8x1_bridge 8/8、test_boundary_endpoint 4/4；完整 regression 由 146 项恢复为 156 项，仅剩既有的 `test_local_receding_stairs_arrives` `E_MAP_EDGE_Z` 基线失败。正式 L1 对提交 `ef83ee5c85c96cd6f75d3e4e61738cc13e393155` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_dynamics_paths_review`，会话 `codex-l1-t38-ef83ee5c-20261226-01`，复跑两个测试、容器导入与 156 项 regression。完整单文件报告：`note/进度/00_专题/00_T-20261226-17_dynamics迁移路径修正_2026-12-26/P_T38_独立复核报告.md`。

### interfaces README 旧校验入口路径修正（T-20261226-18）

- `navigation/interfaces/README.md` 消费者说明仍引用不存在的 flat `navigation/platform/nav_platform/contracts/validate.py`。已更新到现行薄转发入口 `navigation/platform/nav_platform/src/nav_platform/contracts/validate.py`，未改代码或 schema。
- 旧路径不存在、新路径存在，README 本地链接缺失为 0。正式 L1 对提交 `bbee0f66fed0c98377d46dd20d3de3d60c24d847` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_interfaces_docs_review`，会话 `codex-l1-t39-bbee0f66-20261226-01`，复跑路径存在性与 0 缺失链接扫描。完整单文件报告：`note/进度/00_专题/00_T-20261226-18_interfaces-README旧路径_2026-12-26/P_T39_独立复核报告.md`。

### Python 3.8 路径相对化兼容修复（T-20261226-19）

- `scripts/ops/regrid_map.py` 与 `subprojects/console/console/ops/build_world_scenes.py` 直接调用 Python 3.9+ 才有的 `Path.is_relative_to()`，在仓库支持的 Noetic Python 3.8.10 容器中分别导致离线重网格工具在写出部分产物后崩溃和世界场景生成测试失败。现改为 `Path.relative_to()` 加 `ValueError` 回退，保留仓内路径转相对、仓外路径保持绝对的既有语义，并新增离线重网格回归测试与世界场景路径选择测试。
- `sim-viz` Python 3.8 下重网格 2/2、世界场景 3/3，宿主 Python 3.13 同为 2/2 与 3/3；`scripts/ops` 32/32、Console 完整测试 136/136，无字节码编译与 `docs --check` 通过。正式 L1 对提交 `ef7543bd4756cf708e17f7ba0a322ae56439e82c` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_python38_compat_review`，会话 `codex-l1-t40-ef7543bd-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-19_Python38路径兼容_2026-12-26/P_T40_独立复核报告.md`。
- 同轮显式运行 `subprojects/console/console/ops` 发现 `test_world_registry.py` 在容器内把仿真根退回不存在的宿主硬编码路径，导致 17 个 world 被扫描为 0；该问题不属本任务路径相对化范围，留作后续独立切片。

### Console world registry 测试容器路径修正（T-20261226-20）

- `subprojects/console/console/ops/test_world_registry.py` 原先把仿真根写成 Console 内层的 `HERE.parent / 'simulation'`，失败后又退回宿主绝对路径 `/home/jack/ysc-code/ros1-slam/subprojects/simulation`。容器内两条路径均不可用，导致 17 个 world 被扫描为 0，而宿主兜底掩盖了根路径计算错误。现已直接复用 `world_registry.py` 的 canonical `SIM_ROOT` 并先断言目录存在。
- `sim-viz` Python 3.8 直接运行 5/5、显式运维测试目录 8/8，宿主同为 5/5；测试文件已无宿主绝对路径。正式 L1 对提交 `2c87c235b9c003e28fe8b8316b7da54712c2891e` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_console_world_registry_review`，会话 `codex-l1-t41-2c87c235-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-20_console-world-registry容器路径_2026-12-26/P_T41_独立复核报告.md`。

### nav_bt 迁移路径与 goal-gate 常驻检查对齐（T-20261226-21）

- `navigation/platform/nav_bt/README.md` 仍有 4 处 global planning `topic_node.py` 与 2 处 Console 入口指向迁移前路径；现全部改为当前仓库相对完整路径，Markdown 本地断链为 0、旧路径引用为 0。
- README 声明 `subprojects/console/console/check_console.sh` 会运行 `test_goal_gate_policy.py`，但脚本此前只跑 BT 配置检查。现已在 P1 integration 分支接入既有 17 项 goal-gate 测试。容器与宿主均 17/17，`navigation.bt_policy` 统一验证 1/1 PASS，宿主完整 `check_console.sh` 为 `ALL PASS`。正式 L1 对提交 `e4d659f7bff3ae2be559afa9112b7d61f8bc0244` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_nav_bt_paths_review`，会话 `codex-l1-t42-e4d659f7-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-21_nav_bt迁移路径与goal-gate检查_2026-12-26/P_T42_独立复核报告.md`。

### P4 judge 文件资源与测试临时目录清理（T-20261226-22）

- `scripts/verify/p4_judge.py` 的 `load()` 原先 `json.load(open(path))`，默认 `ResourceWarning` 下会报告未关闭文件；测试夹具还存在未读取关闭的 JSON 文件句柄与未清理的 `mkdtemp()` 目录。现改为显式 UTF-8 上下文读取，文件异常时仍关闭句柄，测试夹具自动清理临时目录。
- 新增合法 JSON 无 `ResourceWarning`、缺失/非法 JSON 返回 `None` 且无告警的资源测试。容器与宿主均为 12/12，`TMPDIR` 残留 0；未改任何 P4 阈值或判定语义。正式 L1 对提交 `3e407d3bb82f290e69177919d2e0c5696a737c66` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_p4_resource_review`，会话 `codex-l1-t43-3e407d3b-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-22_P4-judge文件资源_2026-12-26/P_T43_独立复核报告.md`。

### Console ops 测试默认发现接入（T-20261226-24）

- `subprojects/console/console` 的默认 unittest 发现原为 136 项且 `ops_count=0`，`ops` 目录缺少包标记使 world registry/scene 共 8 项运维测试完全漏出默认回归。新增 `subprojects/console/console/ops/__init__.py`，并在 `test_world_scenes.py` 显式把测试目录加入 `sys.path`，保持包上下文下对 `world_registry` 的既有导入方式。
- 中间取证卡 T-20261226-23 仅授权包标记；实测发现测试导入边界后按契约置为 abandoned，未留下半成品，并转入本卡完成完整修复。默认发现现为 144 项且 `ops_count=8`、ID 全部唯一，容器完整 Console 144/144；显式 ops 目录 8/8。正式 L1 对提交 `177e89c1c13ccccc753354b49a935b67501398f3` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_console_ops_discovery_review`，会话 `codex-l1-t45-177e89c1-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-24_console-ops默认发现_2026-12-26/P_T45_独立复核报告.md`。

### nav isolation 容器夹具自替换修正（T-20261226-25）

- `scripts/verify/test_nav_isolation.py` 的 `full_fixture()` 原先生成使用 `iso.HERE/nav_isolation.py` 的 derived 脚本，再整体把 `/opt/ros1-slam` 替换为临时根。容器中 checker 路径也被替换成不存在的临时路径，导致 3 项 baseline 测试失败；宿主路径不命中替换所以一直通过。现先把 `nav_isolation.py` 与 `v3_isolation.sh` 复制到临时仓的 `scripts/verify`。
- 容器内原 3 failures 的 `test_nav_isolation.py` 恢复为 39/39，宿主同为 39/39；未改隔离脚本、哈希冻结值或判定逻辑。正式 L1 对提交 `b9ec61e673f0a1b8cc9d86abcb4108415154ef64` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_nav_isolation_fixture_review`，会话 `codex-l1-t46-b9ec61e6-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-25_nav-isolation容器夹具_2026-12-26/P_T46_独立复核报告.md`。

### passability 迁仓路径与离线自检入口修复（T-20261226-26）

- `subprojects/simulation/tools/passability/passability.py` 迁入后仍写死 `/home/ros1-slam` 的旧配置、旧 `data/maps/lite3.yaml` 与旧产物目录，且文档化 `--selftest` 被 argparse 拒绝；现从 `__file__` 推导仓根并解析迁仓后默认路径，兼容位置参数 `selftest` 与 `--selftest`，同时把 `verify-built` 的自定义 `--map` 真正传入底图校验。
- `data/maps/legacy/lite3.yaml` 历史 SHA 明确不可改写，本次保持字节不变；`load_map()` 仅在绝对 `image` 缺失且 YAML 同目录存在同名图片时回退。文件句柄改为显式上下文管理，自检临时目录由 `TemporaryDirectory` 自动清理。
- 新增 `test_passability.py` 5 项覆盖默认路径、legacy 图片回退、自定义 map 正反控、双 CLI 入口与完整自检。宿主和 `sim-viz` 均 5/5，从 `/tmp` 执行默认 `check` 均为红 0／警 0，legacy YAML sha 保持 `f788851a…`。正式 L1 对提交 `d7fa80e0e99a0d83f9aacd4fbde199c9d80879da` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_passability_migration_review`，会话 `codex-l1-t47-d7fa80e0-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-26_passability迁仓路径_2026-12-26/P_T47_独立复核报告.md`。

### legacy 底图说明同步（T-20261226-27）

- `data/maps/README.md` 仍把 legacy `lite3.yaml` 描述为会导致 `passability` 旧路径 fail-closed；T47 后该说明已失真。现改为说明它仍是离线工具默认底图、历史 YAML 保持不改写，并仅在绝对 `image` 缺失时回退同目录 PGM。正式 L1 对提交 `8b8bceca45585b53cdba77a79f8931cce7d59730` 复核实现 PASS、零代码 findings；独立单元 `/root/l1_legacy_map_docs_review`，会话 `codex-l1-t48-8b8bceca-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-27_legacy底图说明_2026-12-26/P_T48_独立复核报告.md`。

### 取消 navigation/vendored 分类并按职责域落位第三方源码（T-20261226-28）

- 2026-12-14/23 已取消第三方与上游算法冻结，允许直接适配。`navigation/vendored` 继续作为特殊来源桶，会让修改过的现役源码与普通业务源码长期分层，因此本任务把其中 15 个 ROS 包按职责域落位并删除该目录。
- 目标映射保持包名和包内字节不变：驱动四包迁 `navigation/robots/drivers/`，定位四包迁 `navigation/algorithms/localization/`，`elevation_mapping`、`message_logger` 与 kindr 族迁 `navigation/algorithms/perception/`。各包保留许可证并在 `PROVENANCE.md` 或新迁移索引记录旧路径、来源与修改痕迹。
- 同步 `tooling/build/profiles.json` 的 manifest override、Target Workspace 测试、第三方覆盖/pin 工具、现役验证脚本、nav_platform 配置/注册表/冒烟测试以及当前架构与开发指南。历史进度、旧 SHA 快照、旧问题登记和失败证据保持原样，不重写历史。
- 验证以迁移前 `robot=35`、`x86_sim=48` 包闭包为基线，检查迁移后包名与数量一致、无重复包、旧 `navigation/vendored` 活动引用和物理目录清零、受影响单测与脚本通过，并走正式独立 L1。
- 已把 15 个 ROS 包整体迁出特殊来源桶：4 个驱动包进入 `navigation/robots/drivers/`，4 个定位包进入 `navigation/algorithms/localization/`，`elevation_mapping`、`message_logger` 与 5 个 kindr 族包进入 `navigation/algorithms/perception/`；`navigation/vendored/` 物理目录已删除。Git 显示 3,520 个包文件为 100% rename，源码字节未改；仅两组已有补丁的 `PROVENANCE.md` 追加了迁移记录，并为 kindr 族补齐来源记录。
- 迁移核对保持 `robot=35`、`x86_sim=48` 包闭包，所有旧路径清零且无重复包；`livox_ros_driver2` 仍由 manifest override 选择 `package_ROS1.xml`。在清空旧镜像内置 `ROS1_SLAM_EXTERNAL_ROOTS` 的独立临时工作区完成 48 包 `x86_sim` 全量编译，`migration_build_rc=0`。
- 定向回归：Target Workspace 41/41、第三方覆盖面 6/6、职责域与路径默认 3/3、nav isolation 39/39、nav_platform 531/531；`v_fd_h_name_contract` 8 PASS/0 FAIL/1 按设计 ABSENT，`v_tf_edge_conflict` 7 PASS/0 FAIL，Python/Shell 语法与文档链接通过。`test_extrinsics_repo` 的 1 条 `lio_relay.launch` 静态边和 `check_gait_contract_template` 的既有 `PLATFORM_ROOT` 路径问题均为迁移前基线，未在本卡修改。
- 正式 L1 首轮对提交 `098f67d8a9456b40fd861079d717de08af0742e6` 发现 4 份被编辑文档顶部时间戳未刷新并判 FAIL。增量提交 `3660ff76f1eb20dad3612bb2df913f37cb9b57c9` 仅修正这 4 行后，独立单元 `/root/l1_vendored_migration_review` 复核确认非文档差异为零、戳失真 32→31，整体结论转为 PASS、代码 findings 为零；会话 `codex-l1-t49-098f67d8-delta-3660ff76-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-28_取消navigation-vendored分类_2026-12-26/P_T49_独立复核报告.md`。

### 移除 lio_relay 静态 body 到 base_link 双父边（T-20261226-29）

- `test_extrinsics_repo.py` 的既有失败不是测试误报：`lio_relay.launch` 中的恒等 `body→base_link` 静态边会与车辆 `odom→base_link` 动态边形成双父。项目已有 `lio_relay_sim.launch` 按同一理由去掉该边；本次把上游副本同步为同一安全边界。
- 删除 `navigation/algorithms/planning/local/3d/scan_planner/plan_manage/launch/lio_relay.launch` 的 `body_to_base_link` 节点，保留 `world→camera_init`，同步 `lio_relay_sim.launch`、`70_scan.launch` 说明和 relay/TF 验证器。`v_tf_edge_conflict.sh` 改用临时合成夹具做阳性对照，真实扫描面要求 `base_link` 静态入边为 0。
- 回归确认 `test_extrinsics_repo.py` 从 1 failure 恢复为 9/9，`v_scan_relay_equiv.sh` PASS、`v_tf_edge_conflict.sh` 7 PASS/0 FAIL、`v_scan_tf_parent_probe.sh --selftest` 8/8。未改任何外参数值、安全阈值或真机运动许可。正式 L1 对实现提交 `9a45b524a35b53938528beccfc9933853c3bb2bf`、PROVENANCE 提交 `fcb9d2a7bf24dc47375de3981e7d19a3401ecd9a` 与注释清理后的 `c49035500fae1f6837c373764aa7b0261a9683c4` 复核 PASS；独立单元 `/root/l1_scan_tf_edge_review`，会话 `codex-l1-t50-c4903550-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-29_移除lio-relay静态双父边_2026-12-26/P_T50_独立复核报告.md`。

### 步态参数契约自检仓库根与接线扫描修复（T-20261226-30）

- `check_gait_contract_template.py` 原先把 `PLATFORM_ROOT` 写成 `nav_platform`，却拿仓库相对的 `navigation/...` 等 7 条注入路径去拼接，导致自检在注入点存在性处失败；同时“模板未接线”扫描仍只查已退役的 `ws/src`，会形成空集假绿。
- 现从脚本位置稳定推导仓库根，模板 `injection_map` 和文档引用改用完整仓库相对路径；接线扫描覆盖 `navigation/`、`scripts/`、`subprojects/simulation/ws/src/`，并在扫描面为空时直接失败。未改模板数值、状态或任何运行门值。
- 首轮独立复核后补齐 14 处完整仓库相对路径、`.py` 空集拒判、仓库相对目录过滤、AST docstring 精确区间及文档预期输出；扫描先排除注释，候选文件才解析 AST，旧 Python 2 注释不触发误报而无法解析的非注释候选 fail-closed。新增 docstring 同行真实 `open()`、父路径含 `build`、空根与旧语法反控。未改模板数值、状态或运行门值。
- 最终提交 `d36cd16236c8d013f7761faa6f6651c658428b7a`；修复后自检在宿主、`sim-viz` Python 3.8.10、`/tmp`、无 `.git` 全量归档和 `/tmp/build` 父路径均通过，13 行输出与文档逐字一致；`test_gait_guard_wiring.py` 11/11、gait 目录 14/14、nav_platform 531/531、`test_extrinsics.py` 20/20，`docs --check` 通过。正式 L1 复核 PASS、阻断 findings 为零；独立单元 `/root/l1_gait_contract_review`，会话 `codex-l1-t51-delta-d36cd162-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-30_gait契约自检路径_2026-12-26/P_T51_独立复核报告.md`。

### SCAN launch 展开验证器路径规范化（T-20261226-31）

- `v_scan_launch_expand.sh` 在容器内按说明 source `scripts/env.sh` 后仍为 `PASS=6 FAIL=2`；根因是 `x86_sim` profile 将 `scan_planner` 经符号链接暴露，L3/L6 未规范化路径，且脚本默认根写死为 `/home/ros1-slam`。此外直接重 source 基础 Noetic setup 会清掉安装态 overlay 的 `ROS_PACKAGE_PATH`。
- 现从脚本位置推导仓库根；保留有效 Noetic overlay；L3/L6 对替换与展开结果统一 `readlink -f`，精确核对当前包内 `lio_relay_sim.launch` 一次且在位、旧 `lio_relay.launch` 零次；缺失 setup 明确 `INVALID`/rc=9。未改 launch、参数或导航行为。
- 提交 `fe631b99bbc6ded95837554baf73b43eea155cb7` 经当前 profile 符号链接、直接运行、真实 catkin 安装态 overlay 三路验证，均 `PASS=8 FAIL=0`；缺失 ROS setup 为 rc=9，旧 relay 负控 L4/L6 报红。相邻 relay/TF/步态/外参回归通过。正式 L1 PASS、阻断 findings 为零；独立单元 `/root/l1_scan_launch_expand_review`，会话 `codex-l1-t52-fe631b99-20261226-01`。完整单文件报告：`note/进度/00_专题/00_T-20261226-31_scan-launch-expand路径规范化_2026-12-26/P_T52_独立复核报告.md`。
