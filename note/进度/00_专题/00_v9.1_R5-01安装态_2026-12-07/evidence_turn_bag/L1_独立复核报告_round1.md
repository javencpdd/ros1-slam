# T-20261209-04 独立 L1 复核报告（仿真 Stage A 转向原始 bag 采集）

- 复核人：独立 L1 复核单元（独立 session，未参与 T-20261209-04 施工，未认领施工权）
- 时间：2026-12-09
- 被审提交：**`8faa5557c1371c54bc548bcd874b92cd6a181c5b`**（短 `8faa5557`，2026-12-09T02:30:13+08:00，父 `7740ebfb`）；后续 `f09c284ccffe061e387897c41cdb59147d75ff93`（短 `f09c284c`）仅新增两处 `code_ref.txt`（绑定 8faa5557），不改变被审内容
- 依据：卡片 `.ai/tasks/T-20261209-04.md`、规划 `.ai/PLAN_SIM_BAG_FOR_CROSS_LIO_2026-12-09.md`、坑位预检 `.ai/pitfall/T-20261209-04.json`；证据 `evidence_turn_bag/`；工装 `scripts/verify/lio_turn_bag_hook.sh`、`lio_turn_bag_run.sh`、`lio_turn_bag_check.py`，复用 `lio_turn_capture.py`、`lio_t57_plane_diag.sh`
- 约束：只读复核（git／python／容器内离线 rosbag 复读）；未重跑仿真、未重建代际、未改任何代码/证据/生产文件、未 `git add/commit/push`；本报告为本轮唯一仓内写入（新建）

## 1. 结论 — PASS

6 条验收全部通过，无阻断项。bag 实体与 sha256、转向窗覆盖、同轮绑定、发散复现、边界与退净均独立复核成立；README 有 3 处文字范围不精确（非阻断，见 §6）。**可作为 T-20261209-04 的 L1 收口，绑定 `8faa5557c1371c54bc548bcd874b92cd6a181c5b`。**

## 2. 六条验收

| # | 验收项 | 结论 | 独立证据 |
|---|---|---|---|
| 1 | bag 原始文件＋sha256＋rosbag info 落 evidence，话题/帧数/时长齐全 | **PASS** | `turn_raw.bag` 74,666,536 B；文件 sha256＝`ac5d3403fe01dace1097b00863a3330f5c57fbb7c8eb1c34fea09d344d4d8fec`，与 `.sha256` 边车、`run_meta.json`、`roslogs/data_sha256.txt` 四处一致；`rosbag_info.txt`：30.7 s（精确 30.744）、42,325 条、9 话题、6 类型、83 chunks；容器内 `rosbag` 独立复读 42,325 条、start 15.769／end 46.513、9 话题逐项在册（见 §3.1） |
| 2 | 同轮 jsonl 抽取保留，meta 记同一 run_id/代际/时间戳 | **PASS** | `run_meta.json` 与 `meta.json` 的 run_id/代际/起止时间逐字段一致：run_id=run1、generation=`b4dec08e…`、started 2026-12-08T18:26:15Z／ended 18:28:37Z，与 console L1 启动行、exitbase 18:26:16、bag 录制起 18:27:11.25Z、capture phase 窗 18:27:10–18:28:08Z 全落同窗；`capture/{imu,cloud_time,gt,odom,cmd}.jsonl` 五类齐全且行数＝meta counts；phase 走完 pre→out→turn→back→post（见 §3.3） |
| 3 | 转向窗各必需话题覆盖完整、无 >0.5 s 断流 | **PASS** | 独立复算 25–40 s 与 20–45 s 两口径条数与最大间隔全部 ≤0.2058 s；全 bag 口径同样 ≤0.206 s；`/tf` 每条消息恰 1 个 transform（transforms[0] 即全部）；`/tf_static` 3 条 latched、`/cmd_vel` 无 header 仅验存在且到包间隔 ≤0.042 s；必需话题无降级（见 §3.2） |
| 4 | 本轮 Stage A 复现发散（回环误差与 A④ 同量级 FAIL），证明 bag 有效 | **PASS** | console L41 `SMOKE_LIO lio_loop=112.216 gt_loop=0.730 lio_gt_delta=111.486 samples=250`；L44 A③ 0.730＞0.5 FAIL；L47 A④ 0.1463≥1% FAIL；L74 `SUMMARY marks pass=9 fail=2`、L76 `M2 SMOKE: FAIL`；与 T-52～T-58 同族 console 读数 13.761–150.826 m（T-58 56.370）同量级；未写“已解决”，A④ 未当稳定门（见 §3.4） |
| 5 | 不改 launch/world/判据/阈值/生产配置/安装代际，Gazebo 仅在授权窗内 | **PASS** | `git show 8faa5557 --stat` 41 件＝38 件 evidence＋3 件 `scripts/verify`，无 launch/world/install/vendored/note04/判据阈值；install 代际仍 `b4dec08e…`（identity sha256 `d8280a87…`、`libfaster_lio.so` `a4cb2e11…` 实物复算一致）；console exitbase 前零进程/零端口、exitclean 后零残留（见 §4） |
| 6 | 退净记录；独立 L1 PASS；只 commit 不 push | **PASS** | `exitclean.txt` HITS 零命中、PORTS none、`rosnode list` master 不可达；console L71–73 三判 PASS；roslogs 归档 gazebo/mapping/stageA/exitbase/exitclean；本报告即独立 L1；`main` 领先 `origin/main` 28 个提交，`8faa5557` 不是 `origin/main` 祖先＝未 push（见 §4.3） |

