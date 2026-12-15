# L1 独立复核报告 — T-20261215-04（话题与组件 ID 去 v8/lite3）

- 被审提交：`fabf98a0`（父 `3bc88d3a`，`refactor(T-20261215-04): 话题与组件 ID 去 v8/lite3`）
- 复核者：`l1-t20261215-04-topicid-r1`（独立只读，未参与施工）
- 复核时间：2026-12-15 15:31 CST
- 结论：**FAIL**（F1—F3 命中「记录与实物不符 / 历史回改 / 未披露的活面断链」）

复核方式：只读；不采信被审方叙述，事实自取。复跑命令约 40 条（宿主 pytest 14 套、
build plan 2、graph cli check 3、lint 1、容器内 roslaunch 展开 3、独立旧名/白名单扫描 6、
父提交对照 2、路径存在性核查若干），未 commit/push。

## 一、检查表

| # | 项 | 方法 | 读数 | 结论 |
| --- | --- | --- | --- | --- |
| 1 | 提交面/作用域 | `git show --name-only fabf98a0` 577 件；首两层聚合 | navigation/platform 306、scripts/verify 66、navigation/algorithms 59、note/进度 50、subprojects 53、其余 scripts/ops 5、docker 7、web 2、tooling 1、README.md、note/04、note/10、note/架构、note/开发避坑指南；全部在卡 scope 内 | PASS |
| 2 | `.ai/` 入仓 | `git show --name-only | grep -c '^\.ai/'` | 0 | PASS |
| 3 | note/ 新增可执行件 | `git show --name-status -- note/` | 新增 50 件，全为 `.md/.txt/.log`；无 `.py/.sh` | PASS |
| 4 | 冻结件/上游件 | `git diff 3bc88d3a fabf98a0 -- scripts/verify/v3_isolation.sh`、`-- navigation/algorithms/mapping/{faster_lio,super_lio}` | 两处 diff 均为空 | PASS |
| 5 | 历史面未动（note/05、计划书v9.1） | `git diff … -- note/05_复验作业单.md note/计划书v9.1* | wc -l` | 0 | PASS |
| 6 | `/v8/`、`/lite3/` 清零 | 独立 python 扫描 live roots（排除 `__pycache__` 与 `_window_receipt/pyst_face/syn_face`） | 0 / 0（0 文件命中） | PASS |
| 7 | `\bv8\.[a-zA-Z]`（除 v8.1） | 同上 | 1 处：`navigation/algorithms/mapping/faster_lio/thirdparty/tbb-2018-source.tar.gz` 内二进制字节序列；该子树本次 diff 为空 | PASS（误报） |
| 8 | 残留 `v8_/lite3_` token 白名单 | 逐 token 统计 + 抽 8 个核语境（`lite3_planar*`（数据/硬件）、`v8_m1_hdl*`（data 地图）、`lite3_navigation/costmap_layers/task`（历史）、`v3_isolation.sh`（冻结夹具）、`lite3_console_mission/v1`、`docker/Dockerfile`（历史注释）、`tooling/systemd/robot-ros-bridge2.service`、`lite3_visual`） | 47 个 token 全部落在 `mapping_table.md` §6 类别内；无活面包名/节点名/话题 | PASS（另有 F6 级叙述残留） |
| 9 | 组件 ID 与文件名 | 解析 `registry/data/manifests/*.json` id；`git show -M` 重命名表；全仓扫旧 ID/旧文件名 | 13 份 manifest id 全 `nav.*`；11 件改名（registry 6 + framework fixtures 3 + contracts 2）；旧 ID/旧名活面 0 引用（仅 `archive/` 历史） | PASS（文档计数见 F4） |
| 10 | provenance / schema | `registry/data/provenance_core.json` 键；`port_truth.json` 与 `port_conformance.py` | 键全 `nav.*`（teb 无 manifest=基线红）；`schema=nav_port_truth/v1`＝`TRUTH_SCHEMA='nav_port_truth/v1'` | PASS |
| 11 | x86 构建 | `x86_build2.log`（另有 build.log） | `BUILD_RC=0`；`grep -c 'Built target'`=544 | PASS |
| 12 | build plan（宿主复跑） | `target_workspace.py plan --target robot / x86_sim` | 均 rc=0；packages 33 / 46；cache_conflicts 0 | PASS |
| 13 | 宿主单测（逐包复跑） | `PYTHONPATH=/home/jack/sl03_ws/install/lib/python3/dist-packages python3 -m pytest -q`（在各包目录内） | geometry 35P、scripts/build 44P、contracts 32P、registry 3F/26P、composer 2F/20P、verify 3F/12P、orchestrator 28P、validator 33P、adapters 48P、localization 42P（证据记 35P＝其 `tests/` 子集）、navigation_safety 201P、local_native 3F/240P、support 2F/71P | PASS |
| 14 | 失败集是否同集 | FAILED 名对 T-03 同名证据件 diff | registry/composer/verify 集合逐字相同；local_native、support 与各自 `_baseline_HEAD` 逐字相同 | PASS |
| 15 | framework | `tests_framework2.txt`（401 项 2F+12E）对 `00_v9.1_RENAME_2026-12-15/tests_framework2.txt` 失败集 diff | 空（同集）；未再进容器复跑（卡允许二者择一） | PASS |
| 16 | m2 端到端 | `m2_stageA.rc=0`、`m2_stageB2.rc=0`、`m2_stageB.rc=1` 与日志 | stageA：10/0、`fly_ratio=0.0001`、rate 9.9/200 Hz、rtf 0.448；stageB2：8/0、`gate=PASS t=4.4s`；stageB：`FAIL B: /clock 未出` | PASS |
| 17 | m2 工具链修复是否动判据 | `git diff 3bc88d3a fabf98a0 -- …/m2_smoke.sh …/m2_cmd_relay.py` | 17+/13−，仅：回退改 `bringup mode_sim_bt.launch`、`argv` 过滤 `__` 前缀、smoke 自带订阅/发布话题改 `/nav/*`；SUMMARY/gate/阈值行未改 | PASS |
| 18 | 安全链（独立核） | 自写扫描核 5 话题 | `/robot/supervisor/hold`：写 `navigation_safety/scripts/health_monitor.py:35`（latch，唯一输出）→ 读 `safe_cmd_vel_mux.py:61`；`/robot/scan/arrived`：写 `scan_arrival_monitor.py:64` → 读 `scan_bt_bridge.py`；`/robot/liveness/m1_slam`：写 `faster_lio_adapter/launch/mapping.launch:35`、`super_lio_adapter/…:46` → 读 `health_watch.yaml`；`/cmd_vel`：产品面写者仅 `safety_core_node.py:139`（其余为测试/冒烟帧，父提交即如此） | PASS（cancel 见 F7） |
| 19 | 三图 cli check | 宿主复跑 `nav_platform.assembly.cli check` | 3 图均 `ok:true`，digest 与 `graph_check.txt` 逐字一致（e9cb…/6910…/3257…） | PASS |
| 20 | 启动面复展 | 容器 `ros1-slam:noetic-sim` + `roslaunch --nodes` | `nav_bt bt_console` → /bt_console、/goal_gate；`scan 70_scan` → 7 节点（含 lio_odom_vehicle_relay、world_to_camera_init、scan_planner_node、closed_loop_controller、scan_arrival_monitor）；`bringup lio_mapping` → /faster_lio_online、/liveness_m1；均与 `launch_nodes.txt` 一致 | PASS |
| 21 | 文档自洽 | note/04 T-04 段 vs 证据 | 2568/159/278/784、544、10/0、8/0、201、schema 披露、基线同集均对得上；`registry 14 清单` 不符（F4）；`lint_notes.py` 复跑断链 40（仅 `note/` 范围） | 部分不符（F4） |
| 22 | 证据路径可达性 | `git ls-files 'note/进度/nav'`；`ls`；全仓计数 | **`note/进度/nav/` 不存在**；`note/进度/v8/` 存在；活面 30 文件 45 处引用 `note/进度/nav` | **FAIL（F1）** |
| 23 | 活文档链接 | README.md:76 目标存在性 | `note/进度/00_专题/nav_map_loc_2026-11-24/` 不存在（实为 `v8_map_loc_2026-11-24/`）；lint 只扫 `note/`，不覆盖 README | **FAIL（F2）** |
| 24 | 历史回改 | 避坑指南/架构 diff 逐行 | `note/开发避坑指南/04_算法与路径映射.md`「旧路径/旧名」列 12 条由 `v8_*` 改为 `nav_*`；`note/架构/项目架构与目录.md:164` 2026-11-21 历史段被改写且句内自相矛盾 | **FAIL（F3）** |

