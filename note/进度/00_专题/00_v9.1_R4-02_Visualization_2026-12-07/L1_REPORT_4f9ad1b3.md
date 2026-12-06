# L1 独立复核报告 · R4-02 切片 C · 4f9ad1b3

- 复核对象：`4f9ad1b3f952a72192abb061562c993e42c33e48`（T-20261207-08）
- 方式：只读；容器 r4c-run 内 HEAD=4f9ad1b3，工作树无本卡改动；全新复跑 `/tmp/l1_joint`（正式产物 eb60a068…）

## C1 提交范围 —— PASS
35 文件＝33 个 note R4-02 目录（README+L1_REPORT_dae3048e_r2+evidence_joint 全量）+ 2 个代码：新增 `subprojects/visualization/tests/joint_observer_check.sh`（107 行）；`launchers/visualization.py` 仅 detach 的 `os.unlink(SESSION)` 加 FileNotFoundError 幂等（+3/-1）。无越界。

## C2 脚本语义（读原文）—— PASS
`m2_loop_runner.sh --case normal --product "$PRODUCT"` 后台启动；等 `/sim/odom_gt` 与 INTERACTIVE_READY；rospy 探针实测 `/sim/odom_gt` 位移 >0.1 m 后才起网关；attach 前后均落 topics/nodes 快照；探针（45 s timeout）后 kill 网关（正式运行中）；`wait $RUNNER` 后拷 result.json/arrival.json。

## C3 全新复跑（真源）—— PASS
RUNNER_RC=0；probe：HANDSHAKE OK，TOPICS n=121 m2_ok=True，DATA n=3，TF 双 OK，edges=7，VERDICT PASS，PROBE_RC=0；attach_motion moving=true 0.115 m（committed 0.107）；topics before=after=121，diff RC=0（且与 committed 话题集逐行一致）；gateway_after_close 0 字节；result.json ok=true，7 检查全 true；gt_final (3.8641,2.4431)，GT 距离 0.0366 ≤0.15，last_1s_disp=0，last_cmd_vx=0，outside_active=0（committed 分别为 (3.8968,2.4502)/0.0032/0/0）。运行型差异（goal mission 3 vs 2、nonzero_cmd 84 vs 83）属正常波动。

## C4 留存证据复算 —— PASS
result.json 读数与提交说明一致（gt_final 3.8968,2.4502；0.0032；last_1s 0.0；last_cmd 0；outside_active 0）；attach 0.107 m；probe 121/edges=7；topics_diff RC=0；gateway_after_close 0 字节；nodes_diff 我重算：before↔after 仅 runner 侧 `/m2_wait_arrival_*`（before 中的 `/m2_goal_retry_*` 退出），无观察残留。

## C5 范围外（不判）
资源预算、Foxglove 浏览器导入、Raw/Plot 面板、远程观察 OPN-06。

## 异常（不影响）
1. 脚本末尾摘要打印 readings 为 null（键在 result.json 的 `readings` 子对象下，取键错层）——仅控制台观感。
2. `nodes_diff.txt` 只留 diff -q 文件名+RC，不留差异行；README「观察关闭后才启动」措辞不准（`nodes_attached` 已含 wait_arrival）；建议后续证据留 diff 正文。
3. 工作区未跟踪 `VIS_T_MATRIX.md`（不在本提交，非本卡范围）。

## 结论
三态通道：**PASS**。范围合规、脚本与声明一致、复跑与留存证据双复现，观察端中途附着/关闭对正式导航零副作用（话题零变化、到达 0.0366 m≤0.15、cmd 归零）。
