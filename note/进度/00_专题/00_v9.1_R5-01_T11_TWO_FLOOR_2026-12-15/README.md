# T-20261215-11 · 冻结隔离载体重基与 two_floor 运行级五例

> 卡片：`.ai/tasks/T-20261215-11.md`；交接：`交接给qoder_R5-01正式出口非真机任务_2026-12-15.md` §3。
> 目标：按主理人授权修正冻结隔离判据载体，使其与单一路径布局/包名/当前 hash 对齐并做正负对照与 P8 回写，
> 再跑 two_floor 五例运行级。本卡不改 `navigation/`（不在卡面作用域），真机/ARM 保持 NOT_RUN，只 commit 不 push。

## 0. 结论

- **冻结隔离载体已重基 canonical**：`scripts/verify/v3_isolation.sh` 扫描根改为 canonical
  `$ISO_ROOT/navigation` + `$ISO_ROOT/subprojects/simulation/ws/src`（+ `subprojects/console` 如存在），`lite3_bringup→bringup`，
  planning 壳包零 `.cpp/.cc/.h`，显式拒绝旧 `ws/src` 布局；`nav_isolation.py` 重基 planning 四包/插件 live 位/新
  `LEGACY_SHA`；`_iso_alt_wrapper.sh` 去旧 `/home/ros1-slam/ws/src` 注入；`v_window_preflight.sh` 安装模式优先
  `NAV_INSTALL_PREFIX/setup.bash`。旧→新 sha256 与回退路径记入 `note/05`/`note/07`（P8）；零门值/阈值/分母/白名单放宽。
- **正负对照**：`v3_isolation.sh --selftest` 10/10；`v_window_preflight.sh --selftest` 5/5；
  `v_window_preflight_x86_variant.sh --selftest-hg` 2/2；`test_nav_isolation.py` 39/39 OK（含旧布局/旧插件/缺 planning 根/
  退市包/插件四态等负控）；容器 `nav_window_preflight.sh` rc=0（`ISO_RC=0`、numpy `/usr/local`、load1 10.77≤36）。
- **安装代际**：x86_sim 重建 `build_key=a1916d7a3bd4275383cffb023079231d93a125ef1541a5ccff73a01290981f63`
  （`BUILD_RC=0`；`install.ready.json` identity `1acebef1…`、setup `42e35f97…`、python inventory `e4be182d…`）；
  源/安装的 `carrier_kinematics.py`、`gazebo_carrier3d_node.py`、`scene_manifest.json` sha256 全同；`docker/.env`
  （ignored）`NAV_INSTALL_PREFIX` 指向本代际，`sim` 按 compose 重建，容器登录环境 canonical、无 `/opt/ros1-slam/sim_ws`，
  `docker/verify_install.py` rc=0。
- **two_floor 五例（最终代际 `a1916d7a…`）**：**2/5 通过、3/5 受 `navigation/` 既有缺陷阻塞（如实记失败，不宣称整体 PASS）**。
  - `upper_detour` PASS（rc0，验证全部字段通过；517 poses、8 local plans、`visited_height_levels=[10]`）。
  - `blocked` PASS（rc0，验证 `ok=true`/`reason=E_PLAN_NO_ROUTE`；`app_rc=6`，无全局路径，1 张地图拒绝；1071 poses）。
  - `default`/`upstairs` FAIL（rc6，`app_rc=6`）：`local_arrived=false`、`carrier_at_local_goal=false`，carrier 停在首段
    上行台阶口（x≈3.97, z≈0.01），trace 末 `local_status` 为 `E_LOCAL_SUPPORT`。根因：`navigation/algorithms/tracking/tracking/track.py`
    的 `declared_transfer` 仍要求观测 XY 同时在源/目标 cell 内，而 v3 exact cells 的踏面/楼板 cell 集互斥（`ground_floor`
    已扣除楼梯投影），上行过渡的连续中间高度无单面可关联/投影；该文件不在 T-11 作用域，**未改**。
  - `downstairs` FAIL（rc6，`app_rc=0`）：应用侧已 `local_arrived=true`/`carrier_at_local_goal=true`（`carrier_final≈[4.913,1.127,0]`），
    但 trace 验证失败 `linear command integral does not explain observed Z motion`：在 `step10→step09` 公共边界 x=-3.2 处
    局部比例控制从源侧渐近到边界，carrier 在源面被吸附期间本地持续发 z 指令使 command integral 累计偏差超限；同属
    `navigation/tracking` 对互斥 cell 过渡处理缺陷（不在 T-11 作用域，未改）。本卡允许作用域内的载体侧修复
    （`carrier_kinematics.snap_position` 接 `resolution` 用 v3 cells 判支撑、下行邻域按 `support_map.contains_xy`
    对齐并连续下行跨公共边界、上行过渡窗口按 cell 支撑判据；场景 carrier `snap_m=.03`/`body_radius_m=.30`）已落盘并
    使 `downstairs` 应用侧到达由失败转为到达，但无法单独消除上述跟踪层与验证口径阻塞。
