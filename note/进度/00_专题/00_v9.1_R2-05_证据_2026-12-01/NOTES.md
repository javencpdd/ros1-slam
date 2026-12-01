# R2-05 阶段证据索引（能力编排与安全换选）

> 时间：2026-12-01 CST｜任务卡 `T-20261201-04`
> 复现：见 `_commands.txt`；哈希：`_sha256_manifest.txt`；契约：`docs/contracts/swap_handoff.md`

## 一、读数

| 文件 | 证明什么 | 结论 |
|---|---|---|
| `live/swap_safety.json` | 换选五步对**真实 Safety** 的顺序、代次与单写者 | PASS |
| `offline_tests/test_swap_sequence` | 顺序/回滚/代次/单写者（6 例，含变异验证） | OK |
| `offline_tests/test_capability_selection` | 角色/能力/执行域/等价候选归因 + BT 清洁度 + MoveBase 兼容边界（11 例） | OK |
| `offline_tests/framework.log` | 框架全量 | 460 OK |
| `offline_tests/bt_host.log` | BT 宿主套件（含 task_identity） | 全绿 |

`live/swap_safety.json` 关键读数：

- `step_order = [revoke, wait_stopped, drain, bump, start, permit]`（顺序被钉住）
- `generation 0 → 1` 且 `generation_moved_forward=true`（**代次由 Safety 增**，本模块只读回）
- `single_writer_peak = 1`（交接窗口无双写）
- `resumed_tasks = []`（旧任务不复活）
- `permit = refused:E_SAFETY_NO_PERMIT`（换选后 Safety 停在 HOLD，运行期无 enable 入口）
- `safety_status_tail` 含 `stop_suppressed:900001` / `permit_reject:E_SAFETY_NO_PERMIT`

## 二、本轮改了什么

1. **新增 `framework/swapsequence.py`**：五步换选 + 失败回退；`SwapGate` 接口把"撤许可/停稳/代次/授权"
   留给 Safety 实现，顺序判据留在纯 Python 可单测。
2. **新增 `framework/safety_bridge.py`**：对真实 Safety 的实现（`RosSafetyGate`）。
   撤许可走 `v9.stop_request/1(scope=all)`；停稳看状态面是否离开 ACTIVE；代次**只读回**；授权走
   `v9.permit_request/1`。
3. **`framework/execution.py` 新增 `select_component`**：按角色/能力/执行域选组件，四种拒绝都能归因，
   等价候选必须显式指定（`prefer` 一个都没命中就报 `E_SELECT_AMBIGUOUS`，不按名字静默取第一）。
4. **`framework/hotswap.py`**：`apply` 对命令所有者（`command_topic`）直接拒绝（`E_SWAP_NEEDS_GATE`），
   换选入口统一导出 `guarded_swap`；`apply*` 仅用于无命令/无许可组件。
5. **判据测试**：`test_swap_sequence`（6 例，用变异体验证过"跳过撤许可必红"）、
   `test_capability_selection`（11 例，含 BT 源码清洁度与 MoveBase 兼容边界扫描）。

## 二之二、一轮正式 L1 与整改

一轮（`workbuddy-l1-r205a` / `l1-sess-r205a`，被审 `a7d6e301`）判 FAIL：

| 项 | 问题 | 整改 |
|---|---|---|
| **P1（A）** | `select_component` 全仓无生产调用，Assembly 仍只按 `component:` 装配；且不校验 `execution.robot_id`，反例可选中 `robot_lite3` 而目标是 `test_b` | 新增 `runtime.resolve_roles()`：实例可只写 `role:`（配 `prefer/requires/exclude/robot_id`），Assembly **构造期**解析成组件；`select_component` 增 `robot_id` 过滤与 `E_SELECT_ROBOT`；补 3 例（角色解析/缺字段拒绝/机器人身份反例） |
| P2 | 非 ACTIVE 起点换选会"先退净再换代次失败且不回滚" | `guarded_swap` 增 `precheck`：起点不在 `ACTIVE/READY` 直接 `E_SWAP_NOT_ACTIVE`，旧装配不动 |
| P2 | `E_SWAP_NEEDS_GATE` 无回归 | 补 1 例：命令所有者走 `apply` 必拒 |
| P2 | `permit=refused` 被当成"重新授权成功" | 拆成 `permit_outcome`（granted / refused:code）与 `permit_regranted`；探针 reason 明确写"被受理但**未**重新授权" |

