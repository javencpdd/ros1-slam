# L1 独立复核报告（T-20261210-15，qoder-L1 独立子会话）

- 被审卡/提交：T-20261210-15 / 36474a61c9927015ae4a8073e4c0035584fabd9e（12 位 36474a61c992；后续 b41b49c4 仅 code_ref 元数据）
- 复核日期：2026-12-10；方式：只读 + 抽核源值；未跑仿真（未启 Gazebo/链）；未 commit、未 push。
- 复核开始时 `git status --porcelain` 为空；`git rev-list --count origin/main..main` = 21。
- 容器 /tmp 仅做只读抽取（cat 驱动脚本、diff launch 副本；`roslaunch --dump-params` 只解析 launch 不起节点）。

## 逐项结果表

| # | 验收项 | 结果 | 结论摘要 |
| --- | --- | --- | --- |
| 1 | 基线复现 | **PASS** | echo -n1 存活 ok=1；hz 10.319/10.231；ab init 6.6639 → max 572.9（时间线 6.35→568.6 指数发散）；官方 place 21.158 m、window=0；链日志 `initial pose received!!` ×2 |
| 2 | 单变量纪律 | **FAIL**（阻断 N1；非阻断 N2/N7） | E1/E6/E8 成立；**E2/E3 的 invert 变量未实际生效**（nodelet 参数为 False，两跑实为 use_imu=true 重复）；E4/E5/E7 的 /tmp 内层 launch 同改两个参数；生产零改动与 /tmp 纪律成立 |
| 3 | 预锁定门判定 | **PASS** | place 7.367/7.370/7.367 全 >0.15；readiness VERDICT PASS ×3（window 25/25/24）；nav FAIL / obstacle FAIL（离线 5/5 PASS、在线 FAIL）/ cancel PASS；2.69、0.22（可复算 0.220）、0.6727 冻结均与原件一致；「门未过 ⇒ 不宣称修复」与数据一致 |
| 4 | 工具改动默认零行为 | **PASS** | 3 文件 5 hunk 逐一审：est_gt_ab_probe 默认 0/0（输出加 gt_shift）；p4_regression 透传未设=0；p4_nav_hdl 仅 HDL_INSTALL=1 跳过 HDL 清理；bash -n ×2、python compile 均过；默认路径旧读数不变 |
| 5 | 停手条款/范围/卫生 | **PASS** | READING §5「需主理人另裁；本卡不施工生产」在场；36474a61 仅 3 scripts/verify + 169 证据件（无生产 launch/yaml/world/map/源码）；status 空、未推 21；docs rc=9 仅既有「04 段数 548≠537」；lint rc=5 与父同（断链 40/戳 23/空件 0），孤儿 +1（READING）；code_ref 三段 blob sha 全部复算一致 |

## 验收 1（基线复现）抽核

- `baseline_driver.log`：`hdl_odom_echo_ok=1 waited=4s`（rostopic echo -n1 判活）；`average rate: 10.319 / 10.231`（stdbuf hz 读数）。
- 判死方式核查：驱动脚本（容器 /tmp/hdlfix_baseline.sh，只读抽取）先以 `timeout 20 rostopic echo -n1 /hdl_odom` 循环置 ok，再以 `stdbuf -oL timeout 6 rostopic hz /hdl_odom | grep "average rate" | tail -2` **仅记录速率行**；未用 timeout+hz|grep 判死（见 N6 措辞建议）。
- `baseline_ab.json`：init_err.dxy=6.6639；err_timeline sim 7 s 6.35 → sim 27 s 568.6；err_max_dxy=572.9069；final est=(-532.4,-211.6) 对 gt≈(0,0)。
- `baseline_nav.stdout`：`[place] est_gt_offset=21.158 m (限 0.15 m)`、`/v8/local/pose ... window=0（需≥5）`、`VERDICT FAIL nodes=9 topics=5`、机器判定四项 INVALID（缺 nav_arrival 等）——定位前置未过导致。
- `baseline_hdlchain.log` 第 138/999 行两处 `initial pose received!!`；链内安装路径为 `8139fc478657…` 代际（最终代际 8139fc47…）。
- 说明：卡面「复现约 31.5 m」是 T-14 归档的 rerun3 读数（31.544）；本轮 21.158 属同型指数发散（幅值随采样时相不可重复），判定要素（发散、window=0、链活）齐备（N5）。