- **作用域边界**：`navigation/` 零改动（`code_checks.txt` `navigation_diff=none`）；后续需在含 `navigation/` 作用域的卡
  （T-12 起）修复 `track.py` 的 v3 互斥 cell 跨面过渡（观测 XY 任一源/目标 cell + 段内包围盒、反向 bidirectional edge、
  下行边界过渡驱动），再复跑本五例。R5-01 出口判定仍为**未达**，不因本卡改动改判。
- **门禁/文档**：容器/宿主测试读数见 `iso_controls.txt`（`test_gazebo_carrier3d` 17 + `test_scene` 16 = 33 passed；
  `scene.py` `{"ok": true, "changed_or_missing": []}`；语法 OK）；`docs --check` 既有 `04 段数 562≠537`（本卡追加后）；
  `lint`/坑位 validate 见 `docs_lint.txt`/`pitfall_validate.txt`（既有基线失败未改判据）；`docs_lint.txt` 为提交前快照（732 md/孤儿 576），此后归档的 L1 报告 md 每件使 md/孤儿各 +1。

## 1. 验收表

| 判据 | 读数 / 证据 |
| --- | --- |
| 核期望 hash 与冻结脚本实物 hash、旧布局/包名检查；不得只改期望值，载体内容/hash/canonical 布局一致并有正负对照 | `iso_controls.txt`：旧→新 sha 列表（v3 `56276460…→4d944694…`、nav_isolation `457ea112…→3c94fcd3…`、test `0767f0cf…→254569c3…`、_iso_alt_wrapper `88768ee3…→7ca82e21…`、v_window_preflight `556604af…→17bebec6…`；x86_variant/nav_window_preflight/nav_isolation 未改）；`v3 --selftest PASS=10/10`、`v_window_preflight --selftest PASS=5/5`、`x86_variant --selftest-hg PASS=2/2`、`test_nav_isolation Ran 39 tests OK`；容器 direct `nav_isolation.py rc=0`、`nav_window_preflight.sh rc=0`（`ISO_RC=0`），**无门值/阈值/白名单放宽** |
| 按 P8 回写 `note/05_复验作业单.md` 与 `note/07_判据载体代际对照表.md`；旧 hash/新 hash、旧载体/新载体、回退路径、正负对照齐；L1 验证判据未放宽 | `note/05` 第 106 行 T-11 段（旧/新 hash、变更、回退旧对 `c94de44f`、正负控、P8 声明）；`note/07` 新增「七、冻结隔离载体（ISO / preflight）重基登记」表 8 件 old/new/回退与判据映射/正负对照/配套运行级修复；`code_checks.txt` 列出当前脚本实测 sha256 与 note/07 表逐项相同；L1 独立只读复核见本目录 `L1_独立复核报告_T11_r1.md` |
| 重建受影响安装代际；容器 verify_install rc0；登录环境指向 canonical 路径与新前缀 | `build_generation.txt`：`build_key=a1916d7a…`、`BUILD_RC=0`、`install.ready.json` identity `1acebef1…`；源/安装 carrier/node/scene_manifest sha256 全同；`docker/.env` 指向新代际；容器 mounts 无 sim_ws/sim_repo 别名、登录 env `NAV_INSTALL_PREFIX/ROS_PACKAGE_PATH/GAZEBO_MODEL_PATH/GAZEBO_PLUGIN_PATH` 均为新前缀、`sim_ws_exists=no`；`verify_rc=0` |
| two_floor 五例 default/upstairs/downstairs/upper_detour/blocked `--execute` 有真实窗口回执、Gazebo/节点/到达或拒绝判据；blocked 有规划器明确拒绝；跑不通如实写阻塞 | `runtime_windows.txt` + `windows/{default,upstairs,downstairs,upper_detour,blocked}/{attempt.rc,attempt.stdout,attempt.stderr,result.json,result.app.json,result.preflight.log,result.trace.json}`：五例 preflight_rc=0、窗口回执 `T11-TWO-FLOOR-*` 各 1 条（`scripts/verify/_window_receipt.tsv`）；`upper_detour` PASS（validation ok，517 poses/8 plans/level[10]）；`blocked` PASS（validation `reason=E_PLAN_NO_ROUTE`、无 path、1071 poses、carrier_final=[5,1,0]）；`default`/`upstairs` FAIL（app_rc6，local_arrived=false，trace 末 `E_LOCAL_SUPPORT`）；`downstairs` FAIL（app_rc0 到达但 validation Z 积分失败 `linear command integral does not explain observed Z motion`）；**不宣称 5/5 PASS，阻塞如实登记** |
| 更新 R5-01 结果面新增节；note/04 追加；证据落盘；L1；只 commit 不 push | `R5-01_RESULT_MATRIX.md` 新增 §40、`R5-01_EXIT_ASSESSMENT.md` 新增 §2b.16（旧节不回改）；`note/04_配置改动diff.md` 尾部 T-11 段；本目录证据；L1 报告独立；只本地 commit 不 push（残留见提交回执） |

