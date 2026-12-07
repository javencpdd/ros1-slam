# L1 独立复核报告 · R3-06G NDT 监测包按正式名 ndt_odom_monitor 迁入定位域（复审 round 2）

- 被审提交：`0e4ad74a3ea62e2cca8318dc963bcededa505db1`（父 `bc789598f021d3ecd2e3943fa18daa4c32f53809`；基线/祖父 `00fb3bd31eb1d4d514e08a3c840a9880da9c43db`）
- 复核单元：`l1-r306g-r2`
- session UUID：`02fa994a-d2e0-4208-83c4-8e0d3c84cced`
- 复核时间：2026-12-06 00:36–00:45 CST（只读复核：未改代码/配置/证据，未 commit，未运行 `bridge.py` 写命令；唯一写入为本报告，保持未跟踪）
- 口径：以提交树 `0e4ad74a` 为准；工作区仅存 3 个既存未跟踪复核报告（R3-06F 两份、R3-06G 首轮 FAIL 一份），不计入提交内容。证据 README 结论一律用原始日志、代际实物与独立复跑核验，不采信转述。plan 在宿主重跑；探针用 builder 镜像 `ros1-slam:noetic-sim-builder` 复跑（只读挂载代际，空目录遮蔽 `/opt/ros1-slam/ws` 与 `/opt/ros1-slam/navigation`，探针脚本在 `/tmp` 自建、未入仓）。
- 协作范围：任务卡 `.ai/tasks/T-20261206-01.md` 作用域白名单与证据目录 `note/进度/00_专题/00_v9.1_R3-06G_NDT监测更名_2026-12-05/`（README + 21 个日志/清单件，共 22 个跟踪件）。首轮 FAIL 报告 `L1_独立复核报告_round1_FAIL.md` 为未跟踪件、不属任何提交，本次未改动。

## 一、逐项判定表

