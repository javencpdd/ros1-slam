# R4-03 Mission Console 出口评估（2026-12-07）

> 前置：R3-06 收口、R2-06 done、R1-05 PASS；OPN-06 部分签发（D1.1/D2.1/D3.1/D4.1/D6；D3.2 另裁）。本地域完成 A–H，均独立 L1 PASS。

## 1. CON-T01～10 覆盖

| ID | 现状 | 证据 |
|---|---|---|
| T01 独立性 | Agent 可离线启（无 ROS）、关页面/杀 Agent 不影响自主任务 | E 联调：杀 Agent 后 GT 0.0007/0.0036 m 停稳 |
| T02 身份与权限 | IP 判别；远程写 403（tasks）；同源 CORS、跨域 POST 403、XFF 忽略；无令牌（D3.2） | B/D 测试 10/10 |
| T03 任务提交 | `/api/tasks` 原子任务（map/goal/start/surface/generation）；幂等键与 409 | B/C 测试 + ROS 集成 |
| T04 生命周期 | 服务端 mission、`goal_task` 身份、取消前后标记、ACK 与零命令独立观察 | C 集成 1/1 |
| T05 安全与人工会话 | 浏览器 teleop/急停直写停用；Agent 死亡不影响任务；恢复需 D3.2 | E 联调 |
| T06 部署管理 | stale 拒启、停前 cmdline 复核防误杀；错误 master/ready/停前撤权未做（余） | F 3/3 |
| T07 测试方案 | `/api/runs` 复算 digest（与 06 一致）、分母/三态；缺/重/坏 INVALID；写 405 | G 4/4 |
| T08 资产操作 | 活动任务禁换图；regrid source sha256；并发/派生全链路未做（余） | H 2/2 |
| T09 状态与显示 | 每 4 s 重试 stacks；断线日志；RunRecord 只读视图 | A/G |
| T10 审计与报告 | audit.jsonl 0600（主体/动作/任务/键/结果）；栈操作双写 | B/C 测试 |

## 2. 残余（显式）

1. F 余：错误 master 探针、启动后 ready 校验、停前撤权接线（需栈级联/运行器配合）。
2. G 余：与 06 的真实 runner 产物端到端联调（当前以同 digest 与包结构测试证明契约）。
3. H 余：并发派生互斥、派生版本目录与冻结原图 hash 全链路（需真实 PCD/构建脚本）。
4. D3.2：令牌/远程认证/遥操作会话心跳——另件裁定后实施；网关仍只绑 127.0.0.1。
5. 未向真机发送任何负控；所有测试在本地/隔离域。

## 3. 结论建议

本地可达部分已闭环（A–H，提交+证据+独立 L1）；远程/真机与 06 实跑联调挂 D3.2/后续。建议按“本地出口 + 显式残余”认定 R4-03，并把残余登记入 R4-06 前置与 R5 清单。

## 4. 裁决记录

- **2026-12-07 主理人裁决**：R4-03 按“本地出口 + 显式残余”认定；上述 4 类残余挂 R4-06 前置/R5 清单。下一件：起草 OPN-05/07 裁定材料为 R4-04 开路。

## 5. 残余状态更新（2026-12-07 晚）

- **H 并发派生互斥已完成**：`23358429`（regrid 非阻塞锁、忙 409、四路径单释放、锁语义测试；L1 PASS）。H 余项仅剩「派生版本目录与冻结原图 hash 全链路」（需真实 PCD/构建脚本）。
- F 余（错误 master 探针、ready 校验、停前撤权）与 G 余（真实 runner 端到端）、D3.2 远程认证维持原状，未在本轮实施。
- 本更新不改变出口口径（本地出口 + 显式残余）。

## 6. 2026-12-18 OPN-06 补充裁定同步

- Console 远程认证暂不实施、开放权限＋黑名单模式（见 `../00_v9.1_OPN-06_裁定_2026-12-07.md` §6）：`/api/tasks`、`/api/scenarios/dispatch`、`/api/capability` 写接口默认对远程开放；显式黑名单保留 `local_only` 栈、浏览器直写 ROS/遥操作禁用及跨源/Content-Type 校验。
- 本地出口口径不变；真机/ARM 仍 NOT_RUN。

## 7. 2026-12-18 本地残余更新（T-20261218-12）

- **F 残余收口**：Console 栈启动前增加 ROS master 探针（非法/不可达拒绝启动，不执行 nohup）；
  启动后按栈声明的 `ready_topics` 校验就绪（进程存在但缺 ready 话题判失败并清理）；停止前
  `revoke_active_tasks` 对 accepted/running 任务写入 `.cancel` 标记并置 `cancel_requested`（0600），
  然后再走级联/信号；新增负控单测。
- **G 残余收口**：用 06 真实 `python3 -m verification run traversability --quick` 产物（run_spec+records）
  写入运行目录，经 Console `/api/runs` 端到端读取并核对 plan_id/denominator/counts/digest/verdict；
  新测试通过（无伪造 bundle）。
- **H 残余收口**：旧地图编辑/重栅格接口已由 T-20261215-06 退役并从 agent 删除（`test_maps_guard` 验证 404、
  无 `regrid_map.py`/`acquire_regrid`）；`/api/maps/refresh` 仅运行 `build_maps_index.py` 重建 UI 索引且
  受活动任务 409 护栏，脚本只写 `ui/assets/data/maps.json` 与 UI 预览、不写 `data/maps` 源图/registry；
  原“派生版本目录”入口随旧编辑/重栅格退役不再存在，残余按已退役闭环；真机/ARM 仍 NOT_RUN。
- **边界**：只改 Console 侧护栏与测试/文档，不改 Safety 唯一出口、tasks 队列语义或判据阈值；只 commit 不 push；
  证据 `note/进度/00_专题/00_v9.1_R4-03_RESIDUAL_2026-12-18/`。
