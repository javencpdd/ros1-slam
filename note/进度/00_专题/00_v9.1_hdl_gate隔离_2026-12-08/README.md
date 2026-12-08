# hdl_gate 起停/切断/恢复与 locloss 可达性（T-20261208-44，2026-12-08）

- 卡：`.ai/tasks/T-20261208-44.md`｜负责人 `qoder`｜代次 1
- 队列出处：`.ai/NON_LIO_QUEUE_2026-12-08.md` 第 3 项
- 结论性质：**仿真域的门件验证**；不代表 HDL 四工况通过，不写 PASS 混淆。

## 0. 结论

| 项 | 结论 | 证据 |
|---|---|---|
| 代际绑定 | 安装代际 `1c678d77…`；`install.ready.json` sha256 `fc6ab30b…`、`identity.json` sha256 `edebd4c1…` | `gate_diag.json`、`gate_diag_real.json` 的 `identity` |
| 管件三态（合成源，注册模式 `/hdl_odom_raw → /hdl_odom`） | **PASS**：起 30 帧/2.9 s=10 Hz 且斜坡连续；切断 5 s 内 0 帧、源仍推进 50 帧、`/hdl_gate` 不在节点表；恢复 30 帧/2.9 s 且斜坡续接 | `gate_diag.json` |
| 真实数据三态（attach） | **PASS**：`/hdl_odom` 实测 9.97 Hz；起 9 帧/2.7 s；切断 5 s 内 0 帧、源推进 16 帧、gate 消失；恢复 12 帧/2.5 s | `gate_diag_real.json`、`hdl_chain.log` |
| locloss 判据独立读数 | **INVALID（阻断）**：`mode_sim_hdl.launch` 不含 BT/安全 mux/速度源，`/cmd_vel` 无消息、`/v8/local/localization_ok` 无发布者（`/sim/odom_gt` 50 Hz 在） | `locloss_blockers.txt` |
| 环境观察（不作判据） | HDL 里程计在测试窗内数值大幅漂移（约 −18 → −87 m / 6 s），与「HDL 定位不稳定」一致；本卡不据此评 HDL | `gate_diag_real.json` |

## 1. 代际与姿势

- 容器 `ros1-slam-sim`；`source <gen>/install/setup.bash`，`<gen>`＝`workspaces/navigation/x86_sim/x86_64/1c678d77…`。
- 合成管件测试用独立 master `127.0.0.1:11399`（起前端口空、退净端口空），不触碰 11313/11345。
- 真实链用 `mode_sim_hdl.launch gui:=false`（`ROS_MASTER_URI=11313`、`GAZEBO_MASTER_URI=11345`、
  `GAZEBO_PLUGIN_PATH=<gen>/install/lib:/opt/ros/noetic/lib`）。

## 2. 管件三态（合成源，注册模式）

`python3 scripts/verify/v_hdl_gate_diag.py --out gate_diag.json --prefix <gen>/install`

- 源：脚本自建 `/hdl_odom_raw`（Twist，10 Hz 斜坡 0.1+0.001·t）。
- 起：`topic_tools relay /hdl_odom_raw /hdl_odom __name:=hdl_gate` → 收 30 帧/2.9 s＝10 Hz，`ramp_ok=true`（严格递增且在界内）。
- 切：`rosnode kill /hdl_gate` → 5 s 窗收 0 帧；源同期推进 50 帧；`rosnode list` 无 `/hdl_gate`。
- 恢复：重起 relay → 收 30 帧/2.9 s＝10 Hz，`ramp_ok=true`。
- 退净：11399 端口释放（`teardown.port_free=true`）。
- 说明：`*.relay.log`／`*.kill.log`／`*.roscore.log` 为过程日志原件。

## 3. 真实数据三态（attach 到 HDL 链）

- 链状态：`mode_sim_hdl.launch` 起来后 `/hdl_odom` 实测 **9.97 Hz**（`rostopic hz` window 33）；
  `/hdl_localization/status`、`/livox/lidar`、`/imu/data`、`/cmd_vel`（注册但无消息）等在位。
- 注册差异（诚实标注）：该 launch 把 HDL 输出直接 remap 到 `/hdl_odom`，**没有 `/hdl_odom_raw`**；
  asan/p4 的注册闸门模式 `/hdl_odom_raw → /hdl_odom` 由那边的 nodelet remap 提供。
  因此本项用 **`/hdl_odom → /hdl_odom_gated`、节点名仍 `hdl_gate`** 在真实数据上验证同一 relay 机制；
  注册模式的等价性由 §2 的合成源项覆盖。
- 起：9 帧/2.7 s；切：5 s 窗 0 帧、源推进 16 帧、`/hdl_gate` 消失；恢复：12 帧/2.5 s。
- 过程失败原件保留：首轮 attach 因订阅类型错（Twist vs Odometry）无数据（`gate_diag_real.json` 首版已被覆盖，
  但 `hdl_chain.log` 保留 `Client [/v_hdl_gate_diag] wants ... Twist ... our version ... Odometry` 报错）；修正后重跑本项。
- 退净：`pkill -INT` 后容器内无 `roslaunch/gzserver/rosmaster/roscore` 残留，11311/11313/11345 无监听。

## 4. locloss 判据可达性

- 检查（`locloss_blockers.txt`）：`/cmd_vel` 8 s 无消息；`/v8/local/localization_ok` 无发布者；
  `/sim/odom_gt` 50 Hz 在位。
- 结论：`safety_probe.py --mode stop` 的**运动前置不成立**（本链无 BT/mux/速度源），
  无法取得 locloss 停止延迟/滑行读数 ⇒ **INVALID（阻断项如上）**。
  本次不启动 p4 全链（HDL 四工况仍受定位稳定性阻塞），不以本卡冒充四工况。

## 5. 改动与合规

| 文件 | 说明 |
|---|---|
| `scripts/verify/v_hdl_gate_diag.py` | 新增：管件/真实数据三态诊断，代际绑定，JSON 原件 |
| `scripts/verify/test_v_hdl_gate_diag.py` | 新增：纯函数单测 5 例（summarize/ramp_ok/sha256/port_free） |

- 未改 HDL 算法、未改任何阈值/判据/门禁件；`hdl_localization` 等第三方未动。
- 单测：`python3 -m unittest scripts/verify/test_v_hdl_gate_diag.py` → 5 OK。

## 6. 边界

- 只属仿真域；HDL 数值漂移是环境观察，不作 HDL 质量结论。
- 本卡不构成 HDL 四工况回归、不构成正式出口。
- 后续：若需 locloss 实读，应在含 BT/mux 的 HDL 组合（p4 HDL 链）下跑 `safety_probe.py --mode stop`，
  且仍须受 HDL 定位稳定性约束另行裁量。