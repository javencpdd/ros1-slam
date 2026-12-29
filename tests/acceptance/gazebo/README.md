# G1 复验 · x86 Noetic

> 最新更新时间：2026-12-29 CST。限 Gazebo 开发容器。该目录不进入真机包。

## 环境与运行边界

使用带完整工程的 x86 开发镜像，每次只开一个仿真窗口。单独的 PID 和网络命名空间仅有回环网络，不挂设备，不挂宿主 Docker 套接字。源码挂在 `/opt/ros1-slam`，把 `logs`、`.ros` 和 `data/gazebo` 指向本次实验的新目录。HDL 用例需要已登记的 M1 采集、对应生成图和只读的 T12 夹具。保留原有数据，在独立副本运行。源码和安装前缀要匹配。

构建参考 [目标工作区](../../../tooling/build/README.md)。在已加载 Noetic 的 Bash 内执行，`work` 指向一个新目录。

```bash
source /opt/ros/noetic/setup.bash
python3 -B tooling/build/target_workspace.py build --target gazebo --workspace "$work/ws" --jobs 2 --install
python3 -B deploy/x86/install.py --workspace "$work/ws" --output "$work/release"
export NAV_INSTALL_PREFIX="$work/ws/install"
source "$NAV_INSTALL_PREFIX/setup.bash"
export ROS_MASTER_URI=http://127.0.0.1:11657 GAZEBO_MASTER_URI=http://127.0.0.1:11658
export ROS_IP=127.0.0.1 GAZEBO_MODEL_DATABASE_URI=''
export GAZEBO_PLUGIN_PATH="$NAV_INSTALL_PREFIX/lib:/opt/ros/noetic/lib"
export GAZEBO_RESOURCE_PATH=/usr/share/gazebo-11:$PWD/subprojects/simulation/ws/src
export GAZEBO_MODEL_PATH=/usr/share/gazebo-11/models:$PWD/subprojects/simulation/ws/src:$PWD/subprojects/simulation/ws/src/gazebo_sim/models
```

安装包探针检查组件、观察器、任务台和离线规划。在线窗口仍在完整开发容器内运行，需要原预检、窗口登记和场景资源。先按[作业单](../../../note/05_复验作业单.md)核对[当次登记](../../../scripts/verify/_window_receipt.tsv)。预检拒绝就保留日志、结束该次运行。各入口使用新目录和新编号，实际验收分段执行。上一段的 `released` 为真、`rosmaster`、`gzserver`、`roslaunch` 和 `bt_console` 均已退出后，再开下一段。

## 运行矩阵

| 入口 | 参数与判定 |
| --- | --- |
| [patrol_run.py](patrol_run.py) | `python3 -B tests/acceptance/gazebo/patrol_run.py cross run-g1-example01`。经任务台目录、校验和调度构造正式命令，在容器内直接执行命令及遥测。新记录在 `data/gazebo/runs/<编号>`。可分别用 `upstairs`、`downstairs`、`upper_detour`、`free`、`laps`、`cross` |
| 同入口加 `--fault cancel` | 运动中写入该次任务的取消请求。检查 BT 回执、仲裁保持和载体零速，取消不能按正常到达计分 |
| 同入口加 `--fault link` 或 `--fault disconnect` | 分别断开观察者的 BT 订阅、短时暂停本次任务的 BT 子进程。检查断流失败、停车和资源释放，随后用新编号重启。保留独立的停止和载体反馈链 |
| `laps` 加 `--fault crossing` | 模拟器的单一障碍输入发布横穿预测框，检查首段等待零速、恢复跟踪、四次到达和终态。Gazebo 实体箱另由 P4 检查 |
| [sensors.py](sensors.py) | `python3 -B tests/acceptance/gazebo/sensors.py logs/new01 mapping_save --world m1_world.world --bag`。另测 `m1_world_v2.world`、`demo_two_floor.world`、`open.world`。`mapping_auto` 只用于两座 M1 走廊。`stairstudy` 和 `loc_sim_hdl` 不传世界。检查 `summary.json` 和 `track.json` |
| [hdl.py](hdl.py) | `python3 -B tests/acceptance/gazebo/hdl.py logs/newp4`。HDL 入口自己拉起场景，保留原 P4 四项判定、跟踪数据与退出码，`p4/run.log` 和逐项 JSON 为准 |

## 观察与回放

任务台的 Gazebo 页可查看目标、圈次和 BT。`/nav/bt/events` 按 tick 汇集变化，并带完整节点快照。`planned` 一类意图不能证明运动，执行状态还要检查同一目标的局部状态和仲裁。超过 1.5 秒没有 BT 数据时终止观察任务并请求保持。`result.app.json` 记录终止动作，`result.json` 记录独立轨迹验收。

```bash
python3 -B -m unittest discover -s tests/acceptance/gazebo
python3 -B tests/replay/service/report.py data/gazebo/runs/run-g1-example01/events.jsonl "$work/replay.html"
```

安装了 Playwright 和 Chrome 的主机另可运行 `python3 -B tests/acceptance/gazebo/browser.py <成功跨层记录目录> <新截图目录>`。检查程序在本地临时端口提供只读样本，仅在副本中替换显示时钟，覆盖全局、局部、过期和回放跳转。真实运行与浏览器样本分开留证。
