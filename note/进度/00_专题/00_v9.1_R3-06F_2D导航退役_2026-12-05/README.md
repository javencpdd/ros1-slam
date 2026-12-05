# R3-06F 2D 导航专用栈退役与计划登记

> 2026-12-05 CST。卡片 T-20261205-23（gen=1，qoder，holder session `c561bf83-a94e-4e73-a838-1477d2c61f7a`）。
> 基线 HEAD `0d603a6b`；三态口径：本目录读数均为实跑留存，未执行项写明「未做」。

## 1. 范围与结论

- 删除三处 2D 专用源码树：`planning/global/planar`、`lite3_navigation`、`calibration/flat2d`，
  以及 `mode_navigation`/`mode_nav_stub`/`mode_nav_sim`/`mode_sim_teb`/`interactive_2d` 五个 2D launch。
- `calibration_data`/`calibration` 判据、地图投影/地形视图、`lite3_scan` 与共享接口保留；语义桥归属
  `navigation/algorithms/perception/semantic/`（R3-03D），地图版本/查询/缓存/增量服务归属
  `navigation/maps/navigation_maps_service/`（R3-03C/C2），未写入 Maps。
- 施工计划已登记「2D 导航移出 v9.1 交付范围」（`note/计划书v9.1/施工计划.md` R3-06 行验收格；
  `23_v9.1任务队列.md` 行名同步）。
- 历史保留：删除前 blob 清单 `r306f_deleted_manifest.tsv`（356 行，`baseline=0d603a6b`），
  每行 path + sha256 + bytes，可用 `git show 0d603a6b:<path>` 复算。

## 2. 删除清单分类

| 类别 | 行数 |
| --- | ---: |
| `planning/global/planar` | 6 |
| `40_navigation/lite3_navigation`（含其自带 launch 3 件） | 25 |
| `calibration/flat2d` | 296 |
| 顶层 2D launch（mode_navigation/mode_nav_stub/mode_nav_sim/mode_sim_teb/interactive_2d） | 5 |
| 其余随迁测试/夹具/构建/verify 同步 | 24 |
| 合计 | 356 |

`git diff --diff-filter=D HEAD` 的删除面与该清单逐行为同一集合；首轮提交时 `git status` 另含 30 个修改件、
1 个新增证据目录，不含未跟踪源码。复核后的修复提交追加 7 个修改件与本文证据日志（见 §6）。

## 3. 构建代际（目标源码干净构建）

> 2026-12-05 23:2x 复核后重建（第三轮）：第二轮 L1 对 `5736cedd` 判 FAIL 后的 B1–B4 修复再次改到落入
> `package_sources_sha256` 指纹面的文档（`nav_platform/configs/lite3/VENDOR_NAV_EVT_READINESS.md` 等），
> 故按同一 builder/环境重新构建**现行代际**如下；前两轮代际保留在盘上仅作历史。

| 目标 | build_key | identity sha256 | install.ready sha256 | 构建日志 |
| --- | --- | --- | --- | --- |
| `x86_sim` | `4c83130c09692db7d017553cacc1954c4adf8ec27544829bb05c2a6b971a1fb4` | `4a8a5afdf4194b32fb7881a276de55b90b2c994836bd9f1be547000d184fae98` | `36a2ad71a6aef2daf4b034f11185b8a8d860a2bc3e2df11b159ffaa4539cc2e5` | `r306f_build_x86_sim_round3.log`（`BUILD_RC=0`，sha256 `423619a7…`） |
| `lite3` | `6a5b1219c69b684f3b734ef102bdc608a38bbc61163ffce7de8c35bd543e5055` | `9aa20e88ea99cdc7b5f044840179df83d18c9d6b15a7bb8c0136fe9a072e0f49` | `321d47ca0407e803f90201f2e27cf48566c500ffe6525b6e3bbba7ef9565a5a9` | `r306f_build_lite3_round3.log`（`BUILD_RC=0`，sha256 `cef77b2b…`） |

- 两代际 `generation` 记录：`environment_sha256=3ea6015f…`、`builder_sha256=b2f42a4b…`、
  `profiles_sha256=9f8973a4…` 一致；`package_sources_sha256` 分别为
  `e15f6276…`（x86_sim，44 包/32 roots）与 `453eae78…`（lite3，31 包/22 roots）。
- 两代际均 `install.ready.json` 带 `identity_sha256/install_prefix/setup_sha256/python_inventory_sha256`；
  `setup_sha256=42e35f97…`、`python_inventory_sha256=f222650e…` 两代一致。
