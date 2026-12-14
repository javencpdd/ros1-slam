# 交接给 qoder · super_lio 构建拓扑修正 + 镜像重建

> 来源：2026-12-14 主理人侧**真编译**（lite3 全量 `-j4`）暴露，不是猜测。
> 空白提示：本卡不是"重构"，是两处拓扑补齐 + 一次镜像重建；判据全部可执行。

## 0. 为什么要开这张卡（读数）

qoder 在 `T-20261214-06` 完成后，主理人起临时容器跑了一次 lite3 全量构建：

```
build_rc=2
126 个目标 Built（fast_gicp / hdl_global_localization / plan_env / ndt_omp / gicp_kitti / faster_lio 消息全过）
唯一 error：super_lio/src/ros/ROSWrapper.cpp:3:10: fatal error: super_lio/CloudPose.h: No such file or directory
```

**第三方迁出没有破坏构建链**（这一环已证），但 `super_lio` 在**多包并行**下编不过。
根因是 `T-20261214-04` 导入时只验证了"单独 `catkin_make` 两个包（-j2）"，那是串行顺序，
把时序问题藏住了；单独编现在仍是 `rc=0`（已复验），塞进 32 包 `-j4` 才暴露。

**两处缺陷**（都在 `navigation/algorithms/mapping/super_lio/src/super_lio/`）：

| # | 文件 | 缺什么 | 后果 |
| --- | --- | --- | --- |
| 1 | `package.xml` | 无 `<build_depend>basic</build_depend>` / `<run_depend>basic</run_depend>`，而 `CMakeLists.txt:17-28` 有 `find_package(catkin COMPONENTS … basic …)` | catkin 不知道要排在 `basic` 之后 |
| 2 | `CMakeLists.txt` | `add_library(lio …)` 之后无 `add_dependencies(lio ${PROJECT_NAME}_generate_messages_cpp …)` | `lio` 的 `ROSWrapper.cpp` 早于消息生成编译，`CloudPose.h` 尚未产出 |

## 1. 授权与红线（先读这段再动手）

- 2026-12-14 起第三方包**允许为适配直接修改**（`note/09_跨工具协作契约.md` 红线 4 现文，
  原「原样复制、一字不改」已作废）⇒ 这两处**直接改，不走裁决、不申请例外**。
- 但改动必须留痕迹：包内 `PROVENANCE.md` 逐条登记「提交 SHA + 文件 + 原因」（见 §3）。
- 只改这两处。**不许**顺手改上游的 `static`/`const`、不许调参数默认值、不许动 `launch/config`。
- `super_lio` 下 `.gitattributes` 保住 `alias.h` 的 CRLF；你改的两个文件是 LF，不要整体重写行尾。

## 2. 精确改法（两处，各几行）

### 2.1 `src/super_lio/package.xml`

这是 format 1（`<package>` 无 `format` 属性），用 `build_depend`/`run_depend` 旧式标签。
在 `  <buildtool_depend>catkin</buildtool_depend>` **之后**插入两行：

```xml
  <build_depend>basic</build_depend>
  <run_depend>basic</run_depend>
```

### 2.2 `src/super_lio/CMakeLists.txt`

在 `add_library(lio ${LIO_LIB_SRC} ${LIO_LIB_HEADERS})` **之后**插入（含注释，注释是给下一个人看的）：

```cmake
# ★项目补丁（2026-12-14）★ 让 lio 等到消息生成与 basic 就绪后再编译。
# 上游为「单包手工 catkin_make」而写，未声明包级拓扑；进本项目多包并行工作区（-j4）
# 时，lio 会早于 super_lio_generate_messages_cpp ⇒ src/ros/ROSWrapper.cpp 找不到
# 生成的 super_lio/CloudPose.h（实测 fatal error）。单包 -j2 串行构建掩盖此问题。
add_dependencies(lio ${PROJECT_NAME}_generate_messages_cpp ${catkin_EXPORTED_TARGETS})
```

`${catkin_EXPORTED_TARGETS}` 已由第 17 行的 `find_package(catkin …)` 提供，不需要额外引用。

### 2.3 可选但不强求

`catkin_package(CATKIN_DEPENDS …)` 现文没有 `basic`。加上更完整，但 `basic` 不是 catkin 导出包
（`catkin_package()` 为空），加了没有实际收益，**本卡不动**。若你判断必须加，先说明理由再动。

## 3. `PROVENANCE.md` 必须同步（否则可复核性断掉）

`navigation/algorithms/mapping/super_lio/PROVENANCE.md` 现文有两处会因本次改动**失真**：

1. 文件头「目录内其余文件均与上游同字节（`diff -r` 零差异）」—— 改完不再成立。
2. §2 的逐件 sha256 表 —— 这两件的哈希会变。

要求：

- 表内这两行更新为新 sha，并加一列或脚注标「**已改**」。
- 补丁清单（现状为空）新增两条，格式照 `faster_lio/PROVENANCE.md` 的先例：
  「`<提交 SHA>`（T-2026xxxx-xx）：改了哪个文件、为什么」。
- 文件头那句改成「除 §2 标注『已改』的两件外，其余文件与上游同字节」。

**★不要在 `note/04_配置改动diff.md` 里给本批造新段★**：本批没有对应的批记录段，
塞一段没有批记录对表的会造 C5 新增，还会把 `docs --check` 的 `551≠537` 差距再拉大一条。
本批的偏离**只登记在 `PROVENANCE.md`**，04 保持不动（scope 里列它只是为了万一需要时不必再改卡）。

## 4. 重建镜像（本批唯一未验项）

