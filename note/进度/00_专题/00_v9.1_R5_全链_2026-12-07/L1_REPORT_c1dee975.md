# L1 REPORT · R5-01 · c1dee975

- 被审提交：`c1dee975cbeab94b494af99b95ee6658c6547e71`（feat(R5-01): 12 计划 full 容器矩阵；58/61 PASS；登记红漂移如实留档，任务 T-20261207-61）
- 结论：**PASS（无阻断问题）**
- 审验方式：独立 L1 session、只读复核 + 目标容器独立复跑抽查（2026-12-07，镜像 `ros1-slam:noetic-sim-builder`，仓库只读挂载 `/opt/ros1-slam`）
- 审验时 HEAD=c1dee975；复核前后 `git status` 均干净

## 1. 提交范围（PASS）

`git show --stat c1dee975`：6 文件、+2070，全部位于
`note/进度/00_专题/00_v9.1_R5_全链_2026-12-07/evidence_formal/`
（`README_FORMAL.md` + `formal_full_container.json/.out` + `local_execution_full.out` +
`local_planning_known_red_verbose.out` + `local_pose_mux_full.out`），无任何代码改动
（`git show --name-only | grep -v '^note/'` 为空）。

## 2. 证据表一致性（PASS）

以脚本解析 `formal_full_container.out` 的 12 个 `=== PLAN xxx ===` JSON 块，与
`formal_full_container.json` 的 `plans[]`、`totals`、`verdicts` 逐字段比对：

- 12/12 计划全部一致：每计划 verdict、rc、PASS/FAIL/NOT_RUN/expected、
  `scenario_id=container_full`、`selection=full`、`environment=container`、spec_id 逐一相等。
- 合计 `totals`: PASS 58 / FAIL 2 / NOT_RUN 1（=61 套件）；`verdicts`: 10 PASS / 1 FAIL / 1 INVALID。
- `PLAN_RC` 行：10×`PLAN_RC=0`；`local_planning` rc=1；`map_views` rc=9（INVALID 退出码）。
- 与 README §1 表格 12 行逐行一致（含 9/7/6/6/1/1/1/1/5/15/8/1 期望套件数，与 catalog
  `PLANS` 实测套件数一致）。
- spec_id 示例抽查：`localization:container_full:72021454e875`、
  `local_planning:container_full:5879faed6e0c`、`map_views:container_full:5467b5e13b4b` 均相符。

## 3. 独立复跑抽查（PASS，未只信文件）

容器：`docker image inspect` → ID 与 RepoDigest 均为
`sha256:09e9029912120983626253296d8f28dc8066371c9053c081fbf9a261282220e1`，
与 README 引用一致。

1. `verify localization`（V8_VERIFY_CONTAINER=1，full）
   → 命令 rc=0；counts PASS 7 / FAIL 0 / NOT_RUN 0，actual=expected=7；
   `scenario_id=container_full`、spec_id=`localization:container_full:72021454e875`、verdict PASS。
2. `verify local_planning --only local.execution_known_red --verbose`
   → 命令 rc=1（计划判决 FAIL，known_red 保留）；记录 `expected_rc=1, rc=1, known_red=true`；
   原文 `Ran 27 tests`、`FAILED (errors=3)`，3 个 ERROR 均为
   `E_LOCAL_SUPPORT: start requires a matching z support`（planner_core.resolve）。
3. `verify local_planning --only local.pose_mux --verbose`
   → 命令 rc=1（计划判决 FAIL）；记录 `expected_rc=1, rc=0`（不一致即 FAIL）；
   原文 `Ran 82 tests ... OK`。

三者与 README §2 声称（execution rc=1 与期望相符；pose_mux rc=0 期望 1；82 tests 全过）完全一致。

## 4. 原生输出与哈希（PASS）

- `local_execution_full.out`：27 tests、ERROR 3、`FAILED (errors=3)`，无 FAIL 行；rc=1 见矩阵
  记录并经复跑确认。