## 二、Findings

### F1（阻断）`note/进度/v8/` → `note/进度/nav/` 全局改写了不存在的目标目录

- 事实：`git ls-files 'note/进度/nav'` 为空；`ls note/进度/nav` 报「没有那个文件或目录」；`note/进度/v8/` 实体在。抽样证明原引用是有效的：`note/进度/v8/M5/26-11-03/R1122.md` 存在，`note/进度/v8/M0/26-10-25/R633.md` 存在；对应 nav 路径均不存在。
- 规模：非 `note/` 活面 **30 文件 / 45 处**（`git ls-files` 全量自扫）。
- 代表位置：
  - `docker/README.md:302,308-312`（R1120—R1126 证据链接全死）
  - `navigation/platform/nav_platform/registry/data/manifests/manifest_local_planner_scan_planner.json:30-31`（机器读取的 evidence 数组指向不存在文件）
  - `scripts/ops/collect_3d_runs.py:28` `NOTE = REPO / 'note/进度/nav/M5'`（采集工具指向空目录）
  - `scripts/ops/compile_notes.py:27` 仍为 `V8 = ROOT / 'note/进度/v8'`，但第 150/251 行输出文案写成 `note/进度/nav/` —— 同一工具内部自相矛盾
  - `web/index.html:910`（复制即用的 `EVIDENCE_REL` 指向不存在路径）、`:1467`
  - `subprojects/console/console/stacks.json:226`、`subprojects/simulation/ws/src/gazebo_sim/README.md:93`、
    `navigation/platform/nav_platform/framework/smokes/localization_compare_smoke.py:61`、
    `navigation/platform/*/README.md`、`navigation/robots/bringup/launch/scan_nav_real.launch:24` 等
