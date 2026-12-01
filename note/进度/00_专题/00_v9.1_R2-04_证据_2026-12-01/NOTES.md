# R2-04 阶段证据索引（原子任务及取消）

> 时间：2026-12-01 CST｜工作包 R2-04｜任务卡 `T-20261201-03`
> 内容：任务身份/幂等/取消范围/多目标队列/执行代次与安全授权的语义一致；BT 停止改公共请求
> 复现命令：见同目录 `_commands.txt`；哈希清单：`_sha256_manifest.txt`

## 一、读数一览

| 文件 | 证明什么 | 结论 |
|---|---|---|
| `live/task_lifecycle.json` | 任务入口七类拒绝 + 幂等 + 取消先撤权 + BT 不在速度口 | 9/9 检查 PASS |
| `live/cancel_isolation.json` | 停止请求使 Safety 进 HOLD，定位链继续出数据 | PASS（样本 60→92，`s_moved_after_stop=0`） |
| `offline_tests/bt_host.log` | BT 纯逻辑套件（含 `test_task_identity`） | 全绿 |
| `offline_tests/framework.log` | 框架全量（含图装配/清单/执行域） | 442 OK |
| `offline_tests/safety.log` / `interfaces.log` / `verification.log` | 安全核心、公共接口、验证套件 | 196 / 30 / 33 OK |
| `offline_tests/tf_negctl.log` / `common.log` | TF 负控与平台公共件 | 24 / 52 OK |

`task_lifecycle.json` 的九项检查：

1. `idempotent`：同一 `req` 重投 → `task_accepted` 不增、`task_duplicates` 增（此前实现把
   首次的 ACCEPT 原样返回，调用方按"ACCEPT 就入队"会排两次；本轮实测抓出并修）；
2. `replay_code` = `E_TASK_SEQUENCE_REPLAY`（同 seq 不同 req）；
3. `behind_code` = `E_TASK_SEQUENCE_BEHIND`（更小 seq）；
4. `stale_rev_code` = `E_TASK_REVISION_STALE`（更小 rev）；
5. `expired_code` = `E_TASK_WINDOW_EXPIRED`（ttl 已过）；
6. `mission_code` = `E_TASK_MISSION_MISMATCH`（任务在跑时换 mission）；
7. `robot_code` = `E_TASK_ROBOT_MISMATCH`（身份不符）；
8. `stop_first`：BT 发往 Safety 的停止请求早于发给执行器的取消帧（`delta_s=0.0`）；
9. `bt_silent_on_cmd`：`/lite3/teleop/app_cmd_vel` 上**没有** BT 发布者。

## 二、复现要点

- 每个场景独立 master：BT 节点名固定，同 master 连跑会让上一轮注册残留把新一轮顶掉。
- `task_lifecycle_probe.py` 自己拉起 `bt_console`（`tree=navigate_with_planner`，不需要规划器出路径：
  `WaitForGoal` 一拿到队列条目 `has_current` 即为真，准入与停止两件事都能读到读数）。
- `cancel_isolation` 用 `loc_safety_revoke_probe.py --mode stop`：先拿到 ACTIVE 与真实运动，
  再发 `v9.stop_request/1`（`origin=bt`），比"直接发一条请求看状态"更接近 BT 取消路径。

## 三、本轮改了什么（与证据对应）

1. `lite3_bt/include/lite3_bt/task_identity.hpp`（新增）：信封解析 + 准入台账（幂等/单调/版本/有效窗/跨 mission）。
2. `lite3_bt/src/bt_console.cpp`：
   - `missionCallback` 走准入，拒绝/重投/接受三态分别计数并进状态面；
   - 操作者单位姿口合成最小身份，不再是绕过准入的后门；
   - `Stop` / `CancelStop` / recovery / 退出不再写 `Twist`，改发 `v9.stop_request/1`（限流 0.5 s、边沿 force）；
   - 取消路径**先停止请求后取消帧**；
   - 外来取消只认状态帧的 `cancel_seq` 字段，不再匹配 `E_FAR_CANCEL_RECEIVED` 等后端私有词表。
3. `lite3_bt/include/lite3_bt/cancel_origin.hpp`：`cancel_seq` 优先、旧 `seq` 兼容。
4. 九张图/配置：`stop_topic: /lite3/teleop/app_cmd_vel` → `stop_request_topic: /v8/safety/stop`。
5. `scripts/verify/task_lifecycle_probe.py`（新增）、`loc_safety_revoke_probe.py --mode stop`（新增模式）、`check_bt.sh`（纳入 `test_task_identity`）。
6. `docs/contracts/task_lifecycle.md` §8 实现对照（含未实现项与归属）。

## 四、如实登记：本包没做的

