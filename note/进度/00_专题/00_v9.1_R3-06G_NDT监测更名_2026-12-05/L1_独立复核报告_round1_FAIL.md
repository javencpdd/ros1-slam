# L1 独立复核报告 · R3-06G NDT 监测包按正式名 ndt_odom_monitor 迁入定位域

- 被审提交：`bc789598f021d3ecd2e3943fa18daa4c32f53809`（父 `00fb3bd3`；main HEAD；`00fb3bd3..bc789598` 仅 1 个提交）
- 复核单元：`l1-r306g-r1` ｜ session UUID：`1cd9e7b4-e19b-43da-9c6b-b6f17a0df197`
- 复核时间：2026-12-06 00:10–00:38 CST（只读复核；未改代码/配置/证据，未 commit，未运行 `bridge.py` 写命令；唯一写入为本报告，保持未跟踪）
- 口径：以提交树 `bc789598` 为准；工作区仅存既有两个 R3-06F 未跟踪复核报告，不计入提交内容；证据 README 结论一律用原始日志、代际实物与独立复跑核验，不采信转述。plan 在宿主重跑（宿主/容器 Python 版本差异不影响 plan，且两次输出与留档逐字节相同）；构建、探针在 builder 容器内复跑。
- 协作范围：任务卡 `.ai/tasks/T-20261206-01.md` 作用域白名单与证据目录 `note/进度/00_专题/00_v9.1_R3-06G_NDT监测更名_2026-12-05/`（README + 21 个日志/清单件，合计 22 件）。

## 一、逐项判定表

