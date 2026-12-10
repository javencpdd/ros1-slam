# L1 独立复核报告（T-20261211-01，qoder-L1 独立子会话）

- 被审卡/提交：T-20261211-01 / `99dff03cb966b67bb9428f18ace21ac625ff113b`（12 位 `99dff03cb966`；父提交 `ed603910`；后续 `82cbb5d8` 仅新增本证据目录 `code_ref.txt`，HEAD=`82cbb5d8`）
- 复核日期：2026-12-11；方式：独立只读 + 哈希复算/日志抽核 + `dev.py docs --check`/`dev.py lint` 只读门；**未跑仿真（未启 Gazebo/链）**；**未 commit、未 push**。
- 卡片：`.ai/tasks/T-20261211-01.md`（in_progress、owner qoder、代次 1、needs_l1；验收 7 条以卡面为准）。
- 复核开始时仓库状态：`git status --porcelain` 空；`git rev-list --count origin/main..main` = 25；本报告不提交，故复核后未推送数仍为 25。

## 总评

**L1 FAIL（阻断 1：B1）**。验收 2–7 全部 PASS；验收 1 的实质（唯一实质改动）成立、其余要求亦成立，**唯 note/04 登记缺「改前 sha256」**（卡面验收 1 要求「行为/前后 sha/回滚」，条目仅有改后 sha256）。与 T-33/C16 先例同类判法（`evidence_lio_c16/L1_REPORT_round1_FAIL.md` B1「note/04 未登记前后 sha」判阻断）。补正方式为 note/04 该行补一行「改前 sha256 43b9d56e… → 改后 02b626b9…」，纯登记补正，**不重编、不重跑**；补正后复核可转 PASS。

## 逐项结果表（验收 1–7）

| 验收 | 判定 | 关键读数（命令见各节） |
| --- | --- | --- |
| 1 唯一实质改动 + note/04 登记 | **FAIL**（唯一实质变量 PASS；note/04「前后 sha」不完整 → **B1**） | launch diff 唯一变量 `use_imu` `true`→`false`（+注释）；提交非证据文件仅 4 件；note/04 L13 含行为/理由/改后 sha/代际/回滚/证据路径，**缺改前 sha256** |
| 2 代际与安装一致性 | PASS | build_key `01c4bf83…`、env `3ea6015f…`、identity 文件 sha256 `dd1b3317…`=`install.ready.identity_sha256`；源/提交/安装 launch 三处 sha256=`02b626b9…`、`cmp` 0；`libhdl_localization_nodelet.so`=`2d517475…`；build2.log 0 error、install 清单在场；build.log `-j32` OOM（9 条 `cc1plus Killed`）与 README 一致 |
| 3 实载证明 | PASS | `run{1,2,3}/use_imu_param.txt` 均 `/hdl_localization_nodelet/use_imu`→`false`；三份 `hdlchain.log` 参数 dump 均 `use_imu: False`（run1 L18222 / run2 L19201 / run3 L17770） |
| 4 三次独立启动 | PASS | `/hdl_odom` echo_ok=1、hz 末值 9.39/9.95/10.02；发散探针中位 2.70/2.70/3.58 m、max 3.33/3.43/5.63、时间线平稳（对照基线 6.7→568 m）；readiness `ok=true` ×9（三跑×三 case，`/v8/local/pose` window 23/22/23、22/21/23、20/8/22）；`VERDICT PASS nodes=9 topics=5` 在各 `*_setup.log`/`*_graph/run.log` L31；judge 行与 README 披露逐条一致；三 teardown 均 four ports none / no procs |
| 5 边界 | PASS | 提交面无 world/map/pcd/判据/阈值/gate/locloss 注入面（`git diff-tree` 非证据文件仅 4 件且均在白名单）；judge「3 定位失效 INVALID 缺 loc_stop.json」三跑恒在＝未做 locloss 施工；`.ai/state.json` 的 T-20261210-16 仍 todo/session null/generation 0；无 two_floor/FAR/Safety/OPN-03、faster_lio 迁移、Super-LIO 切换改动 |
| 6 结果面同步 | PASS | 矩阵 §32 标题/内容与证据一致（抬头 2026-12-11）；出口 §2b.11 在场且绑定证据；§2b.7 P4 HDL 行已更新；出口抬头 L7/L8 与 §2b.8 仍「未达」；越界词扫描仅命中否定句/历史 L1 引文 |
| 7 卫生 | PASS | 复核开始 `git status --porcelain` 空；未推送 25；`dev.py docs --check` rc=9（唯一 fail：04 段数 548≠537）；`dev.py lint` rc=5（断链 40/孤儿 481/戳失真 23/空件 0，孤儿 480→481 按复核口径判非阻断）；code_ref 前后 blob 可复算 |

