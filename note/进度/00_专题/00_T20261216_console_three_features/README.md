# T-20261216-01 · Console 三功能施工与实测证据

> 日期：2026-12-16　施工：`qoder@console-features-01`（代次 1）
> 范围：`subprojects/console`、`subprojects/locomotion_lab`（引用复用，未改）、本证据目录。
> 真机 / ARM：**NOT_RUN**（本卡全部为 Console/纯逻辑与本地无头 MuJoCo 证据；只 commit 不 push）。

## 1. 三项能力实现

### 1.1 BT 编排树查看（只读）

- 后端 `console/bt_tree.py`：
  - `GET /api/bt/trees` 枚举 `navigation/platform/nav_bt/trees/*.xml`，返回默认树、`builtin_status_trees`、
    每棵树的 `name/file/ok/main_tree_to_execute/node_count/sha256`；坏 XML 标 `ok:false,error`，不抛 500。
  - `GET /api/bt/tree?name=<file>` 解析并返回结构化树（`BehaviorTree` 根、节点 `tag/name/attrs/children`、
    `main_tree_to_execute`、`sha256`、`node_count`）；树名仅允许安全文件名，拒绝目录穿越与未知文件
    （未知 404、非法 400），**不返回 XML 原文**。
- 前端（`ui/console.html` 任务板块右侧 `#bt-tree-card`、`ui/assets/console/console.js`）：
  - 树选择/刷新、文件名/主树/节点数/sha256 元信息；按 `/nav/bt/status`（`MissionEvents.parseStatus`）
    对同名节点叠加状态颜色与 badge（RUNNING/SUCCESS/FAILURE/IDLE），并显示 status 里的 tree/root/event/seq。
  - **查看为只读**；实际使用沿用既有执行通道：任务板选目标→发送（`/nav/bt/goal`，由 `bt_console` 写入并执行），
    或从作业栈启动 `bt_console`。单目标树切换在 `bt_console.launch` 已支持 `tree_file:=<file>`
    （默认 `navigate_with_planner.xml`；实查 `bt_navigation.launch` 使用 `navigate_with_action.xml`）。
    Groot2 仍走 ZMQ 5555（UI 仅提示，不建立连接）。
- 测试：`test_bt_tree.py` 5 条（列表/解析/坏树/穿越/未知/默认树）。

### 1.2 地形能力表（Beta 后验）

- 纯逻辑/持久化 `console/capability.py`：
  - 地形定义 4 种（每块 4.0 m）：`flat` 平地；`slope` 12.5° 上坡（10–15° 中值）；
    `irregular` 确定性 1–3 cm 起伏块（`random.Random(20261216)`）；`steps` 3 级 × 12.5 cm 台阶
    （10–15 cm 中值，踏面深 0.5 m，3.0 m 宽，末端平台到 x=4.2 m）。
  - 速度默认 `0.2/0.3/0.4 m/s`；每格默认 30 次；失败原因枚举 `fell/stuck/timeout/unstable/other`。
  - 记录校验后追加到 `data/console/capability/trials.jsonl`（0600＋flock）；按 `robot×terrain×speed` 聚合：
    `S/F/n`、失败分布、成功试验的平均通过时间、`Beta(α=S+1, β=F+1)` 的均值/标准差、保守成功率
    `max(0, mean-std)`、精确 95% 区间（正则不完全 Beta＋二分）；`n<30` 标 `small_sample`。
- 无头 MuJoCo 实测器 `console/capability_runner.py`（未改 `locomotion_lab`，只复用
  `subprojects/locomotion_lab/dynamics/mj_dreamwaq_walk.py` 的观测/PD/姿态函数）：
  - 资产在仓外 `~/.cache/lite3-policy-staging-20261109`（默认策略 `lite3_walk_policy.onnx`，
    输入 `[1,270]`），解释器 `~/.cache/mujoco-demo-venv/bin/python`（numpy 1.24.4 / mujoco 2.3.7 /
    onnxruntime 1.16.3）；可用 `LITE3_DEMO_ROOT`/`LITE3_DEMO_PY` 覆盖。
  - 判据：`success` 为机体 x ≥ 4.0 m（通过时间=仿真时间）；摔倒 `fell` 为相对局部地形高度 < 0.12 m
    或倾角 cos < 0.5（>60°）；`unstable` 为非有限状态/动作；`stuck` 为连续 5.0 s 前进增量 < 0.1 m；
    超时 `timeout` 为超过 `max(15, 2.25 * 4.0 / speed)` s；50 Hz 策略、PD 力矩 25*(q_target−q)−0.5*qvel 限幅。
  - 每次试验种子按 terrain→speed→trial 顺序递增（`seed_base=0`），状态写
    `data/console/capability/runs/<run_id>.json`、逐次明细写 `<run_id>.details.jsonl`。
