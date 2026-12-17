# T-20261218-06 · 代码质量对比与重复代码去重优化

> 最新更新时间：2026-12-18；负责人：qoder；基线：`5d6e8e29`（工作树 `5d6e8e29` 的独立 worktree）。
> 边界：仅本机源码、仓库文档与宿主测试；真机 / ARM **NOT_RUN**；未启动真实 ROS/MuJoCo/ONNX 运行时与 GUI；只 commit 不 push；未改判据、阈值、安全链与旧失败证据。

## 1. 度量口径与复算

- 工具：`scripts/ops/code_metrics.py`（新增，401 行；命令见文末；输出同时记录 `zero_token_skipped` 与 `unclassified_code_files`）。
- 范围：`git ls-files` 仅跟踪源码；排除 `note/`、`data/`、`logs/`、`archive/`、`third_party/`、`opt/`、`.git/`、`.ai/`、`tooling/skill/`（技能夹具前缀）、构建/安装/生成目录（`build`、`devel`、`install`、`__pycache__`、`ui/assets/data` 等）。基线 `5d6e8e29` 有 1,589 个有效 token 源码文件（另 40 个零 token 文件——空 `__init__.py`、纯注释头等——被跳过，未分类源码 0）；优化后 1,593 个（零 token 跳过同样 40，未分类 0）。`subprojects/simulation/tools/`（含 `passability.py`）归部署辅助。
- 分类（路径规则，互斥主分类 + 非互斥后端子集/公共模块子集）：
  - `vendor_internalized`：内迁上游包（`mcl_3dl*`、`faster_lio`、`super_lio`、`far_planner`、`visibility_graph_msg`、`scan_planner`、`drivers`、仿真 `local_sensing`/`Mid360_simulation_plugin`/`mockamap`/`map_generator`/`description`）。
  - `automated_tests`：路径段含 `test/tests/test_results/verify/smokes/regression`，或文件名 `test_*`/`*_test.*`/`*smoke_*`/`*_smoke.*`/`*test_support*`（含 P4 探针壳与 Console HTTP 测试支撑）。
  - `deploy_and_support`：`docker/`、`scripts/`（`scripts/verify` 优先归 tests）、`tooling/`、`web/serve.py|build.py|publish.sh`、子项目 `scripts/`。
  - `core_business`：剩余一方源码（`navigation/` 业务模块、Console、Visualization、locomotion_lab、gazebo_sim/simulation、`web/`）。
  - `backend_programs`（非互斥）：非 vendor/非 test 的后端目录中的 `.py/.c/.cpp/.h/.hpp/.inl`（排除 `/ui/` 前端）。
  - `common_modules`（非互斥）：`navigation/algorithms/common/`、`navigation/interfaces/`、`navigation/robots/capability/`、`navigation/platform/nav_platform/src/nav_platform/`、`subprojects/console/console/ops/`。
- 重复率定义：归一化 token 跨文件克隆（标识符/数字/字面量归一化，注释丢弃；`k=20`、最短 60 token；Python 用 `tokenize`，其余通用词法），按文件并集覆盖率统计 `token 重复率`；`行重复率` 的分母/分子为“至少含一个 token 的有效行”。另列原始字节完全相同的文件组（`exact_duplicate_groups`）。该口径是结构/文本近重复观测值，不等同于语义等价判定，也不改变项目门禁阈值。
- 原始数据：`metrics_before.json/txt`（基线 worktree）、`metrics_after.json/txt`（优化后工作树，已暂存新增源码）。

## 2. 前后对比（重复率）

说明：行数为有效 token 行（去空行/纯注释），另给原始行；“一方自有”= 全部有效代码剔除内迁第三方。`deploy` 前后均含 `passability.py`，after 仅新增度量工具本身。