- 两次构建均由 `ros1-slam:noetic-sim-builder` 一次性容器执行，参数
  `--workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f… --jobs 8`；
  lite3 传入同一 builder 指纹（`abi` 记录为构建宿主 x86_64；Jetson/ARM 原生部署构建仍属真机前置，未在本卡声称）。
- profiles 两目标已移除 `lite3_navigation` root；`docker/Dockerfile` 自检清单与 `scripts/gen_shell_pkgs.sh`
  同步删名；x86_sim 源视图/CMakeCache 中不再出现三处 2D 名。
- 历史代际（只读保留）：第二轮 `ad380e1b…`（x86_sim）/`78cdf147…`（lite3），由 `5736cedd` 内容所建，
  第二轮 L1 抽样对象；第一轮 `1447bf02…`/`693efd63…`，由 `8f575c06` 所建。

## 4. 安装态核验

### 4.1 退役包缺失

两代际 `install/` 树对 `lite3_navigation`、`navigation_global_planar`、`flat2d` 路径级查找均为 0 命中
（内容级仍有带退役注/§6 例外的旧引用，见复核 D1）；
`rospack find lite3_navigation` 在两代 install 环境下均报 `not found`。

### 4.2 x86_sim 无源码安装态真实运行（`r306f_install_probe_x86_sim_round3.log`，`PROBE_RC=0`，代际 `4c83130c…`）

容器仅只读挂载该代际目录，并把镜像内 `/opt/ros1-slam/ws`、`/opt/ros1-slam/navigation` 以空目录遮蔽：

- `SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`（无源码回退面）；
- `nav_msgs_ext.__file__`、`map_service.__file__`、`local_motion.__file__` 均指向该代际
  `install/lib/python3/dist-packages/`；`local_motion.base.dynamic_margin_extra(Config(), 0.3)` 实调返回 `0.075`；
- `nav_msgs_ext/MapDelta` 全类型名 `nav_msgs_ext/MapDelta`、MD5 `588bc2391d0cb7a03af347c4b9f2fc80`；
  真实 `rospy` 发布/订阅回环收到 `map_id=r306f-probe`、`base_version=7`、`delta_id=probe-1`（`PUBSUB_OK`）。

### 4.3 lite3 安装态导入（`r306f_install_probe_lite3_round3.log`，`PROBE_RC=0`，代际 `6a5b1219…`）

同样遮蔽源码后，`nav_msgs_ext`/`map_service`/`local_motion` 均从 lite3 代际 dist-packages 导入，
`MapDelta` 类型与 MD5 同 x86_sim，`RETIRED_HITS=0`、`lite3_navigation` 不可见。

## 5. 门禁与回归

