# R5-01 安装态回归（2026-12-07）

> 最新更新时间：2026-12-07

- 任务：`T-20261207-69`（首卡），后续全量矩阵续卡。
- 目标：用 R4-07I 迁移后的正式安装产物完成 R5-01 全链回归；独立复核者能确认每个受支持组合实际加载、运行与结果。
- 修改范围：仓库代码与文档；安装代际在 `workspaces/`，不进 Git。

## 0. 起点与构建身份

| 项 | 值 |
| --- | --- |
| 现场 HEAD（接续时） | `96f51657` |
| I-5 干净代际 | `b2344331…`（identity `af7c9ed2…`，`/home/jack/work/i5clean`） |
| 其后触及安装闭包的提交 | `e30b031c`（`nav_platform` 的 `repo_root` 与测试）与 `42360a54`（m2 smoke 源根） |
| 其余提交 | 文档 / `catalog.py` / `v_tf`，不在 x86_sim 安装闭包 |
| HEAD 容器构建键 | `23f4d62a…`（Python 3.8；宿主 3.10 复算 `e025d7a6` 仅作参照） |
| 环境 SHA | `3ea6015f…`（与 I-5 相同） |
| profiles SHA | `25d1ca44…`（未变） |

- 结论：I-5 产物不能直接复用——`nav_platform` 包源已变（`paths.repo_root` 与 m2 smoke），
  构建键变更；按正式流程重建。逐文件影响见 `evidence_build/source_impact.txt`。
- 构建命令与原始日志：`evidence_build/rebuild_e025d7a6.log`（文件名沿用计划期键，实际生成 `23f4d62a…`）。
- **结果**：build rc=0；`identity_sha256` `cb0afd77…`；install 内 `symlinks=0`、
  share 包 **47**；`docker/verify_install.py` **rc=0**。

## 1. 安装态运行器

- `verification` 新增 `install_quick|install_full|install_explicit` 场景与
  `--install-prefix/--install-evidence`。
- 安装态下子进程 `PYTHONPATH` 只含：
  `scripts/verify/install_guard`、`<install>/lib/python3/dist-packages`、
  ROS underlay、`<install>/lib/<该套件所属包>` 及其余安装 lib、套件 `tests/` 夹具目录。
- 守卫（`scripts/verify/install_guard/sitecustomize.py`）：
  - 安装闭包内的顶层模块强制从安装路径解析，即使夹具插入源码路径；
  - 退出时写 `<suite>.imports.json`（模块 → `__file__`）；
  - 出现安装外解析或仓库 `navigation/` 业务源码导入即 rc=97。
- 套件按 `cwd` 所属包名优先挂 `<install>/lib/<包名>`，解决同名 `ros_node.py`（坑202）冲突。
- 三条代表用例已固化为可复跑脚本
  [`scripts/verify/r5_install_probe.sh`](../../../../scripts/verify/r5_install_probe.sh)：
  `--generation <host-代际目录> --evidence <dir>`，自动读取 identity 的容器前缀、
  挂载安装树、屏蔽镜像内源码目录并落 import 日志。

## 2. 代表用例（新代际 `23f4d62a…`，`evidence_install/`）

| 类别 | 用例 | 结果 | 实际加载 |
| --- | --- | --- | --- |
| 导航（装配/渲染） | `v_platform_install_smoke.py` | **PASS**，A–F 6/6；`repo_source_visible=false`、`sys_path_repo_entries=[]` | `nav_platform` 与模块均在 install 前缀；渲染 10 节点，重复写者/未知组件负控生效 |
| 定位 | `localization.pose_contract` | **PASS**（`install_explicit`，rc=0） | `navigation_localization(.pose_contract)` 落 `install/lib/python3/dist-packages` |
| 局部规划 | `local.contracts` | **PASS**（`install_explicit`，rc=0） | `local_native`/`ros_node`/`path_goal_node` 落 `install/lib/lite3_local_planning`；`support_map`/`navigation_geometry` 落 dist-packages |

- 每个套件的 `outside=[]`、`source_business=[]`（`*.imports.json`），即无安装外解析、无源码业务导入。
- 补充安装态通过：`localization.extrinsics`、`local.trajectory_validation`（I-5 摸底同口径）。
- 无源码探针（`nosource_probe.out`）：15 个 ROS 包全落 install share；
  `mid360-real-centr.csv` sha256 `aa486c66…553`；`nav_platform`、`map_service`、
  `navigation_localization`、`support_map`、`local_native` 全落 install。
- 复跑：`scripts/verify/r5_install_probe.sh --generation <host-gen> --evidence <dir>`
  （自动屏蔽镜像内源码目录）。

## 3. lite3 ABI 口径

- I-5 `lite3` 代际 `2f3932ad…`（identity `800a72e0…`）按 **x86_64 构建目标**登记；
  `verify_install.py` 设计只接受 x86_sim，lite3 以构建 rc=0 + 无源码探针为证据。
- **ARM 实载：NOT_RUN**（无目标硬件/交叉环境，另行授权后执行）。
- HEAD 的 `nav_platform` 变更同样影响 lite3 包源；R5-01 全量矩阵若需 lite3 产物，
  须按同一流程重建并另记代际，不复用 `2f3932ad…` 作 HEAD 实载。

## 4. 首卡边界

- 已完成：HEAD 影响核对、正式重建、安装态运行器、三条代表用例与无源码探针。
- 未含：12 计划安装态全量矩阵、M2/P4/Stage A/G5 运行门禁、SCAN install 启动、
  `local.execution_known_red` 三项 ERROR / `pose_mux` 82 项 / `map_views` NOT_RUN 复核——
  转入后继卡片。