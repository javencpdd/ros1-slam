# T-20261218-12 · R4-03 F/G/H 本地残余收口

> 最新更新时间：2026-12-18；负责人：qoder；边界：本地 Console/验证证据；真机/ARM **NOT_RUN**；只 commit 不 push；不改 Safety 唯一出口/判据阈值/旧证据。

## 1. F 部署管理护栏残余

- `subprojects/console/console/agent.py`：
  - `parse_master_url`/`probe_master`：启动栈前解析并探测 `master`（`<container>/dev/tcp`），非法 URL 或不可达返回失败，**不执行 nohup**；
  - `wait_stack_ready`：启动后按 stacks 可选 `ready_topics` 轮询 `rostopic list`，超时判“启动后未就绪”并调用 `stop_stack` 清理（进程存在但未 ready 不再冒充成功）；
  - `revoke_active_tasks`：`stop_stack` 在任何信号前对 accepted/running 任务写 `tasks.dir/<id>.cancel`（0600）并置 `cancel_requested`，返回消息记录“停前撤权取消 N 个任务”，随后才走级联/INT/TERM/KILL；
  - `stacks.json`：为 `sim_m1`/`stairstudy`（`/clock`、`/rslidar_points`）、`bt_console`/`scan_flat`/`scan_ramp`（`/nav/bt/status`）增加 `ready_topics`。
- 单测：`test_deploy_guard.py` 7 tests OK（原 stale 拒启/身份防误杀 + 新增 master 非法/不可达拒启、ready 缺话题失败、进程存在未 ready 被清理、stop 前撤权标记先于 kill）；README 同步。

## 2. G 真实 runner 端到端

- `test_runs_api.py` 新增 `test_real_runner_bundle_end_to_end`：真实执行
  `python3 -B -m verification run traversability --quick`（rc=0，产出 `run_spec`+`records`），写入 runs 目录后经 Console
  `GET /api/runs` 读取，断言 `verdict=PASS`、`plan_id=traversability`、`denominator=1`、`counts.PASS=1`、digest 一致。
- 证据：`t12_real_runner.json`（真实 runner 输出原件）、`t12_targeted.txt`、`t12_console_all.txt`。

## 3. H 旧派生接口退役后的冻结资产/刷新护栏

- T-20261215-06 已删除 `/api/maps/edit|regrid` 与 `regrid_map.py`/并发锁，`test_maps_guard.py` 验证两个旧端点 404、agent 无
  regrid 引用、活动任务下 `/api/maps/refresh` 409（`test_maps_guard` 2/2）；`/api/maps/refresh` 只调用
  `build_maps_index.py` 重建 `ui/assets/data/maps.json` 与 UI 预览，不写 `data/maps` 源图/registry；原“派生版本目录”入口随旧
  edit/regrid 退役不再存在，残余按已退役闭环；`R4-03_EXIT_ASSESSMENT.md` §7 追加记录。真机/ARM NOT_RUN。

## 4. 测试与证据

- Console 宿主 11 模块 **66 tests OK**（含 deploy_guard 7、runs_api 5、maps_guard 2 等）；`test_mission_events.js` **ALL PASS**；
  真实 `verification run traversability --quick` rc=0。文档门禁见 `docs_gates.txt`。真机/ARM NOT_RUN；只 commit 不 push。
- 证据：`README.md`、`t12_targeted.txt`、`t12_deploy_guard.txt`、`t12_console_all.txt`、`t12_node.txt`、`t12_real_runner.json`、`docs_gates.txt`、L1 报告（后置归档）。