| # | 验收项 | 判定 | 实跑要点 |
|---|--------|------|----------|
| 1 | 提交面（stat/旧路径消失/新包 8 件/清单与作用域一致/证据目录无代码） | PASS（附注） | `git show --stat bc789598`：37 件、+12974/−34；`git show --stat 0e4ad74a`：1 件、+2/−1；`git rev-parse 0e4ad74a^ bc789598^` → `bc789598`/`00fb3bd3`；`git ls-tree -r 0e4ad74a` 中 `ws/src/90_platform/v8_ndt_odom` 命中 0；新包 8 件齐全（CMakeLists、README、include/ndt_odom_monitor/pose_history.h、package.xml、src/ndt_odom_node.cpp、src/ndt_score_probe.cpp、test/history_test.cpp、test/ros_monitor_probe.py）；`git diff --name-status 00fb3bd3..0e4ad74a` 恰为 8 个 R（R094–R100）＋7 个 M（profiles、a6 smoke、nav_platform/adapters 两 README、MIGRATION_READINESS、SENSOR_ODOMETRY_INVENTORY、ws/README）＋22 个证据 A，全部落在作用域；证据目录 `.py/.sh/.launch` 命中 0（规则⑨）。附注：0e4ad74a 实为 +2/−1（修正 generation 行＋新增自指行），并非严格「一行修正」；新增自指行的失封见 B1 |
| 2 | 命名与实现等价 | PASS | `package.xml <name>ndt_odom_monitor`、CMake `project(ndt_odom_monitor)`、头文件 `<ndt_odom_monitor/pose_history.h>`、namespace `ndt_odom_monitor`、`ros::init(argc, argv, "ndt_odom_monitor")`；10/10 处 ROS_* 日志前缀 `[ndt_odom_monitor]`；`add_executable` 仍为 `ndt_odom_node`/`ndt_score_probe`/`ndt_history_test`；`ndt_score_probe.cpp` 迁移前后 blob sha256 均 `fbb4d460a68834980eaff388e3bacd601e92036bee2de9d76a0623e77d991aaf`（R100，0 行差异）；`ndt_odom_node.cpp` 11 个 hunk 与 `history_test.cpp` 2 行逐行核对，全部为命名/路径替换，无实现体改动；`r306g_source_sha256.txt` 8 行 old/new 全表复算 OK（pose_history 旧 `ea3897d3…` 对应旧 include 路径、新 `27b26f74…`）；README 构建命令 `cd navigation/algorithms/localization/ndt_odom_monitor` 与 `g++ … test/history_test.cpp` 实编实跑通过，3 个链接（`note/进度/README.md`、`note/进度/v8/README.md`、`nav_platform/adapters/README.md`）均解析到真实文件 |
| 3 | 构建面（profiles/plan/旧名清零） | PASS | `tooling/build/profiles.json` 旧名 0 处、新名 3 处（:50/:64/:96）；宿主实跑 `python3 -B scripts/build/target_workspace.py plan --target x86_sim|lite3`，rc=0，输出 sha256 `40af2ff2…`/`211e4918…` 与留档逐字节相同：x86_sim roots=32/packages=44、lite3 roots=22/packages=31；两 plan 中 `ndt_odom_monitor` 均解析到 `navigation/algorithms/localization/ndt_odom_monitor`（manifest_sha256 `1632a08f…` 与新 package.xml 一致），旧名与 `90_platform/v8_ndt_odom` 在 plan 全文命中 0 |
| 4 | 代际（build_key/sha/rc/安装树/日志） | PASS（备注 D1） | 两代目录 `92f2195f…`/`7dd90555…` 在位；`identity.json` sha256 `eb38df88…`/`140f32a2…`、`install.ready.json` `8ce8d8dd…`/`b524f4ab…` 与 `r306g_generation_sha256.txt` 逐项一致；`r306g_build_*_rc.txt` 内容均为 `0`；两代 `install/lib/ndt_odom_monitor/{ndt_odom_node,ndt_score_probe}` 均 `-rwxr-xr-x`（333992/113144 B）；`install/share` 与代际 `src/ndt_odom_monitor/package.xml` 名均为 `ndt_odom_monitor`，两代 `src` 无旧名目录、安装树路径级旧名 0 命中；identity 内 generation.builder `b2f42a4b…`、environment `3ea6015f…`、package_sources `3ffa6145…`（x86）/`ed5273bb…`（lite3）、profiles `e017853b…`（＝现 profiles.json 实算）与留档一致；identity roots/packages 32/44、22/31；final 日志含两可执行 `Built target` 与 `install/lib/ndt_odom_monitor` 的 Installing/Up-to-date 记录、error 行 0；rc 落盘（x86 00:25:31.295、lite3 00:23:49.616）晚于 install.ready（00:25:30.938／00:23:49.280） |
| 5 | 证据自索引（全部条目重算，18/18；首轮失封闭合） | FAIL（阻断 B1） | 文件现为 19 条：18 个证据件条目全部重算一致（含 `r306g_generation_sha256.txt` `55eeb84a…`，首轮 B1 已闭合）；第 19 条为自指行 `3145e652…  r306g_sha256.txt`，实际 `sha256sum r306g_sha256.txt` = `f3af111d…`，去掉该行 = `c3573968…`，父提交旧版 = `93f67996…`，三者均不等于清单值；`sha256sum -c r306g_sha256.txt` → 18 成功、1 失败、rc=1。自指哈希（文件包含自身 SHA-256）实际不可满足；兄弟目录 R3-06D/R3-06E 的索引均不自封。详见 B1 与 D7 |
| 6 | 无源码探针（双目标日志＋至少一目标复跑） | PASS（备注 D5/D8） | 两留档日志齐全：`SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`、`ROSPACK_NDT` 指向对应代际 `install/share/ndt_odom_monitor`、`OLD_ROSPACK=NOT_FOUND`、六私有话题（debug/healthy/initialpose/odom/relocalized/score）、`RESET_RC=0`、`HEALTHY_RC=0`、`SCORE_RC=0`、`PROBE_RC=0`。独立复跑（镜像 `ros1-slam:noetic-sim-builder`，只读挂载代际，空目录遮蔽 `/opt/ros1-slam/ws` 与 `/opt/ros1-slam/navigation`，探针脚本 /tmp 自建未入仓）：x86_sim 与 lite3 用留档探针输入重放，输出均与留档逐字节一致（仅 `IP=` 行不同）；另用 1681 点地图/441 点扫描变体复跑 x86，`PROBE_RC=0`、六话题齐、RESET/HEALTHY/SCORE rc=0、score `0.7402932643890381` |
| 7 | 测试（SYN/PYST、mapping、history） | PASS | 复跑 `GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh`：成员 11 行（gate_chain.txt 现读 11 个活动成员）、SYN rc=0（88 件）、PYST rc=0（70 件），与留档同值；`PYTHONPATH=ws/src/navigation/verification python3 -B -m verification run mapping`：PASS=9/FAIL=0/actual=9/expected=9/verdict=PASS、rc=0，与留档一致；`history_test` 自编自跑输出五项断言 JSON、history_rc=0，与留档逐字相同 |
| 8 | 消费面同步与旧名残留归类 | PASS（备注 D2/D3/D4） | a6 smoke 为 `rosrun ndt_odom_monitor ndt_odom_node`（:215）；nav_platform/README:61 与 adapters/README:41 改指新包的两处相对链接均解析到真实文件；MIGRATION_READINESS:99 旧名带「R3-06G 后更名 `ndt_odom_monitor`」注；SENSOR_ODOMETRY_INVENTORY:37 路径已更新，其 `:42` 行号仍对应 `only monitor role is authorized; continuous backend is not enabled`（新文件第 42 行实测一致）；ws/README:22/68 两行正确；全仓（排除 note/、archive/、.git/、workspaces/）旧名实扫 27 行/13 文件，逐条归类均为历史/流程语境，`*.launch/*.sh/*.py/*.yaml/*.yml/*.xml` 等活动运行指令 0 引用（仅 `.ai/state.json` 流程层） |
| 9 | 非阻断项 | — | 见第三节 D1–D8 |