| # | 验收项 | 判定 | 实跑要点 |
|---|--------|------|----------|
| 1 | 提交面（stat/旧路径消失/新包 8 件/清单与作用域一致/证据目录无代码） | PASS | `git show --stat`：37 件、+12974/−34；`git ls-tree -r bc789598` 中 `90_platform/v8_ndt_odom` 命中 0；新包 8 件齐全（CMakeLists、README、include/ndt_odom_monitor/pose_history.h、package.xml、src/ndt_odom_node.cpp、src/ndt_score_probe.cpp、test/history_test.cpp、test/ros_monitor_probe.py）；`git diff --name-status 00fb3bd3..bc789598` 恰为 8 个 R（R094–R100）＋7 个 M（profiles、a6 smoke、nav_platform/adapters 两 README、MIGRATION_READINESS、SENSOR_ODOMETRY_INVENTORY、ws/README）＋22 个证据 A，与作用域一致；证据目录 `.py/.sh/.launch` 命中 0（规则⑨） |
| 2 | 命名与实现等价 | PASS | `package.xml <name>ndt_odom_monitor`（blob sha256 `1632a08f…`）、CMake `project(ndt_odom_monitor)`、头文件 `<ndt_odom_monitor/pose_history.h>`、namespace/`ros::init`/日志前缀均为 `ndt_odom_monitor`；`add_executable` 仍为 `ndt_odom_node`/`ndt_score_probe`；`ndt_score_probe.cpp` 迁移前后 blob sha256 均 `fbb4d460a68834980eaff388e3bacd601e92036bee2de9d76a0623e77d991aaf`（R100，0 行差异）；`ndt_odom_node.cpp` 11 个 hunk 13 行、`history_test.cpp` 2 行逐行核对，全部为命名/路径替换，无实现体改动；README `g++ -std=c++14 -I/usr/include/eigen3 -Iinclude test/history_test.cpp` 实编实跑通过，3 个链接（`note/进度/README.md`、`note/进度/v8/README.md`、`nav_platform/adapters/README.md`）均解析到真实文件 |
| 3 | 构建面（profiles/plan/旧名清零） | PASS | `tooling/build/profiles.json` 旧名 0 处、新名 3 处（:50/:64/:96）；宿主实跑 `python3 -B scripts/build/target_workspace.py plan --target x86_sim|lite3`，输出与留档逐字节相同（sha256 `40af2ff2…`/`211e4918…`）：x86_sim roots=32/packages=44、lite3 roots=22/packages=31；两 plan 中 `ndt_odom_monitor` 均解析到 `navigation/algorithms/localization/ndt_odom_monitor`（manifest_sha256 `1632a08f…` 与新 package.xml 一致），旧名与 `90_platform/v8_ndt_odom` 在 plan 全文命中 0，旧 ws 源码路径不再被选中 |
| 4 | 代际（build_key/sha/rc/安装树/日志） | PASS（备注 D1） | 两代目录 `92f2195f…`/`7dd90555…` 在位；`identity.json` sha256 `eb38df88…`/`140f32a2…`、`install.ready.json` `8ce8d8dd…`/`b524f4ab…` 与 `r306g_generation_sha256.txt` 逐项一致；`r306g_build_*_rc.txt` 内容均为 `0`；两代 `install/lib/ndt_odom_monitor/{ndt_odom_node,ndt_score_probe}` 均 `-rwxr-xr-x`；`install/share` 与代际 `src/ndt_odom_monitor/package.xml` 名均为 `ndt_odom_monitor`，两代 `src` 无旧名目录、安装树路径级旧名 0 命中（`r306g_install_tree_check.txt` 六项读数全部复算相符）；identity 内 builder `b2f42a4b…`/environment `3ea6015f…`/package_sources `3ffa6145…`（x86）/`ed5273bb…`（lite3）/profiles `e017853b…`（＝现 profiles.json 实算）与留档一致；final 日志含两包 `Built target` 与 `install/lib/ndt_odom_monitor` 的 Installing/Up-to-date 记录、无 error（少量 `did not complete successfully` 均为 CMake 对镜像内 VTK 缺件的既有告警，非构建失败） |
| 5 | 无源码探针（双目标日志 + 至少一目标复跑） | PASS（备注 D5） | 两留档日志齐全：`SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`、`ROSPACK_NDT` 指向对应代际 `install/share/ndt_odom_monitor`、`OLD_ROSPACK=NOT_FOUND`、六私有话题（debug/healthy/initialpose/odom/relocalized/score）、`RESET_RC=0`、`HEALTHY_RC=0`、`SCORE_RC=0`、`PROBE_RC=0`。独立复跑（镜像 `ros1-slam:noetic-sim-builder`，只读挂载代际，空目录遮蔽 `/opt/ros1-slam/ws` 与 `/opt/ros1-slam/navigation`，探针脚本在 /tmp 重建未入仓）：x86 第 2 次与 lite3 第 2 次输出均与留档逐字节一致（仅容器主机名不同），含 `data: 0.7402932643890381` |
| 6 | 测试与证据一致性（SYN/PYST、mapping、history、sha256 清单） | FAIL（阻断 B1） | 复跑 `GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh`：成员 11 行、SYN rc=0（88 件）、PYST rc=0（70 件），与留档同值；`PYTHONPATH=ws/src/navigation/verification python3 -B -m verification run mapping`：PASS=9/FAIL=0/actual=9/expected=9/verdict=PASS、rc=0，与留档一致；`history_test` 自编自跑输出五项断言 JSON、history_rc=0，与留档逐字相同。但 `r306g_sha256.txt` 18 项重算 17 项一致、1 项不符（见 B1） |
| 7 | 消费面同步与旧名残留归类 | PASS（备注 D2/D3/D4） | a6 smoke 为 `rosrun ndt_odom_monitor ndt_odom_node`（:215）；nav_platform/README 与 adapters/README 改指新包的两处相对链接均解析到真实文件；MIGRATION_READINESS:99 旧名带「R3-06G 后更名 `ndt_odom_monitor`」注；SENSOR_ODOMETRY_INVENTORY:37 路径已更新，其 `:42` 行号在迁移后仍对应 `only monitor role is authorized; continuous backend is not enabled`（新文件第 42 行实测一致）；ws/README:22/68 两行正确；全仓（排除 note/、archive/、.git/、workspaces/）旧名实扫 27 行，逐条归类均为历史/流程语境，launch/脚本/配置等活动运行指令 0 引用 |
| 8 | 非阻断项 | — | 见第三节 D1–D6 |

## 二、阻断项

