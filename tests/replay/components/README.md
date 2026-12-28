# 公共导航组件的离线回放

> 最新更新时间：2026-12-28 CST。对应 [v10 A2](../../../note/计划书v10/23_实施与验收.md)。只在 x86 的 Noetic 开发环境使用。

## 从空工作区复现

在现有 x86 开发容器的仓根执行。下例假设能读取本目录。若容器没有挂载 `tests/`，先把本目录复制到容器的临时目录，再把 `cases` 指向副本。保留 `work` 可复查安装物、输入、输出和日志。

```bash
set -e
source /opt/ros/noetic/setup.bash
work=$(mktemp -d /var/tmp/nav-replay.XXXXXXXX)
cases="$PWD/tests/replay/components"
python3 -B scripts/build/target_workspace.py build --target x86_sim \
    --workspace "$work/ws" --jobs 2 --install
export A2_PREFIX="$work/ws/install"
source "$A2_PREFIX/setup.bash"
cd "$work"
python3 -B -m nav_platform.assembly.catalog "$A2_PREFIX"
python3 -B "$cases/test_catalog.py"
python3 -B "$cases/run.py" "$A2_PREFIX" --output "$work/run"
```

`--output` 须为新目录。`--role` 可选 `mapping`、`global_localization`、`global_planner`、`local_planner`。退出 0 表示本次所选离线用例通过，1 表示有失败，2 表示环境或依赖不足。任何一项失败都保留记录。`report.json` 逐角色记录输入及摘要，逐组件记录版本、配置引用与覆盖值、关键文件摘要、时限、实测耗时、质量和失败原因。用例耗时从锁定装配开始，包含依赖核验、进程起停和回放，不用于比较单帧延时。原始子进程输出见同目录的 `*.log`。

## 安装、兼容与准入

每个包的 `components/manifest_*.json` 是唯一的 v3 接口声明。`components/component.json` 引用该文件，补充首选顺序、目标、地图能力、入口、依赖、配置覆盖、健康信号、取消方式与离线预算。构建器在安装到 `share/<包>/components/` 后，通过[目录模块](../../../navigation/platform/nav_platform/src/nav_platform/assembly/catalog.py)生成 `share/nav_platform/catalog/index.json`。索引只保存身份、相对路径和摘要。重读时检查实际文件，拒绝同 ID 冲突、接口不兼容、依赖缺失、目标不符、重复角色、TF 子帧或输出话题争写。旧路径见 [framework](../../../navigation/platform/nav_platform/framework/fixtures/manifests/README.md) 和 [registry](../../../navigation/platform/nav_platform/registry/data/manifests/README.md)。

| 算法 | v3 ID | 原读取入口 |
| --- | --- | --- |
| Super-LIO、Faster-LIO | `nav.odometry.super_lio`、`nav.odometry.faster_lio` | registry，补齐点云、建图角色及 TF 所有权 |
| HDL NDT、MCL-3DL | `nav.fw.hdl_nodelet_group`、`nav.localization.mcl_3dl` | 前者保留 framework 入口，后者新增 |
| Support、PCT | `nav.fw.global3d_topic`、`nav.fw.global_pct` | 前者保留两个入口，后者保留 framework 入口 |
| local_native、SCAN | `nav.fw.local_native`、`nav.fw.scan_local` | 前者保留两个入口，后者保留 framework 入口 |

旧目录是源码相对链接，安装和 Lite3 源码导出时转为普通文件。`local_native` 默认 `twist_topic` 为空，统一声明保留标签及实际默认输出。需要原始速度的其他专用声明单独保留。上述表格仅记录迁移，不被程序读取。原框架的其他角色、组合及历史证据继续按原入口使用。

## 测了什么

- 建图与定位各自使用同输入的静止房间。每帧 32 线、180 个方位，有逐点相对时间，IMU 200 Hz。建图用 40 帧，需至少两个位姿和非空配准点云。Faster-LIO 在独立工作目录启用轨迹存储。回放核对文件头、单调时间、有限值和位姿条数，完整记录写入 `artifacts.trajectory_t_xyz_xyzw`。定位用 16 帧和独立偏移半个方位采样间隔的先验。初始位姿和静止里程计预测为单位变换。HDL 还检查末帧收敛和内点，MCL 检查协方差对角线。两种定位接口均验证点云、IMU、先验和位姿输出的类型及话题。MCL 单独接收 `/prediction` 里程计，禁用真值输入。最大离原点距离用于观察静止误差。
- 全局和局部用安装内同一张 0.1 m 平地支撑图，起点为原点，目标沿 X 正向 1.5 m，无动态障碍。全局调用 Support、PCT 的求解入口。局部调用 local_native 的规划内核，SCAN 由同一地面生成观测与直线参考，单独运行规划节点并按节点声明的机体高度把 B 样条采样还原到地面。检查有限非零路径及终点误差不超过一格。
- 每个 ROS 用例独占一个回环 master，核对 PID 后才初始化节点，退出时关闭子进程。没有启动控制器、导航服务或运动桥。算法结果通过 `lock_replay` 和 `check_result` 校验会话、版本、输入、结果状态与时间窗。运行目录不从历史 PASS 推导运动资格，所有候选均保持 `enabled=false`。

此处没有测移动中的累积漂移、现场定位精度、动态避障、闭环到达、停止距离、ARM64 或真实底盘。现场与 Gazebo 的正式组合需要各自后续证据。
