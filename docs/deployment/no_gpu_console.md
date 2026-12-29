# 无 NVIDIA GPU 主机运行 Console 仿真与过程可视化

> 最新更新时间：2026-12-24 CST。

无显卡主机可以使用 Console 完成 x86 Gazebo 仿真任务，并在网页内建 3D 视图中查看载体位姿、全局路径、局部轨迹和 BT 状态。网页过程视图使用普通 Canvas 绘制，不依赖 WebGL、宿主机 X、NVIDIA 驱动或独立 rosbridge。

## 前提

- Linux `x86_64` 主机和可用的 Docker Engine
- 宿主机 Python 3.8 或更新版本，Console agent 依赖 `python3`
- Docker Compose v2.24 或更新版本，用于支持 `!reset` 与 `!override`
- 已加载或构建 `ros1-slam:noetic-sim` 镜像
- 建议至少 6 GiB 可用内存和 10 GiB 可用磁盘

## 启动

在仓库根目录执行：

```bash
bash scripts/migration/start_console_nogpu.sh
```

若控制台已有运行中的仿真任务，请先在页面停止任务。脚本首次切换配置时会重建 `ros1-slam-sim-viz`，已经运行同一无 GPU 配置时不会主动重启。

脚本会完成以下步骤。

1. 加载 `docker/docker-compose.yml` 与覆盖文件 `docker/docker-compose.nogpu.yml`。
2. 清除 `slam` 和 `sim-viz` 的 NVIDIA device reservation。
3. 去掉 Console 所用 `sim-viz` 的宿主机 `/tmp/.X11-unix` 挂载，避免无桌面主机生成不可写的 X socket 目录。
4. 在固定容器名 `ros1-slam-sim-viz` 内启用 Xvfb `:99` 和 Mesa `llvmpipe`。
5. 启动宿主机 Console agent，并检查 `http://127.0.0.1:8780/api/health`。

浏览器打开 `http://127.0.0.1:8780/console.html`。固定测试任务和自由导航测试都可以勾选“可视化过程”，运行后到“③ Gazebo 视图与遥控”查看实体世界、位姿、路径和 BT 状态。

## 验收

基础配置与渲染验收：

```bash
bash scripts/migration/verify_no_gpu_console.sh
```

已有任务时追加 run id，检查任务结果与 live 四通道：

```bash
bash scripts/migration/verify_no_gpu_console.sh run-20261224-155022-7326c1
```

验收脚本检查以下条件。

- Compose 展开结果不含 NVIDIA device reservation。
- 容器不挂载宿主机 `/tmp/.X11-unix`。
- 容器内 `USE_XVFB=1`、`LIBGL_ALWAYS_SOFTWARE=1`、`DISPLAY=:99`。
- `glxinfo` 报告 `llvmpipe` 或 `softpipe`。
- Console agent 健康接口正常。
- 指定任务的 `console_live/v1` 快照包含位姿、全局路径、局部轨迹和 BT 状态。

## 已验证范围

`T-20261224-06` 已用最终配置完成以下验证。

- 历史固定任务 `two_floor_upstairs` 用 Support + local_native 完成上楼并通过全部场景校验。现行局部规划固定为 SCAN，跨层能力须单独复测。
- 自由导航 `two_floor_open` 的近距离目标完成并返回 `rc=0`。
- live 四通道均为真，全局路径 57 点，局部轨迹 3 点。
- 使用 `--disable-gpu` 的 headless Chrome 打开控制台，3D 场景显示载体位于 `(-5.73, 1.10, 1.10)`，路径与 BT 在线。
- 原主机有 GPU，验证通过移除容器设备请求并实际使用 `llvmpipe` 完成，尚未在物理无显卡主机上再次实跑。

完整记录和截图见 [`note/进度/00_专题/00_无GPU主机控制台仿真与可视化_2026-12-24`](../../note/进度/00_专题/00_无GPU主机控制台仿真与可视化_2026-12-24/README.md)。

## 边界

| 能力 | 无 GPU 状态 |
| --- | --- |
| Console 固定导航与自由导航 | 已验证 |
| 网页内建 3D、路径与 BT 过程视图 | 已验证 |
| Gazebo 仿真与 ROS 实时遥测 | 已验证，使用 Xvfb 与 `llvmpipe` |
| 原生 Gazebo GUI、RViz | 不在本次验收内，无 GPU 软件渲染可能明显变慢 |
| Foxglove 与独立 rosbridge | 属于另一条话题显示链路，不作为网页过程视图前置 |
| 手动自由建图遥控 | 依赖 rosbridge 与仿真 ROS 域互通，当前未纳入本次验收 |

基础 Compose 仍保留 NVIDIA 透传，供有显卡的桌面工作站直接使用。无 GPU 主机应始终加载 `docker/docker-compose.nogpu.yml`，不要只靠设置软件渲染环境变量，因为设备预留会在容器创建阶段直接失败。