## 验收 1（唯一实质改动）细核

- `git show 99dff03c -- navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch`：单 hunk（@@ -9,8 +9,9 @@），仅 `-<arg name="use_imu" default="true"/>` → `+<arg name="use_imu" default="false"/>`，并注释 2 删 3 增（诊断口说明与 2026-12-10 裁定注记）；无其它行变化。
- `git diff-tree --no-commit-id --name-only -r 99dff03c`（剔除本证据目录）：非证据文件仅 4 件＝该 launch、`note/04_配置改动diff.md`、`R5-01_RESULT_MATRIX.md`、`R5-01_EXIT_ASSESSMENT.md`；无 vendored hdl_localization 源码、无 `lite3_localization/hdl_localization.launch` 默认值、无其它 launch/world/map/pcd/判据/阈值/gate。
- `git log --oneline -1 -- data/maps/lite3.pcd` 空（该文件被 `.gitignore:14 data/maps/*` 忽略，不可提交）；其实体 mtime 2026-11-27 07:48，未动。
- 旁证：`navigation/algorithms/localization/lite3_localization/launch/hdl_localization.launch` 仍 `use_imu default="true"`（未改）；`navigation/vendored/20_localization/hdl_localization/launch/hdl_localization.launch` 的 `default="false"` 系 `3df45407`（R4-07I-2 迁移）既有状态，非本卡改动。
- note/04 第 13 行 2026-12-11 条目：行为（`true`→`false`、理由/边界）、诊断代际（build_key/identity/lib sha256）、回滚（默认改回 true 并重建代际）、证据路径均在；**sha 仅「改后」`02b626b9…`，无「改前」sha256**。实查 `grep 43b9d56e|f494f72c|909bd952 note/04` 零命中；改前值可由 `git show 99dff03c^:…` 复算＝`43b9d56ee2c678f5b9d89c59f30b330c23cf4d1dda178be3f0e6f1a4ca801122`（pre blob `f494f72c…` at `ed603910`），改后=`02b626b9…`（post blob `909bd952…`）。对照本文件其它 2026-12 条目均含「改前/改后」双 sha，本条缺失属登记不完整 ⇒ **B1（阻断）**，见「发现问题」。

## 验收 2（代际与一致性）细核

- `identity.json`：`generation.build_key=01c4bf83b30c4faeec317e83825438917abf0c3b0ce681d1bac8ba07e6d88651`、`environment_sha256=3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86`；`sha256sum identity.json=dd1b33172c4932ced82c87327a8b22faecfc37a3c61917c8dfb6603d198ed839`＝`install.ready.json.identity_sha256`。
- launch sha256（三处一致）：仓库工作树＝`git show 99dff03c:` blob＝`install/share/lite3_bringup/launch/mode_sim_hdl.launch`，均 `02b626b9c4125f44ece1efec4e94b2dc6cd97bbab0ee30dbab4e1af6e3bcf01b`；`cmp` 仓库源 vs 安装件 rc=0（0 差异）。
- `install/lib/libhdl_localization_nodelet.so` sha256=`2d517475853773df2d87316c4f74f179a3c0496b2b73bdbcae5dbc8320404d3b`（与 README/note/04 一致）。
- `build.log`：尾部 `#### Running command: "make -j32"`＋`Invoking "make -j32" failed`；正文 9 条 `c++: fatal error: Killed signal terminated program cc1plus`（OOM）——与 README「多条 cc1plus Killed」一致。
- `build2.log`：`make -j8` 构建至 `[100%]`，随后 `Install the project...` 与逐件 Installing/Up-to-date 清单；`grep -E "fatal error|Error [0-9]|error:"` 仅命中源码行/宏上下文（如 `NODELET_ERROR`），无编译错误；`install.ready.json` mtime 00:44 晚于 build2.log（00:43），安装完成性由 install.ready 与安装件 sha 复核互证（见 N2）。

