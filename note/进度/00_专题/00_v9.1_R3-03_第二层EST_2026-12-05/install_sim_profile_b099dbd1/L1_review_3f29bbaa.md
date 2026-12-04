# 3f29bbaa1b9a · 独立 L1 复核：`T-20261205-03` 外参 schema v2 单源多 Profile 与仿真安装态实测

- 复核身份：unit=`qoder-l1-extrinsics-v2`，session=`l1-extrinsics-20261205`，形态=同工具独立审查单元（只读，不认领施工权，不修改源码与 `.ai/` 黑板）。
- 被审提交：`3f29bbaa1b9a8b48defa1d32ec464ec9560df500`
  - 标题：`feat(calib): 外参 schema v2 单源多 Profile 与仿真安装态实测`
  - 作者/时间：jack，2026-12-05 03:56:10 +0800；基线 `60e5f2e37b80`；审查时 HEAD==被审提交，工作树干净。
- 任务卡：`.ai/tasks/T-20261205-03.md`（九项验收原文逐条核对）。
- 判据载体：`docs/contracts/localization_pose.md` §2.1/§2.1.1/§3；`note/架构/定位语义契约_2026-12-04.md` §七；`note/05_复验作业单.md:103`（2026-12-05 条 P8 声明）；`note/09_跨工具协作契约.md:146,243-244`（正式 L1 要求：未参与提交的独立单元、单文件报告、正文写明被审 SHA、登记 unit/session/scope）。

## 0. 审查范围（实际读过什么）

- 设计/契约：`docs/contracts/localization_pose.md`（§2.1/§2.1.1/§3/§4）、`note/架构/定位语义契约_2026-12-04.md`（全篇，重点 §七）、`note/架构/高度契约T1T2T3_2026-11-27.md`（新增更正段）、`note/05_复验作业单.md:103`、`note/09` L1 章节。
- 源码：`navigation/algorithms/localization/navigation_localization/extrinsics.py`、`pose_contract.py`、`__init__.py`、`pyproject.toml`；`navigation/platform/nav_platform/src/nav_platform/assembly/calibration.py`、`execution.py`、`graph.py`（注入点）、`render.py`（路径改写）；`framework/nodes/localization_node.py`、`framework/localization_contract.py`；`navigation/robots/lite3_calibration/{CMakeLists.txt,package.xml,README.md,calibration/robot_extrinsics.json}`。
- 测试：`tests/test_extrinsics.py`（20 项）、`tests/test_extrinsics_repo.py`、`tests/test_pose_contract.py`、`framework/tests/test_execution.py`（新增幂等用例在 `:486`）、`scripts/verify/test_m2_extrinsic_ab.py`、`scripts/verify/m2_extrinsic_ab.py`、`scripts/verify/calibration_profile.py`、四个探针脚本 diff、`scripts/verify/loc_tf_contract_probe.launch`。
- 差异：`git show 3f29bbaa --stat/--name-status` 全 57 项，并逐一看过 docs/note/launch/graph/test/assembly 的具体 hunk（含 `git show 60e5f2e3:` 旧 v1 文件）。
- 证据：`install_sim_profile_b099dbd1/` 全部文件（`README.md`、`generation_identity.json`、`generation_install_ready.json`、`robot_extrinsics.installed.json`、`nine_items_check.txt`、`regression_tests.txt`、`verify_bundle.{sh,txt}`、`run_sim_profile/` 探针 JSON/raw JSONL/两臂 A/B/负控日志）；`install_baseline_86197a0a/run_main_cab5d93d/m2_extrinsic_ab_v2.json`；本机安装空间 `workspaces/…/b099dbd1…/{identity.json,install.ready.json,install/…}` 实物。
- 只读执行：python 单测、模块级复算、git 只读命令；未运行 ROS、未构建、未联网、未 commit。

## 1. 九项逐条结论（按卡原文顺序）

### 1）schema v2 加载器只接受 v2，无 v1 回退；缺键/重复 id/恒等生产 body 未声明等 fail-closed —— **PASS**

