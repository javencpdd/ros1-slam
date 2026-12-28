# Lite3 现场巡航规划台

> 最新更新时间：2026-12-28 CST。新增独立地图对入口，支持按格核对地面缺失。

Lite3 运行独立的 Python 3 服务，操作员用浏览器选点。服务只规划和保存草稿，不连接 ROS，不访问底盘，也不提供执行、遥控或启停接口。开发机上的 Gazebo 任务台有自己的进程、界面、地图列表和任务格式。

## 准备源码

在开发机仓库根执行 `python3 -B scripts/deploy/package_lite3.py /tmp/lite3-source.tar.gz`。导出器读取本地 HEAD，比较裁剪前后的 robot 构建计划，并写入 `lite3-source.json`。目标文件须为新文件。包内保留原生导航源码和专用台，排除 x86 仿真栈、通用 Console、Docker、自动化测试、地图及本机覆盖文件。使用 FastGICP 默认 CPU 构建，不含其可选 CUDA 与 Python 扩展依赖。

在 Lite3 上使用独立空目录核验源码包，保留现有 `/home/ros1-slam` 中的地图、外参、配置和回退版本。以下命令均在**所选源码根目录**执行。规划台需要 Python 3.8 以上版本和 PyYAML。网页无需联网或安装 Node.js，无需启动导航节点。导航平台本身还需核对 ARM64、Noetic、BehaviorTree.CPP 及传感器 SDK，使用目标构建器执行原生构建。

```bash
python3 -B scripts/build/target_workspace.py plan --target robot
python3 -B scripts/build/target_workspace.py build --target robot --install
```

默认原生安装目录为 `ws/.profiles/robot/install`。旧 `scripts/env.sh` 指向 `ws/devel`，不用于启动这套规划台。构建计划本身不检查系统依赖。

## 现场地图与巡航任务

有实采合并点云时先按[离线平地工具](../../../../targets/lite3/maps/README.md)构建地图对。原生包包含工具，另需 NumPy。使用 `python3 -B navigation/platform/nav_platform/patrol_console/serve.py serve-pair lite3_real 6` 明确选择一对本地资产。缺失、跨版或损坏的先验、变换及质量记录会阻止加载或预览。导航草图可选点，原始近地和模拟旧裁剪仅检查回波。未核验的图不得用于运动。

旧版 `serve` 只打开明确指定的 `data/lite3/sites/<名称>.site.json`。两种入口均不会枚举 `data/maps/registry.json`、仿真世界或通用任务库。可以用 `--store /绝对路径` 指定独立存储根，放在子命令之前。

首次迁移已有的实采支撑图时，使用现场档案自己的登记文件。以下为历史档案例子，实际目录、图号和版本以现场为准。源码包不附带样例地图。只接受 `data/maps/real_*/` 内有文件校验值、PCD 来源、map 系和实测栅格的 v3 支撑图。导入不会修改原档案，已有同名现场图不会被覆盖。导入者需核对采集地点及来源，文件校验只能验证登记一致性。

```bash
editor=navigation/platform/nav_platform/patrol_console/serve.py
python3 -B "$editor" import-site data/maps/real_lite3_20261103 lite3_real 4 --name '历史场地'
python3 -B "$editor" serve lite3_real_v4
```

在本机浏览器访问 `http://127.0.0.1:8791/`。通过 Wi-Fi 远程使用时，可在操作电脑上用已核实的 Lite3 SSH 别名执行 `ssh -N -L 8791:127.0.0.1:8791 <Lite3别名>`，浏览器使用同一地址。服务只监听回环地址。

1. 选择实测支撑面，点选计划起点，依次添加至少两个巡航点。起点是离线规划假设，未读取实时位置。
2. 调整顺序、朝向、停留时间和循环次数。当前按 BT 默认队列容量将总到访次数限制在 16 次。多圈时校验前一圈末点到下一圈首点，最后一圈不自动回起点。
3. 预览逐段静态全局路径。切换支撑面可查看对应图层。点击「保存为新任务」会重新规划，校验通过后才创建草稿。选择已保存的任务可重新编辑。
4. `lite3.site/v1` 保存实采图层、栅格、障碍物和点云来源。只在调用 Support 算法时转换内存中的几何数据。`data/lite3/patrols/*.patrol.json` 使用 `lite3.patrol/v1`，包含现场图文件摘要、起点、点序、图层、格坐标、角度、停留秒数和圈数。仅列出当前图版本的任务。未接入 BT 执行，静态路径不证明定位、动态避障、步态或现场可通行性。