## 验收 3（实载证明）细核

- `run{1,2,3}/use_imu_param.txt`：均含 `/hdl_localization_nodelet/use_imu` → `false`（实际私有命名空间，与卡面注一致）。
- `run{1,2,3}/hdlchain.log` 参数 dump 均含 `* /hdl_localization_nodelet/use_imu: False`；同段可见 `specify_init_pose: True`、`reg_method: NDT_OMP`、`/use_sim_time: True`，链从新代际 install（`01c4bf83…/install`）启动。

## 验收 4（三次独立启动）细核

- 独立性与存活：`driver.log` 三跑起止分别 16:53:20–17:04:41、17:04:57–17:16:40、17:16:55–17:28:02（UTC，同日顺序不重叠）；每跑 `gen=…/01c4bf83…/install`、`install_launch_sha=02b626b9…`、`hdl_odom_echo_ok=1`；stdbuf hz 两次均值为 run1 9.180→9.387、run2 9.913→9.953、run3 10.088→10.024（README/提交取末值 9.39/9.95/10.02）。
- 发散探针（`divergence_ab.json`，gt_shift=(5.2,2.45)）：`err_median_dxy`=2.6969/2.6963/3.5841、`err_max_dxy`=3.3311/3.4322/5.6278；`err_timeline` 全程平（run1/run2 约 2.69–2.70 m，run3 起段 3.8–5.6 m 后回落 3.5±0.2 m），无指数增长。对照 `evidence_hdl_locfix_2026-12-10/baseline_ab.json`：init 6.6639 → 27 s 中位 568.6352、max 572.9069（即「6.7→568 m」基线在册）。
- readiness：`nav_graph/obstacle_graph/cancel_graph` 的 `readiness.json` 三跑全部 `ok=true`，`/v8/local/pose` window 分别 run1 23/22/23、run2 22/21/23、run3 20/8/22（需≥5），nodes=9 topics=5；`VERDICT PASS nodes=9 topics=5` 在各 `{nav,obstacle,cancel}_setup.log` 与 `*_graph/run.log` L31。
- judge 行（`ev/run.log` 汇总）：run1 nav FAIL（gt=1.555/est=2.487）、obstacle FAIL（离线 A/A2/B/C/D 5/5 PASS、在线 FAIL）、cancel PASS（ack=1:cancelled、零速窗 11.22 s sim、move5s=0.007 m）；run2 nav FAIL（gt=1.300/est=2.315、无非零运动）、obstacle PASS（在线 zero=23.01 s、pen=0）、cancel INVALID（注入前未取得非零运动，行为前置）；run3 nav FAIL（`/initialpose` 发布失败、est 走旧初值 18.521）、obstacle FAIL（place 19.232 m）、cancel PASS（ack=2:cancelled、move5s=0.011 m）。三跑 `grep ABORT` 于 run1/2/3 全部证据零命中（无定位前置 ABORT）。
- place est_gt_offset：run1 nav/obstacle/cancel=7.368/7.362/7.359；run2=7.367/7.366/7.369；run3 nav 发布失败（无读数）、obstacle=19.232、cancel=7.369；README/矩阵/出口均按「全 >0.15、仿真地图/评测口径问题已另案」如实记录。
- teardown：三跑均 `four ports: none` + `no ros/gazebo procs`。
- 披露一致性抽核：README 对 `run1_v2_noprobe` 的「loc 跳变门拒收（post-reset 0.597 m 与后续 23.7/18.3/12.9 m 滑动）导致 window=0」与原始 `run1_v2_noprobe/ev/*_graph/graph.log` 的拒收读数 0.597/23.683/18.309/12.859 m 及 `readiness.json`（窗 0）一致；run3 nav 发布失败、obstacle 19.232 m 的披露与原始 stdout 一致，并明确「行为 FAIL，不是定位前置 INVALID」。
- 附注：judge 汇总的「3 定位失效 INVALID（缺 loc_stop.json）」三跑恒在——属未施工的 hdl_gate/locloss 面（T-20261210-16 todo），见 N4。