## 验收 2（单变量纪律）抽核

- 生产零改动（提交级）：`git show --stat 36474a61` = 172 文件 = 3 个 scripts/verify + 169 个证据件（其中 168 为日志/读数，READING.md 1 件）；无生产 launch/yaml/world/map/源码。
- `git diff --name-only 3d708ba2..36474a61 | grep -vE '^note/'` 实际含前卡文件：`tooling/far_overlay/env.sh`、`scripts/verify/p4_nav_hdl.sh(+5)` 属 T-20261210-10（238afe59，L1 PASS 93a9f30a）；`scripts/sim/two_floor_nav.py`、`subprojects/…/two_floor_nav/{apps/*.yaml,graphs/navigation.yaml,registry.json,scene.py,scene_manifest.json}`、`subprojects/…/v8_simulation/config/sim_backends.yaml` 属 T-20261210-12（06bda6a5，L1 PASS 2b65f501）。复核清单「只有 3 个 scripts/verify 与 evidence」对**区间**不成立、对**被审提交**成立（N7）。
- `data/maps/lite3.pcd`：`git log --oneline -1 -- data/maps/lite3.pcd` 无输出（该路径被 .gitignore:14 忽略、无版本史）；实物 mtime 11月27 07:48（早于本卡会话），未重采。
- NDT 复制件：容器 /tmp 存在 `mode_sim_hdl_ndt1.launch`（内含 /tmp/hdl_localization_ndt1.launch）、`mode_sim_hdl_ndt15.launch`、`hdl_localization_ndt1/ndt15.launch`（另见 ndt05 未见使用）；仓库 `git ls-files` 无任何 ndt 副本。
- 逐组单变量：
  - E1 `exp_useimu_false`：仅 `use_imu:=false`（nodelet 转储 use_imu=False），NDT2/downsample1.0 生产值。
  - **E2/E3 `exp_inv_acc/inv_gyro`：不成立**。驱动以顶层 CLI 传 `invert_imu_acc:=true` / `invert_imu_gyro:=true`，但安装态 `mode_sim_hdl.launch` 只声明 `map_name/use_imu`，invert 参数只存在于内层 `hdl_localization.launch`（默认 false）且未被外层转发；两跑链内参数转储均为 `invert_acc: False / invert_gyro: False`；以同命令行 `roslaunch --dump-params`（只解析）复现仍为 false。两跑实为 use_imu=true 的基线重复（1357/1337 m 是重复发散，不是「invert 变体」）。
  - E4/E5/E7：/tmp 外层副本仅改 include 指向（单点），但内层 `hdl_localization_ndt1/ndt15.launch` 相对生产**同时改两个参数**：`ndt_resolution 2.0→1.0/1.5` 与 `downsample_resolution 1.0→0.5`（链内转储实证 0.5）；「NDT 改细劣化/冻结」归因含第二变量（N2）。
  - E6 `exp_prod_off`：生产 NDT2/downsample1.0 + `use_imu:=false`，变量为初值 (4.7,2.0)（对 E1 的 5.2/2.45）——成立；结果滑到 (6.021,−0.01)，final dxy=2.593。
  - E8 `exp_place6`：同 E1 配置与初值，变量为探针窗 6 s（同 place 口径）——成立；中位 2.6913、final (7.061,0.51)。

## 验收 3（预锁定门判定）抽核

