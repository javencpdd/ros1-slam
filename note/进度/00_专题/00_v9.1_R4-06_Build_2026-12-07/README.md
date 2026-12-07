# v9.1 R4-06A · x86 代际重建与安装闭包（2026-12-07）

- 任务卡：`T-20261207-32`；基线提交 `ebe35542`；builder 镜像 `ros1-slam:noetic-sim-builder`（环境 SHA `3ea6015f…98a86`）。
- 目的：在 maps 迁移（R3-03C/C2）、dynamics 停止安装（R4-04B）之后重建 x86_sim 代际，验证安装闭包与无源码加载。

## 一、构建

- 命令（宿主）：`docker run --rm -e JOBS=4 -v <repo>:/opt/ros1-slam -w /opt/ros1-slam ros1-slam:noetic-sim-builder bash docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86`
- 结果：`BUILD_SH_RC=0`；Built target 438；日志 `build1.log`（含 install 阶段）。
- 代际：`workspaces/navigation/x86_sim/x86_64/7a73a0dd63a1414f38d01bc084fdf6ccca1632737b31ca028e3f07470662d4df/`
- `install.ready.json`：`identity_sha256=c8c112b53d6b043a1feb1ce5909bb112a0b794d0b07c4490557b18c60c2eb9a9`，`setup_sha256=42e35f97…`，`python_inventory_sha256=f222650e…`。

## 二、安装验证

- `docker/verify_install.py <install>`（builder 容器内）：`verify_rc=0`（`evidence_a/verify_install.out`）。
- `install/share/lite3_gazebo_sim/dynamics`：**不存在**（`dynamics_in_install.count=0`）；旧代际 `f8253936…` 同路径存在，可作为对照。

## 三、无源码加载探针

- 容器遮蔽：`--mount type=tmpfs,destination=/opt/ros1-slam`（仓内源码不可见，`repo_ws_present False`，`sys_path_has_repo False`）；仅只读挂载 `workspaces → /gen`。
- `PYTHONPATH=<install>/lib/python3/dist-packages` 导入：
  - `map_service` → `…/install/lib/python3/dist-packages/map_service.py`
  - `elevation`、`support_map`、`v8_grid` 同前缀命中
  - `IMPORT_RC 0`（`evidence_a/import_probe.log`）。
- 结论：map_service 及感知/几何模块可从该代际安装独立加载，不依赖源码树回退。

## 四、范围与残余

- 本切片只做代际重建与安装验证；Web/Console/Lab 的宿主机独立测试另存 `evidence_host/`（宿主 Python 3.10 与 builder Python 3.8 各一轮：Console 5 套件、Lab 4/6/3、Viz 3/3）。
- 真机/ARM 代际不在本切片；BLD-T06 另行验证。

## 五、证据补记（L1 首轮观察项，2026-12-07）

- Lab 4/6/3 原始输出：`evidence_host/lab_test_host.out`（宿主 3.10）与 `evidence_host/lab_test_target.out`（builder 3.8）。
- Console 逐套件读数（10/3/4/2/17）：`evidence_host/console_test_host.out`。
- `verify_install` 显式 RC：`evidence_a/verify_install_rc.out`（`VERIFY_RC=0`）。
