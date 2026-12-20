# L1 独立复核报告 · R3-06F 2D 导航退役（第二轮）

- 被审提交：`5736ceddcea5321d2b3509c37ae21cb8ab570ef4`（父 8f575c06）
- 复核单元：l1-r306f-r2 ｜ session：7f3c2a9e-b0d4-4c11-9a57-5736cedd2f04
- 复核时间：2026-12-05 22:00–23:10 CST（只读；未改代码/配置/证据，未跑 bridge.py 写命令，未 commit）
- 口径：以 5736cedd 提交树为准；工作区未跟踪件（含本目录 round1_FAIL 报告）不计入提交内容；证据 README 结论一律抽查原始文件/日志/命令输出。
- 协作范围：任务卡 T-20261205-23 作用域白名单与 §6 登记口径为准。

## 一、逐项判定表

| # | 验收项 | 判定 |
|---|--------|------|
| 1 | 删除面与清单（355 行 sha256 全量重算、与 diff 集合一致、保留件在位） | PASS |
| 2 | x86_sim/lite3 两代构建/安装同一性与 install.ready/build_key/generation 字段一致 | PASS |
| 3 | 无源码探针日志与本地复跑（SOURCE_TREE_PRESENT=NO、MD5、PUBSUB_OK、RC=0） | PASS |
| 4 | 测试与门禁（隔离 37 OK、SYN/PYST、mapping 9/9、verification 33 OK、framework 454、基线 2F/19E 真实修复） | PASS |
| 5 | 计划/文档同步（计划登记、profiles、Dockerfile、gen_shell_pkgs、docker/README、bringup README、VENDOR 不得引导已删件） | FAIL |
| 6 | 活动面退役名引用清零（排除 note/archive/.ai/.workbuddy/workspaces 后逐条可归类） | FAIL |
| 7 | 首轮遗留 B2/B3/B4 闭合与 round1_FAIL 报告保留 | PASS |

## 二、阻断项（成立 ⇒ 总评 FAIL）

- **B1（第 6 项）门禁成员与自测入口悬空**：`scripts/verify/gate_chain.txt:44` 成员 12 REALGATE 仍指向本任务已删的 `scripts/verify/v_real_migration_gate.py`；`scripts/verify/test_real_migration_gate.py:13` 仍 `import v_real_migration_gate`，实跑 `ModuleNotFoundError` RC=1。`GATE_ONLY=REALGATE bash scripts/verify/run_gate_chain.sh` 输出「件不在位 ⇒ 报缺失，不当绿」，证据 README §6 未登记此例外。「旧路径测试入口退役或改写」验收不成立。
- **B2（第 5 项）VENDOR 文档仍引导运行已删脚本**：`navigation/platform/nav_platform/configs/lite3/VENDOR_NAV_EVT_READINESS.md` L10 退役注只覆盖 mode_navigation/nav_init_readiness/vendor_nav_chain；L209/L234/L255/L268（G3/G4 作业步骤）仍要求执行已随本提交删除的 `scripts/preflight_navigation.sh`，属「不得仍引导已删 launch/脚本」直接违反。
- **B3（第 6 项）根 README 运行入口表含已删 launch**：`README.md:47`「运行入口与配置 / 传统启动」表仍列 `mode_navigation.launch`、`interactive_2d.launch`（均在本提交删除），且 README.md 不在任务卡作用域/例外登记中，无退役注。
- **B4（第 6 项）web 控制台仍教启动已删 launch**：`web/index.html` L844–861 的 2D 交互卡片（注 2026-11-08）仍写 `roslaunch lite3_gazebo_sim interactive_2d.launch rviz:=true`，与证据 README §6「不再引导 interactive_2d.launch」结论相反。

## 三、非阻断清单（D）

- D1（第 2 项备注）安装树路径级 0 命中成立；内容级仍有旧引用（`SIM_TO_REAL_PARAM_SHEET.yaml.template` L114/131、`MIGRATION_READINESS.md`、`sim_pose`/`precheck` 配置），均已有退役注或落在 §6 例外声明内，不阻断，建议后续清理。
- D2 活动文件陈旧注释：`mode_localize.launch:11/19`、`scan_nav_real.launch:16`、`95_sim.launch:18`、`sim_pose_tf.py`、`elevation_costmap.yaml:4`。
- D3 safety 默认引用 2D 键：`90_supervisor.launch:8`、`health_monitor.py:13`、health_watch 配置（任务卡注明后移 Safety 战线，按登记不阻断）。
- D4 `support/ros_node.py:277` 动作名 `'/move_base_flex/get_path'`；`vcc_known_findings.tsv` 过时抑制项。
- D5 计划书未出现逐字「2D 导航移出 v9.1」；`施工计划.md:90` 有等义 R3-06F 登记段、`23_v9.1任务队列.md:38` 有指向，语义满足、字面不符，仅记录。
- D6 首轮 `L1_独立复核报告_round1_FAIL.md` 保留于工作区但未跟踪（按任务口径不计提交内容）。

