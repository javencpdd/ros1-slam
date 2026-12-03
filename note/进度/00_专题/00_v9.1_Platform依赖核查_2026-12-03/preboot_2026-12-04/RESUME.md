# 重启后接续清单（2026-12-04 03:3x 写入）

## 为什么重启
加载中的内核模块是 `580.178.04`，而磁盘模块/dkms/用户态库都是 `580.196.07`
⇒ `nvidia-smi` 报 `Driver/library version mismatch`、`nvidia-persistenced` inactive、
`/run/nvidia-persistenced/socket` 不存在 ⇒ `slam`/`sim-viz` 容器创建即失败。
重启后内核加载新模块应自愈；若仍不匹配，再考虑 `modprobe -r nvidia*` 后重载。

## 恢复顺序（不要跳步）
1. `nvidia-smi` 应输出 GPU 信息；`cat /sys/module/nvidia/version` 应为 `580.196.07`；
   `systemctl is-active nvidia-persistenced` 应为 `active`，socket 存在。
2. `docker info | grep -i runtime` 应能看到 `nvidia`；`docker run --rm --gpus all <img> nvidia-smi` 能跑通。
3. 常驻容器：`docker ps -a` 里 `ros1-slam-roscore`/`ros1-slam-sim` 是 Exited 状态（已 stop，未删除）。
   **sim 容器用的是旧镜像 `97aed397…`**，恢复时应 `--force-recreate` 到当前镜像 `sha256:1337dfc0fc61…`。
   启动命令（安装前缀必须与 identity 记录的绝对路径一致）：
   ```bash
   INST=/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/834cf4a3…/install
   NAV_INSTALL_PREFIX=$INST docker compose -f docker/docker-compose.yml up -d roscore
   NAV_INSTALL_PREFIX=$INST docker compose -f docker/docker-compose.yml --profile sim up -d --force-recreate sim
   NAV_INSTALL_PREFIX=$INST docker compose -f docker/docker-compose.yml up -d --force-recreate slam
   NAV_INSTALL_PREFIX=$INST docker compose -f docker/docker-compose.yml --profile viz up -d --force-recreate sim-viz
   ```
4. 验证：`docker exec ros1-slam-sim bash -lc 'rospack find nav_platform'` → `install/share`；
   `docker exec ros1-slam-dev bash -lc 'python3 -c "import nav_platform;print(nav_platform.__file__)"'` → dist-packages。
5. 继续未完成的运行时问题：`assembly_launch_run.txt` 里 **map 节点 exit 1**（缺地图参数）以及另外
   若干节点启动失败，需要逐个看日志确定是参数、资源还是时序问题——不要因为 GPU 恢复就当作已解决。

## 不能丢的资产
- 镜像 `ros1-slam:noetic-sim`（`sha256:1337dfc0fc61…`）、卷 `docker_ros1_*`（6 个）、
  安装代际 `workspaces/navigation/x86_sim/x86_64/834cf4a3…`（identity + install.ready + setup_sha256 见 `install_and_gpu.txt`）。
- 本目录 `compose_config.yml` / `containers_inspect.json` / `log_*.txt` 是重启前现场。
