# T-20261223-04 C：耗时计算移出 ROS 回调与共享锁

> 边界：仅 x86 受控测试；真机与 ARM **NOT_RUN**；不 push。

## 1. 实现

- `live.py` 新增 `LatestOnlyWorker`：单工作线程、submit 非阻塞、按 lane 只保留最新待计算请求（snapshot 独立 lane 不被 heartbeat 覆盖），记录 submitted/dropped/processed，支持 wait_idle/close；请求携带不可变原文与 token。
- `scan_local_bridge.py`：`~live_compute_async` 默认 true（测试契约显式 false 保持同步确定性）。快照/心跳/旧全量回调只把原始数据提交到工作线程并立即返回；校验、快照/心跳评价与路线检查在 worker 中执行。`_publish_live_state` 仅在任务 token 为最新且 `live_job_epoch` 未变时应用结果；取消/停车/故障/block 都会递增 epoch，旧结果即使计算完成也无法回写或覆盖取消/故障/停车，不能凭旧结果发令。
- 发令路径 `on_scan_cmd` 发布锁内再次执行 runtime 轻量校验并原子发布；旧结果与输入代次不匹配时直接丢弃；慢计算期间 cloud/pose 回调继续更新，取消立即零速。

## 2. 验证（容器 98 tests OK）

- `evidence/tests/traversability.txt`：新增 `test_latest_only_worker_drops_queued_requests`（只保留最新请求、dropped>=3、最终处理 latest 4）与 `test_async_live_callbacks_do_not_block_and_cancel_wins`。
- 慢计算实测：将 `evaluate_live` 注入 120 ms 延迟后，快照+心跳 ROS 回调总耗时 `async_live_callback_ms=1.667`（<50ms 断言通过）；随后 cancel 立即零速，旧结果不回写；`eval_calls=1` 说明未重复计算。
- 既有 6000 格+100 心跳计数保持 `evaluate_calls=1`；桥侧 `evaluate_calls=0/route_live_calls=0/view_path_calls=0`。
- 结论：当前回调/P99 与锁等待已远低于 1s 源龄门限，单进程工作线程+latest-only 队列足够，**本轮不需进程拆分或 C++ 重写**；后续若实测出现持续高延迟再评估。

## 3. 残余边界

- 真机与 ARM **NOT_RUN**；本轮未新增 Gazebo 运行。
- `local_native` 原生规划仍走既有 PlannerWorker 进程，控制发布锁内已有 `check_active_route` 原子复核；本卡异步队列主要覆盖 SCAN 桥回调。本轮未测跨进程 P95/P99 全量分布，仅记录上述慢计算注入读数。