读数更新：`framework 465 OK`、`test_swap_sequence 7 OK`、`test_capability_selection 15 OK`，
`live/swap_safety.json` 仍 PASS（`step_order=[precheck, revoke, wait_stopped, drain, bump, start, permit]`）。

## 二之三、二轮正式 L1 与整改

二轮（`workbuddy-l1-r205b` / `l1-sess-r205b`，被审 `bc17b176`）判 FAIL：

| 项 | 问题 | 整改 |
|---|---|---|
| **P1-①** | 清单加载只保留 `kinematics`，`capability` 整份被丢掉 ⇒ 任何 `requires` 恒判能力不满足 | `config.load_components` 保留 `capability` 全文；补 1 例 |
| **P1-②** | role-only 只停在孤立函数层：`load_graph` 强制 `component:`，生产图 41/41 仍写死组件 | `config.load_graph(path, catalog=None)` 支持 `role:/prefer/requires/exclude/robot_id`，加载期解析（缺 catalog 直接 `E_CFG_ROLE_UNRESOLVED`）；补 3 例（角色图解析/无 catalog 拒/能力字段存在） |
| **P2** | `precheck` 放行 `READY`，而 READY 无许可可撤 ⇒ 退净后换代失败且不回滚 | precheck 只接受 `ACTIVE`；README 与契约同步 |
| **D** | 无"局部目标不强求全局规划"的专项证据 | 增 1 例：`graph_local_native.yaml` 含 `local_planner` 且不含 `global_planner` |

读数更新：`framework 469 OK`、`test_swap_sequence 7 OK`、`test_capability_selection 19 OK`；
`live/swap_safety.json` 仍 PASS（`permit_outcome=refused:E_SAFETY_NO_PERMIT`、`permit_regranted=false`）。

## 二之四、三轮正式 L1 与整改

三轮（`workbuddy-l1-r205c` / `l1-sess-r205c`，被审 `2a61f174`）判 FAIL：

| 项 | 问题 | 整改 |
|---|---|---|
| **P1** | role-only 只在函数层可达：`cli.py` / `app_runner_prepare.py` 调 `load_graph` 不传 catalog | 两处生产调用点补 catalog（`app_runner_prepare` 把清单加载提到图加载之前） |
| P2 | `resolve_roles` 不读计划顶层 `execution_mode/robot_id` | 缺省从计划顶层取；补 3 例（上下文生效/绑定机器人必须声明/两条解析路径一致） |
| P2 | 无上下文时 role-only 可选中 `robot_lite3`（graph.check 还通过） | `resolve_roles` 与 `load_graph` 双处**fail-closed**：计划/图未声明 `robot_id` 而候选绑定具体机器人 ⇒ `E_SELECT_ROBOT` / `E_CFG_ROLE_UNRESOLVED` |
| P2 | `apply_instance` 缺命令所有者守卫 | `apply_instance` 补守卫（重叠路径保留其专用 `E_SWAP_OVERLAP`） |
| P2（**未修，记在此**） | `apply` 对畸形 record 仍抛 `TypeError` 而非 `E_SWAP_RECORD` | 四轮 L1 指出：上一条只改了 `apply_instance`；修一处断言不等于该族免疫——按同样判据复查 `apply`/`apply_overlap` 归 R2-06 |

读数：`framework 472 OK`、`test_swap_sequence 7 OK`、`test_capability_selection 22 OK`；`live/swap_safety.json` PASS。

## 三、如实登记（未做/归他包）

| 项 | 现状 | 归属 |
|---|---|---|
| 运行期 `enable` 入口 | Safety 从 HOLD 出来只能靠启动参数；换选后重新授权被拒 `E_SAFETY_NO_PERMIT` | R2-06 |
| 健康事实时间基准 | `observed_wall` 实为单调时钟；跨机部署会恒判过期 | R2-06 / R4-01 |
| 单实例热替换（`apply_instance`） | 仍是"停旧起新"，没有撤权/代次；仅允许非命令所有者 | R2-06 收口 |
| 完整 EST 生产链证据 | 需要 mux/safety/BT 组合，归 R2-06 | R2-06 |
| 引用类任务（path_ref）解引用器 | 仍 fail-closed 拒收 | R2-06/R3 |

## 四、风险

- `guarded_swap` 换的是**整个装配**；单实例换选仍在旧路径上，两者并存期间必须靠
  `_owns_command` 守卫拦住"带命令的组件走旧路径"。
- 探针自带健康事实源，因此它证明的是"换选顺序"，不证明"生产链有健康源"。