- 只认 v2：`extrinsics.py:267-272`，`schema_version` 非 2（含 bool）即 `E_EXTRINSIC_SCHEMA`；代码中无 v1 分支、无按版本分派的回退路径。
- 结构 fail-closed：frames 三段须互异（`:273-282`）；`base_from_sensor` 恒等按"未标定"拒 `E_EXTRINSIC_IDENTITY`（`:283-287`）；`profiles` 须非空（`:288-295`）；profile 未知键拒（`:205-208`）；`applies_to`/`estimator` 键集校验（`:210-243`）；body 恒等而未 `allow_identity_body:true` 拒 `E_EXTRINSIC_IDENTITY`（`:244-254`）；重复 `calibration_id` 拒 `E_EXTRINSIC_PROFILE_ID`（`:292-295`）。
- 我自己的读数：`cd navigation/algorithms/localization && python3 -m unittest discover -s tests` → **Ran 33 tests OK**；其中 `tests.test_extrinsics` 单跑 **Ran 20 tests OK**，覆盖 v1 拒（`:101-106`）、重复 id（`:108-113`）、恒等 body 未声明（`:115-120`）、恒等 base（`:122-127`）、frame 重名（`:129-134`）、非有限数（`:136-141`）、未知键（`:143-148`）、空 profiles（`:150-155`）。
- 限定：顶层未知键未拒绝（非"缺键"路径），记 N2，不改变本条判据。

### 2）六元组唯一选择；缺失/歧义/跨域/估计模式不符均拒绝 —— **PASS**

- `extrinsics.select()` `:311-360`：0 命中 `E_EXTRINSIC_NO_PROFILE`；>1 命中 `E_EXTRINSIC_AMBIGUOUS`；显式 `calibration_id` 仍重核适用面，不符 `E_EXTRINSIC_PROFILE_MISMATCH`（`:337-344`）；`resolve()` `:363-367` 是节点用的显式 id 入口。
- 单测 `:34-97`：生产/仿真各自唯一命中；sim+`extrinsic_est_en=true` 拒；real+`est_en=false` 拒；双向跨域拒；生产缺 `robot_id` 拒；重复适用面歧义拒；未知 id 拒。
- 安装代际负控：`run_sim_profile/negative_cross_domain.log`、`negative_est_en.log` 各 1 行 `E_EXTRINSIC_PROFILE_MISMATCH`，`negative_rc.txt` 为 `NEG_CROSS_DOMAIN_RC=1`、`NEG_EST_EN_RC=1`。我用模块复现两条，得到同码同因（见 §3.4）。

### 3）生产 Profile 数值与 v1 逐项一致、`t2_status=nominal_pending_field_freeze`；仿真 Profile 仅 body=identity 且 `allow_identity_body=true`，T2 仍非恒等 —— **PASS**

- 元素级比较（`git show 60e5f2e3:navigation/platform/nav_platform/configs/lite3/robot_extrinsics.json` vs 新文件）：`calibration_id`、`frames`、`base_from_sensor.{xyz,rpy}`、`body_from_sensor.{xyz,rpy}` **全部相等**（§3.3 表）。
- 生产 estimator：`mode=faster_lio`、`extrinsic_est_en=true`、`t2_status=nominal_pending_field_freeze`（`robot_extrinsics.json:37-41`）。
- 仿真 Profile：`body_from_sensor` 全 0 且 `allow_identity_body=true`（`:59-63`）；派生 T2 `xyz=(0.08799847533485705, -0.0, -0.32841478093828325)`、`rpy=(0, -0.2617993877991494, 0)`，`is_identity=false`（§3.2）；`tests/test_extrinsics.py:47-59` 亦锚定此结论。

### 4）标定 JSON 在 lite3_calibration、加载/派生在 navigation_localization、Assembly 只选择并注入 —— **PASS**

- 数据：`navigation/robots/lite3_calibration/calibration/robot_extrinsics.json`；包 `CMakeLists.txt` 只 `install(DIRECTORY calibration …)`，`package.xml` 无运行代码。
- 加载/派生：`navigation_localization/extrinsics.py`（`parse/load/select/resolve/body_to_base/body_to_base_rpy/digest/describe`）；`pose_contract.py` 由 framework 迁入同包（R099）。
- Assembly：`assembly/calibration.py:136-167` 只 `ex.select` + `ex.digest`，向 `params` 注入 9 个平铺键（`:122-133`），不派生 T2、不写数值。
- 节点：`framework/nodes/localization_node.py:166-200` 只按注入 id 解析并复核适用面/digest/t2_status；T2 用 `ex.body_to_base_rpy`（`:282`）。职责边界成立（Assembly 计算 digest 属"身份选择"，不是"变换派生"）。