- 未披露：证据 README §6 只写 `pyst_face/syn_face/_window_receipt` 中的 `note/进度/v8/`「不回改」，未披露其余位置被整体改写，也未说明目标目录尚未重命名。
- 性质：活面证据寻址断裂 + 历史目录引用被改写，命中「记录与实物不符」「历史回改」「新增断链未披露」。

### F2（阻断）README.md 新引入死链

- `README.md:76`：`[历史 P4 专题](note/进度/00_专题/nav_map_loc_2026-11-24/README.md)`；实际目录为 `note/进度/00_专题/v8_map_loc_2026-11-24/`（README 存在），`nav_map_loc_2026-11-24` 不存在。
- 该文件不在 `lint_notes.py` 扫描范围（只扫 `note/`），所以「断链 40」不能覆盖此回归；证据 README/note/04 均未披露。

### F3（阻断）历史段落/「旧路径」列被回改

- `note/开发避坑指南/04_算法与路径映射.md`：:27、:29、:35、:36 的「旧路径 / 旧名」列把 `ws/src/80_algorithm/v8_algorithm/...` 改成 `nav_algorithm/...`；:33 `ws/src/90_platform/v8_ndt_odom/`→`nav_ndt_odom/`；:38 `v8_msgs/`→`nav_msgs/`；:39 `lite3_supervisor/`→`supervisor/`；:88、:105-117 的旧→新映射表同类改写（共 12 条）。该列语义是「旧路径/旧名」，改写后失去对照功能，且上述 token 本来就在 `mapping_table.md` §6.3 白名单内。
- `note/架构/项目架构与目录.md:164`（「进展（2026-11-21）」历史段）：`ws/src/80_algorithm/v8_algorithm` 被改成 `nav_algorithm`，同句末尾仍写「从 `v8_platform` 移到 `v8_algorithm`」，句内自相矛盾，说明是机械替换而非有意修订。
- 与卡面「历史面零回改」及被审方自建白名单（`v8_algorithm/platform/ndt_odom/msgs` 为允许历史叙事）相悖；证据与 note/04 未披露这些历史段改写。

### F4（记录不符，非阻断）registry 清单计数

- note/04 T-04 段与证据 README §0/§1 均写「registry 14 清单 id 全 `nav.*`」；实物为 13 份 `*.json` + 1 份 `README.md`（无 id）。registry 测试自身文档串亦为「核心格 13 份真实 manifest」。建议改为「13 清单（目录 14 文件）」。

### F5（复算性，非阻断）改前计数不可复算

- `residual_scan_final.txt` 只给 RULES 干跑结果，未落规则文件/命令。我用同 roots 对父提交（3bc88d3a）本提交触及的 577 文件复算得 `/v8/` 2468、`/lite3/` 172、`/v8_` 350、`\bv8\.[a-zA-Z]` 924，与宣称的 2568/159/278/784 不一致（口径无法对齐）。改后为 0 已独立证实，故不单独构成阻断，但 note/04 落账的四个数当前不可复算。

### F6（低）叙述性旧名残留（白名单邻近）

- `navigation/algorithms/planning/local/spatial/scan/README.md:24`、`.../scripts/scan_bt_bridge.py:2` 的「SCAN ↔ v8/BT 契约桥」；`navigation/algorithms/common/geometry/nav_grid/__init__.py:11`「不依赖任何 v8_* 包」。非标识符，属叙述，建议注明或并入白名单。

### F7（低，非新增）
`/robot/safety/cancel_cmd_vel` 全仓无发布者（仅 `cmd_vel_mux.yaml:29` 订阅方与 `scan_bt_bridge.py:134` 参数默认值），`safety_chain.txt` 也未声称有写者；父提交同样如此，非本卡新增，但验收标准「各有真实写者读者」对该源不成立，建议注明。

## 三、Verdict

**FAIL**。改名主体（话题/组件 ID/schema/文件名、构建、单测失败集同集、m2 两段 PASS、三图 ok、启动面、安全链、冻结件与上游件）经独立复跑均站得住；但 F1/F2/F3 属于「记录与实物不符、历史回改、未披露的活面断链」：约 45 处活面证据/文档路径指向不存在的 `note/进度/nav/`，README 新引入死链，避坑指南「旧路径」列与架构 2026-11-21 历史段被品牌化改写。需订正后方可判 PASS。