- `probe_cases2/nav.stdout`：place 7.367；判定 `1 正常导航 FAIL  gt=1.300 m est=18.400 无非零运动 BT未报reached`。
- `probe_cases2/obstacle.stdout`：place 7.370；`A2=PASS A=PASS B=PASS C=PASS D=PASS`（离线 5/5）、`在线=FAIL`；在线 JSON：`moving_before_spawn=false, max_travel_m=0.0, verdict=FAIL`。
- `probe_cases2/cancel.stdout`：place 7.367；`4 取消安全 PASS  ack=1:cancelled zero=11.86 s sim move5s=0.017 m after_v=0.0 replay=PASS`；cancel.json `hdl_alive=true, gazebo_alive=true, v8_nodes_after=9`；cancel_replay.json `pass=true`。
- readiness：`probe_cases2/ev/{nav,obstacle,cancel}_graph/run.log:31` 均 `VERDICT PASS nodes=9 topics=5`；readiness.json `/v8/local/pose` window=25/25/24（需≥5）。
- `exp_place6_ab.json`：err_median_dxy=2.6913（gt_shift 5.2/2.45 已入工具口径）。
- `exp_useimu_false_ab.json`：final est=(4.9837,2.4914)，gt=(0,0)（该跑早于工具补丁、JSON 无 gt_shift）；0.22 复算：sqrt((4.9837−5.2)²+(2.4914−2.45)²)=0.220 —— 与 READING 一致。
- `exp_ndt1_off_ab.json`：全时间线恒 0.6727（est 冻结 (4.7000,2.0000)，对平移后 gt 0.5/0.45 偏置）——冻结正控成立。
- 结论句「预锁定门未过 ⇒ 不宣称修复」与以上读数一致；READING §0.4 明确 place ≤0.15×3 FAIL（readiness PASS 注明「单次全链」，见 N3）。
- 修复前后对照：`probe_cases/hdlchain.log:4001-4007`（nav 用例进行中）`globalmap_server_nodelet-8 / hdl_localization_nodelet-9` `process has finished cleanly`（容器 roslaunch 节点 stdout 日志 mtime 10:53 旁证），obstacle/cancel place 9.999 哨兵；`probe_cases2` 同类退出仅出现在收尾（17305–17307），链全程存活——工具缺陷①「HDL_INSTALL=1 清外部链」与修复效果成立。

## 验收 4（工具改动默认零行为）抽核

- `est_gt_ab_probe.py`（blob 5a293e06…→decd2d86…，3 hunk）：新增 `--gt-shift-x/y` 默认 0.0；`on_gt` 加平移；输出加 `gt_shift` 键。默认 0 时 gt 数值与父提交一致，仅多一个声明性键。
- `p4_regression.sh`（61958de2…→cdbf2f87…，1 hunk）：探针调用加 `--gt-shift-x "${PLACE_GT_SHIFT_X:-0}" --gt-shift-y "${PLACE_GT_SHIFT_Y:-0}"`；stderr 重定向随行保留；下游 `python3 -c` 只读 err_median_dxy，新增键无影响；未设环境变量时读数不变。
- `p4_nav_hdl.sh`（a72072f9…→a11f0427…，1 hunk）：HDL 栈残留清理包进 `if [ "${HDL_INSTALL:-0}" != "1" ]`；HDL_INSTALL 未设/为 0 时执行同一清理循环（父提交等价）；=1 时跳过即预期修复。
- 语法：`bash -n` p4_nav_hdl.sh / p4_regression.sh 通过；est_gt_ab_probe.py `compile()` 通过（未落 __pycache__）。
- 行为旁证：probe_cases（旧版）链被清死；probe_cases2（新版，nav/obstacle/cancel stdout 均打印「安装态 HDL 已在外部启动」即 HDL_INSTALL=1 分支）链存活。
- 默认路径与父提交「逐字节等价（除新增参数行）」成立。

## 验收 5（停手条款/范围/卫生）抽核

- READING §5 推荐：A1（IMU 语义修复或固化 use_imu=false）、A2（仿真域地图/对齐/判据口径）均注明「需主理人另裁；本卡不施工生产」；§6 边界（未改生产、未重采 lite3.pcd、GT 仅评估）。
- `git show --stat 36474a61`：172 文件 = 3 个 scripts/verify + 169 证据件（READING 1 + 其余 168 日志/读数），与卡面作用域一致。
- `git status --porcelain` 复核开始时为空；`git rev-list --count origin/main..main`=21（只 commit 不 push）。
- `python3 scripts/dev/dev.py docs --check` rc=9，唯一 fail 行「04 段数 548 ≠ 期望 537」（既有）。
- `python3 scripts/dev/dev.py lint` rc=5：范围 630 份、断链 40、戳失真 23、空件 0（与父/T-14 记录 629/40/23/0 一致），孤儿 478（父 477，+1 即本目录新增 READING.md；本报告落盘后同目录 md 再 +1，性质相同）。
- code_ref 复算：pre=`36474a61^:` / post=`36474a61:` 三段一致 —— est_gt_ab_probe 5a293e06…/decd2d86…、p4_regression 61958de2…/cdbf2f87…、p4_nav_hdl a72072f9…/a11f0427…。
- 退净：`baseline_teardown.txt` 与 `probe_cases2/teardown.txt` 均 `four ports: none` / `no ros/gazebo procs`。