### 5）loc 节点强制 `calibration_id/digest/estimator` 校验；状态面显示 profile/estimator/t2_status/effective —— **PASS**

- 必填：`_required()` `:160-163`，`:173-183` 要求 `calibration_id/calibration_digest/execution_mode/robot_model/sensor_set/estimator_mode/robot_id`，`extrinsic_est_en` 必须 bool；digest 不符 `E_EXTRINSIC_DIGEST`（`:192-194`）；`t2_status` 不符 `E_EXTRINSIC_T2_STATUS`（`:195-198`）。
- 状态面：`describe()` `:404-431` 输出 `schema_version/calibration_id/digest/source/frames/applies_to/estimator{mode,extrinsic_est_en}/t2_status/base_from_sensor/nominal_body_from_sensor/effective_t2_body_to_base{xyz,rpy,is_identity}/body_is_identity`；节点 `:334` 注入状态，`localization_contract.py:143-144` 落 `payload['extrinsics']`。
- 安装态实物：`m2_est_chain_probe.json#status_last.extrinsics` 12 键齐（profile、estimator、`t2_status=exact`、`effective_t2_body_to_base`、`source` 指向 b099dbd1 安装 share），且 `body_is_identity=true` 而 `effective_t2_body_to_base.is_identity=false`。
- 限定：`~calibration_t2_status` 缺失时跳过该项比对（N4）；`digest` 的 `core()` 已含 `estimator.t2_status`（`extrinsics.py:195-197`），语义无洞。

### 6）六个 M2 图、验证脚本、探针/A-B 消费者全改 v2；旧 v1 文件与 framework 外参副本删除 —— **PASS**

- 六图 `graph_3d_m2_lio_{bt,bt_far,accept_bt,est,est_body,est_far}.yaml`：均声明 `calibration:`（lite3/mid360/faster_lio/`extrinsic_est_en:false`）+ `extrinsics_file: navigation/robots/lite3_calibration/calibration/robot_extrinsics.json`（grep 实测 6/6）。
- 消费者：`loc_tf_contract_probe.launch:21-30`（v2 路径 + id/digest/t2_status/五面）；`calibration_profile.py` 为直接起节点的探针生成同套参数；`cancel_isolation_probe.py`、`loc_contract_scenarios.py`、`loc_safety_revoke_probe.py` 改用 `profiles.node_args()`；`test_execution.py:50-55`、`test_m2_extrinsic_ab.py:18`、`m2_extrinsic_ab.py:30-31` 全部指向 v2。
- 删除：`configs/lite3/robot_extrinsics.json`（D）、`framework/extrinsics.py`（D）、`framework/tests/test_extrinsics.py`（D）；`framework/pose_contract.py` 与 `framework/tests/test_pose_contract.py` 为 R099/R090 **重命名**（非删除，N5 措辞）。
- 悬空 import：在 `navigation/ scripts/ tooling/ subprojects/` 内检索 `import extrinsics`（裸）、旧 `pose_contract` 位置、旧 v1 路径，均无有效引用；`workspaces/` 下旧安装空间（无 git 跟踪）仍有旧副本，属构建产物。
- 渲染可解析：`render.py:151` 对全部参数走 `_pkg_rel()`，v2 相对路径按 walk-up 命中新 `package.xml` → `$(find lite3_calibration)/calibration/robot_extrinsics.json`；`assembly/calibration.py:_resolve_path` 支持 `$(find …)`。

### 7）同一 raw JSONL 上 A/B 复算 PASS，invariant 对实测 EST 保持；错误运行域组合仅作负控拒绝 —— **PASS**

- 两臂同一输入：`inputs.probe_sha256=202f1af358c6cd60987ba250f0889d66ce6783facc94cb47163774451fa00eb6`、`inputs.raw_sha256=cfcbb374165c7b038e181733edadc8f9f20482a37af256b820fd56e246d9dd88`（实物 4375 行同 sha）、`inputs.extrinsics_sha256=95272928…`、`extrinsics_schema=2`。
- sim 臂：`verdict=PASS`、`invariant_against_first_profile={profile:sim_zero_body,n:497,resid_norm_max:0.0}`。
- production 臂：`verdict=FAIL`、`resid_norm_max=0.051088`、`reason="recomputed production profile disagrees with measured EST"`。
- 配对差 `production − sim_zero_body`：dx +0.0008 / dy −0.0233 / dz +0.0454 / norm 0.0511（n=497，std≈1e-4），与 README §4 一致。
- 我独立用 raw 复算（模块函数，未写文件）：结论与数值同上（§3.4）。

