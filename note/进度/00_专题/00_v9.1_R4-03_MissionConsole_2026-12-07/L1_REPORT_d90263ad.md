# L1 独立复核报告 · R4-03B · d90263ad

- 被审 SHA：d90263adc25fd01fb6e8f269cfd5a3889601ef9e（功能）；后续 b59f03f47ad2ac61dab4d9ba69f4c42140d5b184 仅改 console_syntax.out（宿主 node v24 证据）
- 任务卡：T-20261207-17；复核环境：r4c-run（容器内仓库 HEAD=b59f03f4）；方式：只读，测试与临时运行目录均在 /tmp
- 复核时间：2026-12-06（容器内时钟 2026-12-07 04:55 CST 前后）

## 1. 提交面
git show --stat d90263ad：6 文件 +78/-21 —— agent.py、task_executor.py、ui/assets/console/console.js、evidence_b/{test_tasks_api.out,console_syntax.out,bridge_publish_count.txt}。作用域内；README 未随本提交改动（契约文档已在 768acaea 落地），属观测项非缺口。

## 2. 代码审读（逐项）
- validate_task：goal3d 必须 goal 且 goal.x/y 数值 + goal.surface_id；start 可缺省（若给须 x/y 数值）；start3d 必须 start；TASK_TYPES=(goal3d,start3d)。符合卡面。
- 幂等：task_id_for 仅对 idempotency_key 做 sha256 取前 12；同 canonical 请求→200 duplicate:true 同 task_id；同 key 不同 payload→409。
- 远程写拦截：do_POST 在读取 body 之前对 api/tasks* 做 classify_client，非本地→403 并记 audit（task_write/reject）。
- 取消：POST api/tasks/<id>/cancel → state=cancel_requested，写 .cancel（0600，JSON 含 task_id/requested），返回 cancel_ack:null 与 note（本地 ACK/物理停止由执行器另记），audit 记 task_cancel。
- audit.jsonl：O_APPEND 0600，字段 ts/client/local/action/task_id/idempotency_key/result/detail（detail 截 300）；栈操作双记（audit_json stack_<op>）。
- 执行器：发布前若 .cancel 存在→append_result suppressed(“cancel before publish”) 并 os.replace 入 done/；publish 按 request 是否含 goal/start 分别发布 /v8/bt/goal、/v8/3d/global/start。

## 3. 实跑读数（r4c-run，全新）
- python3 subprojects/console/console/test_tasks_api.py：Ran 6 tests，OK，RC=0。
- 手工起 agent（port 18883，临时 V8_CONSOLE_RUN）：A 首提 200 duplicate:false task-9f9f5111f7b2；B 同 key 同 payload 200 duplicate:true 同 task_id；C 同 key 改 goal 409 "idempotency key reused with different payload"；D 缺 surface_id 400 "goal.surface_id required"；E cancel 200 state=cancel_requested cancel_ack:null + separation note；.cancel 与 audit.jsonl 均 mode 600；audit 6 行字段齐全（首行含 ts/client/local/action/task_id/idempotency_key/result/detail）；kill 收尾。GET /api/tasks 返回 404（仅 POST，预期）。

## 4. UI 审读
console.js：bridge.publish 仅 1 处（行 222，pub() 辅助定义内部）；3D 起点分支（行 1377）apiTask type=start3d、3D 目标分支（行 1403）apiTask type=goal3d，均带 idempotency_key(taskKey) 与 map=taskMap()；2D 路径 /initialpose、/move_base_simple/goal 原样保留。

## 5. 证据交叉核对
- evidence_b/test_tasks_api.out：Ran 6 tests OK RC=0（与实跑一致）。
- evidence_b/console_syntax.out：node --check OK (host node v24) RC=0（b59f03f4）。
- evidence_b/bridge_publish_count.txt：1（与 grep 实测一致）。

## 6. 边界与遗留
BT goal_task 身份发布、ACK/物理停止接线属下一片（C），本提交未越界；2D 兼容保留。观测项（不阻塞）：publishStart 3D 分支在 apiTask 后无条件 log ok（拒绝时 apiTask 自身已记 err）；agent.py 第 153 行 TASK_LOCK 占位死代码为基线既有。

## 结论
PASS。1–6 项均符合卡面与契约；实测与证据一致，无 FAIL 级异常。
