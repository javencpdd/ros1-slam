# R4-02 Visualization 切片 A（2026-12-07）

> 任务卡 `T-20261207-06` · 计划 `R4-02` 切片 A · 基线 `0f48166a` · 设计依据 [08 专项](../../../计划书v9.1/08_Visualization独立可视化系统架构.md)。
> 本件登记：`subprojects/visualization/` 骨架、三份既有资产迁入与等价转发、R4-01C 归档回放首个可运行交付、参数化连接探针实测。
> 证据目录：`evidence_replay/`（doctor.out、tests.out、replay_start.out、topics.txt、probe.out、replay_summary.json、layout_sha256.txt、session_processes.txt、detach.out、after_detach.txt）。

## 1. 前置核对

| 前置 | 证据 | 结论 |
|---|---|---|
| R3-06 | [R3-06 阶段收口登记](../00_v9.1_R3-06_阶段收口登记_2026-12-06/README.md)（G1–G10；G6 已 `84ed6cb6` 复核关闭） | 满足 |
| R1-05 | [R1-05 统一验证入口](../00_v9.1_R1-05_统一验证入口_2026-11-30.md)（L1 PASS `1a4a48c1`） | 满足 |
| OPN-06 | 施工计划：「Console/观察权限在 R4-02/03，对应远程/正式观察服务启用前」。本切片仅本地 loopback 只读观察与离线回放，**不启用**远程/正式观察服务（认证、资源预算未裁） | 未触发；远程入口保持关闭 |

## 2. 迁移映射（旧→新，旧入口保留等价转发）

| 旧入口 | 新位置 | 转发 |
|---|---|---|
| `docker/viz.sh` | `subprojects/visualization/launchers/viz.sh` | `docker/viz.sh` 薄转发 |
| `scripts/ops/gen_foxglove_layouts.py` | `subprojects/visualization/layouts/foxglove/gen_layouts.py`（新增 `--replay`） | 旧脚本 `runpy` 转发 |
| `scripts/verify/foxglove_ws_check.py` | `subprojects/visualization/connections/foxglove_ws_check.py`（新增 `--need-topics/--tf-chain/--min-data`） | 旧脚本 `runpy` 转发 |

行为变更（按专项 08 §2/§4）：`viz.sh` 移除隐式生产启动与第三方布局回落——缺 master 只提示不代起（`need_master`），缺 `rviz_sim_nav.rviz` 直接报错；`doctor` 只自检不起服务。

## 3. 回放交付（R4-01C 已归档数据）

- 输入：`../00_v9.1_R4-01C_M2_FAR闭环_2026-12-06/evidence_c4/cancel_r1/raw.jsonl.gz`，
  sha256 `3a822b79b9c72a3c655417c812c43ca88e7d1e90e4d8fb75534b9c4a586940f7`，13,716 条记录。
- 隔离域：master `http://127.0.0.1:11437`（`FORBIDDEN_PORTS` 拒绝 11311/11312/11313/11345/11537），rosbridge `127.0.0.1:19090`。
- 身份保留：状态/位姿/路径/任务话题原名 + **源时间戳**；命令/目标/取消/障碍输入镜像到 `/visualization/replay/...`；
  `/tf` 的 `map→base_link` 为 EST 派生 display-only；GT（`/sim/odom_gt`）独立图层且布局默认关闭；`/visualization/replay/status` 带 REPLAY 标记与源 sha256。
- 用户可见：任务身份（`/v8/bt/goal_task`，6 条）、EST 轨迹（`/v8/local/pose` 193 条 + 派生 TF）、规划输出（`/v8/3d/global/path` 37 条）、
  Safety 状态（`/v8/safety/status` 413 条、`stop_status`）、停稳过程（EST 停驻 + 命令镜像 `/visualization/replay/cmd_vel` 448 条 + stop_status）。
- 回放倍率：本次证据用 `--rate 2.0`（仅播放节奏；消息源时间戳不变、未平滑/插值）。全量 `13,716/13,716` 发布、0 话题零发布；源戳 4.537→27.437 s。

## 4. 实测读数（容器 `r4c-run`）