## 2. 改动文件

- **隔离载体/预检**：`scripts/verify/v3_isolation.sh`、`nav_isolation.py`、`test_nav_isolation.py`、
  `_iso_alt_wrapper.sh`、`v_window_preflight.sh`、`_window_receipt.tsv`（追加 T-11 五窗口回执）。
- **仿真场景/载体（允许作用域内）**：`subprojects/simulation/ws/src/gazebo_sim/scenarios/two_floor_nav/scene.py` 及
  重生成 `apps/*.yaml`、`graphs/navigation.yaml`、`configs/local.yaml`、`scene_manifest.json`、`test_scene.py`；
  `subprojects/simulation/ws/src/simulation/scripts/carrier_kinematics.py`、`gazebo_carrier3d_node.py`（传 resolution）、
  `test/test_gazebo_carrier3d.py`（17 项）。
- **P8/文档/证据**：`note/05_复验作业单.md`、`note/07_判据载体代际对照表.md`、`note/04_配置改动diff.md`；
  `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/{R5-01_RESULT_MATRIX.md,R5-01_EXIT_ASSESSMENT.md}` 新增节；
  本目录 `README.md`、`iso_controls.txt`、`code_checks.txt`、`build_generation.txt`、`runtime_windows.txt`、
  `docs_lint.txt`、`pitfall_validate.txt`、`windows/**`、L1 报告。
- **未改**：`navigation/`、真机/ARM 授权、旧失败证据、受管 `data/maps`、判据阈值/分母；无新增含 `v8` 命名（新增行扫描见 code_checks）。

## 3. 测试与门禁读数

- `iso_controls.txt`（最终）：host `v3_isolation.sh --selftest PASS=10/10`、`test_nav_isolation.py Ran 39 tests OK`、
  `pytest` carrier+scene `33 passed`（carrier 17 + scene 16）、`scene.py` 自检 `{"ok": true, "changed_or_missing": []}`；
  container `nav_isolation.py rc=0`、`v3_isolation.sh --selftest rc=0`、`v_window_preflight.sh --selftest rc=0`、
  `v_window_preflight_x86_variant.sh --selftest-hg rc=0`、`nav_window_preflight.sh rc=0`（load1 10.77≤36）；语法检查 OK。
- 文档门：`docs --check` 既有 `04 段数 562 ≠ 期望 537`（本卡追加后，`docs_lint.txt`）；`lint` 快照与既有基线差异见
  `docs_lint.txt`；坑位预检 `pitfall_validate.txt` `[ok]`。

## 4. 运行读数摘要