- `local_pose_mux_full.out`：`Ran 82 tests`、`OK`；rc=0 见矩阵记录并经复跑确认。
- `sha256sum` 五个数据文件与 README §6 逐条一致：
  `1ae85b8e…` json、`8ea4ea5a…` out、`609f0648…` execution、`35bc09b3…` verbose、
  `11a5777b…` pose_mux。

## 5. 登记口径与判决器（PASS）

- `navigation/verification/verification/catalog.py`：
  - `local.execution_known_red`：`expected_rc=1, known_red=True`，描述
    "original 27 tests: 6 FAIL/3 ERROR; R0 baseline b04bb072 (execution.log)"；
  - `local.pose_mux`：`expected_rc=1, known_red=True`，描述
    "80 tests: 79 pass + the 7th failure of the registered 234-test R0 baseline
    (test_mid_step_catchup, …)"；
  - `map_views.views`：`not_run_reason='map views suite is R3-03 scope'`、environment='none'。
  与 README §2/§3 转述一致，未在本次提交中被改动。
- `evaluator.py`：failures 即判 FAIL、known_red 仅追加 reason；invalid/not_run 判 INVALID；
  `runner.py`：`rc==expected_rc and not known_red` 才 PASS，known_red 恒记 FAIL。
  `git diff 572b32e9 c1dee975 -- navigation/verification/` 为空 → 判决口径未被本次提交改动。
- README 对执行红“成分漂移”（6 FAIL 未复现、3 ERROR 保留）与 pose_mux“红未复现”均如实记录，
  未改写 PASS、未自行重登记，移交 R5-02，与评测输出吻合。

## 6. 诚实性（PASS）

- README §4 明示：源码树套件在目标容器运行时中的功能回归，**不是 dist-packages 安装态全量矩阵**；
  “安装态全量矩阵 / 最终门禁链（dev.py、gate_chain、p4_judge）”仍未执行，“R5-01 不予声称完成”。
- 未把 NOT_RUN/INVALID 计入 PASS（58=58，map_views 单列 NOT_RUN 1、计划 INVALID 不入 PASS 串）；
  61=58+2+1 加总正确；未见 500/234 混算（234 仅出现在登记红基线描述中）。

## 7. 运行身份绑定（PASS）

`workspaces/navigation/x86_sim/x86_64/44cfd73e28b8b89722f2537055eab10d2755c812ae738ef2a3277acdade0544b/install.ready.json`
`identity_sha256 = 314a3fec700acfd80ca70494d0d21206cb1b12a2a5bc6fe9aa9ba83be627b4d3`，
与 README §0 引用及 `formal_full_container.json` 的 generation/identity_sha256 一致。

## 8. 发现的问题

- 阻断：无。
- 非阻断 1：`local_planning_known_red_verbose.out` 的 run_spec 为
  `environment=host / scenario_id=explicit / spec_id=local_planning:explicit:…`（路径为容器内
  `/opt/ros1-slam`，即容器内未带 `V8_VERIFY_CONTAINER=1` 的显式抽取）。它是补充追踪件，
  README §2 的读数主证据是两份 `*_full.out`（container_full），不构成过度声称；建议后续
  在 README 标注该件场景为 explicit，便于追溯。
- 非阻断 2：README §2 称 pose_mux “判决器按 expected 不一致仍记 FAIL，属保守保留”——表述成立；
  补充事实是 known_red 套件即使 rc==expected 亦恒记 FAIL（runner 口径），不影响结论。

## 结论

c1dee975 为纯证据提交；矩阵读数、原生输出、哈希、登记口径、判决器语义、诚实性与运行身份
七项全部核对通过，独立容器复跑复现了 localization 7/7 PASS（container_full）与两项登记红读数
（execution rc=1 期望 1；pose_mux rc=0 期望 1，82 tests OK）。**L1 复核 PASS**。