注：`capture/meta.json` 本身只记 wall/phase/counts，不含 run_id/代际字段；同轮绑定由 `run1/meta.json`＋`run_meta.json` 承载，卡片 #2 由二者满足。

## 3. 独立复算

方法：容器 `ros1-slam-sim`（本跑所用同一 sim 容器）内 source `/opt/ros/noetic`，用 `rosbag` 只读重读取证；脚本经 stdin 执行，不落盘、不起 master、不启动任何节点。复算不引用 `bag_check*.json` 中间值。

### 3.1 bag 实体

| 项 | 提交值 | 独立复算 | 判定 |
|---|---|---|---|
| 文件大小 | 74,666,536 B | 74,666,536 B | 一致 |
| sha256 | `ac5d3403…` | 文件／边车／run_meta／data_sha256 四处均 `ac5d3403fe01dace1097b00863a3330f5c57fbb7c8eb1c34fea09d344d4d8fec` | 一致 |
| 时长/起止 | 30.744／15.77–46.51 | `get_start_time=15.769000`、`get_end_time=46.513000`、差 30.744000 | 一致 |
| 总条数 | 42,325 | `get_message_count=42325`；逐话题求和亦 42,325 | 一致 |
| 话题/类型 | 九话题、六类型 | 见 §3.2 表；类型六种（Twist/Odometry/Clock/Imu/PointCloud2/TFMessage） | 一致 |
| 提交内实物 | blob `396fecca…` | `git rev-parse 8faa5557:<bag>`＝`git hash-object <bag>`＝`396fecca677f2c25cfe9b4dd67d4a5145e2c842c` | 一致 |

### 3.2 覆盖复算（header stamp，仿真时间）

| 话题 | 总条数 | 25–40 s 条数 | 25–40 s 最大间隔 | 20–45 s 条数 | 20–45 s 最大间隔 | ≤0.5 s |
|---|---:|---:|---:|---:|---:|---|
| `/rslidar_points` | 303 | 147 | 0.203 | 247 | 0.203 | PASS |
| `/livox/imu` | 6,149 | 3,001 | 0.005 | 5,001 | 0.005 | PASS |
| `/sim/odom_gt` | 1,537 | 751 | 0.020 | 1,251 | 0.020 | PASS |
| `/Odometry` | 302 | 147 | 0.2058 | 247 | 0.2058 | PASS |
| `/tf` | 1,839 | 898 | 0.020 | 1,498 | 0.020 | PASS |
| `/tf_static` | 3 | —（latched） | — | —（latched） | — | 存在性 PASS |
| `/cloud_registered` | 302 | 147 | 0.2058 | 247 | 0.2058 | PASS |
| `/clock` | 30,748 | 15,001 | 0.001 | 25,001 | 0.001 | PASS |
| `/cmd_vel` | 1,142 | —（无 header） | — | —（无 header） | — | 存在性 PASS |

