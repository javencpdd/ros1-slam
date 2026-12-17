# 目标构建计划与隔离空间

> 最新更新时间：2026-12-03 CST。[工程标准](../../note/架构/工程标准.md) · [构建部署设计](../../note/计划书v9.1/12_构建部署与依赖管理架构.md)。

Target Builder 从根 `navigation/` 解析全部源码（R4-07I-5 起主仓 `ws/src` 已物理清空，2026-12-08 起主仓 `ws/` 过渡工作区整体清退；仿真分仓经 `subprojects/simulation/ws/src` 并入 x86_sim）。同名 Catkin 包重复出现会终止计划。公共 Python 包从 `profiles.json` 登记的目标源码构建，安装至目标的 devel 和 install 空间。

从仓库根执行：

```bash
python3 -B scripts/build/target_workspace.py plan --target robot
python3 -B scripts/build/target_workspace.py plan --target x86_sim
python3 -B scripts/build/test_target_workspace.py
```

2026-11-14 物理分仓后，`x86_sim` 默认把主仓 `subprojects/simulation/ws/src` 并入 source view；可用 `--extra-source DIR`（可重复）显式指定。机器人目标不并入。

`plan` 只读，宿主无需 ROS、catkin_pkg 或 PyYAML。目标与动作必须显式填写；不从 CPU、主机名或已 source 的环境猜目标。输出 JSON 包括根包、完整声明依赖闭包、manifest SHA256、隔离空间、未核验的外部依赖、忽略包和缓存冲突。闭包或路径错误返回 2；已有旧缓存只记入 `cache_conflicts`，不妨碍只读审计，也不创建、修补或清理空间。

显式生成工作区时，使用同一组参数在固定的构建环境里执行计划和构建：

```bash
python3 -B scripts/build/target_workspace.py plan --target x86_sim \
  --workspaces-root "$PWD/workspaces" --abi linux-amd64-noetic \
  --environment-sha256 "$BUILDER_ENV_SHA256"
python3 -B scripts/build/target_workspace.py build --target x86_sim --install \
  --workspaces-root "$PWD/workspaces" --abi linux-amd64-noetic \
  --environment-sha256 "$BUILDER_ENV_SHA256"
```

`BUILDER_ENV_SHA256` 为固定构建镜像或依赖锁的 SHA-256，传入 64 位小写十六进制。构建键绑定目标、ABI、环境摘要、profile、所选包源码、构建器和 Python 版本。生成目录为 `workspaces/navigation/<target>/<abi>/<build-key>/`，同一键单写者持锁。每次新键用独立目录，`--clean` 清理当前已认领键。编译、Catkin 安装和公共包装齐后才生成 `install.ready.json`。生成模式在已备齐 setuptools 和 wheel 的构建环境中离线安装公共包。正式部署仍须按实际目标核验依赖、安装物和运行证据。

| 目标 | 根包范围与状态 | 源码视图 | build / devel / install |
| --- | --- | --- | --- |
| `robot` | 显式选择驱动、建图、定位、导航、SCAN、安全、任务与平台壳包；只取真机依赖 | `WS/.profiles/robot/src` | `WS/.profiles/robot/` 下分别存放 |
| `m20` | 未实现硬件协议及 ROS 适配，计划和构建均拒绝；修改 profile 的 supported 字段也不能启用 | 不生成 | 不生成 |
| `x86_sim` | 公共算法 + 同级 P2 仿真仓（默认 `subprojects/simulation/ws/src`，`--extra-source` 可覆盖） | `WS/.profiles/x86_sim/src` | 保留 `WS/build`、`WS/devel`、`WS/install`，兼容现有仿真运行路径 |

`WS` 默认是本仓 `ws/`（2026-12-08 起已清退为不含源码的空目录，`plan` 在 `WS/src` 缺失时按「无过渡源码」继续），可用 `--workspace` 指定过渡工作区。上表使用未指定生成根时的过渡路径；正式构建须带 `--workspaces-root`，产物落在 `workspaces/navigation/<target>/<abi>/<build-key>/`。`--profiles` 默认使用 [profiles.json](profiles.json)。新增本地包或更换根包时同步维护配置名册，根包取包内 `<name>`。旧 launch 的未声明运行依赖仍按包逐项审查。

解析遵循 catkin 包边界：遇 `CATKIN_IGNORE` 排除整棵子树，发现包后停止向包内第三方目录递归；重复包名、所需本地包缺失或被忽略都会拒绝。闭包包含 build/build_export/buildtool/buildtool_export/exec/run/depend；test/doc 不参与，构建固定 `CATKIN_ENABLE_TESTING=OFF`。format 3 仅求值明确的 `$ROS_VERSION == 1/2`、`!=` 条件，固定 ROS1；其他条件和 group 依赖保守拒绝。不会用任意 `eval` 或宿主变量猜测。

