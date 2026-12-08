# T-20261208-43 L1 独立复核报告（第二轮）

> 复核单元：`qoder-l1-t43-r2`；会话：`l1-t43-r2-20261208`；复核者：`qoder`（独立 L1，只读复核，非施工者）。
> 被审提交：`34aa017df6637545cead5ee5b46400be9e81da75`（2026-12-08 12:30:44 +0800，HEAD）。
> 基线父：`be7b3345f6c4ba236540b029c954932cf2967722`（复核区间 `be7b3345..34aa017d`；`34aa017d` 的直接父为 `4790ddf1`，即首轮被审提交）。
> 复核日期：2026-12-08 CST。
> 临时目录：`/tmp/l1_t43_r2/`（自产脚本 `inventory.py`、`analyze.py`、`w1seg.py`、`misc.py`、`w3rot.py`、`lio.py`、`final.py`；只读引用仓内 trace 与 raw 日志；未复跑仿真）。
> 唯一写入（仓内）：本报告。其余全部只读；未 `git add/commit/push`，未改判据/阈值/其它文件；旧证据 `run8_diag/scan.log` 未触碰。

## 总评 —— FAIL

结论面全部成立：**（c）SCAN 残留为主因、（a）探针盲点且可假 PASS、（b）mux 无责、（d）桥自解除是转发面的直接通路**，均被本次自产读数支持；D1–D9 九条实质内容已落地。
但订正版 `DIAG.md` §4(c) 新增的「三跑分别晚于取消 **0.62/0.62/2.17 s**」中 **w1 数字错误：实测 0.835 s（应为 0.84，首轮报告原值即 +0.84）**；另有 4 处轻微精度/措辞项（§0/§4(c)「0.23–0.35」、§2「LIO 静漂(前 3 s)」标签、§4(d)「2 ms」、§4(d)「转发面被消费」措辞）。
按「发现新问题如实写 FAIL」，本轮总评 **FAIL**；无需重做诊断，只需对 `DIAG.md` 做一行数字订正（附几处建议性收紧）即可转 PASS，结论与证据链不动。

---

## 1. 订正落地（D1–D9）—— FAIL（唯一硬错误在 D4 的 w1 差值；其余 8 条 PASS）