- 与 `bag_check_turn.json`／`bag_check.json` 逐值一致；全 bag 口径最大间隔：cloud 0.203、imu 0.005、gt 0.020、Odometry 0.206、tf 0.020、clock 0.001、cloud_registered 0.206 s，无 >0.5 s 断流。
- `/tf`：1839 条消息每条恰含 1 个 transform（直方图 {1: 1839}），故 `transforms[0].header.stamp` 取到的就是该消息唯一时间戳；另以“每消息最小 stamp”复算同为 898 条／0.020 s，结论不变。两条连接分别来自 `/gazebo` 与 `/faster_lio_online`，均有覆盖。
- `/tf_static`：3 条 latched，header 0.0/0.062，内容为 `base_link→rslidar`、`base_link→TORSO`、`map→camera_init`、`map→odom`；其仅验存在的理由成立（latched 一拍，不可能也不需要在窗内按间隔覆盖）——注意它并非“无 header”，简报中“二者无常规 header”只对 `/cmd_vel` 字面成立。
- `/cmd_vel`：1,142 条 geometry_msgs/Twist 全无 header（逐条核对 no_header=1142）；独立按到包时间复算，25–40 s 内 680 条、最大间隔 0.042 s，20–45 s 内 945 条、最大间隔 0.042 s，比“仅验存在”更强。
- 检查器没有把必需话题降级：`/cloud_registered`（规划必需之一、README 称辅助）在 `lio_turn_bag_check.py` 中仍按断流口径校验（GAP_TOPICS 含之）；仅 `/tf_static`（latched）与 `/cmd_vel`（无 header）为存在性判定，理由成立。

### 3.3 同轮绑定与计数差

- 时间链：console L1 `[bag-run] gen=b4dec08e… run=run1 … start=2026-12-08T18:26:15Z` → exitbase 18:26:16 → capture 首条 imu 18:27:10.81（phase out 18:27:10.84）→ rosbag 订阅 18:27:10.95–10.98、录制行 18:27:11.25 → smoke 相位 out→turn→back→post（capture phase_log 末条 post＝18:28:08.94）→ console exitclean 18:28:29 → run 结束 18:28:37Z → `exitclean.txt` 复核 18:29:23Z。全部落在 `run_meta`/`meta.json` 的 18:26:15–18:28:37Z 窗内。
- jsonl：`imu 6187／cloud_time 305／gt 1546／odom 304／cmd 1151` 行，与 `capture/meta.json` counts 逐项相等；cmd phase 分布 out 455／turn 259／back 436／post 1，phase_log `pre→out→turn→back→post` 完整。
- 与 bag 计数差：imu 38、cloud 2、gt 9、odom 2、cmd 9。差异全部来自起停先后，可逐流对上：capture 首帧比 bag 首帧早 imu 0.19 s（15.58 vs 15.77）、cloud 0.205 s（15.487 vs 15.692）、gt 0.18 s（15.6 vs 15.78）、odom 0.202 s（15.5699 vs 15.772），末端首尾 stamp 逐流相等（imu 46.51、cloud 46.289、gt 46.5、odom 46.252）；38≈0.19 s×200 Hz。因此“起停先后”解释成立，但 README “差 2–11 条”的数值区间不含 imu 38（非阻断，见 §6）。
- 接收回执：bag 内 `/cmd_vel` 到包时间 15.789–40.964，capture cmd 首墙钟 18:27:10.836，符合 capture 先订阅、rosbag 后订阅的起跑差。

### 3.4 发散复现与同族量级