| 项 | 现状 | 归属 |
|---|---|---|
| `task_id` / 任务链编号 | 只用 `request_id` 做幂等 | R2-05 |
| `capability_version` / `map_id` / `map_version` 绑定 | BT 入口未校验 | R2-05 / R2-06 |
| `deadline_s`（预算） | 现用 `ttl`（绝对时刻），语义偏"有效性" | R2-05 |
| `TaskAck`/`TaskFeedback`/`TaskResult` 三消息面 | 仍是单一 `/v8/bt/status` | R2-06 |
| 真机速度仲裁 | 未变，仍由 Safety + mux 负责 | 不在本包 |
| 完整装配下的"取消→停车"端到端 | 只证到"停止请求→HOLD + 定位不停"；`/cmd_vel` 出口的 mux/safety 组合归 R2-01/R2-06 | R2-06 |

## 四之二、一轮正式 L1 的整改（2026-12-01）

一轮独立子代理（`workbuddy-l1-r204a` / `l1-sess-r204a`，被审 `8491812b`）判 FAIL，三条 P1：

| P1 | 问题 | 整改 |
|---|---|---|
| 1 | **自锁**：`publishStopRequest` 内部加锁，而 `Recovery::applyLocked` 已持锁调用 ⇒ 出厂 `recovery_mode=skip` 下路径一失败就冻住（实测状态面 4 s 零新增，进程 futex 等待） | 拆成 `publishStopRequestLocked`（调用方持锁）与 `publishStopRequest`（自锁）；recovery 与 StopExecutor 走 Locked 版；探针增 `bt_alive`（3 s 内状态 ≥2 条） |
| 2 | **停止帧被 Safety 全量拒收**：`property_tree` 把数字写成字符串（`"stop_seq":"1"`），Safety 判 `E_VERSION` / `E_SAFETY_FIELD` ⇒ 撤权从未发生，而"有 stop 帧"看起来是通的 | 改为手写 JSON 输出数字类型；探针用公共 schema 校验 BT 实际发出的帧（`stop_frame_schema=true`） |
| 3 | **生产者没迁移**：`mission.goal_wire` 产物 4/4 被 `E_TASK_FIELD_MISSING` 拒收 | `goal_wire(goal, index, total, identity)` 身份必填并校验；`app_runner_execute` 按任务 id 生成 mission/session/robot/gen；探针增 `producer_accepted` |

另修 P2：`gen` 按契约改为必填（缺项即 `E_TASK_FIELD_MISSING`）；接受任务时把入站代次落到
`g_state.exec_generation`，出站停止请求与状态面用同一套代次；台账 `acks_` 上界 512 条；
`StopExecutor` 也改为"先撤权后取消"。

## 四之三、二轮正式 L1 的整改（2026-12-01）

二轮（`workbuddy-l1-r204b` / `l1-sess-r204b`，被审 `7f204758`）判 FAIL：一轮三条 P1 均复现闭合，
新阻断项是 B 上的 **fail-open**。

| 项 | 问题 | 整改 |
|---|---|---|
| **P1（B）** | `kind=path_ref/support_ref` 被受理后不解引用，直接按 `(0,0,0)` 下发；仅带 `points` 也算引用齐备 | 引用类任务要求 `ref` + `points` 齐备，否则 `E_TASK_FIELD_MISSING`；BT 侧在本节点接上解引用器之前**一律拒** `E_TASK_REFERENCE_UNSUPPORTED`（新码，进契约表）；探针加 `reference_fail_closed` |
| P2 | 裸 `seq` 被读成外来取消（实测把活腿停掉） | 解析器只认 `cancel_seq`；旧用例迁移为"裸 seq 不得被当外来取消"；FAR 侧改发 `cancel_seq` 之前该诊断通道视为未接（记在未覆盖项） |
| P2 | 生产者默认 `request` 不含 session，跨运行互判重复 | 默认改为 `mission-session-index` |
| P2 | `task_id` 带中文/超长时 `goal_wire` 抛错 | `app_runner_execute._mission_token` 规范化（非法字符换 `_`、截 64） |

读数：`task_lifecycle` 13 项检查全绿（含 `reference_fail_closed`），框架 443 OK。

## 五、风险与已避开的坑

- **去掉 BT 的零速发布**依赖 mux 的"无源即零速"（`safe_cmd_vel_mux.py` 的 C8 分支）与 Safety 撤权。
  若将来有人把 mux 改成"无源则保持上一帧"，BT 侧就没有兜底了 —— 这条依赖写进
  `docs/contracts/task_lifecycle.md` §4，改动 mux 时必须同步。
- 探针首帧可能落在订阅发现之前（发布者在、订阅端未连上），因此基线发送重试到台账确实记下为止；
  这不是把断言放宽，而是把"首帧丢失"从被测语义里排除。
