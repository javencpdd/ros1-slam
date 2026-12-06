# Visualization（专项 08）

> 切片 A · 2026-12-07 · 施工计划 R4-02。只读观察、连接与回放；不运行导航、物理仿真、机器人控制或正式判据。
> 设计依据：[08｜Visualization 独立可视化系统架构](../../note/计划书v9.1/08_Visualization独立可视化系统架构.md)。

## 边界

- 只连接/显示/回放，**不启动** roscore、gzserver、建图、规划或导航 app；缺数据有界等待并提示，不回落到别的图或布局。
- 关闭、崩溃、断连不改变生产任务、运动许可或被观察系统生命周期。
- 生产 TF/模型/时钟/任务控制权不归本系统；回放域的派生 TF 仅用于显示并显式标注。
- 远程/正式观察服务（含公网/LAN 桥、认证与资源预算）**未启用**，待 OPN-06 裁定；当前仅本地 loopback 与容器内同域观察。

## 结构

```txt
subprojects/visualization/
├── README.md
├── launchers/
│   ├── viz.sh              # doctor/gzclient/rviz-*（旧 docker/viz.sh 迁入，旧路径转发）
│   └── visualization.py    # doctor/attach/status/detach/replay 统一入口
├── connections/
│   └── foxglove_ws_check.py  # 参数化连接探针（旧 scripts/verify 迁入，旧路径转发）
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

- 状态话题保留原名（任务身份 `/v8/bt/goal_task`、EST `/v8/local/pose`、规划 `/v8/3d/global/path`、Safety `/v8/safety/*`）；
  命令/目标/取消/障碍输入镜像到 `/visualization/replay/...`，绝不以生产话题名出现在回放图。
- `/tf` 的 `map→base_link` 由 EST 位姿派生，标注 display-only；GT（`/sim/odom_gt`）独立图层且默认关闭。
- 回放 master 端口必须在隔离域（拒绝 11311/11312/11313/11345/11537）。

## 验证

```bash
# 连接探针（在回放 master 环境内，只读）
python3 subprojects/visualization/connections/foxglove_ws_check.py ws://127.0.0.1:19090 \
  --need-topics /v8/local/pose,/v8/bt/status,/v8/local/status,/v8/3d/global/path \
  --tf-chain map:base_link
```

VIS-T01–09 全矩阵与真实客户端渲染见后续切片；本轮证据见
`note/进度/00_专题/00_v9.1_R4-02_Visualization_2026-12-07/`。