### 8）生成安装代际并在安装态以正确仿真 Profile 实测；EST 仍满足既有判据 —— **PASS**

- 代际：`generation_identity.json#generation` 的 `build_key=b099dbd16742…`、`package_sources_sha256=bb376a49…`、`environment_sha256=3ea6015f…`、`builder_sha256=8ecdf7ba…` 与 README §1 表逐项一致；`generation_install_ready.install_prefix` 指向 `b099dbd1…/install`，`identity_sha256=1864e422…`、`setup_sha256=42e35f97…`、`python_inventory_sha256=6ce8b538…` 与 README §1 注一致。
- 本机实物对得上：`workspaces/…/b099dbd1…/identity.json` 的 generation 三元组与证据 `generation_identity.json` 全等；该 `identity.json` 的 sha256 恰为 `1864e422…` == `install.ready.json.identity_sha256`。
- 标定同字节：repo 源与 `robot_extrinsics.installed.json` 同 sha `95272928…`（`cmp` 通过）；`verify_bundle.txt` 记安装空间 share 副本同 sha。
- README 读数抽查（README vs 原始 JSON）：TF `body->base_link` xyz `[0.088,0,-0.32841]`/rpy_deg `[0,-15,0]`、`base_link->rslidar` `[0,0,0.34]`/`[0,15,0]`；`steady.dxy mean 0.0514 / max 0.0786`、`dz mean 0.0426 / max 0.069`、n=497；`pair_quality 0.996`；`est_gap_max_s 0.121`；`counts` cloud 546/est 547/gt 2735/imu 10942/odom 547；`status_parse_errors 0`；`status_last.calibration_id=lite3-m2-mid360-sim-zero-20261205`、`digest=ab84fc6f…`、`t2_status=exact`；probe JSON sha `202f1af3…`。全部对得上。
- EST 既有判据口径未改（`invariant` 残差、`steady` 指标、`pair_quality`）；相对基线代际读数（`install_baseline` 探针 dxy 0.2666/dz 0.0623）本次 sim Profile 读数改善，未引入退化。
- 证据时序：probe `identity.git_commit=60e5f2e3`、`git_dirty=true`（安装先于提交，README §7 已披露）。我核到安装空间 node 与 `extrinsics.py` 与提交**字节一致**，`assembly/calibration.py` 与提交仅差幂等复核重构 → 安装态读数覆盖已提交 loader/node；装配幂等修复由框架回归覆盖（N6）。

### 9）受影响回归通过；独立 L1 复核无阻断项 —— **PASS**（L1 部分由本报告闭环）

- 复跑读数（§3.5）：`scripts.verify` 12 模块 **213 tests OK**；framework 全量 **468 tests / errors=1（`test_localization_contract`：`ModuleNotFoundError: nav_msgs`）/ skipped=1**；localization **33 tests OK**；定向 `test_execution`+`test_graph_wiring` **47 OK**（含新增幂等/篡改用例）。与 `regression_tests.txt` 完全一致。
- 环境性确认：`nav_msgs` 导入在**基线提交**同一文件第 38 行已存在（`git show 60e5f2e3:…/localization_node.py`），`test_localization_contract.py` 不在被审提交改动集（`git show --name-only | grep` 为空）。
- L1：本报告（同工具独立审查单元，只读），绑定同一 SHA；结论见 §5。

## 2. 补充验证（复核指令第 10、11 条）

### 10）装配幂等改动 —— **PASS**

- 代码 `assembly/calibration.py:136-167`：首次带 `calibration` 块 → 选择并注入（`pop('calibration')` 后 `update(_injected)`）；二次带齐 `SELECTION_KEYS` → 重新按文件选择、按 9 键逐项比对，任一不符 `E_CALIBRATION_PROFILE`（`:157-167`）；缺块/缺键 `E_CALIBRATION_DECL`。
- 调用链真实存在二次 apply：`graph.check` → `execution.check_component`（`graph.py:179-180`）注入 `rec['params']`；`render/check_plan` → 再 `check_component`（`execution.py:281-300`）；`execution.py:219` 是唯一进入点。
- 测试 `test_execution.py:486`（单跑 **OK**；整体 47 OK）：sim 注入成功且 `calibration` 块消失；real 域 `E_EXEC_MODE`；`extrinsic_est_en` 篡改 `E_CALIBRATION_PROFILE`；缺块 `E_CALIBRATION_DECL`；二次 apply `again == sim`；digest 篡改为全 0 被拒。
- 失效面：两次 apply 之间文件被改、注入值被改、上下文换域/换机均拒绝 → fail-closed 成立；`effective_params` 每次新建 dict，`pop` 不改图对象。