- 后端 API（`console/agent.py`）：
  - `GET /api/capability/summary?robot_id=`、`GET /api/capability/trials?limit=`、
    `GET /api/capability/assets`、`GET /api/capability/runs`、`GET /api/capability/runs/<id>`；
  - `POST /api/capability/trials`（JSON、仅本地客户端，单条或 `{trials:[...]}` ≤200 全量校验后落盘）；
  - `POST /api/capability/bench`（JSON、仅本地，校验资产/解释器/参数，单活跃批次，冲突 409，202 返回 run）。
- 前端（任务台 ③ MuJoCo / ONNX 板块 `#capability-card`）：四地形说明、批量运行（robot/policy/
  trials/speeds/heading hold/进度条/日志/轮询）、手工录入、汇总表（机器人/地形/速度/n/成功失败/
  平均通过时间/Beta αβ/后验均值/标准差/保守 p/95% CI，小样本黄行）。
- 测试：`test_capability.py` 7 条、`test_capability_runner.py` 6 条、`test_console_features_api.py` 4 条
  覆盖 Beta 数值、精确区间、校验/落盘/汇总、资产参数校验与 CLI 组装、HTTP 路径。

### 1.3 路网保守风险规划

- 纯逻辑 `console/route_planner.py`：
  - 路网 `nodes`（dict / id 字符串列表 / `{id,x,y}` 列表）与 `edges`：
    `{id,from,to,length_m(>0),terrain}`；网络默认双向，`directed:true` 可设单向，
    `bidirectional:true` 可逐边覆盖；上限 500 节点/2000 边；校验重复节点/边、未知端点、自环、长度。
  - 每条边按能力表中同地形的**每个速度**展开为平行候选边；通过时间取
    `mean_pass_time_s × length_m / terrain_length_m`（即 4 m 实测比例缩放，缺时间时回退 `length_m/speed`）；
    保守成功率 `p = max(0, min(1, posterior_mean − posterior_std))`；
    风险 `risk = −ln(p)`；代价 `cost = time_s + λ × risk`（λ≥0，默认 1.0）。
  - Dijkstra 最小化总代价；路线成功率 `exp(−Σrisk)=Πp_i`；结果给出逐步 `edge/terrain/speed/time/
    probability/risk/cost`、总时间/风险/代价、成功率、`explored`、`skipped`（无能力或 p≤0 的候选）。
  - 失败关闭：没有匹配能力返回 `verdict=NO_ROUTE, reason=E_ROUTE_NO_CAPABILITY`；
    无可用路径返回 `reason=E_ROUTE_NO_PATH`；不会编造概率。
- 后端：`POST /api/route/plan`（JSON 必需，读取当前 trials 并汇总后规划；因此远程只读查询可调用，无写盘）。
- 前端（新页签 ⑥ 路网风险规划 `#panel-route`）：内置示例 `ui/assets/console/route_sample.json`
  （5 节点/8 边 `demo_test_yard`，只含节点坐标与边长度/地形，无伪造能力值），可编辑 JSON、应用、
  选择机器人/起点/终点/λ，结果表展示每段速度/时间/概率/风险/代价与公式/跳过项详情。
- 测试：`test_route_planner.py` 6 条（公式恒等/λ 保守性/并行速度选择/NO_ROUTE 两因/网络校验/缩放）。

## 2. 实测能力表（真实运行，非伪造）

- 运行命令（真实执行，非模拟数据）：
  `~/.cache/mujoco-demo-venv/bin/python subprojects/console/console/capability_runner.py --robot lite3 --policy lite3_walk_policy.onnx --trials 30 --speeds 0.2,0.3,0.4 --terrains flat,slope,irregular,steps --quiet`