## 二、阻断项

- **B1（第 5 项）证据自索引新增自指行失封：`r306g_sha256.txt` 第 19 条 `3145e652…  r306g_sha256.txt` 与文件实际内容不符。**
  - `0e4ad74a` 实际为 `+2/−1`：除修正 `r306g_generation_sha256.txt` 行（`b52ef0e7…`→`55eeb84a…`，与提交内实际内容一致，首轮 B1 已闭合）外，还新增一条自指行。
  - 实算：文件实际 sha256 `f3af111df0daa77bad07f564425eaad6fcea433c375b20eaf50fa19f4b1483bd`；删除该自指行后的 18 行内容 sha256 `c3573968a08e31b5e28b135f008c3d20820f3f17e0d2e02adbbf17a4d2c3d5dc`；父提交 `bc789598` 版本 `93f6799695958189c96c0e7757e3b398b8ad829804413c203a0037aa8158b029`；`3145e652…` 与三者均不符，无法由任何可重建版本复现。
  - `sha256sum -c r306g_sha256.txt` → 18 项成功、1 项失败（该自指行），rc=1。文件包含自身 SHA-256 属固定点问题，实际不可满足；兄弟证据目录 R3-06D/R3-06E 的索引均不自封。
  - 影响面：18 个证据文件本身全部已封且一致，迁移/构建/探针/测试实质结论不受影响；但按首轮同一口径（「索引内各 sha256 重算一致」不成立即失封）与「全部条目一致」的字面验收，本项不成立。
  - 修复：删除该自指行（或改为索引不含自身、另用外部锚点封索引），重新提交；无需改动任何实测结论。

## 三、非阻断清单（D）