| 项 | 命令 | 读数 | 结论 |
|---|---|---|---|
| 单元测试 | `python3 subprojects/visualization/tests/test_replay_jsonl.py` | `OK 3 tests`（无 pytest 直跑；含空输入负控、gzip 输入、计数/时间戳断言） | PASS |
| doctor | `visualization.py doctor` | X:99、glxinfo/gzclient/rviz/roslaunch/roscore 全在；`production graphs started no` | PASS |
| 回放+连接探针 | `foxglove_ws_check.py ws://127.0.0.1:19090 --need-topics /v8/local/pose,/v8/bt/status,/v8/local/status,/v8/3d/global/path --tf-chain map:base_link` | HANDSHAKE OK；TOPICS n=29 关键集齐；DATA n=3；TF(local) OK；TF(ws) OK edges=1；**VERDICT PASS** | PASS |
| 观察隔离 | `rostopic list`（回放域） | 29 话题；**无 `/cmd_vel`**；含 `/visualization/replay/cmd_vel`、`cmd_vel_arb` 镜像 | PASS |
| 退净 | `visualization.py detach`；3 s 后 `ps` 复查 | 只停本会话 roscore/replayer/rosbridge；`after_detach.txt` 为空 | PASS |

注：`detach.out` 为加固前输出（`remaining` 因 SIGTERM 延迟未即时归零，3 s 后实测已清空）；`visualization.py detach` 已改为最多等待 5 s 再判定，后续复跑以新语义为准。

### 4.1 L1 复核与两处加固（绑定 `a93c899d`）

- 独立 L1 报告：`L1_REPORT_a93c899d.md`，**PASS**（范围 25 文件无越界、迁移等价、隔离护栏 11313 实测 exit 2、rate 6 独立复跑 13,716/13,716 + 探针 PASS、单测 3/3）。
- A1（已修）：布局生成器默认输出目录按新位置层数解析，实测无参运行写回仓库 `docker/foxglove/`，三份 sim 布局与提交版逐字节一致（无 diff）。
- A2（已修）：`pid_alive` 将 zombie 视为已退出；复跑 detach 实测 `remaining=[]`、`DETACH_RC=0`、会话文件删除。
| 布局 | `gen_layouts.py --replay` | 3 份 JSON；sha256 见 `layout_sha256.txt` | 产出 |

## 5. VIS-T 覆盖（本切片）

- VIS-T01（部分）：doctor 缺服务只提示、不启 roscore/gzserver/算法；回放会话 detach 只清自有进程。
- VIS-T07（部分）：同一 raw + 布局可复跑，源戳保留、源证据只读、无跨域发布（生产话题名不在回放域）。
- VIS-T02/T03/T05/T06/T08/T09：待后续切片（真实客户端导入导出、网关拒写负控、资源预算、兼容矩阵、交付边界）。
- 远程/正式观察（认证/授权/资源预算）待 **OPN-06** 裁定后另行实施，不在本切片宣称。

## 6. 未完成（后续切片）

- 真实 Foxglove/RViz 客户端导入导出与逐面板渲染（VIS-T03）、错误数据源识别（VIS-T02）、网关拒写与跨域负控（VIS-T05）、
  资源开销与断连退净矩阵（VIS-T06）、客户端/部署兼容（VIS-T08）、截图/视频交付边界（VIS-T09）；
- 观察端关闭后导航继续运行的联合验证（与运行器联调切片）；
- Gazebo 实联归 R4-06。
## 7. 切片 B：只读网关、真实 RViz 渲染与断连退净（T-20261207-07）

证据目录：`evidence_gateway/`。

| 项 | 命令/输入 | 读数 | 结论（判据） |
|---|---|---|---|
| 网关只读数据面 | `foxglove_ws_check.py ws://127.0.0.1:19096 --need-topics /v8/local/pose,/v8/bt/status,/v8/local/status,/v8/3d/global/path --tf-chain map:base_link` | HANDSHAKE OK；TOPICS n=27 关键集齐；DATA n=3；TF(local) OK；TF(ws) OK；**PASS** | VIS-T02 正控 PASS |
| 拒写负控 | `ws_write_attempt.py ws://127.0.0.1:19096`（advertise/publish/call_service/set_param/advertise_service/白名单外 subscribe） | 六项全 **REFUSED**，`disallowed-subscribe-data NONE`；服务端 `gateway.log` 6 条 `refused`（含 `/cmd_vel outside observation whitelist`）；**PASS** | VIS-T05 PASS |
| 错误数据源 | 空图 roscore 11445 + 网关 19097，probe 同域 | HANDSHAKE OK 但 `TOPICS n=2 m2_ok=False`、缺关键话题、DATA 0、TF FAIL；**VERDICT FAIL（RC=1）** | VIS-T02 负控 PASS（判负） |
| 真实客户端渲染 | RViz（ROS1 Noetic 实际版本）+ `layouts/rviz/replay.rviz`，Xvfb `:99`，`xwd|convert` | `rviz_replay.png`：fixed frame=map、Grid、`global_path`（黄线）、EST/base_link TF 轴、Displays 列表 `global_path/est_pose` 有数据；EOL 弹窗版留存 `rviz_replay_dialog.png`（`DISABLE_ROS1_EOL_WARNINGS=1` 后重拍干净版） | VIS-T03 部分 PASS（Path/TF/Pose；Raw/Plot 与 Foxglove 客户端实导未测） |
| 关闭客户端不影响源 | 渲染后 kill RViz，`after_client_close.txt` | roscore(11443) 与只读网关仍在，回放继续 | VIS-T06 部分 PASS |
| 退净 | `visualization.py detach`；`after_detach.txt` | `stopped=['roscore','gateway'] remaining=[]`；无残留进程 | VIS-T06 部分 PASS |

