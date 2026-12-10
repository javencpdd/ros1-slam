# P4 HDL 安装态装配旧视图混源修复（T-20261210-10，2026-12-10）

> 最新更新时间：2026-12-10。只修装配层旧视图混入；不启动 HDL 定位/gate 新设计。
> 结论一句话：**装配旧视图混源已修**（install-only 下四个 py 节点全部从安装树解析并在册：
> 9/9 节点、三工况 `cannot launch` 均为 0）；**HDL 发散未解决**（place `est_gt_offset`
> 31.544 m、`/v8/local/pose` 无流），三工况按原判据原样落盘（判定行与 rerun2 相同）。
> 本卡只回答「装配旧视图是否修好」，不回答「HDL 发散是否解决」。

## 0. 边界

- 未改 HDL 估计器/地图初值/gate/阈值/判据/scene/world；未改 `p4_regression.sh`/`p4_judge.py`。
- locloss 未跑：安装树缺 `hdl_gate`，按既有口径单独登记、不混算（同 T-20261208-12/T-44）。
- 驱动为容器内 `/tmp/hdl_p4c_driver.sh`（文件脚本，cmdline 不含被 pkill 的匹配串）；
  正文见 §6（P-302：`note/` 只记录命令文本，不落可执行代码）。

## 1. 根因（rerun2 登记的 out-of-scope 缺陷③）

- 容器命名卷仍带旧 ws 视图：`/opt/ros1-slam/ws/{devel,build,install,.profiles/x86_sim/src}`
  （宿主 `ws/` 为空，但容器内卷真实存在——本次实查 `ws/.profiles` 与 `ws/devel` 均为 yes）。
- 旧 `env.sh` 无条件 `source ws/devel/setup.bash` 并前置 `ws/.profiles/x86_sim/src`；
  overlay 的 `setup.bash` **覆盖** `ROS_PACKAGE_PATH` 后，install 前缀的 `share` 不再补回。
- ⇒ 安装树里只存在于 `install/lib/<pkg>/` 的四个 py 节点 roslaunch `cannot launch`
  ⇒ readiness `nodes=5`、`/v8/local/pose` 无流（rerun2 现场）。

## 2. 修复（两件，作用域内）

1. `tooling/far_overlay/env.sh`：新增 `FAR_INSTALL_PREFIX` install-only 分支——
   不 source `ws/devel`、不前置 `ws/.profiles/x86_sim/src`；按前缀剔除
   `ROS_PACKAGE_PATH`/`LD_LIBRARY_PATH`/`PYTHONPATH`/`CMAKE_PREFIX_PATH`/`GAZEBO_PLUGIN_PATH`
   里的 `/opt/ros1-slam/ws/` 一族；补回 `install/{share,lib,lib/python3/dist-packages}` 与
   `CMAKE_PREFIX_PATH=install`；`GAZEBO_PLUGIN_PATH` 钉 `install/lib` 在最前。
   无 install 标记时走原分支，默认开发态行为逐字节不变（§3 对照）。
2. `scripts/verify/p4_nav_hdl.sh`：`P4_WS_SETUP` 分支导出 `FAR_INSTALL_PREFIX=<install>`；
   开发态 `unset FAR_INSTALL_PREFIX`（缺省行为不变）。

## 3. 修复前后 env 快照（install 态 / 开发态）

实读环境：容器 `ros1-slam-sim`、代际 `8139fc47…`（identity `39cb9f21…`）`install`。

| 变量/读数 | pre（旧 env.sh） | post（新 env.sh） |
| --- | --- | --- |
| `ROS_PACKAGE_PATH` | `…/ws/.profiles/x86_sim/src:…/far_overlay/src:/opt/ros/noetic/share` | `<gen>/install/share:…/far_overlay/src:/opt/ros/noetic/share` |
| `rospack find lite3_global_planning` | 空（ResourceNotFound） | `<gen>/install/share/lite3_global_planning` |
| `rospack find lite3_local_planning` | 空 | `<gen>/install/share/lite3_local_planning` |
| `rospack find local_motion` | 空 | `<gen>/install/share/local_motion` |
| `find_node` 四 py（roslib，roslaunch 同法） | `ResourceNotFound` | 四件全部 `<gen>/install/lib/<pkg>/<script>` |
| `LD_LIBRARY_PATH` | `ws/devel/lib:overlay/devel/lib:/opt/ros/noetic/lib` | `<gen>/install/lib:overlay/devel/lib:/opt/ros/noetic/lib` |
| `PYTHONPATH` | `ws/devel/…:overlay/…:/opt/ros/noetic/…` | `<gen>/install/lib/python3/dist-packages:overlay/…:/opt/ros/noetic/…` |
| `CMAKE_PREFIX_PATH` | `ws/devel:overlay/devel:/opt/ros/noetic` | `<gen>/install:overlay/devel:/opt/ros/noetic` |
| `GAZEBO_PLUGIN_PATH` | `<gen>/install/lib:/opt/ros/noetic/lib`（未受旧视图影响） | 同左 |

