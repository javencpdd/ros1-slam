# 无界面运行与 BT 回放

> 最新更新时间：2026-12-29 CST。对应 [v10 A4](../../../note/计划书v10/23_实施与验收.md)。只在 x86 Noetic 开发环境运行。设备端包不包含本目录。

隔离服务对两种目标都锁定 SCAN，传输夹具只跟随经 SCAN 桥裁剪的 `reference`。它验证任务顺序、停止和回执。实时 B 样条轨迹及到达情况由 Gazebo 单独验证。

## 复现

在具备完整源码的开发容器里从仓根运行。若用分目录挂载，请先在容器临时目录展开同一提交的完整副本。以下命令使用全新工作区和全新结果目录，保留原始失败。

```bash
set -e
source /opt/ros/noetic/setup.bash
work=$(mktemp -d /var/tmp/nav-service.XXXXXXXX)
python3 -B tooling/build/target_workspace.py build --target gazebo \
  --workspace "$work/ws" --jobs 2 --install >"$work/build.log" 2>&1
export A4_PREFIX="$work/ws/install" A4_OUTPUT="$work/results"
source "$A4_PREFIX/setup.bash"
export PYTHONPATH="$A4_PREFIX/lib/global_planning:$PYTHONPATH"
mkdir "$A4_OUTPUT"
python3 -B tests/replay/service/test_operations.py >"$A4_OUTPUT/suite.log" 2>&1
for domain in lite3 gazebo; do
  run=$(awk -v d="$domain" '/test_two_domains/ && $(NF-1)==d {print $NF}' "$A4_OUTPUT/suite.log")
  python3 -B tests/replay/service/report.py "$run/events.jsonl" "$A4_OUTPUT/$domain.html"
done
```

浏览器直接打开两个 HTML。每份文件只内嵌一条会话流，不加载网络资源。默认停在首个跟踪回执，可逐帧、跳转或定速播放。生成的文件含位姿与任务摘要，按运行记录保管。重放时按原件单调时间逐事件计算。在线读者按同一会话的单调时间调用 `Projector.snapshot`，断序后需新的完整快照。

## 运行边界

- [现场服务](../../../targets/lite3/operations/service.py) 使用临时现场库。合成静止房间加入向下采样，Super-LIO 输出末帧位姿用于配准一帧原始点云，保留原始点密度。生成现场地图对后，另起私有 master，HDL 用该对中的 `localization.pcd` 和显式初值匹配。输入相同场景，不评估泛化误差或动态定位。HDL 的里程计输出按当前实现落到地平面。
- [仿真服务](../../../targets/gazebo/operations/service.py) 封存并复验 two_floor 声明几何，用隔离位姿源。未运行 Gazebo 物理世界。两域以不同格式保存任务，均用 Support 预览和重算，用 SCAN 桥接器裁剪参考路径作为测试候选。测试端按候选样本推进位姿，单独注入到达、制动、测速与停车回执。时间为受控时钟，断开客户端用例使用单调实时时钟。没有速度输出、真实制动测量或现场标定。
- [服务核心](../../../navigation/platform/nav_platform/src/nav_platform/orchestration/operations.py) 每个实例绑定一份设备或世界身份、一个数据目录、一个安装前缀和一个隔离端口。安装树必须有对应组件与 [BT 树](../../../navigation/platform/nav_bt/trees/headless/patrol_leg.xml)。真实现场与在线 Gazebo 的输入绑定仍待独立接入。服务重启建立新会话、新操作授权，旧记录仅可读。单次会话仅受理一次执行。
- `resolved.json` 保存装配来源和树拓扑，`mission.json` 保存实际起点、任务、地图和参数，`events.jsonl` 保存有序变化和周期快照，`route.jsonl` 仅记录已派发的全局路径和局部候选，`trace.jsonl` 保存观测，`stop.json` 和 `result.json` 分别保存停机证据和终态。每次重规划先撤销上一尝试并确认停车。停留按新测量时间判定，超时的停车回执不能恢复任务。

## 本地接口

由目标侧宿主创建 `service.open_session`，绑定由宿主提供的隔离端口。示例端口、地图输入和请求顺序见 [fixture.py](fixture.py)，真实 Unix 套接字与客户端退出用例见 [test_operations.py](test_operations.py)。宿主调用 `service.serve(session, 新套接字目录, shutdown_event)` 后独立轮询。`observe` 仅接受 `describe`、`events` 和 `snapshot`，`control` 需要宿主单独授予的会话令牌。令牌只给获准的本机进程。读接口不会返回令牌，令牌不能代替独立底盘许可。

同域 CLI 用 `python3 -B -m targets.gazebo.operations.service 目录` 或 `python3 -B -m targets.lite3.operations.service 目录`，标准输入为一条 JSON，如 `{"op":"snapshot"}`。拉取事件用 `{"op":"events","after":0}`，按末条 `seq` 分页。操作进程另加 `--control`，从环境变量 `NAV_OPERATOR_TOKEN` 读取当前授权。每条操作包含 `domain/session/key/op/body`。预览返回的 `binding` 原样用于启停。同一键重发读取原处理结果和最新状态，旧会话和同键异参均拒绝。超时后仍可取消当前任务。运行中没有通用文件写入、反馈注入、ROS 调用或底盘命令接口。