备注：
- 回放三轮均 `13,716/13,716` 发布（rate 3 主跑、rate 6 L1 复跑、rate 10 拒写短跑）；源 sha256 未变。
- 网关 `rosapi/topics` 经 master 图返回 27 条（rosbridge 29 条；关键集与类型均齐），探针判据按关键集，不以数量等价。
- 截图依赖容器安装 `x11-apps`+`imagemagick`（镜像原无，属本容器一次性增量；复跑需同装或改用其他抓屏）。`xwd.err` 为空。
- Foxglove 浏览器客户端导入导出与 Raw/Plot 逐面板仍待后续切片；远程/正式观察待 OPN-06。
- 独立 L1 报告：`L1_REPORT_dae3048e.md`，**PASS**（21 文件范围、网关静态性质、rate 6 正控、空图负控、截图实看、证据复算全过）。记名异常：A1 白名单 `/tf_static` 类型竞态误计拒绝（已修：有界重试 + 无类型记 `no_type` 信息事件，复跑 6 拒绝 + 1 信息、双探针 PASS）；A2 探针须先导出 `ROS_MASTER_URI`（原 L1 两次挂死即此因，README 已注明）；A3 高倍率空窗时序（README 已注明建议 rate 2~3）。

## 8. 切片 C：观察端开关与正式导航联调（T-20261207-08）

证据目录：`evidence_joint/`（脚本 `subprojects/visualization/tests/joint_observer_check.sh`）。正式产物同 build key `eb60a068…`，normal 工况全流程单跑。

| 项 | 读数 | 判定 |
|---|---|---|
| 运动中途附着 | `attach_motion.json`：`moving=true`，位移 0.107 m，pose (5.094, 2.440)；目标已下发（mission 2，goal.json ok） | 附着时机成立 |
| 生产图只读探针 | `probe_prod.out`：HANDSHAKE OK；**TOPICS n=121 m2_ok=True**；DATA n=3；TF(local) OK；TF(ws) OK **edges=7**；**VERDICT PASS** | VIS-T02 正控（真实图）PASS |
| 观察关闭 | kill 网关后 `gateway_after_close.txt` 0 字节；`nodes_attached` 含 `/visualization_readonly_gateway`，关闭后不在场 | VIS-T06 退净 PASS |
| 前后图一致 | `topics_before_attach` vs `topics_after_close`：**121=121，diff RC=0**；节点差异仅运行器自身的 `/m2_wait_arrival_*`（附着前尚未启动、属正常到达流程），无观察残留 | 观察零副作用 |
| 关闭后任务完成 | `result.json`：`ok=true`；gt_terminal_le_tol=true；**gt_final (3.8968, 2.4502)，GT 距离 0.0032 m ≤0.15**；stopped_last_1s=true（1 s 位移 0）；gt_v_zero=true；cmd_zero=true（末 cmd 0）；cmd_only_active=true（outside_active=0） | 到达与停稳 PASS |
| 运行器整体 | `runner_rc.txt` 见目录；`arrival.json` 在案 | 结束正常 |

备注：本切片观察端为只读网关（与切片 B 同一实现，含类型竞态修复）；联调不引入任何观察侧发布/授权/参数写。远程/正式观察仍待 OPN-06。

## 9. 切片 D：观察开销与 TF 树负控（T-20261207-09）

证据目录：`evidence_d/`。工具：`connections/tf_tree_check.py`、`connections/tf_inject.py`、`tests/observe_overhead.py`。

### 9.1 TF 客户端实收校验（VIS-T04）

| 场景 | 命令 | 读数 | 判定 |
|---|---|---|---|
| 正控（回放域） | `tf_tree_check.py --chain map:base_link --seconds 5` | edge_count=1；chain_reachable=true；multi_parent={}；cycles=[]；stale=[]；**verdict PASS** | PASS |
| 负控（注入第二父帧） | 同图并发 `tf_inject.py --child base_link --parent map_bad --rate 4` 后重跑 | **multi_parent={base_link:[map,map_bad]}**；verdict FAIL（RC=1） | 判负成立 |

