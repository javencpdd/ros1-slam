# R3-06I v8_algorithm 残余处置（T-20261206-03）证据

> 基线：`64bcf1dfbf3d913e28ea5c0af8a3ebd00f94bba2`（2026-12-06）。
> 口径：纯路径/字节等价迁移＋空壳退役；实现体不动（calibration.py 仅导入定位行）。
> 归属依据：`note/进度/00_专题/00_v9.1_R3-06_归属盘点_2026-12-05/README.md` G4。

## 1. 处置决定

| 原路径 | 去向 | 判定 |
|---|---|---|
| `ws/src/80_algorithm/v8_algorithm/calibration/calibration.py` | `navigation/platform/nav_platform/regression/calibration.py` | V8 判据封版，与消费者同域；非机器人外参，纠正盘点表「迁 lite3_calibration」 |
| `…/calibration/calibration_data.py` | `navigation/platform/nav_platform/regression/calibration_data.py` | 纯数据，字节不变 |
| `…/calibration/test_calibration.py` | `navigation/platform/nav_platform/regression/test_calibration.py` | 63 项回归随件 |
| `…/representation/tests/test_terrain_s4.py` | `navigation/algorithms/common/geometry/tests/test_terrain_s4.py` | 地形守卫归公共几何 |
| `…/representation/README.md`、`package.xml`、`CMakeLists.txt` | 删除 | 空壳包退役 |
| `ws/src/80_algorithm/v8_algorithm`（整目录） | 删除 | 退出 lite3/x86_sim 构建闭包 |

补：`ws/src/80_algorithm` 随之整体消失；语义桥已在 R3-03D 归
`navigation/algorithms/perception/semantic/`，地图服务在 R3-03C 归
`navigation/maps/navigation_maps_service/`，本卡不重复处置。

## 2. 字节与路径对照

- `r306i_before_sha.txt` / `r306i_after_sha256.txt`：迁移前后 sha256。
  - `calibration_data.py` 迁移前后字节一致（`fc656e65…`）。
  - `test_calibration.py`、`test_terrain_s4.py` 仅路径锚点改动。
- `r306i_calibration.diff`：`calibration.py` 唯一实现体文件改动为导入定位块
  （`HERE`/`_REPO`/scenarios/trajectory_validation 路径），其余逐字节不变；
  基线自带的重复 `HERE = Path(__file__).resolve().parent` 原样保留（最小 diff）。
- `r306i_changeset.txt`：18 项源码/构建改动＋4 份文档纠偏（ws/README、
  nav_platform/README、framework/README、interfaces/README）。

## 3. 构建闭包

- `r306i_profiles.diff`：`tooling/build/profiles.json` 三处删除 `v8_algorithm`
  （local_packages、lite3 roots、x86_sim roots）。
- `r306i_plan_lite3.json/.err`、`r306i_plan_x86_sim.json/.err`：
  lite3 roots=21/packages=30；x86_sim roots=31/packages=43；JSON 无
  `v8_algorithm`，两目标 rc=0。
- 修复三处悬空 `exec_depend`（support / local_native / lite3_tracking 的
  package.xml）——R3-03A 后 support_map 由 `navigation_geometry` 提供，旧依赖
  悬空致 plan rc=2。

## 4. Host 侧验证

| 项 | 读数 | 证据 |
|---|---|---|
| calibration 回归 | 63 项 OK，CAL_RC=0 | `r306i_test_calibration.log` |
| geometry 全量 | 35 项 OK，GEOM_RC=0 | `r306i_geometry_tests.log` |
| framework 全量 | 250 项 1F/14E/1S，FW_RC=1；失败集与基线 `64bcf1df` 完全相同 | `r306i_framework_tests_full.log` / `r306i_framework_tests_baseline.log` |
| mapping 套件 | PASS | `r306i_mapping.log` |
| dev 验证 | PASS | `r306i_dev_verify.log` |
| 门禁 SYN/PYST | SYN 88 / PYST 70，双 rc=0 | `r306i_gate_syn_pyst.log` |
| 旧路径 grep | 见登记（残余为 R3-02 遗留消费者） | `r306i_old_path_grep.txt` |