| 口径 | 文件 before→after | 原始行 before→after | 有效行 before→after | 归一化 token before→after | token 重复率 | 行重复率 |
| --- | --- | --- | --- | --- | --- | --- |
| 全部有效代码（含内迁第三方） | 1589→1593 | 323467→323233 | 228052→227800 | 2411502→2408443 | 17.48%→17.06%（-0.42pp） | 18.16%→17.69%（-0.47pp） |
| 全部有效代码（一方自有） | 1025→1029 | 168506→168272 | 139063→138811 | 1528970→1525911 | 13.06%→12.38%（-0.68pp） | 13.80%→13.02%（-0.78pp） |
| 核心业务代码 | 345→346 | 63985→63853 | 53137→53006 | 565597→563962 | 8.57%→7.76%（-0.81pp） | 8.53%→7.72%（-0.81pp） |
| 自动化测试代码 | 614→616 | 95130→94627 | 78407→77926 | 886121→881194 | 16.75%→16.15%（-0.60pp） | 18.39%→17.62%（-0.77pp） |
| 部署及辅助代码 | 66→67 | 9391→9792 | 7519→7879 | 77252→80755 | 3.54%→3.48%（-0.06pp） | 3.23%→3.20%（-0.03pp） |
| 内迁第三方代码 | 564→564 | 154961→154961 | 88989→88989 | 882532→882532 | 25.14%→25.14%（0.00pp） | 24.97%→24.97%（0.00pp） |
| 后端程序 | 328→330 | 56993→57262 | 46800→47029 | 476989→478857 | 8.77%→7.78%（-0.99pp） | 8.54%→7.60%（-0.94pp） |
| 公共模块文件 | 87→87 | 11996→11996 | 9794→9794 | 98700→98700 | 6.77%→6.77%（0.00pp） | 6.95%→6.95%（0.00pp） |

- 精确重复组前后均为 3 组：`repo_paths.py` 三份（各 9 行，保留为包内自包含，避免跨包运行依赖）、两份 `tests/__init__.py`、GLM 两个 `.inl`（内迁第三方，不动）。
- 高重复主项已消除：`location_record.py`/`_en.py` 882-token 克隆；六个 P4 探针壳 839/822-token 成对克隆；`mj_ros_bridge.py`/`mj_ros2_bridge.py` 338-token 克隆；Console HTTP 测试 400-token 级公共启动/请求样板。
- 残余高重复首位（未在本卡扩大改动面）：`gazebo_verification_smoke.py`↔`mujoco_verification_smoke.py` 572 token；`pct/tests/test_pct_planner.py`↔`support/tests/test_support_map_v3.py` 556；`hdl_group_smoke`/`nodelet_group_smoke`/`plugin_smoke` 494–510；`flypoint_capture`↔`lio_sensor_capture` 496；`semantic_*_smoke` 490；`ramp_nav/scene.py`↔`two_floor_nav/scene.py` 387。建议后续按 smoke/test fixture 与场景几何分别切片处理。

## 3. 公共模块文件清单（分组汇总）

`common_modules` 共 87 个文件、9,794 有效行、98,700 token，重复率 6.77%。按公共模块目录分组（`metrics_after.json` 的 `common_files` 含逐文件清单）：

| 公共模块组 | 前缀 | 文件 | 有效行 | token | 重复 token | token 重复率 |
| --- | --- | --- | --- | --- | --- | --- |
| 算法公共库 | `navigation/algorithms/common/` | 16 | 1513 | 15918 | 1303 | 8.19% |
| 公共接口/校验 | `navigation/interfaces/` | 2 | 647 | 7093 | 95 | 1.34% |
| 机器人能力 | `navigation/robots/capability/` | 2 | 112 | 977 | 0 | 0.00% |
| 平台公共内核 | `navigation/platform/nav_platform/src/nav_platform/` | 64 | 6697 | 65293 | 4767 | 7.30% |
| Console 公共运维脚本 | `subprojects/console/console/ops/` | 3 | 825 | 9419 | 517 | 5.49% |

本卡新增/归并的共享支撑文件（不纳入上述目录口径，单独说明）：`subprojects/simulation/ws/src/gazebo_sim/scripts/mj_bridge_core.py`（176 行）、`subprojects/console/console/console_http_test_support.py`（108 行）、`navigation/algorithms/planning/local/spatial/scan/verify/v_scan_p4_probe_common.sh`（113 行）、`navigation/platform/task_tools/tools/location_record.py`（双语共享实现；`_en.py` 5 行入口）。

## 4. 已落地优化

