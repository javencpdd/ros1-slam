# R4-03A Mission Console 盘点与契约缺口（2026-12-07）

> 任务卡 `T-20261207-16` · 计划 `R4-03` 切片 A · 基线 `0248e06e` · 前置：R3-06（收口）、R2-06（done）、R1-05（L1 PASS）；OPN-06 已签发 **D1.1/D2.1/D3.1/D4.1/D6**（观察网关仍只绑 127.0.0.1；D3.2 另裁）。
> 本切片**只盘点与列缺口，不改行为**。设计依据：[09 Mission Console](../../../计划书v9.1/09_MissionConsole任务控制台架构.md) §11 CON-T01–10、[08](../../../计划书v9.1/08_Visualization独立可视化系统架构.md)。

## 1. 现状（源码事实）

| 件 | 事实 | 证据 |
|---|---|---|
| `subprojects/console/console/agent.py`（758 行） | HTTP API：`/api/health`、`/api/stacks`（白名单启停）、`/api/whoami`（按来源 IP）、`/api/voxels/*`、`/api/maps/*`；静态服务 `ui/`；启动时 `validate_stacks()` 禁元字符；审计写 `/tmp/v8-console/audit.log`（文本行）；**无任务提交/取消/状态 API** | agent.py:527/530/455/707/135-142 |
| `ui/assets/console/console.js`（2219 行） | 浏览器**经 rosbridge 直连**：`bridge.advertise`（166）、`bridge.publish`（196，含 3D 目标 `/v8/bt/goal`、起点 `/v8/3d/global/start`、2D goal/initialpose）、`callService('/move_base/cancel')`（1560）、`/rosapi/*`（1918/1930）。页面注释即 "mission + monitor + teleop over rosbridge" | console.js:1/166/196/1560 |
| `ui/assets/console/mission_events.js`（100 行） | 纯函数：`/v8/bt/status` → 任务判定事件（reached / fail 类）；可 node 单测 | mission_events.js:1-30 |
| 权限 | `whoami`：回环/宿主 IP/`LITE3_LOCAL_CIDRS` 为本地，其余远程；远程把本机卡片灰化、`local_only` 栈 agent 侧 403；**无令牌/无主体签名，默认 bind 0.0.0.0 信任 LAN** | agent.py:455/530/707；README §栈与权限 |
| 审计 | append 文本 `audit.log`（client/action/stack/ok/message），**不是 D4.1 的 JSONL 结构，也无任务身份/幂等键/授权结果** | agent.py:135-142 |
| 测试 | `test_agent_contract.py`、`test_mission_events.js`、`test_bt_config.py`、`check_console.sh` | 目录实查 |

## 2. CON-T01～10 缺口矩阵

| ID | 现状 | 缺口（切片归属） |
|---|---|---|
| T01 独立性 | Agent 可无 ROS 启、离线记录浏览（maps.json）；关页面不影响任务 | 需补“主系统无 Console 运行”对照与离线记录浏览实测（B） |
| T02 身份与权限 | IP 判别 + local_only 403；无令牌/CSRF/CORS 策略；浏览器可直写 rosbridge | **浏览器直写路径退役**；本地首版主体=OS/loopback（D3.1）；远程写拒绝；CORS/Origin 最小策略（B/D） |
| T03 任务提交 | 3D 目标由浏览器直发 `/v8/bt/goal`；无原子任务 API、无幂等键、无并发/旧代次负控 | 服务端任务 API：原子任务（map/高度/支撑面）+ 幂等键 + 重复/并发/旧代次拒绝（B/C） |
| T04 生命周期 | 多目标前端状态机 + `mission_events` 判定；3D 无独立 cancel；超时语义未定义 | 服务端快照/重连、乱序/迟到结果、取消 ACK 与物理停稳分离（C） |
| T05 安全与人工会话 | teleop 经 rosbridge；无会话/心跳/断连停止 | 移除浏览器 teleop 直写；人工会话独立心跳+Safety 保护（受限域，E；D3.2 前不做远程） |
| T06 部署管理 | 栈白名单/级联停/pid 身份校验；audit | 错误 master/端口探针、进程存在非 ready、停止前撤权、误伤负控（F） |
| T07 测试方案 | 现有 CLI/CI 入口；Console 未接统一 RunSpec | Console→Verification API 同计划同 digest、run 取消/失败/无效/少跑分母（G） |
| T08 资产操作 | maps/world registry 主源；派生版本机制未见 | 派生新版本、错 hash/路径/并发、冻结图不变、活动任务不静默换图（H） |
| T09 状态与显示 | 每 4 s 重试 stacks；断线日志 | STALE/UNKNOWN 显式、身份一致、只读嵌入（D） |
| T10 审计与报告 | 文本 audit | D4.1 append-only JSONL（主体/动作/任务身份/幂等键/结果/时间），权限 0600，证据链接（B） |

## 3. 实施切片建议（作用域与顺序）

