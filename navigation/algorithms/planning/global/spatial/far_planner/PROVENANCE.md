# FAR Planner 来源与依赖登记（2026-11-25；2026-12-16 内迁）

> 2026-12-16（T-20261216-05）：`far_planner` 与 `visibility_graph_msg` 已从独立 overlay
> (`tooling/far_overlay/`) 内迁至 `navigation/algorithms/planning/global/spatial/`，纳入 target
> 构建闭包；不再依赖仓外 overlay 环境。相对上游固定 SHA，除下述本地适配提交外未改源码；
> 本次仅给 `far_planner/CMakeLists.txt` 增加 `config/` 安装（保证安装态 `far_stack.launch`
> 的 `$(find far_planner)/config/default.yaml` 可解析），并在 `global_far/package.xml` 增加
> `far_planner` 运行依赖。

## 1. 上游与版本锁定（2026-11-25 补齐）

| 项 | 值 |
| --- | --- |
| 上游 | `MichaelFYang/far_planner`，分支 `melodic-noetic` |
| 完整 SHA | **`2799b6964c141cacd1c32a14b19bc7abffbe0e52`**（2025-03-31，作者 Ji Zhang） |
| 获取方式 | `curl codeload.github.com/MichaelFYang/far_planner/tar.gz/2799b696…`，解包后按包收入 |
| 内容指纹 | `src/` 42 件：`f57ad057a39876fbd8035e3d8074376f1bd9dd509bbfc023395e92cd0f814c0e` |
| 许可证 | `BSD`（`far_planner/package.xml` 的 `<license>`） |
| 版权 | `Copyright (C) 2021 Fan Yang - All rights reserved`（`src/*.cpp` 头注）；维护者 `Fan Yang <fanyang2@alumni.cmu.edu>` |
| ★许可文件缺失如实登记★ | 上游仓库**没有 LICENSE 文件**（根目录只有 `.gitignore`/`img`/`README.md`/`src`）；许可声明仅见于 `package.xml` 与源码头注。本仓不代拟许可证全文 |

### 1.1 源码指纹验证（可复跑）

```bash
curl -sSL https://codeload.github.com/MichaelFYang/far_planner/tar.gz/2799b6964c141cacd1c32a14b19bc7abffbe0e52 -o /tmp/up.tar.gz
tar -xzf /tmp/up.tar.gz -C /tmp && cd /tmp/far_planner-2799b6964c141cacd1c32a14b19bc7abffbe0e52
# 与 git 历史 tooling/far_overlay/src/<pkg>（现 navigation/.../spatial/<pkg>）逐文件 sha256 对表
```

实测结果（2026-11-25）：`far_planner` **38/38 件字节相同**、`visibility_graph_msg` **4/4 件字节相同**，
无「仅上游」、无「仅本地」——即仓内副本与固定 SHA 的上游**逐字节一致**。

### 1.2 上游还有哪些包（本 overlay 未收，理由）

上游 `src/` 下共 6 个包：`far_planner`、`visibility_graph_msg`、`boundary_handler`、`graph_decoder`、
`goalpoint_rviz_plugin`、`teleop_rviz_plugin`。本 overlay 只收前两个：
`far_planner/package.xml` 的依赖里没有后四个（后四个是可视化/遥控/边界处理的配套件），
`far_stack.launch` 也不起它们。**未收 ≠ 遗漏**，是按依赖闭合裁剪。

## 2. 包与依赖

| 包 | 作用 | 依赖（取自 package.xml） |
| --- | --- | --- |
| `far_planner` | 3D 全局后端（可见图） | roscpp／std_msgs／sensor_msgs／visibility_graph_msg／pcl_ros |
| `visibility_graph_msg` | 可见图消息 | std_msgs／geometry_msgs |

★更正一处口径★：任务书写的是 "far_planner + far_planner_msgs"，但**上游没有 `far_planner_msgs`
这个包**（`find` 零命中，`package.xml` 里也没有该依赖）；真正的消息依赖是 `visibility_graph_msg`。

## 3. 构建（2026-12-16 起：随 target 构建闭包，旧 overlay 步骤仅作历史）