- 运行 `run_id=20261216-123336-8f164f`，`2026-12-16T12:33:36` → `12:36:35`（墙钟 2 分 59 秒），
  `total_trials=360 / completed=360 / passed=279 / failed=81`，`error=""`；`trials.jsonl` 360 行、
  `invalid_lines=0`，全部 `source=mujoco_bench`、`robot_id=lite3`。
- 资产：`lite3_walk_policy.onnx` sha256 `881b6604494f…`，`Lite3.xml` sha256 `9f2fb022793b…`；
  `heading_hold=true`，`seed_base=0`（每地形×速度×trial 顺序递增种子）。
- 归档副本：`capability_summary.json`（sha256 `7a9d900b3a34…`）、
  `capability_trials.jsonl`（`71e22a8fd311…`，360 行）、
  `capability_run.json`（`3427b592a21a…`）、`capability_details.jsonl`（`c728ebbc3687…`，360 行逐次位姿/明细）。

| 地形 | 速度 m/s | n | 成功/失败 | 失败原因 | 平均通过时间 s | Beta(α, β) | 后验均值 | 后验标准差 | 保守 p=mean−std | 95% CI |
| --- | ---: | ---: | ---: | --- | ---: | --- | ---: | ---: | ---: | --- |
| 平地 (`flat`) | 0.2 | 30 | 30/0 | — | 6.74 | (31, 1) | 96.9% | 3.0% | 93.8% | 88.8%–99.9% |
| 平地 (`flat`) | 0.3 | 30 | 30/0 | — | 4.23 | (31, 1) | 96.9% | 3.0% | 93.8% | 88.8%–99.9% |
| 平地 (`flat`) | 0.4 | 30 | 30/0 | — | 3.67 | (31, 1) | 96.9% | 3.0% | 93.8% | 88.8%–99.9% |
| 10–15° 坡 (`slope`) | 0.2 | 30 | 29/1 | stuck:1 | 7.15 | (30, 2) | 93.8% | 4.2% | 89.5% | 83.3%–99.2% |
| 10–15° 坡 (`slope`) | 0.3 | 30 | 30/0 | — | 5.33 | (31, 1) | 96.9% | 3.0% | 93.8% | 88.8%–99.9% |
| 10–15° 坡 (`slope`) | 0.4 | 30 | 30/0 | — | 4.69 | (31, 1) | 96.9% | 3.0% | 93.8% | 88.8%–99.9% |
| 不规则地面 (`irregular`) | 0.2 | 30 | 25/5 | stuck:4, fell:1 | 7.40 | (26, 6) | 81.2% | 6.8% | 74.5% | 66.3%–92.5% |
| 不规则地面 (`irregular`) | 0.3 | 30 | 30/0 | — | 4.44 | (31, 1) | 96.9% | 3.0% | 93.8% | 88.8%–99.9% |
| 不规则地面 (`irregular`) | 0.4 | 30 | 30/0 | — | 3.75 | (31, 1) | 96.9% | 3.0% | 93.8% | 88.8%–99.9% |
| 10–15 cm 台阶 (`steps`) | 0.2 | 30 | 0/30 | fell:29, stuck:1 | — | (1, 31) | 3.1% | 3.0% | 0.1% | 0.1%–11.2% |
| 10–15 cm 台阶 (`steps`) | 0.3 | 30 | 3/27 | fell:27 | 4.89 | (4, 28) | 12.5% | 5.8% | 6.7% | 3.6%–25.8% |
| 10–15 cm 台阶 (`steps`) | 0.4 | 30 | 12/18 | fell:18 | 4.32 | (13, 19) | 40.6% | 8.5% | 32.1% | 24.5%–57.8% |

（`small_sample` 全为 `false`（n=30 已达阈值）；失败格的平均通过时间 `—` 表示无成功样本；
成功率随速度提高的趋势来自实测：`steps` 0.2→0.4 成功 0→12/30；`irregular/slope` 低速更易卡住。）

## 3. 路网规划样例计算（使用第 2 节实测能力表）

用第 2 节实测 360 条能力表与 `ui/assets/console/route_sample.json`（`demo_test_yard`，A→F）实算，
完整输出归档 `route_sample_plan.json`（sha256 `d9d8e04c4e01…`）：