1. **位点录制双语去重**：`navigation/platform/task_tools/tools/location_record.py` 增加 `ZH_LABELS`/`EN_LABELS` 与 `main(labels)`；`location_record_en.py` 改为 5 行薄入口。fake PyQt5/rospy/tf 入口对照旧文件：中英文 7 项界面文本与退出码逐项相等（`location_equivalence.txt`）。
2. **P4 探针壳共享**：六个全链探针壳（layer/boxface/cloud_map/geom/prepost/body_frame）抽出 `v_scan_p4_probe_common.sh`（初始化/锁/ROS source/等待话题/链启动/退净/判据兜底 INVALID）；各壳保留原注释与差异化变量，107–108 行降至 21–22 行。变量映射静态核对 PASS、全量 `bash -n` rc=0；mock 环境（仅替换 ROOT/source 并桩 ROS 命令、假探针）六壳 rc=0 且各自 `*.json` 与环境变量映射正确（`p4_probe_mapping.txt`、`p4_probe_mock_run.txt`）。真实 ROS 链未启动。
3. **Console HTTP 测试支撑去重**：新增 `console_http_test_support.py`（`free_port`、`request/post/get`、`start_agent/stop_agent`、`AgentServerTestCase`）；`test_console_features_api/test_scenarios_api/test_tasks_api/test_runs_api/test_maps_guard` 改继承/复用，保留各自数据准备差异。重定向后 5 套件 24 项 OK；宿主可跑全套 Console unittest（14 模块）79 项 OK（`console_tests.txt`）；`test_executor_ros.py` 依赖宿主没有的 `rospy`，未跑。代码中保留 `test_tasks_api` 的原 API 语义（含空 body/raw/headers 覆盖）。
4. **MuJoCo ROS1/ROS2 桥共享核心**：新增 `mj_bridge_core.py`（模型/策略初始化、关节地址解析、观测构造/推理步进、射线扫描、速度/加速度、Odometry/JointState/Imu/LaserScan/TransformStamped 构造）；`mj_ros_bridge.py` 249→145 行、`mj_ros2_bridge.py` 217→118 行。宿主假 ROS1/ROS2 模块各跑一 tick：新旧两版消息字段、话题计数、TF、几何分组、物理时间与力矩逐字段相等（`bridge_equivalence.txt`；未启动真实 ROS/MuJoCo/ONNX 运行时）。
5. **度量工具**：新增 `scripts/ops/code_metrics.py`，可对任意 `--root`（含 worktree）复算上述分类、token/行重复率、精确重复组与公共文件清单；本报告所有前后数字由 `--k 20 --min-tokens 60 --top 20` 生成。

净行数：修改/新增源码（不含度量工具 401 行与 `compile_notes.py` 常量）净减 635 行（旧壳/重复实现删除 1,225 行、修改与共享模块新增 590 行，按 `git diff --cached --numstat` 口径）。

## 5. 验证与边界

- 语法：`python3 -B -m py_compile` 全部改动 Python 通过；`bash -n` P4 全部壳与公共库通过；`git diff --check` rc=0（`syntax_checks.txt`）。
- Console：5 改造套件 24 tests OK；宿主 14 模块 79 tests OK（`console_tests.txt`）。
- 等价性：`location_equivalence.txt`（fake Qt 中/英）、`bridge_equivalence.txt`（fake ROS1/ROS2 单 tick，old==new True）。
- P4：`p4_probe_mapping.txt`（OVERALL PASS）与 `p4_probe_mock_run.txt`（六壳 rc=0）。
- 文档：`python3 -B scripts/dev/dev.py docs --check` rc=0、`lint` rc=0、`scripts/ops/compile_notes.py --check` rc=0、`scripts/ops/verify_design_baseline.py` rc=0（`docs_lint.txt`）；`note/04` 新增本卡段，`EXPECT['sec04']` 577→578，重建索引/编译层。
- 未改：冻结判据/阈值/安全链、双工/真机路径、旧失败证据；真实 ROS/MuJoCo/ONNX 运行时、GUI、真机与 ARM 均未执行（NOT_RUN）；只 commit 不 push。
- 备注：附带运行的 `scripts/verify/test_project_standards.py` 为 76/77，其唯一失败（`coverage` 25≠24）在基线 `5d6e8e29` worktree 同样存在，属既有红与本卡无关；`test_project_standards.py` 未被本次改动触及。

## 6. 复算命令

```bash
# 基线：在本卡开始时的 HEAD 上建临时 worktree
git worktree add --detach /tmp/ros1-slam-metrics-before 5d6e8e29
python3 -B scripts/ops/code_metrics.py --root /tmp/ros1-slam-metrics-before --top 20 --json > metrics_before.json
python3 -B scripts/ops/code_metrics.py --root /tmp/ros1-slam-metrics-before --top 20 > metrics_before.txt
# 优化后：新增源码已纳入 git index
python3 -B scripts/ops/code_metrics.py --top 20 --json > metrics_after.json
python3 -B scripts/ops/code_metrics.py --top 20 > metrics_after.txt
```

## 7. 证据文件

- `metrics_before.json/txt`、`metrics_after.json/txt`：前后全量读数。
- `console_tests.txt`、`syntax_checks.txt`：宿主测试与语法/空白检查。
- `bridge_equivalence.txt`、`location_equivalence.txt`：旧/新实现假运行时逐字段对照。
- `p4_probe_mapping.txt`、`p4_probe_mock_run.txt`：P4 壳变量映射与 mock 运行。
- `docs_lint.txt`：文档/基线门禁；`note/04` 已同步本卡记录。