### 11）提交范围 —— **PASS**（57 文件全在卡作用域内，含两项核准件）

- `git show --stat` 与 `--name-status` 均 57 项；分布：导航源码/测试/图 24 项、`lite3_calibration` 4 项、`note/05`+`note/架构` 3 项、本专题证据 17 项、`scripts/verify` 9 项、`tooling/build/profiles.json` 1 项。
- 两项核准件：`docs/contracts/localization_pose.md`（按卡工作笔记纳入）；`subprojects/simulation/ws/src/lite3_gazebo_sim/launch/m2_mapping.launch`（diff 仅注释 2 行，无 T2 数值）。
- 逐 hunk 抽查：均围绕 v2、证据、契约或删除旧副本；未见夹带的无关改动或他会话改动。`install_baseline_86197a0a/run_main_cab5d93d/m2_extrinsic_ab_v2.json` 是同一 baseline raw 的 v2 复算留档（probe `a9ec474a…`/raw `a06de110…`、`verdict=PASS`、n=495），属本卡证据，不是夹带。

## 3. 独立复算记录

### 3.1 digest 复算（本机 python3.10.12 + 仓库源文件）

| Profile | digest（我复算） | 与卡/证据一致 |
|---|---|---|
| `lite3-m2-mid360-factory-20261128` | `30309d73b8284f116cc19a9924c3ae92b9f24b88c426adce7674443854efd16f` | 是（卡称 30309d73…） |
| `lite3-m2-mid360-sim-zero-20261205` | `ab84fc6f75b47f485c6aef315c9a7e144ebd8770ccff74b759540fbdbf0584d9` | 是（卡称 ab84fc6f…；probe status_last 同值） |

### 3.2 派生 T2 复算

| Profile | T2 xyz | T2 rpy | body_is_identity | T2 is_identity |
|---|---|---|---|---|
| production | `(0.07699847533485706, -0.02329, -0.28429478093828325)` | `(0.0, -0.2617993877991494, 0.0)` | false | false |
| simulation | `(0.08799847533485705, -0.0, -0.32841478093828325)` | `(0.0, -0.2617993877991494, 0.0)` | true | false |

### 3.3 v1↔v2 元素级比较（旧值取 `git show 60e5f2e3:…/configs/lite3/robot_extrinsics.json`）

| 项 | 结果 |
|---|---|
| `calibration_id`（v1 顶层 vs v2 生产 Profile） | 相等（`lite3-m2-mid360-factory-20261128`） |
| `frames` | 相等 `{base:base_link, sensor:rslidar, body:body}` |
| `base_from_sensor.xyz` / `.rpy` | 相等 `[0,0,0.34]` / `[0,0.2617993877991494,0]` |
| `body_from_sensor.xyz` / `.rpy`（生产 Profile） | 相等 `[-0.011,-0.02329,0.04412]` / `[0,0,0]` |
| 生产 `estimator` | `faster_lio / true / nominal_pending_field_freeze` |
| 仿真 `body_from_sensor` + `allow_identity_body` | 全 0 + `true` |

### 3.4 同一 raw 的 A/B 独立复算（直接调 `m2_extrinsic_ab` 模块函数，不写文件）

- `sim_zero_body`：`verdict=PASS`，`resid_norm_max=0.0`；per-profile error `dxy mean 0.0514 / dz mean 0.0426`。
- `production`：`verdict=FAIL`，`resid_norm_max=0.051088`，`reason` 字符串与证据逐字相同；`dxy mean 0.0498 / dz mean 0.088`。
- 配对差（两臂同值）：dx +0.0008、dy −0.0233、dz +0.0454、norm 0.0511，n=497。
- 负控复现：sim id + `real_robot` → `E_EXTRINSIC_PROFILE_MISMATCH`；sim id + `extrinsic_est_en=True` → `E_EXTRINSIC_PROFILE_MISMATCH`。

