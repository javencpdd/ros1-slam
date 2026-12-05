# lite3_task_tools · Lite3 位点录制与步态/UDP 指令封装

> 2026-12-06 由 `ws/src/50_task/pipeline_tracking`（vendor 包名 `pipeline`）按 R3-06H 迁入。
> 实现体保持字节等价，仅包名与元信息锚点改为正式名 `lite3_task_tools`。

## 内容与职责

| 路径 | 作用 |
| --- | --- |
| `scripts/constants.py` | Deep Robotics 底盘 UDP 指令码（心跳、站立/卧倒、软急停、步态切换、模式切换） |
| `scripts/RobotCommander.py` | UDP 指令发送与心跳线程封装（硬编码控制端 `192.168.1.120:43893`，原样保留） |
| `scripts/TaskPoint.py` | 航点位点模型：位姿、三类步态选项、按 `order` 命名 |
| `tools/location_record{,_en}.py` | PyQt5 位点录制界面（读 `map → base_link` TF，写包内 `data/<order>.json`） |
| `action/MoveBase.action` | 任务行动作定义，随包生成消息（当前无消费者） |

本包是 **vendor 工具面，不在导航运行链**：无 launch/manifest/graph 消费者，task 执行由
[nav_bt](../nav_bt/README.md) 承担。`Task.py`/`TaskTransfer.py`（2D/MBF 任务加载与转移）
已随 R3-06F 的 2D 退役删除，不随迁。

## 构建与安装面

- Catkin 构建只生成 `MoveBase` action/msg（share 与 python 消息模块），与迁移前一致；
- `scripts/` 与 `tools/` 为源码树运行，不进入 install（与迁移前一致）；GUI 需要 PyQt5 与 X 显示，
  且 UDP 指令面向真实底盘，未获真机授权不得对真机执行。
- 航点 JSON 写在包内被 `.gitignore` 排除的 `data/`；共享数据目录见 [`data/waypoints`](../../../data/waypoints/README.md)。

## 迁移验收

证据目录：`note/进度/00_专题/00_v9.1_R3-06H_任务工具迁移_2026-12-06/`（双代际构建、无源码安装态探针、
目标源码实跑与独立 L1 记录）。