1. **B（R4-03B）服务端任务 API 与审计**：`agent.py` 增 `/api/tasks`（submit/cancel/status，仅本地主体；3D 原子任务：map_id/version、goal、支撑面、start；幂等键；返回 task_id/generation）；审计改 JSONL/0600；**console.js 3D 目标/起点改走该 API**，保留 rosbridge 仅订阅显示与 2D 兼容路径（退役另裁）。
2. **C 生命周期与取消**：重连快照、乱序/迟到、取消 ACK 等待（`/v8/local/cancel_ack`）与物理停稳分离判定；超时不自动重发。
3. **D 权限负控**：伪造身份/跨域/CSRF/过期键/越权任务类型；远程写 403；Origin/CORS 最小化。
4. **E 安全会话（受限域）**：浏览器冻结/Agent 死亡/断连不改变任务；teleop 退出浏览器直写。
5. **F–H**：部署/测试/资产三组按 CON-T 表补证据；G 接 Verification RunSpec。

## 4. 约束

- D3.2 未裁前：观察网关仅 127.0.0.1；Console **远程只读**，不做远程写。
- 不绕过 Safety 唯一出口；Console 不拥有速度/授权；不改冻结判据；不用前端隐藏按钮充当权限边界。

## 5. R4-03B 契约（卡 T-20261207-17；后端已实现、UI 切换待续）

- **API**：`POST /api/tasks`（本地主体；远程 403）
  - body：`{type:"goal3d", idempotency_key, map:{id,version}, generation, start:{x,y,z,yaw}, goal:{x,y,z,yaw,surface_id}}`
  - 幂等：同键同 canonical JSON → 200 返回原 `task_id`（`duplicate=true`）；同键异参 → 409；缺键 → 400。
  - 任务身份：`task_id = "task-" + sha256(key|canonical)[:12]`；响应含 `state=accepted|running|cancelled`、`generation`、`created_at`。
  - `GET /api/tasks/<id>`：状态与最近事件；`POST /api/tasks/<id>/cancel`：仅本地主体，写 cancel 请求并返回 `cancel_ack` 关联字段（ACK 由执行器回填，物理停稳另判）。
  - 越权/非法组合（缺 surface_id、非 map id/version、非 local）→ 4xx 并审计。
- **审计（D4.1）**：`audit.jsonl`（`$DIR/audit.jsonl`，0600，append-only）每行 JSON：
  `{ts, client, local, action, task_id, idempotency_key, result, detail}`；栈启停沿用并迁移为同格式（保留旧 audit.log 只读）。
- **执行器拓扑**：agent 不直连 ROS。`task_executor.py` 在 ROS 可达侧运行，轮询 `$DIR/tasks.dir/`（0600）任务文件，向 `/v8/bt/goal`（含 `goal_task` 身份/代次）与 `/v8/3d/global/start` 发布；回写 `tasks_result.jsonl`（published/ack/cancelled）。文件队列离线可测，容器/宿主路径由部署配置。
- **UI**：`console.js` 的 3D 目标/起点改 `POST /api/tasks`；删除这两处 `bridge.publish`；显示 task_id/generation/duplicate 与取消状态；rosbridge 仅保留订阅与 2D 兼容路径（退役另裁）。
- **测试**：本地 agent 无 ROS 起服；幂等（同/异参）、远程 403、缺字段 400、cancel 关联、audit.jsonl 0600/字段齐、执行器文件队列（无 ROS mock 发布计数）。
- **边界**：不触碰 Safety 唯一出口；不写生产 TF/参数；D3.2 前远程只读。

**后端进度（2026-12-07）**：`agent.py` 已加 `/api/tasks`（submit/status/cancel；本地主体、幂等键→task_id、同键异参 409、缺字段 400、remote write 403）、`audit.jsonl`（0600，主体/任务/键/结果）与栈操作 JSONL 双写；`task_executor.py` 文件队列消费（dry-run/once，先撤后发抑制）；`test_tasks_api.py` 6/6 通过（幂等、冲突、400、取消标记 0600、审计字段/权限、远程判别、执行器 dry-run 消费）。**未完成**：console.js 两处 3D `bridge.publish` 改走 API 与 UI 标识展示。

## 6. R4-03C 身份与取消关联（实现中）

- **mission 由服务端递增**（agent `MISSION.next`），task 响应/GET 含 `mission_id`；GET 另返回 `events`（该 task 的最近 20 条结果，来自 tasks_result.jsonl）。
- **执行器**：start → goal → `goal_task`（latch）顺序发布；身份含 `task_id/mission_id/execution_generation/map_id/map_version/frame=map/reference_type=path`；订阅 `/v8/local/cancel_ack` 与 `/cmd_vel`（只读），取消后记录 `cancel_ack(reason)` 与 **首个零 `/cmd_vel`** 为独立观察（物理停稳仍由导航栈/判据给结论）；取消标记在发布前→`suppressed`，发布后→`cancelled_after_publish` 并等待 ACK。
- **UI**：设起点按钮单独走 `start3d`；带起点的 3D 目标把 start 并入同一 `goal3d` 请求，消除两条异步请求的先后竞态。
- **证据**：`evidence_c/`（6/6 单测 + ROS 集成：goal 帧 map/坐标、goal_task mission=7/task_id/generation/map、ACK 关联 `E_LOCAL_CANCELLED`、cmd_zero 事件；临时 roscore 独立域）。
- **已知语义**：rospy 发布时自动覆盖 `header.seq`（实测置 7 收到 1），任务身份以 `goal_task.mission_id` 为准；重连快照/乱序/超时策略与 ACK≤2s 类判据留待 C 后续或 D。