- 同轮 console 逐字：L41 `SMOKE_LIO lio_loop=112.216 gt_loop=0.730 lio_gt_delta=111.486 samples=250`；L42 `drift=0.730 … fly_ratio=0.1463 rtf_motion=0.437`；L44 `[FAIL] A③(M2-4): 漂移 0.730 >0.5`；L47 `[FAIL] A④: 飞点 0.1463 ≥1%`；L74 `SUMMARY marks pass=9 fail=2`；L76 `M2 SMOKE: FAIL`。A③ 为 GT 回环口径、A④ 为飞点率口径，README 均未把 A③ 冒充 LIO 读数（LIO 主证另列 `lio_loop=112.216`）。
- 同族对照（本目录 console／矩阵可检索）：T-52 `94.851`、T-55 `54.195`、T-56 `53.115`、T-57 A/B `13.761/17.595/29.833/23.343/67.204/150.826`、T-58 `56.370`；evidence 内 console 读数范围 **13.761–150.826 m**。112.216 与 A④ 14.63% 均落在同族 FAIL 量级，足以证明本轮是发散轮、bag 有效。
- 未越界表述：README §6 明示跨算法回放对照在仓外、判据不用 A④，本卡只产出 bag；全文无“已解决／已修复／跨算法结论”。

## 4. 边界、代际与退净

### 4.1 改动面

- `8faa5557` 变更 41 件：`note/进度/…/evidence_turn_bag/` 38 件（README＋run1 全量证据）＋`scripts/verify/` 3 件（hook 15 行、run 71 行、check 76 行），共 +22832；无 launch/world/install/vendored/`note/04`/判据阈值改动，`git show --name-only` 对禁止路径零命中。
- `f09c284c` 仅新增 `evidence_turn_bag/code_ref.txt` 与 `run1/code_ref.txt` 两件（内容相同）。
- 工作区除既存未暂存 `evidence_scan_obs/run8_diag/scan.log`（会话开始快照即 M，不在两提交内）外干净；证据目录属主/权限 `jack:jack 664/775`（x86 无 `ros1-slam` 账户，按 P-303 边界满足组可读）。
- 运行期仅用 `/tmp` 诊断副本（m2_smoke_t57 等 4 件由 console FP sha 固定），生产源件三 sha `7c1e4211/857075f8/590427f5` 与仓内实物同；`PLANE_THR=0.10` 与 update probe/state dump/cloud probe 均沿用 T-58 诊断链，非生产阈值变更。

### 4.2 代际与 Gazebo 授权窗

- `run_meta.generation`／`meta.json`／console `MODE=install prefix` 均为 `b4dec08e…`；本机 install 实物复算 `identity.json` sha256＝`d8280a87b9362fa13cca250c…`、`install/lib/libfaster_lio.so`＝`a4cb2e112cd04d42950ad070…`，与 README 首行及矩阵 §18 的 T-58 代际绑定一致 ⇒ 未重建、未改代际。
- Gazebo 独占窗：exitbase（18:26:16）进程/PIDS 空、四端口 TCP=0/UDP=0；console `stageA world=m1_world(default)`；exitclean（18:28:29）零残留；当前容器复查同样零 `gzserver/faster_lio/rosbag/roscore` 进程、四端口零监听、master 不可达。

### 4.3 退净与提交面

- `exitclean.txt`：HITS 空、PORTS none、`ERROR: Unable to communicate with master!`；console L71–73 三判 PASS（端口计数面/身份面/进程面）；`roslogs/` 归档 gazeboA/mappingA/stageA/exitbase/exitclean.A 与 sha 清单。
- 提交只本地：`git branch -vv` → `main f09c284c [origin/main: 领先 28]`；`git merge-base --is-ancestor 8faa5557 origin/main` = NOT-PUSHED；`origin/main` 停在 `efbedacc`。
- code_ref：简报称 6 个 blob，实测 `code_ref.txt` 为 6 行＝1 行注释＋5 个 blob；5/5 与 `git rev-parse 8faa5557:<path>` 全等——hook `0ebb31e3…`、run `a76bdd57…`、check `9f531879…`、capture `8add9bca…`、diag `9585332c…`；README §5 列出的工装恰为这 5 件，无缺件，属简报计数口径差（非阻断）。

## 5. 坑位抽查与命令摘录