- 文件：`env_pre_install.txt`、`env_post_install.txt`、`env_pre_dev.txt`、`env_post_dev.txt`。
- **开发态等价**：pre/post 两份快照的变量行 `diff` 为空（`DEV_EQUIV_IDENTICAL`，见两文件）。
- install 态 post 自检：`[far-env] ok: nav_platform / far_planner / livox_laser_simulation /
  HDL nodelet 库均可解析`（`env_post_install.txt` 首行；HDL .so dlopen WARN 为既有构建层缺陷，非本卡）。

## 4. 三工况复跑（rerun3）

### 4.1 入口与环境

- 代际/identity 同 §3；入口 `P4_WS_SETUP=<gen>/install/setup.bash HDL_INSTALL=1`，
  `EV_ROOT=<本目录>/rerun3/ev`。
- HDL 链：`roslaunch lite3_bringup mode_sim_hdl.launch map_name:=lite3`
  （`hdlchain.log`；NDT 4728 点、配准行持续输出）。
- 驱动 env：`env_driver_start.txt`；渲染 `render.json` 三例均 `{"ok": true, "digest": "243c640a…"}`
  （与 rerun2 同 digest，渲染入口未变）。
- 时序（`driver.log`，UTC）：start 08:51:45 → nav 08:59:28–09:01:03 → obstacle 09:01:03–09:02:37
  → cancel 09:02:37–09:04:10 → teardown 09:04:15。

### 4.2 装配（本卡核心读数）

| 工况 | v8_nodes | 四个原缺失节点 | `cannot launch` | NODE 检查 | 就绪唯一红 |
| --- | --- | --- | --- | --- | --- |
| nav | **9/9** | global/path_goal/local/mux3d 全部在册 | **0** | 9× ok=True | `/v8/local/pose` window=0 |
| obstacle | **9/9** | 同上 | **0** | 9× ok=True | 同上 |
| cancel | **9/9** | 同上 | **0** | 9× ok=True | 同上 |

- 节点全名：`/v8/3d/{carrier,global,loc,local,map,mux3d,path_goal,perception}`、`/v8/bt/bt`。
- 就绪表（三例同文）：`VERDICT FAIL nodes=9 topics=5`，仅 `TOPIC loc /v8/local/pose stream
  ok=False window=0（需≥5）`；其余 5 项（localization_ok/heartbeat、local status、bt status、
  map latched）全 ok。⇒ 装配层已就位，红在 **HDL 位姿流**（`/hdl_odom` 发散/无有效流），
  不是包解析/节点启动。
- 原始：`rerun3/ev/{nav,obstacle,cancel}_graph/graph.log`（逐例 0 条 cannot launch）、
  `readiness.json`、`scene/`（失败现场）。

### 4.3 原判据读数（place 与机器判定，未改阈值）

| 工况 | place `est_gt_offset` | p4_nav_hdl | 机器判定（`p4_judge`） |
| --- | --- | --- | --- |
| nav | **31.544 m**（限 0.15） | rc=9（编排未就绪） | **INVALID**（缺 `nav_arrival.json`） |
| obstacle | **9.999 m**（探针未配对哨兵） | rc=9 | **FAIL**（离线 A/A2/B/C/D **5/5 PASS**；在线=缺） |
| cancel | **9.999 m**（同上） | rc=9 | **INVALID**（缺 `cancel.json`） |

- 与 rerun2 对照：place `32.404/9.999/9.999` → 本轮 `31.544/9.999/9.999`（同型，HDL 发散读数随跑次变）；
  判定行**逐项相同**（rerun2 `obstacle.stdout` 亦为「2 障碍安全 FAIL … 在线=缺」）。
- 离线碰撞回归 5 场景逐项（`ev/obstacle.json`）：A `pass_rate_after 0.921 ≥ before 0.921`、
  A2 `blocked_before=True blocked_after=False`、B `smallest_passable 0.650 ≥ required 0.613`、
  C `extra_monotone=True failclosed=True`、D `open=True far=True`。