> `r306i_framework_tests.log`（31 项 2F/5E）为 `test_framework.py` 单文件子集；
> 与基线可比口径以全量 `r306i_framework_tests_full.log` 为准。
> 250 项口径的调用式：`cd navigation/platform/nav_platform && python3 -B -m unittest discover -s framework/tests -t .`；
> 另以正式包路径（`PYTHONPATH=nav_platform/src:navigation/interfaces`）复跑为
> 333 项 3F/13E/1S，HEAD 与基线两层口径失败集均逐条相同。

## 5. 双代际构建（生成代）

- x86_sim：`cea37ab010ccd37ec1a63757c2b2c62c5118ba058e6c02c34b28d076c89091ea`，ready 落盘（identity sha256 `c52b4246…`），X86_SIM_BUILD_RC=0。
- lite3：`4e99d7703be2213a807ab828f7bccc75feb0acd7c9b3921f01b37790b43d3b24`，
  ready 落盘（identity sha256 `76ab11f6…`，python inventory `f222650e…`），LITE3_BUILD_RC=0。
- 两代际 `identity.json` 均无 `v8_algorithm`；安装树
  `find install -iname '*v8_algorithm*'` 均为 0。
- 构建日志：`r306i_build_both.log`（lite3）；`r306i_build_x86_sim.log`（x86_sim：
  首次因误加 `--jobs` 被 build.sh 拒绝，改 `JOBS=8` 重跑；该次又因 600s 任务
  上限在 `make install` 中被截断，随后以同 build_key 增量续跑至 rc=0，日志内
  有 RESUME 标记）。
  `r306i_build_both.log` 末尾的 `BUILD_RC=1` 是外层聚合值（因同日志前段记录的
  x86 首试 `--jobs` 被拒 rc=2），lite3 自身的终态为 `LITE3_BUILD_RC=0`。
- 构建元数据：`r306i_gen_meta_lite3.txt`、`r306i_gen_meta_x86_sim.txt`
  （keys、ready sha256、identity 摘录）。

## 6. 无源码安装态探针

- 方法：代际只读挂回同绝对路径 `/opt/ros1-slam/workspaces/...`；空卷遮蔽
  `/opt/ros1-slam/ws` 与 `/opt/ros1-slam/navigation`；source 代际
  `install/setup.bash` 后剔除 `PYTHONPATH`/`ROS_PACKAGE_PATH`/`CMAKE_PREFIX_PATH`
  中 `/opt/ros1-slam/ws/` 前缀项。
- 断言：`map_service`/`map_bundle`/`map_cache`/`map_router`/
  `navigation_geometry`/`support_map`/`elevation`/`semantic_map` 的
  `__file__` 均位于该代际 install dist-packages；`rospack find v8_algorithm`
  失败；`rospack find navigation_maps_service` 指向代际；安装树旧包 0 命中。
- x86_sim 追加 ROS 实跑：`rosrun navigation_maps_service map_cache_node.py
  _map_id:=r306i_probe`，`rostopic echo -n1 /v8/cache/status` 取得运行读数；
  首次探针按不带 `.py` 的节点名调用失败后已改用安装树实名（见工作笔记）。
- lite3 实测（`r306i_probe_lite3.log`）：8 个模块全部 `INSIDE_GEN=True`；
  `ROSPACK_OLD_ABSENT_OK`、`INSTALL_TREE_OLD_HITS=0`、`IDENTITY_HAS_OLD=False`、
  `PROBE_FAIL_COUNT=0`；源码树遮蔽生效（NAV_SRC_ENTRIES=0、WS_SRC_EXISTS=NO）。
