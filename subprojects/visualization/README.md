# Visualization（专项 08）

> 最新更新时间：2026-12-28 CST

> 切片 A · 2026-12-07 · 施工计划 R4-02。只读观察、连接与回放；不运行导航、物理仿真、机器人控制或正式判据。
> 后续设计见 [v10 操作与观察](../../note/计划书v10/26_操作界面与观察.md)。历史依据见[08｜Visualization 独立可视化系统架构](../../note/计划书v9.1/08_Visualization独立可视化系统架构.md)。

## 边界

- 只连接/显示/回放，**不启动** roscore、gzserver、建图、规划或导航 app；缺数据有界等待并提示，不回落到别的图或布局。
- 关闭、崩溃、断连不改变生产任务、运动许可或被观察系统生命周期。
- 生产 TF/模型/时钟/任务控制权不归本系统；回放域的派生 TF 仅用于显示并显式标注。
- 按 OPN-06 2026-12-18 主理人裁定：远程观察网关与 Console 远程认证暂不实施，开放权限、
  黑名单模式（未列入黑名单默认开放）；观察网关只读数据面仍拒绝写操作，默认监听 `0.0.0.0`。
  本系统仍不启动生产图、不改变任务/运动许可。

## 结构

```txt
subprojects/visualization/
├── README.md
├── launchers/
│   ├── viz.sh              # doctor/gzclient/rviz-*（旧 docker/viz.sh 迁入，旧路径转发）
│   └── visualization.py    # doctor/attach/status/detach/replay 统一入口
├── connections/
│   ├── foxglove_ws_check.py  # 参数化连接探针（旧 scripts/verify 迁入，旧路径转发）
│   ├── readonly_gateway.py   # 只读 rosbridge 兼容网关（话题黑名单默认开放；写操作全拒）
│   └── ws_write_attempt.py   # 拒写负控客户端（advertise/publish/service/param 全应被拒）
├── layouts/foxglove/
│   └── gen_layouts.py      # 布局生成器（旧 scripts/ops 迁入，旧路径转发）
├── replay/
│   └── replay_jsonl.py     # R4-01C raw.jsonl → 隔离 ROS 图（源时间戳保留）
├── configs/                # 预留：ConnectionProfile/ViewProfile
├── tests/
└── docs/
```

## 回放 R4-01C 归档（首个可运行交付）

```bash
# 容器内（r4c-run），已 source /opt/ros/noetic/setup.bash 与安装前缀
python3 subprojects/visualization/launchers/visualization.py replay \
  --input note/进度/00_专题/00_v9.1_R4-01C_M2_FAR闭环_2026-12-06/evidence_c4/cancel_r1/raw.jsonl.gz \
  --master-port 11437 --bridge-port 19090 \
  --log-dir /tmp/ros1_slam_viz_replay
# Foxglove 连接 ws://127.0.0.1:19090（Rosbridge (ROS 1)），导入
# subprojects/visualization/layouts/foxglove/ros1_slam_replay_layout.json
python3 subprojects/visualization/launchers/visualization.py status|detach
```

- 状态话题保留原名（任务身份 `/nav/bt/goal_task`、EST `/nav/local/pose`、规划 `/nav/3d/global/path`、Safety `/nav/safety/*`）；
  命令/目标/取消/障碍输入镜像到 `/visualization/replay/...`，绝不以生产话题名出现在回放图。
- `/tf` 的 `map→base_link` 由 EST 位姿派生，标注 display-only；GT（`/sim/odom_gt`）独立图层且默认关闭。
- 回放 master 端口必须在隔离域（拒绝 11311/11312/11313/11345/11537）。

## 只读网关（VIS-T05）

```bash
# 与回放/被观察图同域；默认监听 0.0.0.0（OPN-06 2026-12-18 开放远程观察，无认证）
python3 subprojects/visualization/connections/readonly_gateway.py --port 19091
# 或随回放一起起：visualization.py replay ... --gateway-port 19091 [--gateway-address 0.0.0.0]
# 负控：六类写操作必须全被拒
python3 subprojects/visualization/connections/ws_write_attempt.py ws://127.0.0.1:19091
```

- 话题黑名单模式（默认开放，未列入黑名单的话题允许）：默认黑名单 `/cmd_vel`；可用 `--deny <regex>`
  追加/替换。`/rosapi/topics|topic_type|services` 只读查询允许。当前无发布者/无类型的话题
  记 `no_type` 信息事件且不建订阅，不计入拒写；类型表就绪前对有类型话题做 ≤0.5 s 有界重试。
- 显式黑名单拒绝并计数：`advertise/unadvertise/publish/advertise_service/unadvertise_service/call_service(非 rosapi)/set_param/delete_param/send_action_goal`，以及参数读取/未知 op。
- 网关自身从不向 ROS 发布；`/visualization/replay/...` 派生只在回放域内。
- 远程开放无认证/TLS（主理人 2026-12-18 裁定）；写操作与 `/cmd_vel` 订阅仍拒，风险边界见 OPN-06 §六。

## 验证（回放倍率）

- 行为复跑建议 `--rate 2~3`：更高倍率（如 6）下滑毁存活窗口仅数秒，探针必须紧耦合启动，否则空窗判负。
- 探针与拒写负控都要在**同一 shell 内** `export ROS_MASTER_URI=<回放 master>` 后执行。

## 验证

```bash
# 连接探针（必须导出同一 master；未导出时 rospy 会永续重试而挂死）
export ROS_MASTER_URI=http://127.0.0.1:11437
python3 subprojects/visualization/connections/foxglove_ws_check.py ws://127.0.0.1:19090 \
  --need-topics /nav/local/pose,/nav/bt/status,/nav/local/status,/nav/3d/global/path \
  --tf-chain map:base_link
```

VIS-T01–09 全矩阵与真实客户端渲染见后续切片；本轮证据见
`note/进度/00_专题/00_v9.1_R4-02_Visualization_2026-12-07/`。