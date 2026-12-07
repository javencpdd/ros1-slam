# L1 独立复核 · R4-03H2 · 8c3bdb0300e10716cd58ec1b271ef4a53a86f001

- 任务：T-20261207-55；日期 2026-12-07；模式：只读复核（`subprojects/console/console`）。
- 结果：**FAIL**（功能面通过，代码面存在真实缺陷）。

## 1. Diff 与控制流

- 新增 `REGRID_LOCK`、`acquire_regrid()`（`blocking=False`）、`release_regrid()`；regrid 路由在参数校验与 `source_sha256` 比对之后才 `acquire_regrid()`，失败即审计 `map_regrid/reject` 并 409 `another regrid is in progress`。✓
- 临界区释放逐路径核对，**无双重释放、无泄漏**：`run_script` 异常分支显式 `release_regrid()` 后 return（不进入外层 finally）；`returncode != 0`、`build_maps_index.py` 异常、成功三条路径均由外层 `try/finally` 恰好释放一次。✓
- **缺陷 1（阻断项）**：`agent.py` 顶层锁定义被写坏。第 47 行已定义 `REGRID_LOCK`，第 157 行又以 `REGRID_LOCK = threading.Lock()  # … if False else None  # placeholder; LOCK is shared below` 二次定义，把旧占位语句残片（`if False else None`、“LOCK is shared below”）塞进注释，属明显坏编辑的残留；同名全局重复绑定。当前因二次绑定同样是非阻塞 `threading.Lock()` 且 helpers 调用时查全局，功能暂未劣化，但语义载体已不可读、后续维护必炸。
- **缺陷 2**：同一 hunk 将 `TASK_LOCK` 由 `None`（注释明示“LOCK is shared below”）静默改为 `threading.RLock()`。全仓检索 `TASK_LOCK` 仅此一处引用，暂无行为影响，但属未申报的附带改动，需登记或还原。
- 测试：`test_regrid_mutex_nonblocking` 仅覆盖 helper 层的同进程二次 acquire 失败与释放后可再取；未覆盖 HTTP 并发第二请求 409 路径（H2 判据由人工/后续用例兜底，本次不单独判负）。

## 2. 复跑读数（本机，工作树 = 提交树 HEAD 8c3bdb03）

```
python3 -B test_maps_guard.py   → Ran 3 tests, OK, rc=0（与 evidence_h2/test_maps_guard.out 一致）
test_tasks_api                   → OK, rc=0
test_deploy_guard                → OK, rc=0
test_runs_api                    → OK, rc=0
test_agent_contract              → OK, rc=0
```

## 3. 行为判据

- active task 409、hash mismatch 409 均在取锁之前发生（源码顺序：active-task 守卫 → 参数/命名/路径 → sha256 → 数值参数 → acquire）；锁只包住真正的派生（regrid + 索引刷新）。✓
- 409 拒绝路径新增 `audit_json(..., 'map_regrid', result='reject')`，审计未削弱。✓

## 4. 边界

- 提交仅 3 个文件：`agent.py`、`test_maps_guard.py`、`evidence_h2/test_maps_guard.out`，均在本专题目录与 console 工作区；无远端操作、无 ROS/真机面。✓

## 结论

判定 **FAIL**：并发互斥的控制流与释放计数正确、5 套件全绿，但 `agent.py` 第 157 行残留坏编辑（同名 `REGRID_LOCK` 二次定义＋占位语句碎片入注释）且静默改写 `TASK_LOCK`，须修复为单一清晰定义（或还原 `TASK_LOCK = None` 占位）后重提复评。修复面极小，预计一次重跑即可转 PASS。

SHA-256/提交：`8c3bdb0300e10716cd58ec1b271ef4a53a86f001`