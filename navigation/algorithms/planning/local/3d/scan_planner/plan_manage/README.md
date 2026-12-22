# scan_planner · SCAN 局部规划与项目壳层

> 最新更新时间：2026-12-23 CST（主理人取消上游源码冻结；改动按 note/09 第 2 节第 4 条登记 PROVENANCE）。现行规划见仓库[计划书 v9.1](../../../../../../../note/计划书v9.1/README.md)，能力状态见[进度入口](../../../../../../../note/进度/README.md)。

原 `scan` 壳包的 launch/脚本/验证已并入 `scan_planner/plan_manage`（与上游五包同仓内）；
本包现同时承载项目侧 launch、参数外化、消息适配、验证入口与上游 `plan_manage` 规划节点。2026-12-23 主理人裁定取消上游源码冻结：之后可直接修改上游算法源码，
改动须在对应包 `PROVENANCE.md` 登记「提交 SHA + 文件 + 原因」；49 件基线只作历史快照、不再判全等。

## 上游来源

- 上游项目：SCAN-Planner <https://github.com/wuyi2121/SCAN-Planner>
- 本仓上游核心：`navigation/algorithms/planning/local/3d/scan_planner/`（T-20261217-05 自
  `external://third_party/navigation/vendored/30_3rd/` 整体内迁；各包 `PROVENANCE.md` 登记）的
  `plan_manage`（ROS 包名 `scan_planner`，`version 0.0.0`）、`plan_env`、`bspline_opt`、
  `path_searching`、`traj_utils`；仓外 `30_3rd/` 仅剩可选依赖 `elevation_mapping`、`message_logger`。
- 上游源码允许为适配项目直接修改（冻结已取消）；改动在 `PROVENANCE.md` 最小登记，本包承载项目侧 launch、参数、桥接与验证入口。

| 入口 | 实际职责 |
| --- | --- |
| `launch/70_scan.launch` | include 壳包内上游 `advanced_param.xml` 的项目参数档（`scan_advanced_param_base.xml`，随安装树分发；已含上游 `grid_map/ground_filter_*` 可选参数）并装配自有参数/到达观测 |
| `launch/lio_relay_sim.launch` | LIO 话题/TF 中继，消费模式由源话题与上层装配决定，不启动 Gazebo |
| `scripts/scan_arrival_monitor.py` | 我方请求目标的 J1 到达与距离观测，不为上游 FSM 合成失败事件 |
| `scripts/scan_local_bridge.py` | 平台 local 角色契约桥（`/nav/local/{pose,goal,cmd_vel_3d,trajectory,status,cancel}` ↔ SCAN `navi_mode=3`/`/scan_local/*`）；只翻译，规划与跟踪留在 SCAN；真机执行 NOT_RUN |
| `grid_map/ground_filter_*`（上游 `scan_planner/plan_env`） | 可选上游内置地面平面过滤（默认关闭）；`70_scan.launch` 通过 `upstream_ground_filter:=true` 启用，`ground_filter_distance/column/self_radius/passable_height/iterations` 可调；`passable_height>0` 时将不高于该高度的地面/低台阶点视为可通行地形 |
| `/grid_map/terrain_step`（上游 `scan_planner/plan_env`） | 可选前方台阶高度观测：`upstream_terrain_probe:=true` 时基于地面平面与前方 ROI 发布 `scan_terrain_step/v1` JSON（`type`/`step_m`/`distance_m`）；默认关闭，仅作算法观测，不写步态/命令 |
| `scripts/scan_cloud_ground_segment.py` | 壳侧地面平面分割（RANSAC + 自车圆柱 + 贴地障碍基座保留；A*/通用场景） |
| `scripts/scan_cloud_ground_filter.py` | 壳侧固定 `min_z` 过滤（坡面 P4 用；保留贴地障碍点） |
| `verify/v_scan_p1.sh`…`v_scan_p4.sh`、`v_scan_p3_triple.sh` | 占据/目标规划/跟踪/重规划与三次运行验证入口 |
| `verify/test_scan_cloud_ground_segment.py` | 地面分割纯函数单测（22 项） |
| `verify/test_scan_local_bridge.py` | 平台 local 契约桥纯函数单测（姿态旋转/参考路径/坐标变换/参考路径裁剪） |
| `verify/v_scan_launch_expand.sh`、`v_scan_relay_equiv.sh`、`v_tf_edge_conflict.sh`、`v_scan_o1.sh` | launch、基线、TF 和到达接口合同 |

调整 SCAN 行为可先用本包参数、relay 与编排；确实需要修改上游五包时直接改，并按 note/09 第 2 节第 4 条登记 `PROVENANCE.md`。
命令进入 M6 的 `scan_planner` 源，保持 `/cmd_vel` 唯一仲裁输出。
引用 P4 等历史结果须同时说明载体代际与实际构建件；文件数量或目录在位不是运行验收。

普通运行依赖包含 SCAN、SLAM 壳、消息、`topic_tools` 与 `tf2_ros`。
`gazebo_sim` 和 `gazebo_msgs` 仅供 `verify/` 的仿真回归使用，声明为测试依赖；机器人目标不选入这些测试依赖。
安装时保留 `launch/`、`scripts/`，`verify/` 仅在 `CATKIN_ENABLE_TESTING=ON` 时安装；目标构建入口关闭测试安装。已移除原安装清单中不存在的 `sink/` 引用。
源码内仍保留原验证脚本和历史兼容路径，真实仿真测试须在具备全部测试依赖的 x86 环境执行。构建目标范围及尚未验证的目标环境见[构建说明](../../../../../../../tooling/build/README.md)。