校验器按客户端方式订阅 `/tf`+`/tf_static`，检查所请求链的可达、双父、环路与动态超龄；注入器仅用于隔离测试图。

### 9.2 观察开销（VIS-T06，隔离回放域）

`observe_overhead.py` 四相位（无客户端 → 1 客户端 → 2 客户端 → 断连后），回放 rate 1.2，相位 6 s（另存 4 s 首测 `overhead/overhead_phase4s.json`）：

| 相位 | CPU%（容器整体，噪声±2） | 网络 KB/s | 观察侧 RSS（roscore/replayer/gateway） |
|---|---|---|---|
| base | 5.68 | 14.0 | 41.6 / 65.5 / 55.9 MB |
| 1 客户端 | 4.11 | 58.9 | 41.6 / 65.6 / 57.0 MB |
| 2 客户端 | 8.82 | 56.0 | 41.6 / 65.6 / 57.2 MB |
| 断连后 | 4.34 | 0.1 | 41.6 / 65.6 / 57.2 MB |

- 客户端交付：1 客户端 6 s 内 pose 28 / safety 124；2 客户端 pose 30 / safety 69 / path 6（订阅时点不同，量级一致）。
- 结论口径：观测经网关引入的稳定开销约 +1.3 MB RSS（网关自身 55.9→57.2 MB）、两客户端 ~56–59 KB/s WS 流量；断连后网络回落到 ~0；replayer/roscore RSS 不变。
- 局限：CPU% 为容器整体读数、受宿主负载影响，不作精确归因；未测 GPU/RTF/传感器频率（回放域无 Gazebo 与物理步进），未做真机/生产图开销测量（不在本卡范围）。

## 10. 切片 E：回放控制与坏输入（T-20261207-10，VIS-T07）

证据目录：`evidence_e/`（`control_result.json`、`control_stdout.json`、`logs/`）。工具：`replay_jsonl.py` 新增 `--expect-sha256`、`/visualization/replay/command` 与 `/visualization/replay/control_status`；`tests/replay_control_check.py` 端到端。

| 检查 | 读数 | 判定 |
|---|---|---|
| 坏 sha256 | `--expect-sha256 deadbeef` → exit 2，输出“sha256 不符…拒绝回放”，未初始化 ROS | 判负 |
| 正确 sha256 | 同摘要 dry-run → exit 0，`sha_ok=true` | 判正 |
| 暂停前有数据 | 暂停前 4 帧 pose | 防空窗 |
| 暂停期间零数据 | 命令后 2 s 窗口内 pose **0** | 判正 |
| 续放恢复 | 续放后 1.2 s 窗口 pose 7 | 判正 |
| 倍率生效 | `rate=3.0` 后摘要 `rate=3.0` | 判正 |
| seek 清屏 | seek 后首个 Path 消息 **n=0**（清空旧路径），随后 n=2 | 判正 |
| seek 续播 | 从源时间 22.0 s 起，最后 pose 源戳 **24.639 ≥22.0** | 判正 |
| 控制记录 | 摘要 `controls=[pause,resume,rate,seek]` | 判正 |

结论：11/11 全过（RC=0）。seek 语义为**源时间戳**（未带戳记录按前向填充定位），暂停期间虚拟时钟不前进，倍率切换即时生效；清屏事件与源时间恢复均可从证据复算。

## 11. 切片 F：取消身份清屏与 TF 环路/超龄负控（T-20261207-11，VIS-T04 余项）

证据目录：`evidence_f/`（`identity_result.json`、`identity_stdout.json` 与三个子场景日志）。工具变更：回放遇 `/v8/local/cancel_ack` 时发布空 Path（清屏）并广播 `identity_clear`；`tf_inject --mode loop` 注入 2-环；`tf_tree_check` 环路检测改为全图 DFS。

| 场景 | 读数 | 判定 |
|---|---|---|
| 取消 ACK 清屏 | 客户端在 mirror `cancel_ack` 后 **0.0 s** 收到空 Path（n=0），路径序列 `[2,2,2,0,2,2,...]` | PASS |
| 环路注入负控 | `base_link<->map_bad` 2-环：verdict **FAIL**，`cycles=["map_bad"]`，multi_parent 同时可见 | 判负成立 |
| 停止发布超龄负控 | rate 8 回放结束后继续观察：verdict **FAIL**，`stale=[{edge:[map,base_link], age_s:10.5}]`（阈值 4 s） | 判负成立 |
| 汇总 | `identity_result.json ok=true` | 3/3 |