- **B1（第 6 项）证据索引失封：`r306g_sha256.txt` 对 `r306g_generation_sha256.txt` 的 sha256 与提交内实际内容不符。**
  - 清单值 `b52ef0e77c3944385e12d7684f0af5bfd48a78bb2a5ce08615889f45fab7b5f7`；提交内实际值 `55eeb84a8b1f1db73902b8aefed1838a69fb4016e5c30504472763e4809baeb6`（`git cat-file -p HEAD:<path>` 复核同值）。
  - 时序实证：`r306g_sha256.txt` mtime 00:26:20.045，`r306g_generation_sha256.txt` mtime 00:26:27.797，提交时刻 00:26:44——索引封存后清单又被编辑，未重新封。
  - 影响面：该清单正文（两代 identity/install.ready 四个 sha256 与 builder/environment/package_sources/profiles）已与代际实物逐项核对全部相符，故本项失封不影响迁移/构建/探针实质结论；但「`r306g_sha256.txt` 内各 sha256 重算一致」不成立（17/18）。
  - 修复：重算并更新 `r306g_sha256.txt` 该行（或恢复被封版本后重新核对余 17 项）后重新提交；无需改动任何实测结论。

## 三、非阻断清单（D）

- **D1（第 4 项备注）** final 构建日志尾部为 Python 标准输出缓冲 artifact：`make install -j8` 命令抬头刷在 install 输出之后、日志无显式 `BUILD_RC` 行；完成性由 rc=0、`install.ready.json` 刷新时刻（lite3 00:23:49.28、x86 00:25:30.94，均早于对应 rc 落盘）与安装树实物互证。建议后续在日志尾部追加显式完成标记。
- **D2（第 7 项备注）** 旧名 grep 证据只覆盖 5 个文档 7 行；本次全仓（排除 note/、archive/、.git/、workspaces/）实扫 27 行，另 20 行分布：`data/maps/real_lite3_20261103/env_inventory.txt` 3 行（历史环境清单采样）、`.workbuddy/memory/2026-11-09.md` 1 行（历史记忆）、`.ai/` 16 行（任务卡/TASKS/state/HANDOFF 流程层，含本卡作用域声明）。均历史或流程语境，无活动运行指令引用旧包名；建议后续注明 grep 根与排除面。
- **D3** 既有坏链（父提交同样存在，非本提交引入）：`navigation/platform/nav_platform/README.md:3/61` 的 `[项目进度](../../../../note/进度/README.md)` 与 `adapters/README.md:41` 的 `[进度](../../../../../note/进度/v8/README.md)` 相对路径越过仓根，解析到 `/home/jack/ysc-code/note/…` 不存在；本提交改指新包的两处链接均有效。建议另行订正。
- **D4** `MIGRATION_READINESS.md:95`「lite3 构建闭包…今日 27 包」与本次 plan（packages=31）不一致，属停更计数（本次仅按作用域加更名注），建议后续文档 pass 更新。
- **D5** 探针 `~score` 回显存在时序竞争：4 次独立复跑中 2 次 `SCORE_RC=124`（15 s 窗口未追上；`PROBE_RC` 判定不含 SCORE_RC）；重跑消除负载后 x86 与 lite3 均与留档逐字节一致（含 `data: 0.7402932643890381`），判为环境敏感而非证据缺陷；建议后续把 SCORE_RC 纳入 PROBE_RC 并放宽订阅窗口。
- **D6** `r306g_plan_x86_sim.err`/`r306g_plan_lite3.err` 为 0 字节占位件（无害）。

## 四、实跑命令与关键输出摘录

1. 提交面：
   - `git show --stat bc789598` → 37 files changed, 12974 insertions(+), 34 deletions(-)。
   - `git ls-tree -r bc789598 --name-only | grep -c '90_platform/v8_ndt_odom'` → `0`；新包 8 件全列。
   - `git diff --name-status 00fb3bd3..bc789598` → 8 R（CMakeLists R097、README R091、pose_history.h R096、package.xml R094、ndt_odom_node.cpp R094、ndt_score_probe.cpp R100、history_test.cpp R094、ros_monitor_probe.py R098）＋7 M＋22 A；`find <证据目录> -name '*.py' -o -name '*.sh' -o -name '*.launch' | wc -l` → 0。