| 项 | 判定 | 本次自产读数（独立命令，非照抄施工/首轮） |
|---|---|---|
| D1 w1 第二段与 still_disp 来源 | PASS | `trace_w1.jsonl`：`/scan_planner/cmd_vel` 13.408–14.636 为负向段（−0.29/−0.30，尾段 −0.28/−0.26，与 0 交替），`/cmd_vel` 逐帧镜像；GT 自 9.567 起静止于 `(0.0088,0.4717)`，13.3 后才再动；probe 停稳窗 `[stop_at+0.2, +5.2]=[9.64,14.64]`，窗内最大位移 **0.0835 m**（14.591）、且 13.408→14.64 位移恰 **0.0835 m**；probe 判决 0.0746（`raw_w1/probe.json`）。「still_disp 真正来源是第二段」成立。 |
| D2 w2 0.016 m 归因第二段 | PASS | `trace_w2.jsonl`：`/scan_planner/cmd_vel` 非零段 `[5.88,7.18]`（0.16–0.21 m/s）与 `[10.54,11.03]`（0.25–0.26）；GT 在 9.538 与 10.535 均为 `(−0.0921,0.1306)`（零指令段严格静止）；10.575→11.032 GT 到 `(−0.1459,0.0985)`，原点到点度量 0.1599→0.1761（**+0.0162**），期间实际路径位移 0.0626 m。0.016 增量为第二段执行期所致，非零指令蠕行。 |
| D3 删除钟混用比值 | PASS | 四份 trace 的 `/sim/odom_gt` 时间戳跨度比实测 **sim/wall=0.453**；订正版已把「积分/GT 比值」降格为钟混用说明并明确「不作跟踪效率判据」（§3 末段），不再有该比值结论。 |
| D4 桥自解除改直接通路并承认 traj_id=2 | **FAIL（数字）** | 实质成立：三跑 `raw_w*/scan.log` 均有 `received bspline traj_id=2`（w1 ROS 18.346/dur 2.310；w2 18.824/1.009；w3 20.352/2.231）；`raw_w*/bt.log` 取消观察与悬停 goal 在 ROS 17.511/18.201/18.180，traj2 **差值实测 0.835/0.623/2.172 s**。DIAG 写「0.62/0.62/2.17」——**w1 应为 0.84**（首轮报告亦为 +0.84）。`bt.log` 每跑仅 1 条 `bspline -> /global_path` 的解释成立：rospy `LoggingThrottle` 用 `rospy.Time.now()`（仿真钟，容器 `/opt/ros/noetic/.../rospy/core.py`），首条日志到 traj2 的仿真钟间隔 1.951/1.727/3.213 s 均 <5 s，被 `loginfo_throttle(5.0)` 压制。 |
| D5 wz 覆盖 | PASS | 字段盘点：w1 `/cmd_vel` 0/132、`/scan_planner` 0/662 无 wz；w2 0/99、0/498 无 wz；w3 100/100、505/505 全有 wz；L1 复跑 145/145、727/727 全有。与 §8 订正一致。 |
| D6 trace_w2 损坏行数 | PASS | 逐行字节检查：第 735 行 JSON 碎片 `12853396387816515}`（UTF-8 合法、JSON 非法）；第 736 行 NUL 前缀非 UTF-8（行内后部嵌一条完整 JSON）。恰 2 行，与「1 行非 UTF-8 + 1 行碎片」一致。 |
| D7 GT@取消 0–0.02 m | PASS | 取消时刻 GT 距起点：w1 **0.0209**、w2 **0.0000**、w3 **0.0000**（§2 表 0.021/0.000/0.000 一致；§0「0–0.02」为舍入口径，可接受）。 |
| D8 §10 与 l1_rerun 入证 | PASS | §10 存在且与首轮报告口径一致；`l1_rerun/` 已随 `34aa017d` 入仓；`trace_l1.jsonl` sha256 `366fcfd2…d6b18440` 与首轮临时原件 `/tmp/l1_t43/trace_l1.jsonl` **逐字节一致**（「原样复制未改动」对 trace 可证；`/tmp/l1_t43/raw_l1` 已不在，raw 部分无法直接比对，只能以内容合理性旁证）。 |
| D9 §0/§2 增补假 PASS | PASS | §0 末段与 §2「（附）L1 复跑 PASS（假）」行均在位，与 `l1_rerun/` 读数一致。 |

## 2. 无新错误/无过度声称 —— FAIL（1 个新错误 + 4 条轻微项）

- **「L1 复跑 PASS 属假 PASS」表述成立**（被 `l1_rerun/trace_l1.jsonl` 支持）：取消 wall 8.861（ROS 18.955）；取消前最后一条 GT（wall 8.825）距起点 **0.1946 m**（§0/§2 的 0.195 属实）；取消后 GT 最大位移 `(−0.079,0.465)`，相对取消点再走 **0.2770 m**（0.277 属实）；锁存点 wall 10.858 `cmd=(vx 0.0, wz 1.0)`（按 vx 锁零）；其停稳窗 `[10.858,15.858]` 平移最大 **0.0024 m** → 判决 PASS 2.004/0.0。§2「取消后 GT 仍走 0.277 m，且锁存发生在 wz=1.0 的原地旋转上」逐字成立。
- **§0/§2/§5 其余结论与证据一致**：位移来源层（c）、（a）放大/假 PASS、（b）无责（本次抽检 mux 逐帧配对 100% 等值、lag 中位 9.9–15.9 ms、上限 54.9 ms；`[M6]` 每跑 1 条 `NONE -> scan_planner`；`speed_cap` 全部 0.5；无 hold 消息）、取消后非零指令 1.3–5.2 s、（d）转发面重开，均成立。
- **新错误（阻碍项）**：§4(c)「分别晚于取消 0.62/0.62/2.17 s」→ w1 应为 **0.84**（0.835）。同段其余两个数（w2 0.62、w3 2.17）正确；§0 的「+0.62~+2.17 s」作为区间仍正确（min 来自 w2），可不改。
- **轻微项（建议同次收紧，不单独阻碍）**：
  1. 「偏离真值 0.23–0.35 m」（§0/§4(c)）：自产偏差为 w1 **0.372**、w2 0.233、w3 0.266——应为 **0.23–0.37**（首轮报告即 0.37）。此为 v1 遗留，非本轮新增。
  2. §2 列名「LIO 静漂(前 3 s)」：数值 0.263/0.254/0.257 实为 **MOVE_MIN(0.25) 首次被 LIO 位移越过时的采样值**（自产首次越过值 0.2635/0.2544/0.2569，四位小数吻合）；按「前 3 s」窗自产为 0.295/0.266/0.260（cancel−3 s→cancel）或 0.013/0.016/0.005（起跑前 3 s），均与列内数字不等。建议改为「MOVE_MIN 触发时 LIO 位移」。
  3. §4(d)「取消后 **2 ms**」：bt.log 墙钟差实测 1.818/2.042/3.304 ms（w3 为 3.3 ms），建议写 1.8/2.0/3.3 ms 或「≲3 ms」。
  4. §4(d)「取消后的新轨迹正是经此重新开放的转发面被消费」措辞过度：控制器 `navigation/vendored/30_3rd/plan_manage/src/closed_loop_controller.cpp:237` 直接订阅 `planning/bspline`，**traj2 的执行不经桥**；桥自解除直接重开的是桥侧转发面（bspline→/global_path、arrived→/v8/bt/arrived，后者被 bt.log「SCAN arrival=True」实证）。建议把「使取消后的新轨迹/到达量重新转发——(d) 是直接通路」限定在转发面，并保留「重规划由悬停 goal 触发、与桥锁存无涉」一句（首轮原意），避免把位移主因反向归到锁存修复。