语义说明：清屏事件按源记录中的取消 ACK 触发，与任务身份/代次变化对应；环路与超龄负控均在隔离回放域注入，不写生产图。剩余 T04 项：robot model 标记（需 Robots 模型资源接入，属后续切片）。

## 12. 切片 G：正式联调内观察开销与截图交付清单（T-20261207-12，VIS-T06 生产侧/T09）

证据：`evidence_g/`（三相位 JSON+stdout、双客户端探针、正常到达判决、`screenshot_manifest.json`）；首轮（采样器导入缺陷，导航 ok dist 0.0399）保留于 `evidence_g_attempt1/`。

| 相位（rate 1/采样 4 s） | CPU%（容器） | RTF | pose/ cmd/ GT/ lidar Hz | 导航侧 RSS | 观察侧 RSS |
|---|---|---|---|---|---|
| 附着前（运动中） | 17.62 | 0.453 | 4.5 / 8.99 / 22.73 / 4.5 | 5639.6 MB | 127.3 MB |
| 附着中（网关+2 客户端+采样器） | 17.81 | 0.448 | 4.5 / 8.99 / 22.73 / 4.5 | 5617.8 MB | 186.2 MB |
| 关闭后 | 18.39 | 0.446 | 3.25 / 8.99 / 22.48 / 4.25 | 3201.5 MB（LIO/建图退出中） | 129.3 MB |

- 附着判据：载具移动 0.136 m 时挂载；两个客户端探针均 PASS（TF ws edges=7）。
- 到达与停稳：`result.json ok=true`，GT 距离 0.0025 m ≤0.15，`stopped_last_1s`、`cmd_zero` 均 true——观察开关未改变正式判据。
- 观察代价：导航侧 RSS/关键话题速率/RTF 在附着窗口内无可见变化（±2% 内）；观察侧 +~59 MB，关闭后回落。
- 局限：CPU 为容器整体读数（宿主负载噪声）；未测 GPU 与重载布局渲染；RTF 为 /clock 差分。
- T09：`screenshot_manifest.json` 记录图像/源/布局 sha256、回放倍率、GT/EST/命令域标注与显示损失（无点云、非正式证据）。

## 13. 切片 H：协议负控与布局完整性自检（T-20261207-13，VIS-T01/T08，T03 结构护栏）

证据：`evidence_h/`。工具：`tests/layout_check.py`（离线结构校验，非客户端导入证明）、`connections/ws_protocol_negative.py`。

| 项 | 读数 | 判定 |
|---|---|---|
| 离线 doctor（无 ROS_MASTER_URI） | 全项自检 + `production graphs started no` | PASS（VIS-T01） |
| 布局正样本（回放 3 份，`--replay`） | `ok=true`：顶层键精确、面板类型前缀合法、树引用存在、话题在回放名册、GT 默认隐藏 | PASS |
| 布局正样本（sim 3 份，生产名册） | `ok=true` | PASS |
| 布局负样本 ×3 | 额外顶层键 / GT 可见 / 未知面板前缀 → 均 `ok=false`（RC=1） | 判负成立 |
| 协议负控（活网关） | 非 JSON、未知 op、Foxglove-WS 风格 hello → 均 error status；随后 rosapi 仍可查询（网关存活） | PASS |
| 关闭端口 | 连接 19199 快速失败（fast_fail=True） | PASS（VIS-T08） |

说明：布局校验只证明导出结构与绑定名册一致，**不替代**真实 Foxglove 浏览器导入导出（T03 仍列为受限项）；协议负控在隔离回放域执行。

## 14. 切片 I：生产中机器人模型渲染（T-20261207-14，VIS-T04 模型/身份收口）

证据：`evidence_i/`（`rviz_production_model.png`、`robot_description_head.txt`、`robot_description_params.txt`、`result.json`、`probe_prod.out`）。

| 项 | 读数 | 判定 |
|---|---|---|
| 生产 /robot_description | 参数存在（URDF XML 头 ~200 B），`rosparam list` 命中 1 项 | 客户端可读取 |
| RViz RobotModel 实渲 | `Displays` 中 `robot` 启用；画面可见灰色连杆环绕 base_link（map 帧），与 `global_path`、EST 轴、TF 同屏 | PASS |
| 观察内联调 | 运动中附着，probe PASS；关闭观察后 normal 判决 `ok=true`，GT 0.0126 m ≤0.15、停稳、末 cmd 0 | PASS |

说明：模型与 TF 权威仍属 Robots/Localization；本切片仅只读渲染生产 `robot_description` 与 TF，不写参数、不补生产 TF。