- **D1（第 4 项备注）** final 构建日志尾部为 Python 标准输出缓冲 artifact：`make install -j8` 命令抬头刷在 install 输出之后、日志无显式 `BUILD_RC` 行；完成性由 rc=0、`install.ready.json` 刷新时刻与安装树实物互证。建议后续在日志尾部追加显式完成标记。
- **D2（第 8 项备注）** 证据旧名 grep 只覆盖 5 个文档 7 行；本次全仓（排除 note/、archive/、.git/、workspaces/）实扫 27 行/13 文件，另 20 行分布：`data/maps/real_lite3_20261103/env_inventory.txt` 3 行（历史环境清单采样）、`.workbuddy/memory/2026-11-09.md` 1 行（历史记忆）、`.ai/` 16 行（任务卡/TASKS/state/HANDOFF 流程层，含本卡作用域声明）。均历史或流程语境，无活动运行指令引用旧包名；结论不变。
- **D3（第 8 项备注）** 既有坏链（父提交同样存在，非本提交引入）：`navigation/platform/nav_platform/README.md` 的 :3/:5/:7/:21/:42/:57 与 :61 的「进度」链接、`adapters/README.md` 的 :3/:9/:11/:27–:31/:35/:37 与 :41 的「进度」链接，相对路径越过仓根或指向本树不存在的 adapter `.py`；本提交改指新包的两处链接（:61/:41 的 NDT 链接）均有效。建议另行订正。
- **D4** `MIGRATION_READINESS.md:96`「lite3 构建闭包…今日 27 包」与本次 plan（packages=31）不一致，属停更计数（本次仅按作用域在 :99 加更名注），建议后续文档 pass 更新。
- **D5** 探针 `~score` 回显存在时序竞争（首轮 D5）：探针脚本的 `PROBE_RC` 判定不含 `SCORE_RC`；本轮 x86/lite3 重放均 `SCORE_RC=0`，判为环境敏感而非证据缺陷；建议后续把 `SCORE_RC` 纳入 `PROBE_RC` 并放宽订阅窗口。
- **D6** `r306g_plan_x86_sim.err`/`r306g_plan_lite3.err` 为 0 字节占位件（无害）。
- **D7** `r306g_sha256.txt` 封了 18 个证据件，但未封 `README.md` 与两个 0 字节 `.err`（自身不入索引属正常）；兄弟 R3-06D/R3-06E 的索引均含 README。建议后续把 README 纳入索引（`.err` 由裁定者定）。
- **D8** README §4 称「1681 点小地图」；留档探针脚本 `/tmp/r306g_probe.sh`（mtime 00:22，早于探针日志）构造 441 点地图，441 地图/441 扫描重放可逐字节复现留档；1681 地图/441 扫描变体复跑同样得 `score 0.7402932643890381`，故留档读数本身不能区分两者。属文档口径精度提示，不构成第 6 项判据缺陷。

## 四、实跑命令与关键输出摘录

1. 提交面：
   - `git show --stat bc789598` → 37 files changed, 12974 insertions(+), 34 deletions(-)。
   - `git show --stat 0e4ad74a` → 1 file changed, 2 insertions(+), 1 deletion(-)；`git rev-parse 0e4ad74a^`=`bc789598…`、`bc789598^`=`00fb3bd3…`。
   - `git ls-tree -r 0e4ad74a --name-only | grep -c 'ws/src/90_platform/v8_ndt_odom'` → `0`；新包 8 件全列。
   - `git diff --name-status 00fb3bd3..0e4ad74a` → 8 R（CMakeLists R097、README R091、pose_history.h R096、package.xml R094、ndt_odom_node.cpp R094、ndt_score_probe.cpp R100、history_test.cpp R094、ros_monitor_probe.py R098）＋7 M＋22 A；`find <证据目录> -name '*.py' -o -name '*.sh' -o -name '*.launch' | wc -l` → 0；`git ls-tree -r HEAD -- <证据目录> | wc -l` → 22。
2. 命名与等价：
   - `git cat-file blob` sha256：`ndt_score_probe.cpp` 两侧同为 `fbb4d460…`；`r306g_source_sha256.txt` 8 行 old/new 全表逐项相符（含 pose_history old `ea3897d3…`、new `27b26f74…`）。
   - `git diff -M 00fb3bd3 0e4ad74a -- ws/src/90_platform/v8_ndt_odom navigation/algorithms/localization/ndt_odom_monitor` 变更行逐条：project/包名/头路径/namespace/`ros::init`/10 处日志前缀/README 标题与更新时间与 cd 路径/探针默认二进制路径，无其他改动。
   - `g++ -std=c++14 -I/usr/include/eigen3 -Iinclude test/history_test.cpp -o /tmp/l1r2_ndt_history_test && /tmp/l1r2_ndt_history_test` → `{"two_frame_prediction":true,"rejected_frame_not_fresh":true,"stale_stamp_rejected":true,"reset_clears_history":true,"nonfinite_rejected":true}`，rc=0。
3. 构建面：
   - `grep -c v8_ndt_odom tooling/build/profiles.json` → 0；`ndt_odom_monitor` → 3（:50/:64/:96）。
   - `python3 -B scripts/build/target_workspace.py plan --target x86_sim`（rc=0，sha256 `40af2ff2…`＝留档）；`--target lite3`（rc=0，sha256 `211e4918…`＝留档）；roots/packages＝32/44 与 22/31，`ndt_odom_monitor` 路径与 manifest_sha256 `1632a08f…` 如上，旧名/旧路径命中 0。
