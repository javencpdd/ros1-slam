# super_lio 构建拓扑修正与镜像重建（T-20261214-07，2026-12-15）

> 主理人真编译暴露：lite3 全量 -j4 下 super_lio 编不过（CloudPose.h 不存在）。本卡两处拓扑补齐
> （直接改第三方，按 note/09 红线 4 现文允许）＋PROVENANCE 登记＋镜像重建。

## 0. 结论

- **lite3 全量 -j4 rc=0**（214 targets、0 error；`devel/lib/super_lio/{super_lio_node,relocation_node}` 在位）。
- **x86_sim 全量 -j4 rc=0**（311 targets、0 error；两可执行在位；镜像 builder 阶段同源码再编一遍：
  544 个 Built target、0 error）。
- **镜像重建成功**：`docker buildx build --build-context thirdparty=…`，新镜像 ID
  `a1a86ddd199a`（iid `sha256:a1a86ddd199a7e386ab435230f7cb0b2e3aead6ed79435886b1d56f27bc421c3`）。
- 镜像内：`ROS1_SLAM_EXTERNAL_ROOTS=/opt/ros1-slam/thirdparty/navigation`；vendored 五层目录在位；
  `plan lite3=32（vendored 12）/ x86_sim=45（vendored 16）`，均 rc=0。
- PROVENANCE：两件 sha 更新并标「已改」，补丁清单两条（含提交 `1ba452dd` 与原因）。
- 既有测试不新增红：target_workspace 44 / extrinsics 9 / coverage 5，全 OK。

## 1. 两处拓扑补丁（1ba452dd）

- `src/super_lio/package.xml`：`<build_depend>basic</build_depend>` / `<run_depend>basic</run_depend>`。
- `src/super_lio/CMakeLists.txt`：`add_library(lio …)` 后
  `add_dependencies(lio ${PROJECT_NAME}_generate_messages_cpp ${catkin_EXPORTED_TARGETS})`。
- PROVENANCE（90da4c10）：表内两行新 sha（`ec8051f9…`/`8e008452…`）＋脚注「已改」；补丁清单两条；
  头句改为「除 §2 标注『已改』的两件外，其余与上游同字节」。表仍可 `sha256sum -c` 复算（67/67 OK）。

## 2. 镜像重建（本批唯一未验项的收口）

前置障碍与处置（均已在 Dockerfile/脚本内留痕）：

| # | 障碍 | 处置 | 提交 |
| --- | --- | --- | --- |
| 1 | Docker Hub 不可达（daemon 代理不生效） | 经 7897 客户端 curl 拉 base→docker-archive→`docker load`；层序数值排序、token 逐层刷新、断点续传 | —（宿主操作，日志 `pull_base*.log`） |
| 2 | 默认 base `ros:noetic-ros-base-focal` 缺 tf_conversions 等 234 包 | 按 `docker/.env` 用本地 `fishros2/ros:noetic-desktop-full`（`ROS_BASE_IMAGE/ROS_BASE_TAG`） | —（build 参数） |
| 3 | 官方/鱼香 Ubuntu 源经代理慢且 502 | Dockerfile 第 0 步把 archive/security 主机切 USTC（直连 200，仅换主机名） | 25ab9304 |
| 4 | `catkin_build.sh` 的 `env -i` 剥掉 `ROS1_SLAM_EXTERNAL_ROOTS` | `docker/build.sh` 显式透传 | 79b6647e |
| 5 | `livox_laser_simulation/scan_mode` → `data/third_party_profiles` 断链 | builder COPY 该数据子目录、runtime 继承 | abf5e0ef |
| 6 | runtime 缺 `subprojects/simulation/ws/src` ⇒ 镜像内 x86 plan 缺包 | runtime 从 builder 继承 subprojects | eec143c6 |

构建命令（实跑）：

```bash
docker buildx build -f docker/Dockerfile -t ros1-slam:noetic-sim \
  --build-context thirdparty=/home/jack/ros1-slam-archive/third_party \
  --build-arg ROS_BASE_IMAGE=fishros2/ros --build-arg ROS_BASE_TAG=noetic-desktop-full \
  --build-arg PROFILE=sim --build-arg WITH_RVIZ=1 \
  --build-arg HTTP_PROXY= --build-arg HTTPS_PROXY= \
  --build-arg http_proxy= --build-arg https_proxy= .
```

（不加 `# syntax=` 行；未使用 rsync 把仓外树拷进上下文。）

- base 拉取口径（N1）：宿主 `127.0.0.1:7897` 客户端 curl→docker-archive→`docker load`；
  日志未在正文打印代理 URL，方法与 digest 见 `pull_method.txt`。最终构建实际使用
  `fishros2/ros:noetic-desktop-full`（见上表 #2）。
- rosdep 网络 ERROR（N2）：`image_build*.log` 的 `rosdep update` 段有 raw.githubusercontent 不可达 ERROR，
  该步为 `rosdep init || true && rosdep update || true`，不参与 catkin 构建；构建成功读数不受影响。

## 3. 验收表（§5 八行）

| # | 判据 | 读数 |
| --- | --- | --- |
| 1 | lite3 全量 -j4 | **rc=0**；214 targets/0 error；两可执行 `ls -l` 见 `superlio_build.txt` |
| 2 | x86_sim 全量 -j4 | **rc=0**；311 targets/0 error；两可执行见 `superlio_build_x86.txt`；镜像 builder 同源码再编 544 targets/0 error |
| 3 | 镜像重建 | **成功**；ID `a1a86ddd199a`（iid 见 §0） |
| 4 | 镜像内路径 | 五层目录＋README；`ROS1_SLAM_EXTERNAL_ROOTS=/opt/ros1-slam/thirdparty/navigation` |
| 5 | 镜像内 plan | lite3 32/12 rc=0；x86_sim 45/16 rc=0（`image_acceptance2.txt`） |
| 6 | PROVENANCE | 两件 sha 更新+「已改」；两条补丁（提交 `1ba452dd`+原因）；表 67/67 复算 OK |
| 7 | 既有测试 | 44/9/5 全 OK（`build_acceptance.txt`） |
| 8 | 记忆 | `.workbuddy/memory/2026-12-14.md` 已追加 |

## 4. 基线红（未增加）

lint rc=5/断链 40；docs rc=9（04 段 551≠537）；registry 3F+1E；
`v_scan_relay_equiv`/`v_w3_terrain_design_contract` rc=1 陈旧判据（另卡）。

## 5. 额外自主项与理由

1. **切 USTC Ubuntu 源**（25ab9304）：官方 base 或代理路线在本机不可持续（28 分钟 502）；
   Dockerfile 原有「修源」步骤只处理 ROS 源，补同型处理并把理由写进注释。
2. **build.sh 透传外部根**（79b6647e）：镜像 ENV 被 `env -i` 剥掉，plan 回落宿主路径 exit 2。
3. **COPY data/third_party_profiles / subprojects**（abf5e0ef/eec143c6）：当前仓布局的两条真实依赖，
   不拷则 builder 后处理报断链、runtime 内 x86 plan 缺包。
4. **经 7897 拉 base**：daemon 代理不生效（auth EOF），containerd 无权限；客户端 curl+docker load
   不改变镜像语义（层字节来自 registry，config digest `607ca0f0…`；load 后本地 ID `b0cc97538850`）。
5. **/tmp 4GB tmpfs 满**：按确认清理本卡临时构建工作区并迁移拉取工作区到 `/home`（证据日志已先落 note）。