### 3.5 复跑的测试命令与读数

| 命令 | 读数 |
|---|---|
| `cd navigation/algorithms/localization && python3 -m unittest discover -s tests` | Ran 33 tests OK（test_extrinsics 20 / test_extrinsics_repo+test_pose_contract 13） |
| `python3 -m unittest scripts.verify.test_m2_extrinsic_ab scripts.verify.test_tf_extrinsic_gate` | Ran 15 tests OK |
| 12 模块 `scripts.verify.test_{bt_navigation_runtime,graph_readiness,ledger_source_migration,m2_est_chain_probe,m2_extrinsic_ab,p4_judge_identity,project_standards,real_migration_gate,tf_chain_audit,tf_extrinsic_gate,third_party_coverage,v8_isolation}` | Ran 213 tests OK（30.8 s） |
| framework 全量 discover（绝对 PYTHONPATH） | Ran 468 tests，FAILED(errors=1, skipped=1)；唯一 error=`test_localization_contract` `ModuleNotFoundError: nav_msgs`（宿主环境） |
| framework `tests.test_execution tests.test_graph_wiring` | Ran 47 tests OK |
| `test_execution.…test_calibration_profile_is_selected_from_context_and_fails_closed` 单跑 | OK |
| `python3 scripts/verify/calibration_profile.py` | rc=0（静默） |

### 3.6 安装字节比对

- 安装空间 `share/nav_platform/framework/nodes/localization_node.py` 与提交 **同 sha** `d4a747ed…`。
- 安装空间 `lib/python3/dist-packages/navigation_localization/extrinsics.py` 与提交 **同 sha** `e057e92a…`。
- 安装空间 `nav_platform/assembly/calibration.py` 与提交不同：差异**仅为**"二次 apply 重算比对"重构（README §7 所述时序），首次选择/注入与节点路径语义相同。
- `robot_extrinsics.installed.json` 与仓库源文件 `cmp` 完全一致（`95272928…`）。
- 本机 `b099dbd1` 的 `identity.json` sha256 = `1864e422…` = `install.ready.json.identity_sha256`，generation 三元组与证据 JSON 全等。

### 3.7 README 抽查读数 vs 原始 JSON（至少 3 项，实际 8 项）

`m2_est_chain_probe.json` 实读：`steady.dxy.mean=0.0514`、`steady.dz.mean=0.0426`、`pair_quality=0.996`、`est_gap_max_s=0.121`、`tf_chain["body->base_link"].{xyz,rpy_deg}`、`status_last.extrinsics.{calibration_id,digest,t2_status}`、`counts.*`、`identity.argv` 均与 README 所述一致；`raw` 4375 行、sha `cfcbb374…` 与 README §2 一致。

## 4. 发现的问题（全部为非阻断）

**N1（非阻断，仓库规则偏差，建议收口前处置）**：本提交在 `note/` 下新增可执行脚本
`note/进度/00_专题/00_v9.1_R3-03_第二层EST_2026-12-05/install_sim_profile_b099dbd1/verify_bundle.sh`
（含 bash + python heredoc）。`note/09_跨工具协作契约.md:117-121` 第 10 条（真人 2026-10-28 指令）规定
`note/` 不放可执行代码、`*.sh` 一律不入、历史快照"不追溯删除、只做清单、不新增"。该文件不影响任何运行与读数；
建议移入 `scripts/verify/`（本条作用域内），或在 README 以命令文本留档。附注：历史上有规则生效后的先例
（如 2026-11-24 `ba62edec` 等 `.sh` 入 `note/`），故按"既有形态复现"记，不按新问题加重。

**N2（非阻断，fail-closed 可加固）**：`extrinsics.parse()` 只读取 `schema_version/frames/base_from_sensor/profiles`，
不拒绝顶层未知键。我构造"v2 + 顶层残留 `body_from_sensor`"的文档，`parse()` **接受**并使用 `profiles[]` 内值
（已实测：脚本不报错，生产 body 仍取 Profile 值）。这与"同一文件不得出现第二套转换参数"的意图有张力；
建议对顶层加白名单（`schema_version/_doc/frames/base_from_sensor/profiles`），超出即 `E_EXTRINSIC_FIELD`。