按 `note/09` 对 `.ai/pitfall/T-20261209-04.json` 抽查 applicable 项：P-201（真实跑数 vs rosbag info：逐话题求和 42325 一致）、P-207（latched `/tf_static` 不用 wait_for_message：仅存在性＋内容核对）、P-208（阳性对照：console L21 探针敏感度自检 PASS）、P-214（A④ 不作稳定门：README §6 明示跨算法不用 A④）、P-303（落盘属主/mode：jack:jack 664/775）、P-308（不改 vendored：diff 零命中）。

```bash
git rev-parse 8faa5557                      # 8faa5557c1371c54bc548bcd874b92cd6a181c5b
git show 8faa5557 --stat                    # 41 件：evidence 38 + scripts/verify 3
git show --name-only --format= 8faa5557 | grep -E 'launch|world|install|vendored|note/04|subprojects'  # 无输出
sha256sum turn_raw.bag; cat turn_raw.bag.sha256
docker exec -u ros1-slam ros1-slam-sim bash -lc 'source /opt/ros/noetic/setup.bash && rosbag info <bag>'
docker exec -i -u ros1-slam ros1-slam-sim bash -lc 'source /opt/ros/noetic/setup.bash && python3 -'  # 独立 recount
git rev-parse 8faa5557:scripts/verify/lio_turn_bag_{hook.sh,run.sh,check.py}  # blobs 5/5 命中
git branch -vv; git rev-list --count origin/main..main   # 领先 28
git merge-base --is-ancestor 8faa5557 origin/main         # 非祖先 => 未 push
stat -c '%U:%G %a %n' evidence_turn_bag/run1/turn_raw.bag # jack:jack 664
docker exec -u ros1-slam ros1-slam-sim bash -lc 'ps -eo pid,user,args | grep -E "gzserver|faster_lio|rosbag record|roscore"; ss -ltnp | grep -E ":(11311|11312|11313|11345)"'  # 零残留/零端口
```

## 6. 残余风险与非阻断观察

1. **README §3“与 bag 计数差 2–11 条”不精确**：实际 imu 38、cloud 2、gt 9、odom 2、cmd 9；起停先后机制成立且可逐流复算（首帧差 0.18–0.24 s，末端 stamp 相等），建议改为“差 2–38 条（imu 38 最大）”。
2. **README §0“量级 17–225 m”不精确**：T-52～T-58 自身 console 读数实际为 13.761–150.826 m；225/120/179 属 T-50 B 组（矩阵 §10），不在本组。112.216 仍落在同族量级，结论不受影响；建议改为“13.8–150.8 m”。
3. **README §1 把 `/cloud_registered` 归入“相位/回放辅助”**：规划 §3 将其列为“至少”必需话题，检查器也按断流口径校验（147 帧/0.2058 s）；仅措辞与规划不一致，无覆盖影响。
4. **`roslogs/data_sha256.txt` 自条目为 sha256(空文件)**（`e3b0c442…`）：其余 14 条（console/bag/run_meta/bag_check×2/rosbag_info/capture.meta/exitbase/exitclean.A/gazeboA/mappingA/pcd before/after/stageA）已逐件复算一致；建议下次生成时剔除自引用行或重算。
5. **退净三判 PASS 行只在 `console.out` L71–73**；`roslogs/exitclean.A.txt` 为 9 行原始采集（零命中、端口零），未含裁决行。证据链由 raw＋console 共同支撑，建议后续把完整裁决输出一并归档。
6. **`capture/meta.json` 不含 run_id/代际**（同轮绑定由 `run_meta.json`/`meta.json` 承担）；验收 #2 已满足，建议下一采集件在 capture meta 内直接带 run_id。
7. **时间基准**：bag 与消息头均为仿真时间（`/clock` 15.766–46.513）；回放必须 `--clock` 且 `use_sim_time=true`，README 已显著标注。首帧 `/rslidar_points` header 15.692 早于 bag 起点 15.769（到包滞后所致），不影响窗内覆盖。
8. **bag 以 71.2 MB 二进制入库**属卡面要求（原始消息流）；code_ref 为 5 个 blob（6 行含注释）而非简报“6 个”，5/5 命中、无缺件。