4. 代际：
   - `sha256sum identity.json install.ready.json`（两代）→ `eb38df88…/8ce8d8dd…`、`140f32a2…/b524f4ab…`；`cat r306g_build_*_rc.txt` → `0` 与 `0`；rc mtime 00:25:31.295 / 00:23:49.616 晚于 install.ready 00:25:30.938 / 00:23:49.280。
   - `ls -l install/lib/ndt_odom_monitor` → 两可执行 755（333992/113144 B）；`grep -m1 '<name>'` → `ndt_odom_monitor`（install/share 与代际 src 两处）；`find install -path '*v8_ndt_odom*'`、`find src -maxdepth 1 -name '*v8_ndt_odom*'` → 0/0；identity 内 builder/environment/package_sources/profiles 与留档一致（profiles 实算同 `e017853b…`）；final 日志 `Built target ndt_odom_node`/`ndt_score_probe` 与 install 记录齐、error 0。
5. 证据自索引：
   - `sha256sum -c r306g_sha256.txt` → 18 成功、1 失败（`r306g_sha256.txt`），rc=1；失败行清单值 `3145e652…`，实际 `f3af111d…`，去自指行 `c3573968…`，父版 `93f67996…`（见 B1）。
6. 无源码探针复跑（docker `ros1-slam:noetic-sim-builder`，只读挂载代际，`/opt/ros1-slam/ws`、`/opt/ros1-slam/navigation` 以空目录遮蔽）：
   - x86_sim 重放：`SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`、`ROSPACK_NDT=…/92f2195f…/install/share/ndt_odom_monitor`、`OLD_ROSPACK=NOT_FOUND`、六话题齐、`RESET_RC=0`、`HEALTHY_RC=0`、`SCORE_RC=0`（`data: 0.7402932643890381`）、`PROBE_RC=0`；与留档 diff 仅 `IP=` 行不同。
   - lite3 重放：同判据，读数与留档逐字节一致（仅 `IP=` 行不同）。
   - 自建 1681 地图/441 扫描变体（x86）：`PCD_OK points=1681`、六话题齐、`RESET_RC=0`、`HEALTHY_RC=0`、`SCORE_RC=0`、`PROBE_RC=0`。
7. 测试与证据清单：
   - `GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → 成员 11 行、SYN rc=0（88）、PYST rc=0（70）；`grep -cvE '^ *(#|$)' scripts/verify/gate_chain.txt` → 11。
   - `PYTHONPATH=ws/src/navigation/verification python3 -B -m verification run mapping` → `"FAIL":0,"PASS":9,"actual":9,"expected":9`、`verdict:"PASS"`、rc=0。
   - `history_test` 自编自跑 → 五项断言 JSON、rc=0（与留档逐字相同）。
8. 消费面与残留：
   - `grep -n 'rosrun' a6_ndt_recovery_live_smoke.py` → `['rosrun','ndt_odom_monitor','ndt_odom_node',…]`（:215）。
   - `realpath -m` 两处改指链接均命中真实 README；`MIGRATION_READINESS.md:99` 带更名注；`SENSOR_ODOMETRY_INVENTORY.md:37` 新路径、:42 与源码第 42 行一致；`ws/README.md:22/68` 正确。
   - `grep -rIn 'v8_ndt_odom'`（排除 note/、archive/、.git/、workspaces/）→ 27 行/13 文件：文档 7 行（均为 R3-06G 更名注或历史来源说明）、`data/maps/…/env_inventory.txt` 3 行、`.workbuddy/memory` 1 行、`.ai/` 16 行；`--include='*.launch'/'*.sh'/'*.py'/'*.yaml'/'*.yml'/'*.xml'` 实扫仅 `.ai/state.json`（流程层），活动运行指令 0 引用旧包名。

## 五、总评

**FAIL（阻断 1 项：B1）。** 首轮 B1（`r306g_generation_sha256.txt` 失封）已闭合，18/18 个证据件条目全部一致；第 1–4、6–8 项通过：提交面与作用域合规、命名与字节等价成立、双目标构建接入与代际实物、安装态无源码真实运行（双目标重放逐字节复现）、SYN/PYST、mapping 9/9、history_test 与消费面同步均与留档一致。唯一阻断是 `0e4ad74a` 在索引中新增的自指行——该行哈希与文件任何可重建版本均不符，`sha256sum -c` 因此 rc=1，按首轮同一失封口径判 FAIL。删除该行（或改用外部锚点）后即可复审通过；无需改动任何实测结论。