镜像改动在 `T-20261214-06` 已落地（builder/runtime 双段 `COPY --from=thirdparty navigation …` + `ENV`），
但**从未真正重建过**。现状是：容器里 `navigation` 是 bind mount（新状态、无 vendored），
而 `/opt/ros1-slam/thirdparty` 不存在、`ROS1_SLAM_EXTERNAL_ROOTS` 为空 ⇒ **旧镜像当前编译不了**。

重建命令（★`--build-context` 不可省，缺了 builder 阶段会 `target root missing/ignored`★）：

```bash
cd /home/jack/ysc-code/ros1-slam
docker buildx build -f docker/Dockerfile -t ros1-slam:noetic-sim \
  --build-context thirdparty=/home/jack/ros1-slam-archive/third_party \
  --build-arg PROFILE=sim --build-arg WITH_RVIZ=1 .
```

**不要加 `# syntax=` 行**（`docker/Dockerfile:3` 明写会触发联网拉 frontend、离线卡死；
本机无 frontend 镜像，主理人已实测 named context 在内置 frontend 下可用）。

若构建跑不动，如实报"未验"并给出卡住的层，**不许**用 `rsync` 把第三方临时拷进上下文来"让它过"。

## 5. 验收判据（逐条给读数）

| # | 判据 | 期望 |
| --- | --- | --- |
| 1 | lite3 全量 `build --target lite3 --jobs 4` | **rc=0**，`devel/lib/super_lio/{super_lio_node,relocation_node}` 存在 |
| 2 | x86_sim 全量 `build --target x86_sim --jobs 4` | rc=0（若因 Gazebo 依赖不可用而未跑，须如实标"未验"并说明） |
| 3 | 镜像重建 | `docker buildx build …` 成功，新镜像 ID 记录在案 |
| 4 | 新镜像容器内路径 | `ls /opt/ros1-slam/thirdparty/navigation/vendored` 有 5 个分层目录；`echo $ROS1_SLAM_EXTERNAL_ROOTS` 非空 |
| 5 | 新镜像内 plan | lite3 = 32 包（vendored 12）、x86_sim = 45（vendored 16），rc=0 |
| 6 | `PROVENANCE.md` | 两件 sha 已更新并标"已改"；补丁清单两条含提交 SHA 与原因 |
| 7 | 既有测试不新增红 | `test_target_workspace` 44 OK、`test_extrinsics_repo` 9 OK、`test_third_party_coverage` 5 OK |
| 8 | 记忆 | `.workbuddy/memory/2026-12-14.md` 追加本节读数 |

基线已知红（**不得因本批增加**）：`lint` rc=5 断链 40、`docs --check` rc=9（04 段 551≠537）、
`registry` 3F+1E。`v_scan_relay_equiv` 与 `v_w3_terrain_design_contract` 两件 rc=1 属**陈旧判据**，
本卡不修（另卡）。

## 6. 临验姿势（已跑通，直接用）

容器名是 `ros1-slam-sim`（`ros1-slam-sim-viz` 已不存在）。
临时容器验法，★`unset` 那步不可省★，否则 `foreign/missing CMAKE_PREFIX_PATH overlay` 前置直接拒：

```bash
docker run --rm \
  -v /home/jack/ysc-code/ros1-slam/navigation:/opt/ros1-slam/navigation:ro \
  -v /home/jack/ysc-code/ros1-slam/scripts:/opt/ros1-slam/scripts:ro \
  -v /home/jack/ysc-code/ros1-slam/tooling:/opt/ros1-slam/tooling:ro \
  -v /home/jack/ysc-code/ros1-slam/subprojects:/opt/ros1-slam/subprojects:ro \
  -v /home/jack/ros1-slam-archive/third_party/navigation:/opt/ros1-slam/thirdparty/navigation:ro \
  -e ROS1_SLAM_EXTERNAL_ROOTS=/opt/ros1-slam/thirdparty/navigation \
  ros1-slam:noetic-sim bash -lc '
    unset CMAKE_PREFIX_PATH ROS_PACKAGE_PATH PYTHONPATH
    source /opt/ros/noetic/setup.bash
    cd /opt/ros1-slam && python3 -B scripts/build/target_workspace.py build --target lite3 --workspace /tmp/wsl --jobs 4'
```

单包快验（约 1 分钟，用来确认两处补丁生效而不必等全量）：

```bash
S=/opt/ros1-slam/navigation/algorithms/mapping/super_lio/src
mkdir -p /tmp/sl/src && ln -sf $S/basic /tmp/sl/src/basic && ln -sf $S/super_lio /tmp/sl/src/super_lio
cd /tmp/sl && catkin_make -DCATKIN_WHITELIST_PACKAGES="basic;super_lio" -j4
```

注意：单包 `-j4` 也可能因 `basic` 恰好先编完而不复现原错误 —— **判据只看全量 `-j4`**，
单包只作快速反馈。

## 7. 边界

- 不动 `super_lio_adapter`（尚未创建，另卡；本卡只让 `super_lio` 能编出来）。
- 不动 `launch/`、`config/` 里 8 套数据集参数。
- 不动 `profiles.json` 的 `roots`（`basic`/`super_lio` 已在 lite3 与 x86_sim 中）。
- 不动 `note/09` 与避坑指南（口径已定稿）。
- 不 push。

## 8. 回报格式

按 §5 八行表逐条给读数；另附两处补丁的 `git diff` 片段、`PROVENANCE.md` 改动摘要、
镜像 ID、全量构建的 `Built target` 计数（对齐 `126` 这个基线）与 `super_lio` 两个可执行文件的 `ls -l`。
未做到的项写「未验」并给原因。