- x86_sim 实测（`r306i_probe_x86_sim.log`）：8 模块全部 `INSIDE_GEN=True`；
  `ROSPACK_OLD_ABSENT_OK`、`ROSPACK_MAP_OK`、`INSTALL_TREE_OLD_HITS=0`、
  `IDENTITY_HAS_OLD=False`、`PROBE_FAIL_COUNT=0`；ROS 实跑
  `/v8/cache/status` 读数：`data: "{\"map_id\": \"r306i_probe\", \"base_version\": 1, \"pending\": 0, \"last_delta\"\   : null, \"errors\": []}" ---`。
- 日志：`r306i_probe_x86_sim.log`、`r306i_probe_lite3.log`；探针脚本为一次性
  /tmp 文件，不入仓（note/ 不放可执行代码）。

## 7. 既有债登记（非本卡引入）

基线 `64bcf1df` worktree 同值复现：

- `test_regression`：V8 矩阵仍含已退役组件 `v8.representation.costmap_layers`
  （2026-11-25 b38ec273 退役）与 `v8.controller.teb_adapter`（R3-06F 退役）；
  属冻结判据面，待 L2/后续切片。
- `test_a5_cross_layer_runtime`、`test_a5_v8x1_stop_smoke`：本地 callee
  （local_native/navigation_interfaces）缺路径，属 R3-02 遗留消费者债。
- 旧路径残余 25 处（`r306i_old_path_grep.txt` 26 行含 1 行表头；regression/verify
  脚本指向已迁 `local_planner`），同属 R3-02 遗留；本卡只清理本次移动会新增的
  calibration 引用（3 个文件）。
- `r306i_regression_debt_baseline.log` / `r306i_regression_debt_head.log`：
  修复 trajectory_validation 路径后，test_regression 失败点由缺模块前移为
  `E_COMP_UNKNOWN_ID`（未更糟）。

## 8. 作用域与授权

- 任务卡作用域＋已登记扩围：三处 package.xml 悬空依赖删除、四份现状文档
  指针纠正、本次移动引入的旧 calibration 插入清理；轮次 2 追加（承 L1 B1/D5）：
  `run_topic_node.py` 删已过时 `_V8` 兜底、`run_local_ros_node.py` 删已死
  `v8_algorithm` try/except 块、`package_index.json` 删空条目 `v8_algorithm`。
- 未改冻结判据值与组件表；未改机器人外参；未引入 ROS2。

## 9. 索引

- 本目录 `index.sha256`：自索引（排除自身），干净检出 `sha256sum -c`。

## 10. 轮次 2：B1 修复后重建与安装态复验

首轮独立 L1（报告 `L1_独立复核报告_f4ede530.md`，本报告保持未跟踪）判定 FAIL，
唯一阻断 B1：删包后 3D 主链全局规划入口 `run_topic_node.py` 两代新安装态
`ResourceNotFound: v8_algorithm`（L18 无守卫）。修复与复验如下（承接任务卡
2026-12-06 02:52 扩围登记）：

- 修复面（3 件）：
  - `planning/global/spatial/support/scripts/run_topic_node.py`：删除 `_V8`
    查询与失效兜底；安装态 `_PREFIX` 由本包自身 `share/lite3_global_planning`
    解析，源码树走 `_CANDS` 兜底。
  - `planning/local/spatial/local_native/scripts/run_local_ros_node.py`：删除
    已死的 `v8_algorithm` try/except 块（包退役后永不命中）。
  - `framework/fixtures/package_index.json`：删除空条目 `v8_algorithm`
    （L1 D5 陈旧元数据；全量套件失败集不变）。