2. 命名与等价：
   - `git show 00fb3bd3:ws/src/90_platform/v8_ndt_odom/<f> | sha256sum` 与 `git show bc789598:navigation/algorithms/localization/ndt_odom_monitor/<f> | sha256sum` 全表对照，与 `r306g_source_sha256.txt` 8 行逐项相符；`ndt_score_probe.cpp` 两侧同为 `fbb4d460…`。
   - `git diff -M 00fb3bd3 bc789598 -- ws/src/90_platform/v8_ndt_odom navigation/algorithms/localization/ndt_odom_monitor` 变更行逐条：project/包名/头路径/namespace/`ros::init`/9 处日志前缀/README 标题与更新时间与 cd 路径/探针默认二进制路径，无其他改动。
   - `g++ -std=c++14 -I/usr/include/eigen3 -Iinclude test/history_test.cpp -o /tmp/l1_ndt_history_test && /tmp/l1_ndt_history_test` → `{"two_frame_prediction":true,"rejected_frame_not_fresh":true,"stale_stamp_rejected":true,"reset_clears_history":true,"nonfinite_rejected":true}`，rc=0。
3. 构建面：
   - `grep -c v8_ndt_odom tooling/build/profiles.json` → 0；新名 3 处。
   - `python3 -B scripts/build/target_workspace.py plan --target x86_sim`（rc=0，22198 B，sha256 `40af2ff2…`＝留档）；`--target lite3`（rc=0，16091 B，sha256 `211e4918…`＝留档）；解析读数为 roots/packages＝32/44 与 22/31，`ndt_odom_monitor` 路径与 manifest_sha256 如上；旧名/旧路径命中 0。
4. 代际：
   - `sha256sum identity.json install.ready.json`（两代）→ `eb38df88…/8ce8d8dd…`、`140f32a2…/b524f4ab…`；`cat r306g_build_*_rc.txt` → `0` 与 `0`。
   - `ls -l install/lib/ndt_odom_monitor` → 两可执行 755（333992/113144 B）；`grep -m1 '<name>'` → `ndt_odom_monitor`（install/share 与代际 src 两处）；`find install -path '*v8_ndt_odom*'`、`find src -path '*v8_ndt_odom*'` → 0/0。
5. 无源码探针复跑（docker `ros1-slam:noetic-sim-builder`，只读挂载代际，`/opt/ros1-slam/ws`、`/opt/ros1-slam/navigation` 以空目录遮蔽）：
   - x86 第 2 次：`SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`、`ROSPACK_NDT=…/92f2195f…/install/share/ndt_odom_monitor`、`OLD_ROSPACK=NOT_FOUND`、六话题齐、`RESET_RC=0`、`HEALTHY_RC=0`、`SCORE_RC=0`（`data: 0.7402932643890381`）、`PROBE_RC=0`；与留档 diff 仅 `IP=` 行不同。
   - lite3 第 2 次：同判据，读数与留档逐字节一致（仅 `IP=` 行不同）。
6. 测试与证据清单：
   - `GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → 成员 11 行、SYN rc=0（88）、PYST rc=0（70）。
   - `PYTHONPATH=ws/src/navigation/verification python3 -B -m verification run mapping` → `"FAIL":0,"PASS":9,"actual":9,"expected":9`、`verdict:"PASS"`、rc=0。
   - `sha256sum` 重算 `r306g_sha256.txt` 全部 18 项 → OK=17、BAD=1（BAD 为 `r306g_generation_sha256.txt`，见 B1）。
7. 消费面与残留：
   - `grep -n 'rosrun', 'ndt_odom_monitor' a6_ndt_recovery_live_smoke.py` → `['rosrun','ndt_odom_monitor','ndt_odom_node',…]`；`realpath -m` 两处改指链接均命中真实 README。
   - `sed -n '42p' ndt_odom_node.cpp` → `ROS_FATAL("[ndt_odom_monitor] only monitor role is authorized; continuous backend is not enabled");`（与 INVENTORY `:42` 引用相符）。
   - `grep -rIl 'v8_ndt_odom'`（排除 note/、archive/、.git/、workspaces/）→ 27 行/13 文件，全部归类为历史/流程语境（D2）。

## 五、总评

**FAIL（阻断 1 项：B1）。** 第 1–5、7 项通过：迁移更名、字节等价、两目标构建接入与代际、安装态无源码真实运行（双目标复跑逐字节复现）、消费面同步与 old-name 归类均成立；第 6 项除证据索引一处 sha 失封外，SYN/PYST、mapping 9/9、history_test 均与留档一致。修复 B1（重算并更新 `r306g_sha256.txt` 对应行，或恢复被封版本后复核余 17 项）后可复审通过；无需改动任何实测结论。
