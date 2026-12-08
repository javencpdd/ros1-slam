# R5-01 安装态全量矩阵与门禁（2026-12-07）

> 最新更新时间：2026-12-08。**新代际增量**：C16 消费 time 后的 `f54652f5…` 复跑见
> `MATRIX_INSTALL_f54652f5.md`（12 计划 57/2/2 与本文一致；M2 四工况全 PASS）。

- 任务：`T-20261207-70`；安装代际 `23f4d62a…`（identity `cb0afd77…`）。
- 绑定提交：实现提交 `2d4f4dbe`（首卡）+ 本卡代码/测试适配提交（见 git log）。
- 配置：`install_full`，`spec_id` 形如 `<plan>:install_full:<12位>`，`install_prefix`
  固定为 `/opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/23f4d62a…/install`。

## 1. 12 计划矩阵（`evidence_matrix_final/`）

| 计划 | verdict | PASS | FAIL | NOT_RUN | 套件数 |
| --- | --- | --- | --- | --- | --- |
| mapping | PASS | 9 | 0 | 0 | 9 |
| localization | PASS | 7 | 0 | 0 | 7 |
| global_planning | PASS | 6 | 0 | 0 | 6 |
| local_planning | FAIL | 4 | 2 | 0 | 6 |
| tracking | PASS | 1 | 0 | 0 | 1 |
| perception | PASS | 1 | 0 | 0 | 1 |
| terrain | PASS | 1 | 0 | 0 | 1 |
| traversability | PASS | 1 | 0 | 0 | 1 |
| navigation | PASS | 5 | 0 | 0 | 5 |
| safety | PASS | 15 | 0 | 0 | 15 |
| integration | INVALID | 7 | 0 | 1 | 8 |
| map_views | INVALID | 0 | 0 | 1 | 1 |
| **合计** | — | **57** | **2** | **2** | **61** |

- 每计划原始输出 `plan.out`、rc `plan.rc`、套件级机器汇总 `matrix_summary.json`。
- 59 份 `*.imports.json`（57 PASS + 2 known-red）；全部 `outside=[]`、`source_business=[]`
  （测试夹具文件/目录除外），即业务模块均从安装树解析。
- 对照：源矩阵 **58 PASS / 2 FAIL / 1 NOT_RUN**（R5 证据 `formal_full_container.json`）。
  安装态少 1 PASS = `integration.build_entrypoints`：该套件直接执行仓内 build 入口，
  非安装树用例，安装场景按 `NOT_RUN`（`source build-entrypoint suite`）登记；
  `map_views.views` 同源矩阵，仍为 R3-03 scope 的 NOT_RUN。

## 2. 三项登记红复核（`red_verbose.out`）

| 套件 | 实跑 | 判定 | 说明 |
| --- | --- | --- | --- |
| `local.execution_known_red` | 27 tests，**3 ERROR / 0 FAIL**，rc=1（期望 1） | known_red 恒记 FAIL | 3 个 ERROR 均为 `E_LOCAL_SUPPORT: start requires a matching z support`（planner_core.resolve）；原登记“6 FAIL/3 ERROR”发生成分漂移（6 FAIL 未复现），与源容器 2026-12-07 读数一致 |
| `local.pose_mux` | **82 tests OK**，rc=0（期望 1） | known_red 恒记 FAIL | 实跑全过但不销红；登记来源为 R0 234 项第 7 失败，保留原文 |
| `map_views.views` | 未跑 | NOT_RUN | `map views suite is R3-03 scope`，与源矩阵同因 |

## 3. 最终门禁

### 3.1 `gate_chain` / `dev.py gate`（`gate_chain.out`、`dev_gate.out`）

- `dev.py gate` 汇总：**11 件，非零 2 件 → ISO(rc=1)、VCC(rc=6)**；其余 9 件 rc=0。
- ISO rc=1：件内自报在册已知态；自证 `ws_src_files=0`（主仓 ws/src 已清空）。
- VCC rc=6：在册基线（7 条 RED 均为异机目标差，见 `gate_chain.txt` R400 注释）。
- 原始输出逐件保留；不把“串运行器 rc=0”当门禁通过。

### 3.2 `p4_judge`（`p4_judge_historical.out`）

- 对最近完整 P4 根 `note/进度/00_专题/v8_map_loc_2026-11-24/evidence/regression_20261125_175136`
  执行判定器：**1 PASS / 3 未通过**（导航无受理凭据、定位 FAIL、取消 INVALID），rc=1。
- **该执行仅证明判定器入口可跑；不是安装代际的 P4 验收。** 安装态 P4/M2/Stage A
  需在运行代际上重跑，转后继运行门禁卡；当前阻塞：`p4_regression.sh` 仍以
  `/opt/ros1-slam/ws` 为组装根、依赖运行中的 Gazebo/HDL 组合，需按安装代际接线后再跑。

## 4. 安装态适配（测试夹具层，不改判据阈值）

- 守卫：安装闭包顶层模块固定安装解析；`repo_paths/fixtures/scenarios` 与
  `test_*`/`tests`/`regression` 目录视为夹具；按套件所属包优先选 `install/lib/<pkg>`。
- 子进程 CLI 测试改用**已导入模块的安装路径**（contracts validate、declarations、io_match、
  assembly cli），不再执行源码树脚本。
- 安装树路径断言：`localization.status_contract` 期望 dist-packages、
  `navigation.app` 接受 install 任务路径、`safety.gates` 从 install share 加载 guard 节点。
- 不改任何阈值/正反控语义；源模式行为不变。

## 5. 未完成（后继卡）

- M2 四工况已在安装产物上 PASS（见 `RUNTIME_INSTALL.md`）；
- P4 HDL 组合 / Stage A / 独立多层尚未实跑（阻塞见 `RUNTIME_INSTALL.md` §3）；
- G5 已另卡 PASS：代际 `ee805c11…`、提交 `ac554282`、L1 PASS（`evidence_g5/`、`L1_REPORT_g5.md`）；
- SCAN 从正式 install 启动的四工况转 SCAN 专卡。