```bash
# 现行：由 target_workspace.py 统一构建 x86_sim / robot 闭包（profiles 已登记 local_packages）
python3 -B scripts/build/target_workspace.py plan --target x86_sim
# 旧 overlay（已迁移停用）：bash tooling/far_overlay/build.sh
```

旧 overlay 的 `--extend`/环境补回说明保留在 git 历史；内迁后由构建器生成隔离视图与安装前缀，
不再需要仓外 overlay 路径。产物归 `workspaces/navigation/<target>/<abi>/<build_key>/`。

## 4. 装配读数（2026-11-25 历史 overlay 实测，保留作沿革）

```bash
# 历史 overlay 步骤（已迁移停用）；现行从 target 安装前缀 source setup.bash
source /opt/ros/noetic/setup.bash
source <generation>/install/setup.bash
roscore -p 11399 & roslaunch global_far far_stack.launch
```

| 项 | 读数 |
| --- | --- |
| 构建 | `catkin_make` rc=0，`devel/lib/far_planner/far_planner` 1.19 MB，error 计数 0 |
| 节点 | `/far_planner`、`/nav_global_far` 均起 |
| 订阅面 | `/odom_world`(Odometry)、`/goal_point`(PointStamped)、`/scan_cloud`(PointCloud2) 等，与 far_stack.launch 头注的六话题契约一致 |
| 日志 | `**************** STATIC ENV PLANNING ****************` ⇒ 地形/可见图初始化进入规划态 |

## 5. 运行期环境接缝（历史 overlay 记录，2026-12-16 后由 target 构建器统一环境取代）

旧 overlay 的 `setup.bash` 会覆盖路径（症状见 git 历史）；现行构建闭包安装后由
`<generation>/install/setup.bash` 统一提供 `far_planner` 与 `visibility_graph_msg`，
不再手写 overlay 路径追加。旧命令保留在本文件 git 历史供追溯。

## 6. P2 验收结论（2026-11-25 实测）

环境：`roscore` + `roslaunch gazebo_sim m1_gazebo.launch`（点云 10 Hz、TF map→base_link 通）
+ 渲染后的 `graph_3d_gazebo_far.yaml`（14 节点全起，含 `/far_planner`）。

| 检查项 | 判定 | 读数／证据 |
| --- | --- | --- |
| 包可用性＋装配接线 | **PASS** | `/far_planner`、`/nav_global_far` 均起；FAR 订阅 `/odom_world`／`/goal_point`／`/scan_cloud` |
| FAR 规划在动 | **PASS** | 日志：`Adding Goal to V-Graph`、`Path Search Time: 0.187ms`、`global vertices: 35` |
| 有效路径 | **PASS** | 探针 path 事件 `{"n": 2, "end_x": 1.0, "end_y": 0.0}`：两点契约、终点＝FAR 航点 |
| 取消 | **PASS** | `cancel_sent=1`、`cancel_ack=1` |
| 运动（非零速度） | **INVALID** | `/nav/local/cmd_vel_3d` 的 twist 恒为 0；mux 状态 `reason=track`、`hold=false` ⇒ **不是 mux 挡的**，是 local 本身输出零；探针 `nonzero_cmd_samples=0` |
| BT 到达 | **INVALID** | 车未动，无位移可言（依附上一行） |
| 障碍安全（运动中） | **INVALID** | 无运动，安全行为不可观测 |
| 定位失效停止 | **INVALID** | 运行中栈退出（`/clock` 中断），未能取得失效前后对照 |

★不据上表声称 FAR 具备 3D 导航能力★：只证明「包可用、接线对、图在规划、路径两点有效、取消闭环」。
运动与到达的阻断点在 `local` 侧（输出恒零），与本 overlay 无关，属 v8 local_native 侧待查项。

## 本地适配提交（已核对当前源码差异）

- `7befe73e` / `48e6a3c7` / `57b42a7b`：FAR 原生请求身份（`/far/goal_task` → `/far/waypoint_tagged`，
  JSON `request_id/gen/point/stamp`）、取消/到达兼容与 `header.seq` 身份修复；用于 v9 WaypointStream
  任务身份闸门。详细边界见仓库 `note/04_配置改动diff.md` 与 FAR 相关测试。
- 2026-12-16 `T-20261216-05`：目录内迁 + `config/` 安装；其余上游文件保持原字节。