robot/M20 路径拒绝仿真包（按包名/依赖判定，不再依赖 `95_simulation/` 目录前缀）、`training/`，并拒绝 Gazebo、MuJoCo 和已登记的训练依赖名称；传递依赖同样检查。另有一条 host-only 边界：`web/`、`scripts/console/`、`data/console/` 不得进入机器人 source view 或镜像上下文。`plan` 输出 `host_only` 策略，`prepare_view`/`build` 在生成视图落盘前做机器检查，`.dockerignore` 对 Docker 上下文同步排除；测试覆盖三项路径和 `robot`/`x86_sim` 的策略差异。外部 ROS/系统依赖单列为 `NOT_CHECKED`，本工具不解析 apt 的完整传递关系，也不检查驱动 SDK、设备 ABI 或执行安装。输出的 `rosdep_check_command` 是建议命令，只指向选中的生成视图路径，显式重复 `--dependency-types` 以排除 test/doc；运行它需要视图已生成。不得改成对全量 `WS/src` 的默认 rosdep 安装，再把仿真测试依赖带回机器人。

实际构建必须在目标机器或相应构建环境显式触发：

```bash
source /opt/ros/noetic/setup.bash
python3 -B scripts/build/target_workspace.py build --target robot --jobs 1
# 只清理身份正确的既有本目标产物并重新构建：
python3 -B scripts/build/target_workspace.py build --target robot --jobs 1 --clean
```

`--jobs` 默认 1，硬上限为 4：调用方传入大于 4 的值（如 `--jobs 8`）时，helper 在 stderr 打印警告并按 4 执行（`catkin_make` 的 build 与 install 两步都受此限）。生成模式下同一 `<workspaces-root>` 同一时刻只允许一个构建运行：helper 对 `<workspaces-root>/.build.lock` 持全局锁，不同 build-key 并发启动也会直接拒绝，不再叠加。

入口要求原生 Noetic setup 与 catkin_make 可用，`ROS_DISTRO=noetic`、`ROS_VERSION=1`；`CMAKE_PREFIX_PATH` 只能是 `/opt/ros/noetic`，`ROS_PACKAGE_PATH` 每项只能是该 underlay 的 `share` 或 `stacks`。须使用干净 shell；已 source 旧仿真/机器人工作区时明确拒绝。预检失败不生成 profile 或任何输出目录。入口不透传任意 CMake 参数，不清空 whitelist，不在真实 `WS/src` 初始化 catkin 或写 `CATKIN_IGNORE`。

生成视图只给选中的包建立指向真实源码的相对链接。Livox 上游以 `package_ROS1.xml` / `package_ROS2.xml` 区分版本，配置显式选择 ROS1 manifest。源包已有 `package.xml` 时核对其与 ROS1 件的字节；缺失时仅在生成视图建立目录壳，其他内容相对链接回原包。正式迁到目标根的包可用 `navigation/…` 路径登记其 manifest 选择。

每个 profile 有 `identity.json`，绑定目标、工作区、输出空间、根表、配置与 manifest 哈希。构建还检查 CMakeCache 的源码视图、devel/install 前缀及非空显式 whitelist，拒绝跨目标、旧全量缓存、软链输出或越界源码。配置或 manifest 变化需显式 `--clean`；它先核目标、工作区、路径和 ROS 身份，只清理本目标固定视图与三类产物，不删除原始源码。当 `BUILD`/`devel`/`install` 被挂成容器卷（即目录本身是挂载点）时，该目录节点无法被删除（`rmdir` 返回 `EBUSY`），`--clean` 只清空其内容并保留挂载点目录，不会清理到一半中断；判断顺序仍是先核身份再做第一次改动。无归属旧目录、身份错误或 profile 中有未知文件时拒绝自动清理，须先保留证据并单独迁移。

仿真选择 `livox_laser_simulation` 时，在同一隔离视图内先 configure，枚举并串行构建消息生成目标，再调用 catkin_make；任一步失败即停止。不靠修改上游 CMake 掩盖消息依赖问题。命令使用 [Noetic catkin_make 官方支持的接口](https://raw.githubusercontent.com/ros/catkin/noetic-devel/bin/catkin_make)：`-C`、`--source`、`--build`、`CATKIN_DEVEL_PREFIX` 和 `CMAKE_INSTALL_PREFIX`；rosdep 参数依据[官方实现](https://raw.githubusercontent.com/ros-infrastructure/rosdep/master/src/rosdep2/main.py)。

Docker 镜像构建与容器内重编通过 [build.sh](../../docker/build.sh) / [catkin_build.sh](../../docker/catkin_build.sh) 共用本 helper，固定显式 `x86_sim`；`--plan` 无 ROS 只读，`--clean` 仍只允许清理身份正确的本目标空间。构建子 shell 使用最小环境、固定系统 PATH 与 Noetic include，然后只 source Noetic；不继承旧 overlay 或编译器参数。依赖 SDK 使用系统默认路径与 ldconfig，未提供隐式自定义环境透传。

镜像 builder/runtime 都包含工具、配置和同路径源码视图；`.dockerignore` 保留两个工具目录、排除 WS 生成物。Compose 使用新的 x86 专属 build/devel/install/profile 卷，旧全量卷保留但不自动挂接，避免新身份文件误认旧产物。`PROFILE=core`、旧 `SLIM=1` 明确拒绝；使用方式和缓存边界见 [Docker 说明](../../docker/README.md)。

Lite3 原生目标与 SDK 验证以对应原生构建及运行证据为准。详见 [正式施工计划](../../note/计划书v9.1/施工计划.md)。
