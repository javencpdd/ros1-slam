# L1 复核 · R4-07I-5 — FAIL（1 阻断项）

被审：`40afbdd2326dfd30fe32e24eb9f926c7d4ff436a`（ws/src 物理清空）、`e30b031cff6942823b95a5521e3eb96a8ac430b9`（repo_root 修复＋证据）。复核起点 `git status --short` 为空，本报告为唯一新增件。

## 1. 变更面（核对项 1）— PASS

- `git log --oneline 61ec395d..e30b031c` = 2 提交，无夹带。
- 40afbdd2（8 件，均 M）：docker 2、scan verify 1（仅 1 行注释，无行为变化）、note/04、R4-07 矩阵（顶部 +5 行历史提示）、scripts/verify、tooling/build README、ws README——全部在 T-20261207-66 作用域内（`navigation/algorithms/.../scan/verify` 在卡内）。
- e30b031c（19 件＝17 A＋2 M）：evidence_i5 17 件＋paths.py、test_execution.py；后者按本次 L1 口径列入作用域（任务卡白名单未单列 navigation/platform，见备注 3）。

## 2. 物理清空（核对项 2）— PASS

- `test -e ws/src` = **false**；`find ws -name package.xml` = **0**；`find ws -maxdepth 2 -name CMakeLists.txt` = **0**。
- `git ls-tree -r e30b031c --name-only | grep '^ws/src'` = **0**；非锚定 `grep 'ws/src'` = 591，全部为 `subprojects/simulation/ws/src`（仿真分仓，属预期，见备注 4）。
- 干净检出 /home/jack/work/i5clean 无 ws/src（ws 下仅 README.md）。

## 3. 活跃依赖（核对项 3）— FAIL（1 处残留）

- Dockerfile：`COPY ws/src` 已删（仅余 3 行历史注释与 `COPY subprojects/simulation/ws/src`，后者为仿真分仓）。
- docker-compose：`x-ros-base` anchor 的 `- ../ws/src:/opt/ros1-slam/ws/src` 已删（roscore/slam/slam-host/sim 均继承）；**但 `sim-viz`（profiles: ["viz"]，docker/docker-compose.yml:417）自写 volumes 仍保留同一挂载**。按该文件 105 行自述坑，`--profile viz up` 时 docker 会把缺失 bind 源建出 root 空目录，与“物理清空/活动依赖清零”目标相抵；README_I5 §1“docker-compose.yml 删除 ../ws/src 挂载”与实物不符。最小修复：删该 1 行（顺带 docker/README.md:37 文字），重跑本组三查。
- tooling/build/README.md 明示 ws/src 已清空；test_launch_xml.sh 扫描面＝navigation+subprojects；本机复跑 `bash scripts/verify/test_launch_xml.sh "$PWD"` = **93 份 / 失败 0 / RC=0**。

## 4. 根因修复（核对项 4）— PASS

- paths.py：标记改为 `note ∧ (ws/src ∨ navigation) ∧ scripts/build ∧ tooling/build`，docstring 同步；test_execution 断言同步。
- 本机复跑 `pytest -k repository_root`（ws/src 缺失的主仓树）= **1 passed**。
- 容器证据 i5_r5b.log：navigation 5/5 PASS（contract/bt_policy/app/bt_assembly/bt_swap 全 rc=0，PLAN_RC=0）；对照 i5_r5.log 首跑 navigation.app FAIL rc=1，根因叙事成立。未复跑 docker（按复核纪律）。

## 5. 干净重建（核对项 5）— PASS

- x86_sim：build_key `b2344331…`、identity_sha256 `af7c9ed2…`；lite3：`2f3932ad…`、`800a72e0…`。两代际 `install.ready.json` 均在（实物名非 install.ready），install 内 `find -type l` 均 = **0**。
- i5_build.log：x86_sim RC=0（第 5510 行）、lite3 RC=0、HOST_RC=0；verify_install_x86.out=**VERIFY_RC=0**；lite3 verify rc=2 属脚本 x86-only，README_I5 §2 已如实说明，未伪称通过。

## 6. 无源码探针（核对项 6）— PASS

- x86：8 包落 install/share（lite3_drivers、livox_ros_driver2、message_transformer、hdl_localization、faster_lio、scan_planner、kindr、kindr_ros）；mid360-real-centr.csv 哈希 `aa486c66…`；nav_platform/map_service 自 install/lib/python3/dist-packages 导入。
- lite3：kindr not found 属预期（不在闭包，README_I5 §2 已说明）。

## 7. R5（核对项 7）— PASS

- r5_12plans_summary.json：**58 PASS / 2 FAIL / 1 NOT_RUN = 61**，与基线 58/61 一致；计划判决 10 PASS＋local_planning FAIL＋map_views INVALID；两项 FAIL＝local.execution_known_red、local.pose_mux（i5_r5b.log:373-387 登记红）。

## 8. C4（核对项 8）— PASS

- c4/result.json ok=true，**13/13 checks 全 true**；读数 ack_latency_s=0.055、cmd_samples_10s=200 / cmd_nonzero_10s=0、replay_event_in_window/replay_new_timestamp=true、new_task_motion=0.3702、outside_active=0；i5_c4.log C4_RC=0。
- 两提交未触碰原 R4-01C 文档；README_I5 §5 明写“原记录保持不动”。

## 9. ABI 与边界（核对项 9）— PASS

- abi_builder.txt：Ubuntu 20.04.6 / glibc 2.31 / Python 3.8.10 / gcc 9.4.0 / x86_64 / amd64。README_I5 §3 构建目标与运行 ABI 分列、lite3 未上真机；§6 identity 与检出根相关。

## 10. docs/lint（核对项 10）— PASS（基线口径）

- docs_check.out = “04 段数 548 ≠ 期望 537”（既有基线）。lint_notes.out：断链 69 / 孤儿 318 / 戳失真 21 / 空件 0 / 同名 8 组，类别与既有基线一致，未新增类别（断链前列均为 note/架构/项目架构与目录.md → ws/src 历史链接）。

## 非阻断备注

1. docker/README.md:37 仍描述“绑定挂载 ws/src/…”（文档面，非本片改动）；建议随本阻断项一并订正。
2. scripts/verify 仍有 ws/src 假设：v_tf_extrinsic_gate.py:39 只 walk ws/src（缺省将 fail-closed rc=5）；v_deferred_clause_scan.sh:39 SCAN_SUB 含 ws/src 未纳 navigation（覆盖收缩）。二者均不在本片声明的活跃扫描面，建议下一片收口。
3. e30b031c 的 paths.py/test_execution 位于 navigation/platform，未列入任务卡 T-20261207-66 白名单（卡内仅 navigation/algorithms/.../scan/verify）；按本次 L1 复核口径追认入作用域，建议任务卡补登记。
4. 期望读数口径：install 就绪标记实物名为 install.ready.json；`git ls-tree | grep 'ws/src'` 非锚定 591 命中全属仿真分仓，主仓 `^ws/src` 为 0。

## 结论

除核对项 3 的 sim-viz 残留挂载（1 行）及 README_I5 相应表述外，其余 9 项读数全部成立。修复该 1 行、同步 README 后复评可 PASS。

绑定提交（完整）：`40afbdd2326dfd30fe32e24eb9f926c7d4ff436a`、`e30b031cff6942823b95a5521e3eb96a8ac430b9`