- `locloss` 未跑（缺 `hdl_gate`），不在本表混算。

### 4.4 HDL 链存活性复验（澄清 driver `ready=0`）

`hdl_odom_liveness.txt`（同一链、独立拉起后即刻复验）：

1. 旧检查法 `timeout 5 rostopic hz /hdl_odom | grep -c "average rate"` → **0**
   （SIGTERM 终止导致管道块缓冲丢失，属检查法假阴性——正控失败）。
2. `timeout 20 rostopic echo -n1 /hdl_odom` → 正常退出并给出真位姿
   （`frame_id: map / child_frame_id: base_link`、`seq=0`、x≈0.0786），rc=0。
3. `stdbuf -oL timeout 5 rostopic hz /hdl_odom` → `average rate: 9.852 / 9.867`。

- 与 rerun3 互证：nav place 读到 **31.544 m**（非 9.999 哨兵）⇒ 该窗内 `/hdl_odom` 有真实配对；
  `hdlchain.log` 配准行自起链持续输出。故 `driver.log` 的 `hdl_odom ready=0` 是检查法口径问题，
  **链在跑**；三工况的 INVALID/FAIL 来自 HDL 定位发散与 `/v8/local/pose` 无流，与本修复无关。

### 4.5 退净

`teardown.txt`：`four ports: none`、`no ros/gazebo procs`（driver 收尾）；
liveness 段收尾同口径复验见 `rerun3/liveness_teardown.txt`（`four ports: none` / `no ros/gazebo procs`）。

## 5. 判定

- **装配旧视图混源：已修**。证据链四件：修复前后 env 快照（§3）、四 py 节点 `find_node` 全解析到
  install/lib、三工况 `v8_nodes=9/9` 且 `cannot launch=0`、readiness 的失败项只剩 HDL 位姿流。
- **HDL 发散：未解决**（本卡不答；按执行要求未碰估计器/地图初值/gate）。
- 三工况按原判据原样落盘：nav/cancel INVALID、obstacle FAIL（离线 5/5 PASS、在线缺）；
  不写 PASS、不改判据、不把装配修复外推成行为通过。

## 6. 复现（容器内；驱动为 /tmp 文件脚本，命令文本如下）

```bash
GEN=/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b/install
export ROS_MASTER_URI=http://127.0.0.1:11313
source $GEN/setup.bash
export NAV_INSTALL_PREFIX=$GEN
export GAZEBO_PLUGIN_PATH="$GEN/lib:/opt/ros/noetic/lib"
setsid roslaunch lite3_bringup mode_sim_hdl.launch map_name:=lite3 > $EV/hdlchain.log 2>&1 &
# 存活性建议用：timeout 20 rostopic echo -n1 /hdl_odom（勿用 timeout+hz 判 ready）
for c in nav obstacle cancel; do
  P4_WS_SETUP=$GEN/setup.bash HDL_INSTALL=1 EV_ROOT=$EV/ev \
    bash /opt/ros1-slam/scripts/verify/p4_regression.sh $c > $EV/$c.stdout 2>&1
done
# 收尾：kill 会话组 + pkill mode_sim_hdl（仅文件脚本可用 -f；交互 shell 会自匹配）
```

## 7. 目录

```
env_pre_install.txt / env_post_install.txt   修复前后 install 态快照（路径解析 + find_node）
env_pre_dev.txt / env_post_dev.txt           开发态 pre/post（等价对照）
rerun3/driver.log                            三 case 起止、命令、时序
rerun3/env_driver_start.txt                  驱动侧 env 实读
rerun3/hdlchain.log                          HDL 链原始日志（NDT 配准持续输出）
rerun3/{nav,obstacle,cancel}.stdout          三工况完整 stdout（含 judge 汇总）
rerun3/teardown.txt                          退净（four ports none / no procs）
rerun3/hdl_odom_liveness.txt                 /hdl_odom 正反控（旧检查法 0 命中 vs 修正法 9.85 Hz）
rerun3/liveness_teardown.txt                 liveness 段收尾退净复验
rerun3/ev/{nav,obstacle,cancel}_graph/       graph.launch/log、plan/readiness/render.json、scene
rerun3/ev/{nav,obstacle,cancel}_setup.log    p4_nav_hdl 全程（[far-env]/[env] 行、就绪表）
rerun3/ev/obstacle.json                      离线碰撞回归 5 场景
```