## 验收 5（边界）细核

- 提交面（同验收 1）无 world/map/lite3.pcd/判据/阈值/gate/locloss 注入面改动；无 `scripts/verify/` 改动；`T-20261210-16` 在 `.ai/state.json` 为 `status=todo`、`session=null`、`generation=0`、`owner=qoder`（未 claim）。
- 提交面未见 two_floor/FAR/Safety/OPN-03、faster_lio 迁移、Super-LIO 切换相关文件；工作树干净（无未提交越界改动）。
- 未跑 gate/locloss 施工的旁证：judge「3 定位失效」均因缺 `loc_stop.json` 判 INVALID（未注入），与 README §4 边界一致。

## 验收 6（结果面同步）细核

- 矩阵 §32（`R5-01_RESULT_MATRIX.md`，抬头已改 2026-12-11）：「## 32. 2026-12-11 T-20261211-01：仿真域 HDL use_imu=false 固化（指数发散消除；地图/口径另案）」，改动/代际/实载/三跑/place/行为面/口径七行与证据读数一致（2.70/2.70/3.58、9.39/9.95/10.02、7.36–7.37＋19.232、nav FAIL×3、obstacle FAIL/PASS/FAIL、cancel PASS/INVALID/PASS）。
- 出口 `R5-01_EXIT_ASSESSMENT.md`：§2b.11 在场并绑定本提交与 `evidence_hdl_use_imu_false/`；§2b.7「P4 HDL 四工况」行已改为新读法（use_imu=false 固化、指数发散消除、仍受地图/口径与 hdl_gate/locloss 限制、出口未达）；抬头 L7/L8 与 §2b.8 仍「未达正式出口」。
- 越界词扫描（`已解决|整体通过|已达标|已闭合`）：两文档仅命中 §2b.8 否定句与既往 L1 记录引文；§32/§2b.11 的「已消除/消除」限定于仿真 IMU 预测路径且伴随「不宣称 HDL 全修好/出口仍未达」，属卡面容许的限定表述。

## 验收 7（卫生）细核

- `git status --porcelain`：复核开始时为空（0 行）；`git rev-list --count origin/main..main`=25（只 commit 不 push；本报告不提交）。
- `python3 scripts/dev/dev.py docs --check` rc=9：唯一 fail 行「[fail] 04 段数 548 ≠ 期望 537」（既有）。
- `python3 scripts/dev/dev.py lint` rc=5：断链 40 / 孤儿 481 / 戳失真 23 / 空件 0；孤儿较卡面 480 多 1，按复核口径（证据新增固有 +1）判非阻断；lint 输出未点名本提交任何新件。
- `code_ref.txt`（82cbb5d8 唯一新增）：pre blob `f494f72ce15dc0231dec97a73bce33786788662f`（at ed603910）、post blob `909bd95263c88b96d435f936f2b15241b8ee5c0f`（at 99dff03c）经 `git rev-parse` 复算一致；sha256 `02b626b9…` 与安装一致。

## 发现问题

