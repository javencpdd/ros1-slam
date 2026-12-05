# R3-06G 证据 · NDT 监测包按正式名 ndt_odom_monitor 迁入定位域

> 2026-12-06 CST。任务卡 T-20261206-01；基线 `00fb3bd3`（R3-06F 第三轮 L1 PASS 后的 docs 提交）。
> 协作面：`ws/src/90_platform/v8_ndt_odom` → `navigation/algorithms/localization/ndt_odom_monitor`，
> 包名 `v8_ndt_odom` → `ndt_odom_monitor`；可执行名 `ndt_odom_node`／`ndt_score_probe` 与接口不变。

## 1. 目标与范围

- 按 v9.1 正式命名把定位域 NDT 监测包落入 `navigation/algorithms/localization/`，同步
  Catkin／Target Builder／消费者与文档；x86_sim、lite3 两目标重建并在无源码环境
  以安装代际真实运行。
- 非目标：不改变 monitor-only 授权边界，不把 NDT 升级为连续定位后端；不改
  `faster_lio`、`hdl_localization`、`ndt_omp` 等第三方原件；不重标定外参与门值。

## 2. 迁移与更名

- 8 件源码以 `git mv` 迁入新目录；旧路径已删除。`ndt_score_probe.cpp` 迁移前后
  逐字节相同（见 `r306g_source_sha256.txt`）。
- 命名替换面：`package.xml <name>`、CMake `project()`、C++ 命名空间与头文件路径
  `<ndt_odom_monitor/pose_history.h>`、`ros::init` 节点名、日志前缀 `[ndt_odom_monitor]`、
  开发探针默认二进制路径。除这些命名行外无实现体改动（`git diff -U0` 逐行核对）。
- 来源与原始 sha256 表保留原样（来源根 `/home/jack/temp/ndt_priv/src/v8_ndt_odom/`，
  项目自研代码，第三方 `ndt_omp` 未改）。
- 构建面：`tooling/build/profiles.json` 三处（local_packages 与 x86_sim／lite3 roots）
  改为 `ndt_odom_monitor`。`target_workspace.py plan` 两目标：
  x86_sim roots=32／packages=44，lite3 roots=22／packages=31，新包路径均解析到
  `navigation/algorithms/localization/ndt_odom_monitor`，旧名 0 命中
  （`r306g_plan_x86_sim.json`、`r306g_plan_lite3.json`）。
- 消费面同步：A6 探针 `rosrun ndt_odom_monitor ndt_odom_node`；nav_platform README 与
  adapters README 的相对链接改指新路径；`MIGRATION_READINESS.md` 对历史闭包名加
  「R3-06G 后更名」注；`SENSOR_ODOMETRY_INVENTORY.md` 路径更新；`ws/README.md` 两行更新。
- 旧名字面残留仅历史语境（来源表、迁移注、历史测量记录），见
  `r306g_old_name_grep.txt`；无活动运行指令引用旧包名。

## 3. 构建与代际

两目标以同一 builder 镜像（environment `3ea6015f…`）与环境重建；首轮容器在后台
包装被中断后仍自行完成（`install.ready.json` 落盘），随后补跑增量构建以留完整
`BUILD_RC=0` 日志。

| 目标 | build_key | identity.json sha256 | install.ready.json sha256 | roots/packages |
| --- | --- | --- | --- | --- |
| x86_sim | `92f2195f…` | `eb38df88…` | `8ce8d8dd…` | 32/44 |
| lite3 | `7dd90555…` | `140f32a2…` | `b524f4ab…` | 22/31 |

公共指纹：builder `b2f42a4b…`、environment `3ea6015f…`、profiles `e017853b…`
（名称改动后的 profiles 指纹）；package_sources x86_sim `3ffa6145…`、lite3 `ed5273bb…`
（全文见 `r306g_generation_sha256.txt`）。两目标最终增量构建 rc=0
（`r306g_build_lite3_rc.txt`、`r306g_build_x86_sim_rc.txt`，install.ready 落盘
00:23:49／00:25:30）。构建日志：`r306g_build_x86_sim_final.log`、
`r306g_build_lite3_final.log`（首轮后台包装被中断但容器自行完成的首跑日志为
`r306g_build_x86_sim.log`、`r306g_build_lite3.log`，仅作过程留档）。
两代安装树 `install/lib/ndt_odom_monitor/{ndt_odom_node,ndt_score_probe}` 在位且可执行；
`install/share/ndt_odom_monitor/package.xml` 与代际 `src/ndt_odom_monitor/package.xml`
包名均为 `ndt_odom_monitor`，代际 `src` 无旧名目录，安装树路径级旧名 0 命中
（`r306g_install_tree_check.txt`）。

## 4. 安装态无源码真实运行

容器仅只读挂载代际目录，并把 `/opt/ros1-slam/ws`、`/opt/ros1-slam/navigation`
以空目录遮蔽；探针脚本不入仓（规则⑨），日志留档：

- x86_sim（`r306g_install_probe_x86_sim.log`，`PROBE_RC=0`）：`SOURCE_TREE_PRESENT=NO`、
  `NAV_TREE_PRESENT=NO`；`rospack find ndt_odom_monitor` 指向该代际
  `install/share/ndt_odom_monitor`；`rospack find v8_ndt_odom` 不可见；
  `rosrun ndt_odom_monitor ndt_odom_node` 以 1681 点小地图启动，私有话题
  `~odom/~score/~debug/~healthy/~relocalized/~initialpose` 全部出现；
  `~reset` 服务调用成功；真实点云发布后收到 `~healthy`、`~score` 消息。
- lite3（`r306g_install_probe_lite3.log`，`PROBE_RC=0`）：同一组判据与读数，模块与
  可执行均解析到 lite3 代际 `install/`。

## 5. 门禁与回归

- `GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → 成员 11 行、
  `SYN rc=0`（88 件）、`PYST rc=0`（70 件）（`r306g_gate_syn_pyst.log`）。
- `verification run mapping` → `PASS=9 FAIL=0 actual=9 expected=9`、`verdict=PASS`
  （`r306g_mapping_9sets.log`）。
- 独立变换测试（不依赖 ROS/NDT）：编译运行 `history_test.cpp` →
  五项断言的 JSON 输出、rc=0（`r306g_history_test.log`）。
- A6 重定位实跑探针本轮未执行：依赖 Gazebo/BBS 活传感链，属目标环境实验面；
  本卡只同步其 `rosrun` 包名，未把该实验计为已复验。

## 6. 备注

- 用户目标中「v8_ndt_odom → ndt_odom_monitor 落入定位域」在本卡闭合成
  「源码迁移＋构建接入＋安装态运行」；定位域现有纯 Python 包
  `navigation_localization` 与新 catkin 包 `ndt_odom_monitor` 并存，职责不重叠。
- 本卡作用域白名单外未改动；`note/` 未新增可执行代码。
- L1 复核：第三轮 `l1-r306g-r3`（session `7c7af548…`）对 `6f0d4a16` 总评 **PASS**、0 阻断，
  D1–D10 为非阻断记录；首轮/次轮 FAIL 报告保持未跟踪；报告随本 `docs(verify)` 提交入库。
