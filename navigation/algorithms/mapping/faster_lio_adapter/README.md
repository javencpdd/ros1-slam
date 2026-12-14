# faster_lio_adapter · Faster-LIO 算法启动适配

> 最新更新时间：2026-12-14 CST。T-20261214-05 自 `lite3_slam` 壳剥离：启动归算法、参数归机器。

本包只描述「怎么起 `faster_lio`」，不含机器话题名（除约定心跳 `/lite3/liveness/m1_slam`，可用 `liveness:=false` 关闭）、雷达类型、外参或存盘策略。
机器参数由调用方以 `config:=<yaml 全路径>` 传入：

| 调用方 | config | 其他参数 |
| --- | --- | --- |
| 真机 `lite3_bringup/launch/mode_mapping.launch`（直连）与 `lio_mapping.launch`（机器入口 wrapper） | `lite3_bringup/config/mapping/faster_lio.yaml` | 默认（liveness=true） |
| 仿真 `lite3_gazebo_sim/launch/m1_mapping.launch`、`m2_mapping.launch` | 同上（历史契约：C16 原值）＋launch 内覆盖 | `use_sim_time=true`、`liveness=false`、`pcd_save=false` |
| 仿真通用 `lite3_gazebo_sim/launch/lio_sim.launch` | `lite3_gazebo_sim/config/faster_lio_sim.yaml` | `use_sim_time=true`、`liveness=false` |

## 参数

| arg | 默认 | 作用 |
| --- | --- | --- |
| `config` | 必填 | 机器参数 yaml 全路径（本包不硬编码机器路径） |
| `use_sim_time` | `false` | 真机 false，Gazebo true |
| `liveness` | `true` | 发 `/lite3/liveness/m1_slam` 心跳（仿真台不发） |
| `pcd_save` | `yaml` | 仅当显式传 `true/false` 才覆盖 `pcd_save/pcd_save_en`；不传则尊重机器 yaml |
| `name` | `faster_lio_online` | 节点名（平台按名寻址） |

`rosparam` 在 node 之外加载 = 全局命名空间：同一 roscore 只能跑一套 LIO，`/Odometry`、
`/cloud_registered` 的消费者依赖这个语义，勿改成私有命名空间。

外参唯一真源：`navigation/robots/lite3_calibration/calibration/robot_extrinsics.json`；
机器 yaml 的 `extrinsic_T` 是消费值，仿真侧置零覆盖留在仿真 launch。

算法本体另有 `super_lio` 可选（[PROVENANCE](../super_lio/PROVENANCE.md)，GPLv3 原件同字节），
**默认仍为 faster_lio**；切换 estimator 属另一次裁定，不在本适配包内。

上游 `faster_lio` 的 CMakeLists 没有 `install()`，参数若放回上游目录，装到机器上就不存在——
这是「参数必须进有 install 规则的机器包」的硬理由。