### 阻断（B）

- **B1 · note/04 2026-12-11 条目缺「改前 sha256」，卡面验收 1「行为/前后 sha/回滚」未完整满足（成立，阻断）**
  证据：`note/04_配置改动diff.md:13` 仅登记改后 `02b626b9…`（源与安装逐字节一致）；`grep 43b9d56e|f494f72c|909bd952 note/04` 零命中（其余提及本 launch 的行均为历史创建/参数记录，无本条 sha256 登记）。改前 sha256 实值 `43b9d56ee2c678f5b9d89c59f30b330c23cf4d1dda178be3f0e6f1a4ca801122`（`git show 99dff03c^:…` 复算，pre blob `f494f72c…`），改后 `02b626b9…`（post blob `909bd952…`）。
  处置：在该行追加「改前 `43b9d56e…`（pre blob `f494f72c…`）→ 改后 `02b626b9…`（post blob `909bd952…`）」，纯登记补正，不重编不重跑；补正后复核可转 PASS。同类先例：`evidence_lio_c16/L1_REPORT_round1_FAIL.md` B1。

### 非阻断（N）

- **N1 · run1_v2_noprobe 归档日志内部标签仍为 run1（成立，非阻断）**
  `run1_v2_noprobe/ev/run.log` 的 `EV_ROOT=…/run1/ev`、`driver.log` 标签 `[run1]`，与归档目录名不一致；README 已注明其为「早期无探针预跑」，起止 16:44–16:52 早于正式 run1（16:53–17:04），可区分，不影响判读。
- **N2 · build2.log 尾部为 catkin_make 的缓冲头，「make install」段输出在前（成立，非阻断·过程说明）**
  `build2.log` L3669 起为 `make -j8` 头（缓冲后置），L3868 `Install the project...` 起为安装清单，L5537–5547 为另一次 `make install -j8` 头；文件无 error，安装完成性由 `install.ready.json`（00:44）与安装件 sha（`02b626b9…`/`2d517475…`）互证。README「0 error；install.ready 生成」与证据相符。
- **N3 · run3 nav「无订阅者」为推断（部分成立，非阻断）**
  README 脚注写「`/initialpose` `rostopic pub -1` 超时（无订阅者）」；原始仅记录「发布失败：定位未被重置，拒绝继续」（`rostopic pub -1` 5 s 超时），订阅者数为推断。披露本身如实（行为/harness 偶发、非定位前置 INVALID），不影响判定。
- **N4 · judge「3 定位失效 INVALID」未在 README 三跑表逐行列出（部分成立，非阻断·覆盖性披露）**
  三跑 `ev/run.log` 汇总均含「3 定位失效 INVALID 缺 loc_stop.json」；README §1 表未单列该行，但 §4 边界明写「不做 hdl_gate/locloss 施工（T-20261210-16 保持 todo）」，属覆盖性披露，不构成隐瞒。建议下批在 README 表补一行明示。
- **N5 · 外部循环 driver 脚本未随证据归档（成立，非阻断·可复现性）**
  证据仅 `driver.log`（含 gen/install sha/时间线）与各跑目录；驱动脚本本体未入仓/证据。重跑需另行重建驱动；不影响本次读数复核与代码绑定。

## 结论

- **L1 FAIL（blocking 1：B1）**。
- 验收 2–7 PASS；验收 1 实质（唯一变量、安装一致、note/04 在场）成立，但「前后 sha」登记不完整构成阻断。
- 补正为纯文档补一行（note/04 第 13 行补改前 sha256 `43b9d56e…`），另可选做 N1/N2/N4/N5 的说明性补正；补正后复核（不需重编、重跑、重测）可转 L1 PASS。

## 边界

- 除本报告外未改任何文件；未 commit、未 push；未跑仿真（未启 Gazebo/链）；复核时点未推送提交数 25。
- 本报告落盘后按坑17执行 `setfacl -m u:ros1-slam:rwx`（本文件）。