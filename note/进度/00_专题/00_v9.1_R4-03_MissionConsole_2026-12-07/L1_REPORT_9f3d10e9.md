# L1 独立复核报告 · R4-03D（T-20261207-19）

- 复核对象：commit `9f3d10e98a88e21c963deb39f9895f5b56c4c0f4`（feat(R4-03D)：同源 CORS、跨域写 403、JSON 强制、XFF 忽略）
- 复核者：qoder（L1 独立 session，只读；仅本报告为写面）
- 环境：容器 r4c-run（/opt/ros1-slam ← /home/jack/ysc-code/ros1-slam），复核时 HEAD = 9f3d10e9…，与受审对象一致
- 基线：72829925；plan_id R4-03D

## 结论

**PASS**（三态通道入串）

## 读数（可复算）

1. `git show --stat 9f3d10e9`：5 文件 +99/−10 —— agent.py、test_tasks_api.py、专题 README、evidence_d/{test_tasks_api,test_executor_ros}.out；作用域仅 console + note 专题目录，与任务卡白名单一致。
2. `grep -n Access-Control-Allow-Origin`：agent.py 仅存 `_cors()` 同源回显（L611），通配 `*` 已全删；静态/动态/二进制三类响应均改走 `_cors()`；同源时回 `Vary: Origin`。
3. `do_POST`：`_same_origin()` 门禁位于函数首部、body 解析与路由之前，跨域→403 `cross-origin write refused` 并审计 `cross_origin`；task POST 强制 `Content-Type: application/json`（含 charset 归一），否则 415。
4. `classify_client`（L98）：仅用 socket 对端 IP（loopback/host-ip/local-cidr/lan）；agent.py 全文无 `X-Forwarded-For`/`X-Real-IP` 引用。
5. 容器内实跑（HEAD=9f3d10e9…）：
   - `test_tasks_api.py`：Ran 9 tests, OK, RC=0（0.347s）
   - `test_executor_ros.py`：Ran 1 test, OK, RC=0（9.327s，仅 rospy ResourceWarning）
6. 新增 3 测试断言核对：403 错源 + health 无 ACAO 头 + 同源 200；text/plain→415；伪造 XFF/X-Real-IP(203.0.113.9)→200（按本地处理）。
7. evidence_d 交叉核对：test_tasks_api.out 9/9 OK RC=0；test_executor_ros.out 1/1 OK RC=0 —— 与实跑一致。

## 观察（不影响本次判定）

- O1：工作树 `subprojects/console/console/__pycache__/agent.cpython-38.pyc` 为未跟踪字节码，仍含旧 `*` 字符串（二进制命中）；未入提交，建议不入库即可。
- O2：GET 不做 Origin 门禁，靠“无通配 ACAO”使浏览器跨域读被拦截；与 README §7 口径一致，非缺陷。
- O3：无 Origin 的本地 POST（curl/CLI）放行，符合设计。

## 边界

令牌/过期/远程认证属 D3.2，本切片仅登记，不在判定面内。

- 被审提交（全）：`9f3d10e98a88e21c963deb39f9895f5b56c4c0f4`（qoder 补记，供 Bridge 绑定核验）