- 门禁（第三轮复跑）：`GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → `SYN rc=0`（88 件）、
  `PYST rc=0`（70 件）、串头成员 11 行（`r306f_gate_syn_pyst_round3.log`，sha256 `c0c366ec…`；
  成员 12 REALGATE 撤出见 §6 B1）。
- 隔离件单测（B1 修复后，第三轮复跑）：`python3 -B scripts/verify/test_v8_isolation.py` → `Ran 37 tests … OK`
  （`r306f_isolation_tests_round3.log`，sha256 `62a9b9ab…`，`ISOLATION_RC=0`）；基线 `0d603a6b` 为 `2F/19E`，
  其中 2F 系 `LEGACY_SHA` 未随 R3-06C 的 `v3_isolation.sh` 改动更新，本次一并校正。
- verification 包单测（第三轮复跑）：`Ran 33 tests … OK`
  （`r306f_verification_tests_round3.log`，sha256 `325b27c3…`）。
- framework 套件（容器内 unittest discover，含安装代际环境；第三轮未改 framework 源码，沿用第二轮读数）：
  454 项，`failures=3, errors=5`；8 项全部为既有
  `E_LAUNCH_TYPE: v8.fw.mux: navigation_safety/safe_cmd_vel_mux.py not in index` 存量债，
  非本卡引入（`r306f_framework_tests.log`）。
- `nav_bt` 导航契约：`Ran 1 test … OK`（`r306f_nav_bt_contract.log`）——`parents[5]→parents[4]` 路径修正后通过。
- mapping 九套现跑（第三轮复跑）：`verdict=PASS`, `counts PASS=9 FAIL=0 actual=9 expected=9`, `failures=[]`
  （`r306f_mapping_9sets_round3.log`，sha256 `47e7a4f6…`，`MAPPING_RC=0`）。
  说明：用户目标中「八套通过、map_bundle 基线红」是 R3-03C2 之前的口径；该红态已由 R3-03C2
  夹具基准修正（8 PASS/1 FAIL 基线证据见
  `note/进度/00_专题/00_v9.1_R3-03C2_地图服务迁移_2026-12-05/r303c2_mapping_baseline.log`，
  修后 9/9 见同目录 `r303c2_mapping_after.log`）。本卡在退役后重跑仍为 9/9，未回退。
- map_service 两份测试 21 项：沿用 R3-03C2 实跑 `Ran 21 tests … OK`
  （`00_v9.1_R3-03C2_地图服务迁移_2026-12-05/r303c2_map_service_21.log`）；本卡未改 map_service 源码。
- 预检自测（第三轮）：`test_real_preflight_blocking.py` 现跑 5 项 `2F`；基线 `0d603a6b` worktree 同跑 7 项 `2F`
  （两项 NAV 用例随 `mode_navigation` 退役删除）⇒ 既有失败、非本卡新增红；
  `r306f_preflight_selftest_round3.log`（sha256 `2f3cefc1…`）与
  `r306f_preflight_selftest_baseline_0d603a6b.log`（sha256 `669239ce…`）。
- lite3 依赖闭包（第三轮复跑）：`target_workspace.py plan --target lite3` → roots=22、packages=31、
  退役包名命中 0、`cache_conflicts` 空（`r306f_plan_lite3_round3.json`，sha256 `6d1be711…`，`PLAN_RC=0`；
  stderr 空文件）。

## 6. 已知例外与遗留（不阻塞本卡验收）

- `subprojects/simulation/ws/src/lite3_gazebo_sim/` 内 `sim_pose.py` 帮助文本、`stairstudy/precheck.py`
  提示串与 `verify/retake_driver.sh` 仍引用旧 2D 路径/口径；该目录不在本卡作用域白名单，留待后续切片或另行立项。
- `web/index.html` 历史冻结校准值（`v8_flat2d_calibration_*`、36/36）按协议标识与历史快照保留；
  两处**活动**入口已改为 `mode_sim_bt.launch`/Lite3 运行参数页，不再引导 `interactive_2d.launch`。
- `calibration_data.py`/`test_calibration.py` 中 `v8_flat2d_calibration_*` 为带版本协议标识，按用户目标保留原名。
- `scripts/ops/collect_3d_runs.py` 的 `flat2d` 场景标签属历史渲染数据；`docker/Dockerfile` 注释为退役说明。
- 门禁 DC（`scripts/verify/v_deferred_clause_scan.sh`）自测 T1a/T1b 随宿主退役调整：原断言依赖
  `lite3_navigation` 内 `outdoor_open.yaml`/`mbf_navigation.yaml`，现按「文件缺失且无对应 A/B 类命中
  ＝随宿主退役」判过；T2/T3 合成夹具仍保有分类咬合力，rc 语义与成员身份未变（工作笔记 22:15 已登记）。
- Safety `health_watch` 中 2D 键与 map_bundle 后续切片承接项维持原计划，不在本卡扩围。
- L1 复核后修复与扩围登记（第二次提交，2026-12-05 23:0x）：
  - **B1 阻断修复**：`scripts/verify/v8_isolation.py` 许可集归零、容忍 `ws/src/40_navigation` 整体缺席、
    打印计数改为动态；`test_v8_isolation.py` 夹具自建骨架、缺席根改为达标态、新增「退役包放回即拒」例；
    `LEGACY_SHA` 校正为 R3-06C 后的 `v3_isolation.sh` 实值 `e1c9984d…`（原锁停留在 `6b39e0d8…`，
    导致基线即 2F）。单测 37 项全绿，基线 2F/19E → 0F/0E。
  - **B2 修复**：`ws/src/navigation/verification/verification/catalog.py` 移除已删测试
    `test_nav_init_readiness` 的悬挂入口；`verification` 包自身 33 项单测 OK。
  - **B4 修复**：`docker/README.md` §4.6.1 改为退役声明；`ws/src/70_bringup/lite3_bringup/README.md`
    表项改为现行 launch；`configs/lite3/VENDOR_NAV_EVT_READINESS.md` 退役注补齐 readiness 节点/单测/`vendor_nav_chain`。
  - **B3 扩围登记**（2D 退役的必要清尾，均为删除/改指向，不改运行语义）：
    `navigation/platform/nav_platform/README.md`、`contracts/expected_components.txt`（删 `v8.nav2d.dwa_stack`/`teb_stack`）、
    `framework/nodes/nav_init_readiness_node.py` 与其单测、`scripts/preflight_navigation.sh`、
    `configs/lite3/VENDOR_NAV_EVT_READINESS.md`、`ws/src/70_bringup/lite3_bringup/README.md`、
    `ws/src/navigation/verification/verification/catalog.py`。
  - 上述落在 `package_sources_sha256` 指纹面的文档改动已触发两代际重建（见 §3），安装态探针已在新代际重跑。
  - L1 第二轮复核（对 `5736cedd`）判 FAIL，四项阻断修复（第三次提交，2026-12-05 23:1x）：
    - **B1 门禁悬空成员**：`gate_chain.txt` 第 12 件 REALGATE 撤出名单（成员 12→11，前 11 件与 rc 语义未动），
      `run_gate_chain.sh` 的 REALGATE 分支同批撤除；删除 `test_real_migration_gate.py`（其被测件已在 `8f575c06` 删除）。
      清单补入该件（356 行）；`GATE_ONLY=SYN,PYST` 复跑 `SYN rc=0`/`PYST rc=0`，串头现读 11 行。
    - **B2 VENDOR 文档**：顶注补 `scripts/preflight_navigation.sh` 退役；L209/L234 标注为设计历史；
      G3（L255）与推荐项（L268）的现场回执改由 `scripts/verify/v8_window_preflight.sh` 承担，不再引导已删脚本。
    - **B3 根 README**：「传统启动」行改为 `mode_sim_bt.launch`/`mode_mapping`/`mode_localize`，并注明 2D launch 已退役。
    - **B4 web 控制台**：02 节 2D 交互卡改为 `mode_sim_bt.launch` 3D 主链卡；`sim_pose.py --goal` 的已删入口命令删除；
      「未实现/未接」行改述为 3D 主链真机通路；`lite3_gazebo_sim/README.md` 的 2D 交互条改为退役声明。
    - **D5 字面登记**：`施工计划.md` R3-06 行与 `23_v9.1任务队列.md` 行名加入逐字「2D 导航移出 v9.1 交付范围」。
    - 仍保留的退役名字面（均有归属）：`calibration_data.py`/`test_calibration.py` 的 `v8_flat2d_calibration_*`
      为版本化协议标识；Safety `health_watch`/`health_monitor`/`90_supervisor`/`cmd_vel_mux` 键移交 Safety 战线（D3）；
      `mode_localize.launch`/`scan_nav_real.launch`/`95_sim.launch`/`elevation_costmap.yaml`/`sim_pose_tf.py`/`sim_pose.py`
      为历史注释（D2）；`web/assets/data/3d_runs.json` 与 `data/maps/real_lite3_20261103/env_inventory.txt`
      为历史运行/现场盘点数据；`v_deferred_clause_scan.sh` 自测与 `test_v8_isolation.py`/`v8_isolation.py` 为退役反控夹具。
    - `test_real_preflight_blocking.py` 现跑 2F（5 项），在基线 `0d603a6b` worktree 同跑同为 2F（7 项；两项 NAV 用例随
      `mode_navigation` 退役删除）⇒ 既有失败、非本卡新增红；两份日志 `r306f_preflight_selftest_{baseline_0d603a6b,round3}.log`。
    - 第三轮修复同样落在 `package_sources_sha256` 指纹面（VENDOR 文档），已再次触发两代际重建：
      x86_sim `4c83130c…` / lite3 `6a5b1219…`，安装态无源码探针均 `PROBE_RC=0`（§3/§4）。

## 7. 独立 L1

首轮 L1 对 `8f575c06` 判 FAIL（阻断 B1 已修，见 §6）；第二轮 L1 对 `5736cedd` 判 FAIL（阻断 B1–B4 已修，见 §6）。
第三轮 L1（`l1-r306f-r3` / session `4d444148…`）对 `384933df` 总评 **PASS**、0 阻断，D1–D10 为非阻断记录；
报告随本 `docs(verify)` 提交入库，并接受 D1（路径级 0 命中口径）、D7（launch 件数括注）与 D9（web 措辞）订正。
被审提交与 L1 绑定见 Bridge `done` 记录；本 README、清单与全部日志随被审提交入库。