- 规划结果（λ=1.0）：`ROUTE`，`AC_flat`（4 m，0.4 m/s，p=93.8%，t=3.67 s，risk=0.0635）→
  `CF_irregular`（6 m，0.4 m/s，p=93.8%，t=5.63 s，risk=0.0635）；
  总 `time_s=9.30`、`risk=0.1270`（=2×−ln(0.9385)）、`total_cost=9.427`、`success_probability=0.8807`
  （=0.9385²），`explored=4`，`skipped=[]`，`capability_trials=360`、`invalid_lines=0`。
- λ 敏感性（同一实测表）：λ=0.0→cost 9.300；λ=1.0→9.427；λ=5.0→9.935，三者路径相同，
  因为该最短路两段能力均为 30/30、保守 p 相同且时间最短的 0.4 m/s 占优；
  “λ 越大越保守”的换路行为由单测 `test_lambda_prefers_safe_slower_route`（合成能力表）覆盖。
- 失败关闭：测试覆盖 `NO_ROUTE` 两因（`E_ROUTE_NO_CAPABILITY`、`E_ROUTE_NO_PATH`）与保守 p=0 候选跳过。

## 4. 测试与门禁读数

- 聚合单测（Console 目录）：
  `python3 -m unittest test_bt_tree test_capability test_route_planner test_capability_runner test_console_features_api test_console_ui_features test_agent_contract test_runs_api test_tasks_api test_maps_guard test_voxel_stream`
  → **Ran 72 tests, OK**（其中本卡新增 32 条：5+7+6+6+4+4；既有 Console 相关 40 条同跑无回归）。
- 前端语法/既有测试：
  - `node --check subprojects/console/console/ui/assets/console/console.js` → OK
  - `node subprojects/console/console/test_mission_events.js` → ALL PASS（0 failures，42 条 PASS）
  - `bash -n subprojects/console/console/check_console.sh` → OK
  - `git diff --check` → OK
- `check_console.sh` 实跑：**22 PASS / 1 SKIP / 1 FAIL（rc=1）**；新增资产/语法/单测项均 PASS；
  唯一红项是**既有** `FAIL BT config profile keys`——`test_bt_config.py` 检查的是
  `navigation/platform/nav_bt/config` 与 `bt_console.cpp` 的键集合（当前 demo profile 缺键/code 多键，
  属本卡作用域外的既有漂移，本卡未改 `nav_bt`、未改 `test_bt_config.py`）；`voxels` 因未运行流为 SKIP。
  未把该既有红算作本卡结果，也未修。
- 宿主环境无 `rospy`，既有 `test_executor_ros.py` 无法在宿主运行（未纳入本卡新增测试；不宣称通过）。
- 浏览器验证边界：用临时 agent（`127.0.0.2:8780`＋临时数据）确认页面加载 6 个页签、BT 树 16 节点、
  能力表 4 行 Beta 数值、路网示例 5 节点 8 边均正常渲染，页面 API/静态请求均 200、无 JS 控制台异常
  （仅无 rosbridge 时预期 websocket 失败）。但当前会话内置浏览器面板不可见，**原生指针点击与截图
  未验证**（未绕过面板权限做脚本点击）；按钮对应的后端 API/静态测试已覆盖。已在真实 agent
  `127.0.0.1:8780` 之外使用临时端口/临时数据，测试后已停止临时 agent，真实 agent 保持未动。
- 本卡改动文件：
  - 新增：`subprojects/console/console/bt_tree.py`、`capability.py`、`capability_runner.py`、
    `route_planner.py`、`test_bt_tree.py`、`test_capability.py`、`test_capability_runner.py`、
    `test_route_planner.py`、`test_console_features_api.py`、`test_console_ui_features.py`、
    `ui/assets/console/route_sample.json`
  - 修改：`subprojects/console/console/agent.py`、`check_console.sh`、`README.md`、
    `ui/console.html`、`ui/assets/console/console.js`、`ui/assets/console/console.css`
    （含上一轮已实现但同卡未提交的 6 板块页签拆分）。

## 5. 边界与约束

- 真机 / ARM 实载 **NOT_RUN**；本次能力实测仅本地无头 MuJoCo 的 `lite3` 策略；
  其他机器人可用同一 API/手工录入或提供 `LITE3_DEMO_ROOT` 下策略与 MJCF 运行（本次未提供其他机器人资产）。
- 不新增含 `v8` 的新命名；历史失败证据不回改；`/home/ysc` 只读未触碰；只 commit 不 push。
- `data/console/` 为运行期忽略目录；本证据目录保存运行产物副本，不新增可执行代码。