- 另注：§3 w1 的 GT 序列「取消时 0.021」为距起点口径，而「+1 s 0.131 … +4 s 0.453」为距取消点口径（自产：距起点 0.158/0.293/0.407/0.472；距取消点 0.137/0.271/0.387/0.453）；建议标注基准，防止读者按累积读数理解。

## 3. 判据与行为未改 —— PASS

- `git diff --stat be7b3345..34aa017d -- navigation/`：**恰好 3 个 verify 文件，+206/−0**（probe +36、trace 新增 84、test 新增 86），无其它导航/行为面改动。
- `scan_cancel_probe.py` diff 仅新增旁路记录调用（goal/cancel/ack/verdict 与各回调）与 `from_env` 开关；五个判据常量 `MOVE_MIN=0.25 / STOP_DEADLINE=5.0 / STILL_WINDOW=5.0 / STILL_TOL=0.01 / V_EPS=1e-3` 与 `ok = (stop_at - t_cancel <= STOP_DEADLINE) and max_disp <= STILL_TOL` 在 diff 中只作上下文出现，**逐行未变**；记录器默认关闭（`from_env({})`/`from_env(None)` 返回 None，单测守护）。
- 单测：`docker exec ros1-slam-sim` 内 `PYTHONPYCACHEPREFIX=/tmp/l1_t43_r2_pyc python3 -m unittest test_scan_cancel_trace -v` → **Ran 5 tests … OK**（含 AST 阈值守护 `test_thresholds_unchanged`）。
- 静态三查：容器内 `bash scripts/verify/v_py_static.sh <三件>` → **PY STATIC OK（被检件数=3）**。容器 `/opt/ros1-slam` 三件与仓内 sha256 逐一相同（probe `9efc93dd…`、trace `7e9cb100…`、test `f1aa8499…`）；`navigation` 只读挂载用 `PYTHONPYCACHEPREFIX=/tmp` 绕过，属环境现象。
- 行为面仍是 FAIL：三跑与 L1 复跑均复现「取消后仍有非零控制输出/真实位移」，未因本卡改动。

## 4. 提交面/边界 —— PASS