**N3（非阻断，契约文字强于实现）**：`docs/contracts/localization_pose.md:47-48` 写"`body_from_sensor=identity`
只在 Profile 显式 `allow_identity_body=true` **且运行域为 `simulation`** 时允许"，而 `extrinsics.py:244-254`
只检查 `allow_identity_body is True`，不校验 `execution_mode`。当前文件无"real_robot + identity body + allow"
组合，风险为零；建议实现补 `execution_mode == 'simulation'` 硬约束，或收窄契约文字。

**N4（非阻断，加固建议）**：节点 `localization_node.py:195-198` 对 `~calibration_t2_status` 用
`get_param(..., None)`，缺失即跳过比对；而 §2.1.1 与 §七均写"必须收到并核对"。因 `digest` 的 `core()` 已包含
`estimator.t2_status`（`extrinsics.py:195-197`），摘要一致即隐含状态一致，无实际绕过；建议改 `_required()` 与契约对齐。

**N5（非阻断，文档准确性）**：`nine_items_check.txt` 第 6 项把 `framework/pose_contract.py`、
`framework/tests/test_pose_contract.py` 列为"删除"，实为 R099/R090 **重命名**（旧位置已不存在）。
结论不受影响，建议证据措辞改为"迁移"。

**N6（非阻断，证据溯源限定）**：探针 `identity.git_commit=60e5f2e37b80…`、`git_dirty=true`——安装代际
`b099dbd1` 建于本提交之前（README §7 已披露）。我核到安装空间 node 与 `extrinsics.py` 与提交字节一致，
`assembly/calibration.py` 仅差幂等复核重构，因此安装态读数**可覆盖**已提交的 loader/node/标定文件，
但**不覆盖**装配幂等修复（后者由框架回归覆盖）。引用安装态读数时应连带此限定。

**N7（非阻断，证据完备性）**：两条负控只留单行日志 + `negative_rc.txt`，未记录 argv/完整命令
（与探针 `identity.argv` 的留档标准不同）。建议在 README §5 或证据目录补命令行，便于他人独立重放。

**N8（提示，口径）**：`nine_items_check.txt` 第 6 项"全仓检索无 v1 路径"应读作"源码/消费者路径"：
`note/` 下仍有 49 个历史文件引用旧路径（历史证据快照，按纪律不回改），`workspaces/` 旧安装空间亦含旧副本（未跟踪）。
不影响本卡结论，但引用该句时需带此限定。

## 5. 最终结论

**无阻断项。** 任务卡九项验收在代码、复算、安装态证据与回归四个层面均成立：

1. 加载器只认 v2、结构/身份/数值 fail-closed 成立，20 项 v2 用例全绿；
2. 六元组唯一选择与缺失/歧义/跨域/估计模式不符拒绝成立，安装态负控 rc=1、同码同因；
3. 生产 Profile 与 v1 元素级全等，`t2_status=nominal_pending_field_freeze`；仿真仅 body 恒等且显式放行，派生 T2 非恒等（我复算 digest 与 T2 与卡完全一致）；
4. 数据/派生/选择/复核四层职责归位，节点不自行选择；
5. 状态面 12 键含 profile/estimator/t2_status/effective，`body_is_identity` 与 `effective.is_identity` 分列正确；
6. 六图与全部消费者切 v2，旧 v1 与 framework 外参副本已删/迁，无悬空 import，渲染路径可解析到 `$(find lite3_calibration)`；
7. 同 raw A/B 独立复算复现：sim PASS（残差 0）、production FAIL（0.051088），配对差 +0.0454/−0.0233/0.0511 与文件一致；
8. 代际 `b099dbd1` 身份三元组、install-ready、安装实物与证据互锁，8 项 README 读数对得上原始 JSON；
9. 回归 213/33/468（1 环境性）/47 复跑一致，`nav_msgs` 报错为宿主环境且基线已存在。

N1–N8 均不改变任何数值与结论；其中 N1 为仓库层规则偏差（建议收口前移出 `note/`），N2–N4 为 fail-closed 加固项，
N5–N8 为文档/证据完备性提示。

## 声明

本次复核未修改任何源码、配置或 `.ai/` 黑板文件，未执行构建、ROS 运行、网络访问或 commit；
唯一新建文件即本报告 `install_sim_profile_b099dbd1/L1_review_3f29bbaa.md`。全部结论来自只读 git 命令、
源码/证据阅读与 python 单测/模块复算。