## 发现

- **N1（成立，阻断）**：E2/E3 的 invert 变量**未实际生效**。顶层 `mode_sim_hdl.launch` 不声明/不转发 `invert_imu_acc/gyro`，CLI 传参被静默忽略（`roslaunch --dump-params` 复现：invert_acc/invert_gyro 仍 false）；两跑链内参数转储亦为 False。故 READING §0.1「invert 两符号变体同样发散（1357/1337 m）」与 §2 表 E2/E3 行不成立——两次 run 实为 `use_imu=true` 的基线重复，不能得出「invert 无效」。需在证据中将 E2/E3 改判 INVALID（变量未生效）并撤回该结论；若需该结论，用真正转发 invert 参数的 /tmp launch 复制件重跑后再记。
- **N2（成立，非阻断）**：E4/E5/E7 的 /tmp 内层 launch 同时改 `ndt_resolution` 与 `downsample_resolution`（2.0/1.0→1.0/0.5、1.5/0.5），属两变量；「NDT1.0 冻结、1.5 劣化、NDT2 最优」的归因受混淆（且 E7 中位 2.36 < E8 2.69，差异在运行间噪声域内）。不影响门判定；建议标注双变量或后续单变量补跑。
- **N3（成立，非阻断）**：预锁定门「三次独立启动」未按字面逐一执行——readiness/place 三例来自单次链（一次启动 + 三次 place 重初始化；READING 已注「单次全链」）。因 place 首测 7.37 已超限约 49 倍即触发门 FAIL，且 E1/E8 等独立启动亦无一次 ≤0.15，FAIL 结论过定，不受影响。
- **N4（成立，非阻断）**：复跑性留存不足——READING §6 称「命令见各 *_driver.log 首行」，实际首行仅 marker/参数（无命令全文）；三个驱动脚本只存在容器 /tmp（本轮只读抽核原件仍在：hdlfix_baseline/exp/gate.sh）。建议将命令文本登记入证据（日志形态，非可执行件）。
- **N5（成立，非阻断）**：baseline 官方 place 21.158 m ≠ 卡面「约 31.5 m」（T-14 rerun3 为 31.544）；同型指数发散下幅值随采样时相不可重复，基线判定要素齐备，不构成复现失败。
- **N6（成立，非阻断）**：存活判定用 echo -n1（ok=1），但速率采集行 `stdbuf -oL timeout 6 rostopic hz | grep "average rate" | tail -2` 与禁用组合同型；仅作速率记录、未用于判死，符合禁令实质，建议下轮加注释或拆开写法以免误读。
- **N7（成立，非阻断）**：范围口径——`3d708ba2..36474a61` 区间含 T-10/T-12 归属文件（238afe59/06bda6a5，均已有 L1 PASS）；被审提交 36474a61 本身仅 3 个 scripts/verify + 证据，无生产 launch/yaml/world/map/源码。复核清单「只有 3 个 scripts/verify 与 evidence」仅对提交成立。
- **N8（成立，非阻断）**：READING/提交信息所述 nodelet「10:53:29–30 退出」在归档日志中无墙钟秒级行；以容器同目录 roslaunch 节点 stdout 日志 mtime（10:53）旁证，事件本身成立。

## 结论

**L1 FAIL**（blocking：N1，共 1 项阻断）。

- 成立/不受阻断的核心收口：验收 1、3、4、5 PASS——预锁定门判定（nav FAIL / obstacle FAIL / cancel PASS、readiness PASS、place 7.37 >0.15）与原始读数一致；「门未过 ⇒ 不宣称修复、停手写推荐」执行正确；工具改动默认零行为成立；范围/卫生/未推送/code_ref 均合规。
- 阻断原因仅在验收 2：E2/E3 变量未生效且结论句无据（N1）。处置建议：更正 READING（E2/E3 改 INVALID、撤回「invert 同样发散」句；N2/N3 一并标注）后送再复核；如需保留 invert 结论，须以真正生效的 /tmp 复制件重跑两例。
- 本条不改 R5-01 出口判定（仍「未达」），不涉及生产改动。

## 边界

- 除本报告外未改任何文件；未 commit、未 push；未跑仿真。
- 报告落盘后按坑17执行 `setfacl -m u:ros1-slam:rwx <本文件>`。