- `git show --name-status 34aa017d`：18 个文件全部位于 `note/进度/00_专题/00_v9.1_SCAN取消停止链_2026-12-08/`（DIAG.md、首轮报告原件、l1_rerun/README.md + raw_l1 12 件 + trace_l1.jsonl），无白名单外文件。
- `origin/main` = `5b84bc33dd57ec78aa87e98c37bdc0a012b0da71` 未推进；本地领先 11 个提交；`git branch -r --contains 34aa017d` 为空（未 push）。
- 旧证据 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/evidence_scan_obs/run8_diag/scan.log`：工作树仍为未暂存 4 行追加（`git diff --numstat` = 4/0；时间戳 1796678619–634 早于文件既有末行 1796678717，与陈旧 roslaunch 缓冲晚刷一致）；`git log be7b3345..HEAD -- <该文件>` 为空，**不在任何被审提交内**；本轮未触碰。
- 首轮报告文件名不变（`L1_独立复核报告_round1_FAIL.md`），与 `34aa017d` 提交内容一致；本轮另写 `L1_独立复核报告.md`，两者并存。

## 5. 结论可交付性（诊断卡验收）—— FAIL（条件式；仅被 §4(c) 数字阻碍）

诊断卡验收要素齐备：
- **定位位移来源层**：SCAN（c）为主因，旧轨迹续跑 + 悬停重规划 traj2 两段，真实位移 0.17–0.68 m；
- **候选逐条确认/排除**：（a）确认（放大且可假 PASS）、（b）排除、（c）确认（主因）、（d）确认为转发面直接通路；
- **修正建议**：§6 给出单变量候选（撤权/零速覆盖/SCAN 自停接口、桥锁存修复、判据语义需裁、修正后真实运动前置复跑），并明确判据变更须先裁；
- **失败原件保留**：`raw_w1_fail_gen2d8/`、`raw_w1_fail_devel_missing_module/`（INVALID 未混入）、`raw_w1_tracebug/`（0.001/0.6609，单独列「附」）、`l1_rerun/`（假 PASS 原件）齐备；`probe.err` 均为 0 字节；
- **判据未改**：见 §3。

唯一缺口：§4(c) 的 w1 差值数字（及 §2 四处轻微项）。按卡片验收「独立 L1 PASS」口径，本轮不能关闭；一行订正后即可 PASS。

## 6. 订正清单（施工面仅 `DIAG.md`）

1. **（必须）** §4(c)「分别晚于取消 0.62/0.62/2.17 s」→ 改为「**0.84/0.62/2.17 s**」（w1 = 18.346−17.511 = 0.835 s，ROS 同钟；bt.log 与 scan.log 均可复核）。§0 的「+0.62~+2.17 s」区间可保留。
2. （建议）§0/§4(c)「偏离真值 0.23–0.35 m」→「**0.23–0.37 m**」（w1 0.372）。
3. （建议）§2 列名「LIO 静漂(前 3 s)」→「LIO 越过 MOVE_MIN 时位移」或注明测量口径。
4. （建议）§4(d)「2 ms」→「1.8/2.0/3.3 ms（≲3 ms）」。
5. （建议）§4(d) 把「(d) 是直接通路」限定为**桥侧转发面**（bspline→/global_path、arrived→/v8/bt/arrived），补一句「控制器执行 traj2 直订 /planning/bspline，与桥锁存无涉」。
6. （建议）§3 w1 GT 序列标注基准（「距起点」与「距取消点」）。

## 7. 本次命令摘要（全部只读；超时 300 s）

```
git log/show/rev-parse/diff（34aa017d、4790ddf1、be7b3345、origin/main、name-status、navigation/、DIAG.md 两版 diff、旧证据 numstat/log）
python3 /tmp/l1_t43_r2/{inventory,analyze,w1seg,misc,w3rot,lio,final}.py      # trace 逐帧复算（errors='replace' 读损坏行）
grep -n raw_w*/scan.log（traj_id=2、goal received、arrived）；grep -n raw_w*/bt.log（cancel observed、goal observed、bspline）
sha256sum l1_rerun/trace_l1.jsonl 与 /tmp/l1_t43/trace_l1.jsonl 比对
docker exec ros1-slam-sim sha256sum 三件 + v_py_static.sh；单元测试（PYTHONPYCACHEPREFIX=/tmp/l1_t43_r2_pyc）
docker exec ros1-slam-sim bash scripts/verify/v_py_static.sh <probe/trace/test>
确认 rospy LoggingThrottle 时钟（/opt/ros/noetic/.../rospy/core.py）；确认 closed_loop_controller.cpp:237 直订 planning/bspline
```

边界：本报告只属本次只读复核；读数只属仿真域；未复跑仿真；未改任何判据/阈值/门禁件；未改任何仓内文件（除本报告）。