### 6.1 L1 观察登记（72829925，PASS）

MISSION 进程内计数不持久（重启归 1，mission 仅进程内唯一）；ACK 未校验 payload 内 task_id（单任务假设）；孤儿 `.cancel` 不消费；GET events 读失败静默空；重连快照/乱序/超时与 ACK 时延阈值留后续切片（C 余/D）。

## 7. R4-03D 跨域与伪造来源负控（实现中）

- CORS：删除 `Access-Control-Allow-Origin: *`；仅当 `Origin` 与 `Host` 同源时回显并加 `Vary: Origin`；静/动/二进制响应一致。
- 写请求：任何 POST（tasks/stacks/maps）先查 Origin——跨域→403 并审计 `cross_origin`；同源或无 Origin（本机 curl/CLI）放行；task POST 另强制 `Content-Type: application/json`（否则 415）。
- 来源：`classify_client` 仅用 socket 对端地址；`X-Forwarded-For`/`X-Real-IP` 不参与（测试置 203.0.113.9 仍按本地处理）。
- 证据：`evidence_d/`（单测 9/9、ROS 集成 1/1）。
- 边界：令牌/过期/远程认证属 D3.2 另裁，不在本地首版。

## 8. R4-03E 安全会话边界与 Agent 独立性（实现中）

- 浏览器遥操作/急停直写停用：`publishApp/publishEstop` 仅提示“需独立会话与 Safety 授权”，不再调用 `pub`；`/api/whoami` 增 `capabilities {task_api:true, teleop:false}`。
- Agent 中途死亡联调（正式 normal）：运动中（moving=true）起 Agent → 杀 Agent → 自主任务照常 `ok=true`，GT 0.0007 m ≤0.15、停稳、末 cmd 0；`agent_after_kill` 无进程残留；RUNNER_RC=0。
- 证据：`evidence_e/`（联调 result/whoami/motion/after_kill + 单测 10/10）。
- 边界：浏览器“冻结”等价于观察连接断开（已由 R4-02 切片 C/G 覆盖）；人工遥控恢复需独立会话心跳 + Safety 授权，属 D3.2/后续；未向真机发任何负控。

## 9. R4-03F 部署管理护栏（局部）

- 停止前复核：`stop_stack` 先读容器内 `/proc/<pid>/cmdline`，必须包含 `pid_match`（缺省取 cmd 首词）；不符→拒绝发送任何信号（防 PID/PGID 复用误杀）。
- 启动前拒绝 stale：`stack_state='stale'` 时 `start_stack` 直接拒绝并提示先清场，不覆盖 pidfile。
- 负控单测 `test_deploy_guard.py` 3/3（cmdline 匹配、stale 拒启且无启动命令、身份不符拒 kill）。
- 未见/未做：错误 master 探针、启动后 ready 校验、停前撤权接线（需栈级联与运行器配合）——登记后续 F 余/联合切片。
- 证据：`evidence_f/`（tasks 10/10、guard 3/3、executor ROS 1/1）。

## 10. R4-03G Console 只读 RunRecord（局部）

- `/api/runs`（GET）：扫描 `V8_RUN_RECORDS_DIR`（默认 `data/console/runs`）最多 50 份 JSON 包；输出 spec_id/plan/scenario、复算 digest（sha1(suite_ids)[:12]，与 06 `verification.spec.build_run_spec` 交叉测试一致）、分母与 PASS/FAIL/INVALID/NOT_RUN 计数。
- 负控：suite 重复/缺失/多余、spec_id 不带正确 digest → `verdict=INVALID` 并给 problems；任何 `/api/runs/*` 写 → 405（记录归 06）。
- 不执行判据、不改 RunRecord；只读展示。
- 证据：`evidence_g/`（4/4，含 digest 交叉测试）。

## 11. R4-03H 地图资产护栏（局部）

- 活动任务（accepted/running）下任何 `/api/maps/*` 写 → 409（不静默换图/派生）；cancel_requested 不阻塞（停稳中允许后续换图）。
- regrid 支持 `source_sha256` 期望值：不符 → 409 且不执行 `regrid_map.py`，响应回传实际 sha256；无期望值时回传实际值供登记。
- 负控 `test_maps_guard.py` 2/2；全量回归 tasks 10/10、guard 3/3、runs 4/4。
- 未做：并发派生互斥（LOCK 覆盖脚本执行）、派生版本目录与冻结原图 hash 全链路（需真实 PCD/`build_maps_index.py` 环境）——留 H 余/R4-06。
- 证据：`evidence_h/`。
