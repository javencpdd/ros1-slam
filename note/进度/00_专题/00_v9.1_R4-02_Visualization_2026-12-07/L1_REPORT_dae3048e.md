# L1 独立复核报告 · R4-02 切片 B · dae3048e

- 被审提交：dae3048e14207937f2842b1d32e12075b959f80e（feat(R4-02B): 只读网关+拒写负控+RViz 实渲+断连退净）
- 任务卡：T-20261207-07；复核环境：容器 r4c-run（仓库挂载 /opt/ros1-slam），只读复核，独立复跑。
- 复核时间：2026-12-07；判据载体：README §7、任务卡 6 项。
- 结论：**PASS**（附 3 条记名异常，均不影响切片结论）。

## 逐项读数

| # | 检查项 | 读数 | 判定 |
|---|---|---|---|
| 1 | 提交作用域 | `git show --name-only` 共 21 文件；全部落在 `subprojects/visualization/**`（5）与 `note/进度/00_专题/00_v9.1_R4-02_Visualization_2026-12-07/**`（16）；越界 0 | PASS |
| 2 | 网关静态性质（readonly_gateway.py，201 行） | 订阅白名单 `^(/v8/.*|/tf|/tf_static|/Odometry|/sim/odom_gt|/visualization/replay/.*)$`；拒写集 advertise/unadvertise/publish/advertise_service/unadvertise_service/set_param/delete_param/send_action_goal，另 get_param/set_param/delete_param 与未知 op 一律拒；call_service 仅 `/rosapi/{topics,topic_type,services}`（ROSAPI_READ 集合）；对 ROS 只有 `rospy.Subscriber`，无 Publisher/advertise 路径；读路径 `from rosbridge_library.internal.message_conversion import extract_values` | PASS |
| 3 | 正控（新鲜复跑） | 容器内 `visualization.py replay --input evidence_c4/cancel_r1/raw.jsonl.gz --rate 6 --master-port 11451 --bridge-port 19102 --no-bridge --gateway-port 19102 --log-dir /tmp/l1_b`；probe：HANDSHAKE OK；TOPICS n=27 m2_ok=True；DATA OK n=3 topic=/v8/local/pose；TF(local ROS) map:base_link OK；TF(ws client) OK edges=1；**VERDICT PASS**（RC=0）。`ws_write_attempt.py`：advertise/publish/call_service/set_param/advertise_service/subscribe-outside-whitelist 六项全 REFUSED，`disallowed-subscribe-data NONE`，**VERDICT PASS**（RC=0）。gateway.log 出现 7 条 `"event": "refused"`（见 A1）。退净：`DETACH stopped=['roscore','gateway'] remaining=[]`；session 文件已删；无 11451/19102/readonly_gateway 残留进程（僵尸按已退计）；/tmp/l1_b 已删除 | PASS |
| 4 | 负控（空图） | `roscore -p 11453` + 网关 19104，两进程均 export `ROS_MASTER_URI=http://127.0.0.1:11453`；probe：HANDSHAKE OK；TOPICS n=2 m2_ok=False；DATA FAIL n=0；TF(local/ws) 均 FAIL；**VERDICT FAIL**，REASON=缺关键话题 ['/v8/local/pose','/v8/bt/status','/v8/local/status','/v8/3d/global/path']（RC=1）。两进程已 kill，11453/19104 端口已关 | PASS（判负成立） |
| 5 | 截图为真实 RViz 渲染 | `rviz_replay.png`（Read 实看）：RViz 真窗口；Fixed Frame=map，Global Status Ok/OK，Fixed Frame OK；Grid 可见；`global_path` 黄色折线；`est_pose` 处 base_link RGB 坐标轴；Displays 内 global_path/est_pose/TF 均带数据勾；无 EOL 弹窗。`rviz_replay_dialog.png` 留存：同场景叠加 Noetic EOL 弹窗（含 DISABLE_ROS1_EOL_WARNINGS 提示），与 README 表述一致 | PASS |
| 6 | 证据与 §7 声称一致 | `replay_summary.json`：records_total=13716=published_total（即 13,716/13,716）；源 sha256 复算 `3a822b79b9c72a3c655417c812c43ca88e7d1e90e4d8fb75534b9c4a586940f7` 与 summary 一致；`after_client_close.txt` 显示 RViz 关后 roscore(11443)+网关(19096) 仍在；`detach.out` remaining=[]，`after_detach.txt` 0 字节；仓库内 `gateway.log` 恰 6 条 refused | PASS |

## 记名异常（不影响结论）

- **A1** 本 L1 复跑 gateway.log 为 7 条 refused 而非 6 条：第 7 条为 probe 侧 `/tf_static` 订阅在类型表就绪前到达，`type lookup failed ... NoneType` 被拒。六类写负控仍齐备，且 TF 链经 `/tf` 单一 edge 解析成功，无数据泄漏。建议：README/判据注明 refused 事件同时涵盖写拒绝与白名单内类型竞态，或把该竞态降为 debug 事件。
- **A2** `foxglove_ws_check.py` 内含 `rospy.init_node` 与本地 tf buffer，须为其导出 `ROS_MASTER_URI`；未导出时 rospy 永续重试导致挂死（本 L1 首发两轮即此因，非被测件缺陷）。README 验证段命令未注明该前置，建议补 `export ROS_MASTER_URI=http://127.0.0.1:<master-port>`。
- **A3** rate 6 下回放存活窗口约 3.8 s，probe 必须紧随启动；README“rate 6 L1 复跑”只有在紧耦合时序下可复现。建议判据允许就低倍率（如 rate 3）执行行为复跑。

## 边界

Foxglove 浏览器客户端实导、Raw/Plot 逐面板、远程/正式观察（OPN-06）均不在本次复核范围，不作 FAIL 计。