- 修复后重建（同一环境口径 `environment_sha256=3ea6015f…`、`builder_sha256=b2f42a4b…`、
  `profiles_sha256=dc5621b5…`；两目标均一遍 rc=0，无 RESUME）：
  - lite3：build_key `59e8613b613ae391f4a971583a913abc98a385096deda6d0c87d4b2994bc8c27`，
    identity sha256 `e1a4259e…`，ready sha256 `5fc968ee…`，roots 21/packages 30。
  - x86_sim：build_key `c31f44c3bb7ecada56a772ecad3f375dd1dc3177d63d970d79ad9591174567ac`，
    identity sha256 `0f2b299f…`，ready sha256 `254ae4e0…`，roots 31/packages 43。
  - 日志：`r306i2_build_lite3.log`、`r306i2_build_x86_sim.log`；元数据
    `r306i2_gen_meta_{lite3,x86_sim}.txt`。`LITE3_BUILD_RC=0`/`X86_SIM_BUILD_RC=0`
    为外层包装回显（在主会话任务输出，两份日志内不含该字符串）；构建成功另由
    `install.ready.json` 落盘语义（build/install 均成功才落盘）与
    identity/setup/inventory 哈希联动独立复算。
- 无源码探针（口径同 §6，另增入口烟测）：
  - 新增一次性 `probe_shim.py`（/tmp 件，不入仓）：roscore + `rosrun
    lite3_global_planning run_topic_node.py`，断言节点 `/v8_support_planner_topic`
    注册且 `rosnode info` 发布面含 `/global_path`、`/global_path/status`。
  - lite3（`r306i2_probe_lite3.log`）：8 模块 `INSIDE_GEN=True`、
    `ROSPACK_OLD_ABSENT_OK`、树 0 命中、identity 无旧包、
    `SHIM_ALIVE_OK node=/v8_support_planner_topic pubs_ok=True`、
    `PROBE_FAIL_COUNT=0`。
  - x86_sim（`r306i2_probe_x86_sim.log`）：同上全部 PASS；
    `SHIM_PROBE_RC=0`；另 `map_cache_node.py` 实跑 `/v8/cache/status`
    读数正常（`map_id=r306i_probe`）、`PROBE_FAIL_COUNT=0`。
  - 对照（`r306i2_probe_lite3_prefix_contrast.log`）：同一探针跑首轮代际
    `4e99d770…` 复现 `ResourceNotFound: v8_algorithm`（L18，rc=1）——证明
    修复前后差异确由本修复引入。
- Host 复验：`cd navigation/platform/nav_platform && python3 -B -m unittest
  discover -s framework/tests -t .` 仍为 250 项 1F/14E/1S，与基线失败集相同；
  两脚本 `py_compile` OK；`package_index.json` 解析 OK；`git grep` 全仓已无
  `get_path('v8_algorithm')` 调用。
- 本轮新增证据文件：`r306i2_build_{lite3,x86_sim}.log`、
  `r306i2_gen_meta_{lite3,x86_sim}.txt`、
  `r306i2_probe_{lite3,x86_sim}.log`、`r306i2_probe_lite3_prefix_contrast.log`。

## 11. 独立 L1 复核（轮次 2）

- 复核单元 `l1-r306i-r2`，session `d2ffd768-0213-5773-a58c-c3fa97d91555`；
  被审提交 `78dbf2891a6d632845aec0ffb5d1ec05afdc437e`；报告
  `L1_独立复核报告_78dbf289.md`（本轮收口提交入库）。
- 总评：PASS（0 阻断，3 项非阻断 D）。B1 经两代安装态实跑＋首轮代际对照确认
  修复；首轮 PASS 面（calibration 63、geometry 35、framework 250 同失败集、
  mapping 9+9、SYN 88/PYST 70）无回退；证据自索引 36 条干净检出 rc=0；
  作用域与形态合规。
- 接受报告 D1–D3 订正：构建 rc 的外层回显归属（§10 已改述）、任务卡轮次 2
  笔记时间戳（已改为 02:10/02:22）、`probe_shim.py` 为一次性 /tmp 件
  （§10 已注明）。首轮 FAIL 报告 `L1_独立复核报告_f4ede530.md` 保持未跟踪。