## 四、实跑命令与关键输出摘录

1. 删除面/清单：
   - `git show 0d603a6b:<path> | sha256sum` 逐行对照 manifest（按 4 列兼容读取）→ `OK_ROWS=355 BAD_ROWS=0`；类目计数 6/25/296/5/23。
   - `git diff --diff-filter=D --name-only 0d603a6b 5736cedd` 与清单集合逐一相等；五 launch（mode_navigation/mode_nav_stub/mode_nav_sim/mode_sim_teb/interactive_2d）在 5736cedd 全树零命中。
   - 保留件在位：calibration 判据（calibration.py/calibration_data.py/test_calibration.py，含消费者 test_execution.py:486）、lite3_scan 新位置（spatial/scan，package.xml `<name>lite3_scan</name>`）、地形视图（terrain_observer.py/terrain_status_node.py，被 interfaces/契约引用）、共享接口（nav_msgs_ext/MapDelta）、semantic 目录（graph_semantic_* 消费）、nav_maps/views.py（只读投影，被 run_map_file.py/ci.yml 引用）。
2. 构建同一性：两代 `identity.json`/`install.ready.json` 与证据 README 一致（x86_sim ad380e1b…：roots 32/packages 44；lite3 78cdf147…：roots 22/packages 31；build_key/package_sources/environment/builder/profiles 各 sha 全等）；`find <install> -name '*lite3_navigation*'` 两树均 0。
3. 无源码探针复跑（docker 命令按文档原样，无额外网络限制）：
   - x86_sim：`SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`、ROSPACK 旧件 not found、`MD5 588bc2391d0cb7a03af347c4b9f2fc80`、`PUBSUB_OK`、`PROBE_RC=0`。
   - lite3：`RETIRED_HITS=0`、消息 MD5 同上、`PROBE_RC=0`。
4. 测试/门禁：
   - `python3 -m pytest scripts/verify/test_v8_isolation.py` → Ran 37, OK（无 skip）。
   - `bash scripts/verify/run_gate_chain.sh` → SYN rc=0（面 88）、PYST rc=0（面 70）。
   - mapping 9 组 → PASS=9 FAIL=0 actual=9 expected=9；verification `Ran 33, OK`；nav_bt `Ran 1, OK`。
   - framework：读 `r306f_framework_tests.log` 得 454 项 3F/5E；用 /tmp 脚本比对 baseline/current `package_index.json`，两版均同 4 组件失败（v8.fw.mux/mux_dual/safety_mux_lite3 E_LAUNCH_TYPE、v8.nav2d.mux E_LAUNCH_FILE；baseline 另有重复 `navigation_safety` 键、生效值与现值相同）⇒ 2F/19E 非跳过式修复成立，残留失败为既存非回归。
   - B1 修复抽验：`PACKAGES=set()`；删 `ws/src/40_navigation` 后通过；回填 `lite3_navigation/package.xml` ⇒ 拒绝；注入源码 ⇒ 拒绝、移除 ⇒ 恢复绿；`LEGACY_SHA=e1c9984d…` 与 `v3_isolation.sh` 实算 sha 一致。
5. 同步面：`tooling/build/profiles.json` 无 lite3_navigation（lite3 22 根 / x86_sim 32 根 / m20 0）；`docker/Dockerfile` 自检行已删 lite3_navigation（余 2 处为退役注释）；`scripts/gen_shell_pkgs.sh` 已删该键；`docker/README.md` §4.6.1 已退役化并指向 3D 链；`lite3_bringup/README.md` 表已换现存 launch；VENDOR 见 B2。
6. 引用面：`git grep -n <退役名> 5736cedd -- ':!note' ':!archive' ':!*.ai*' ':!workspaces'` 全量人工归类；未覆盖命中即 B1–B4、D2–D4；`subprojects/lite3_gazebo_sim` 内 mbf_goal_bridge/retake_driver 由 §6 整目录例外覆盖。
7. 首轮遗留：`catalog.py` 套件改为 `test_navigation_app` 且 verification 33 OK（B2 闭合）；§6 登记 4 个作用域外文件与实测完全一致、note/ 外零新增（B3 闭合）；docker/README §4.6.1 与 bringup README 已改（B4 闭合）。

## 五、总评

**FAIL。** 第 5、6 项不成立：门禁成员/自测入口指向已删模块（B1）、VENDOR 文档仍指导运行已删脚本（B2）、根 README 与 web 控制台仍把已删 launch 作为运行入口/操作步骤（B3/B4）。第 1/2/3/4/7 项通过，B1 首轮阻断项（隔离 2F/31E）已真实修复。
