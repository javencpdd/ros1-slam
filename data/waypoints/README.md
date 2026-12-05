# 航点数据目录

> 最新更新时间：2026-12-06 CST。本次按 R3-06H 迁移后实物核对，未录制航点、未启动任务。

本目录目前只有本 README，没有航点 JSON。它是预留的数据目录，**任务工具不会自动从这里读写**。

| 入口 | 实际路径与行为 |
| --- | --- |
| [录制工具](../../navigation/platform/lite3_task_tools/tools/location_record.py) | PyQt5 界面读取 `map → base_link` TF，把 `<order>.json` 写入包内 `lite3_task_tools/data/`（源码树运行，不入 install） |
| [位点模型](../../navigation/platform/lite3_task_tools/scripts/TaskPoint.py) | 解析单条 record 的位姿与三类步态选项，按 `order` 命名，不负责发现本目录 |

原任务加载器 `Task.py` 与任务转移器 `TaskTransfer.py` 已随 2D 导航栈在 R3-06F 退役，本目录不再有自动消费者；v9.1 的任务执行入口是 [nav_bt](../../navigation/platform/nav_bt/README.md)。

录制 JSON 的主要字段为 `order`、`robot_pose`（`pos_x/pos_y/pos_z`、`ori_x/ori_y/ori_z/ori_w`）及 `option`（三类步态布尔值）；准确格式以录制工具和 [TaskPoint](../../navigation/platform/lite3_task_tools/scripts/TaskPoint.py) 为准。

v8 应用使用另一套 task 契约与 map registry，入口见 [v8 平台](../../navigation/platform/nav_platform/README.md)。本目录是否有 JSON 不表示地图、定位或真机任务已验收；当前地图准备和真机排程以[执行队列](../../note/计划书v9.1/23_v9.1任务队列.md)为准。
