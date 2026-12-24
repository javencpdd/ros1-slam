# T-20261224-06 无 GPU 主机控制台仿真与过程可视化

> 最新更新时间：2026-12-24 CST。

## 结论

无 NVIDIA GPU 主机可以通过 `docker-compose.nogpu.yml` 运行 Console 的 `ros1-slam-sim-viz` 容器，完成 Gazebo 导航任务并显示网页内建 3D 过程视图。最终配置在移除 NVIDIA 设备请求、移除宿主机 X11 socket 挂载并使用 Mesa `llvmpipe` 的条件下完成完整上楼任务，任务结果 `rc=0`，六个应用检查项全为真，live 四通道全为真。

## 实现

- `docker/docker-compose.nogpu.yml` 使用 `deploy: !reset {}` 清除 `slam` 与 `sim-viz` 的 NVIDIA 设备预留。
- 覆盖 `sim-viz` 环境为 `USE_XVFB=1`、`LIBGL_ALWAYS_SOFTWARE=1`、`DISPLAY=:99`，并清空 NVIDIA capability 环境。
- 使用 `volumes: !override` 保留仓库和工作区挂载，同时移除宿主机 `/tmp/.X11-unix`。无桌面主机不存在该目录时，Docker 可能将其建成 root 属主目录，导致容器内 UID 1000 的 Xvfb 无法创建 `:99` socket。
- 容器名继续使用 `ros1-slam-sim-viz`，因此 Console 中的固定场景、自由场景、`_start_live_relay` 与网页 3D 读取路径无需分叉。
- `scripts/migration/start_console_nogpu.sh` 负责 Compose 展开、容器重建、软件渲染检查、Console agent 启动与健康检查。
- `scripts/migration/verify_no_gpu_console.sh` 检查展开配置、运行容器、设备请求、X11 挂载、环境、renderer、agent 与可选任务 live 快照。
- `docker/test_build_entrypoints.py` 固化无 GPU 覆盖配置的回归测试，并检查覆盖后的挂载列表与基础配置一致，仅排除 `/tmp/.X11-unix`。

## 最终实跑

| 项目 | 运行 | 结果 |
| --- | --- | --- |
| 完整固定任务 | `run-20261224-155022-7326c1` | `done`、`rc=0`、场景校验通过 |
| 自由导航短任务 | `run-20261224-154947-a67dc5` | `done`、`rc=0`、场景校验通过，live 四通道齐全 |
| 容器设备请求 | `ros1-slam-sim-viz` | 空，不含 NVIDIA |
| OpenGL renderer | 容器内 `glxinfo -B` | `llvmpipe (LLVM 12.0.0, 256 bits)` |
| live 遥测 | `/api/tasks/runs/<run>/live` | pose、global_path、local_trajectory、bt_status 全真 |
| 过程视图 | headless Chrome `--disable-gpu` | 3D 画布、路径、载体位姿与 BT 在线 |

最终完整上楼任务的 `app_checks` 中 `assembly_ready`、`map_configured`、`global_path`、`local_arrived`、`carrier_at_local_goal`、`markers_published` 全为真。`result.json` 的 `ok=true`，`validation_error=null`。live 快照含 57 个全局路径点和 3 个局部轨迹点，最终载体位姿为 `(-5.7329, 1.1000, 1.1000)`。

headless Chrome 截图见 [console-3d.png](console-3d.png)。截图显示载体位于上层 `x=-5.73, y=1.10, z=1.10`，场景中显示全局路径，BT 面板为“已加载 · 状态在线”。

## 复验命令

```bash
bash scripts/migration/start_console_nogpu.sh
bash scripts/migration/verify_no_gpu_console.sh run-20261224-155022-7326c1
python3 -m unittest docker.test_build_entrypoints.BuildEntrypointTests.test_compose_nogpu_override_removes_nvidia_and_uses_software_rendering -v
```

验收输出保存在 [verify-no-gpu-console.txt](verify-no-gpu-console.txt)，结构化摘要和源数据哈希保存在 [run-summary.json](run-summary.json)。

原始任务文件已随证据归档。完整上楼任务的记录包括 [run-state.json](run-state.json)、[result.json](result.json)、[result.app.json](result.app.json)、[live.json](live.json) 与 [result.trace.json](result.trace.json)。自由导航短任务记录见 [free-run-summary.json](free-run-summary.json)、[verify-free-navigation.txt](verify-free-navigation.txt) 及对应的 `free-*.json` 原始文件。`verify_no_gpu_console.sh <run_id>` 同时验证任务 `status=done`、`returncode=0`、结果 `ok=true` 与 live 四通道，失败的 `run-20261224-154504-aca42f` 按预期返回非零，负控记录见 [verify-failed-run-negative.txt](verify-failed-run-negative.txt)。

## 后续修复

自由导航局部规划拒绝导致长时间 `running` 的问题已由 [T-20261224-07 快速失败修复](../00_T-20261224-07_Console局部规划拒绝快速失败_2026-12-24/README.md) 处理。现在检测到 `E_TRAV_VIEW_BLOCKED` 或锁存的 `E_LOCAL_COLLISION` 后会立即终止任务并返回明确原因。

## 过程观察与边界

- 早于最终挂载收口的一次完整上楼试用 `run-20261224-154504-aca42f` 已到达目标，live 四通道齐全，但现有运动积分校验读到 XY 偏差 `0.176 m`，超过 `0.15 m` 阈值。随后测得的宿主 load average 为 `8.15`。最终无 GPU 配置后续完整上楼运行通过，未修改判据。软件渲染叠加高负载时仍需为仿真留出 CPU 余量。
- 本次在当前有 GPU 的开发机上通过清除容器设备请求并实际使用 `llvmpipe` 完成验证。物理无显卡主机尚未上机运行，目标机首次部署仍应按上述命令执行一次 `verify_no_gpu_console.sh`。
- 网页内建过程视图使用 Canvas，不依赖 WebGL。原生 Gazebo GUI、RViz、Foxglove 与手动自由建图遥控属于其他显示或通信链路，本次未作为验收范围。
- 无 GPU 覆盖依赖 Docker Compose v2.24+ 的 `!reset` 与 `!override` 能力。低于该版本时启动脚本会明确拒绝并打印 Compose 错误。