| 窗口 | 结果 | 关键读数 / 证据 |
| --- | --- | --- |
| default | FAIL（rc6/app_rc6） | `local_arrived=false`，trace 末 `E_LOCAL_SUPPORT`，carrier_final `[3.9665,1.2,0.0134]`；`windows/default/` |
| upstairs | FAIL（rc6/app_rc6） | `local_arrived=false`，trace 末 `E_LOCAL_SUPPORT`，carrier_final `[3.9777,1.2,0.0089]`；`windows/upstairs/` |
| downstairs | FAIL（rc6/app_rc0） | 应用到达（`local_arrived=true`，carrier_final `[4.9130,1.1267,0.0]`），但 trace 验证 `linear command integral does not explain observed Z motion`；`windows/downstairs/` |
| upper_detour | PASS（rc0/app_rc0） | validation ok：pose_samples 517、local_plans 8、visited_height_levels `[10]`、命令积分误差 xy 0.00965/z 0.0；`windows/upper_detour/` |
| blocked | PASS（rc0/app_rc6） | validation `ok=true` reason `E_PLAN_NO_ROUTE`、无 global path、carrier_final `[5.0,1.0,0.0]`、pose_samples 1071；`windows/blocked/` |

- 五例窗口回执在 `scripts/verify/_window_receipt.tsv`（`T11-TWO-FLOOR-{default,upstairs,downstairs,upper_detour,blocked}`）；
  `default` 与 `upstairs` 同为 `two_floor_upstairs` 任务口径（回执 `case=upstairs`），`default` 轮次以 `--case upstairs`
  执行并落 `windows/default/`。
- 中间失败尝试/旧代际运行保存于 `windows/*/attempt*` 与 `previous_gen_*` 目录（旧失败不删除、不回改）；其中
  `previous_gen_fbe7cc90`、`previous_gen_e019dcb4`、`previous_gen_63875acc*` 为不同代际/中间修复读数，仅作溯源，
  不作最终代际判据。

## 5. 披露与残余

- **作用域阻塞（主残余）**：`navigation/algorithms/tracking/tracking/track.py` 的 v3 互斥支撑 cell 跨面过渡支持与
  下行边界渐进驱动不在 T-11 白名单（`nav_isolation`/旧 layout 之外无 navigation 权限）；本卡未修改该文件，故
  default/upstairs/downstairs 三例未能在最终代际取得 PASS。需要在包含 `navigation/` 的后续卡修复后复跑五例；
  本卡证据不把 2/5 写成整体通过，R5-01 出口仍未达。
- **下行验证读数**：本卡载体侧 `snap_position` 采用 `support_map.contains_xy` 对齐 cell 边界，允许下行在公共边界
  连续下行；`downstairs` 应用到达成立，但本地跟踪在渐近边界期间持续发的 z 指令使 trace 的 command integral 检查
  失败（`linear command integral does not explain observed Z motion`），非载体碰撞/到达错误，详 `runtime_windows.txt`。
- **真机/ARM**：仍 **NOT_RUN**，不宣称真机验证；未改安全授权边界。
- **镜像**：沿用 T-08/T-09 披露，镜像未重建（`a1a86ddd…`），容器登录环境由 `runtime_env.sh` 覆盖新安装前缀；
  `docker inspect .Config.Env` 静态旧 `GAZEBO_*` 路径非登录环境。
- **旧基线**：`test_execution.py` 在本卡基线 HEAD 有 3 项既有失败（未改 navigation，未改判据）；本卡未将其当作
  新增失败或通过项；`docs --check 04 段数`、lint 断链/孤儿/戳失真为既有基线（数值见 `docs_lint.txt`）。

## 6. 证据清单

`README.md`、`build_generation.txt`、`iso_controls.txt`、`runtime_windows.txt`、`code_checks.txt`、`docs_lint.txt`、
`pitfall_validate.txt`、`windows/{default,upstairs,downstairs,upper_detour,blocked}/`
（`attempt.{rc,stdout,stderr}`、`result.json`、`result.app.json`、`result.preflight.log`、`result.trace.json`、
`previous_gen_*` 归档、`attempt*` 中间尝试）、`L1_独立复核报告_T11_r1.md`（本目录，L1 产生后归档）。
