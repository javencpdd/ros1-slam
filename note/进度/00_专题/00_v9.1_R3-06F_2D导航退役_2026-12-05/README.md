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
- 历史保留：删除前 blob 清单 `r306f_deleted_manifest.tsv`（355 行，`baseline=0d603a6b`），
  每行 path + sha256 + bytes，可用 `git show 0d603a6b:<path>` 复算。

## 2. 删除清单分类

| 类别 | 行数 |
| --- | ---: |
| `planning/global/planar` | 6 |
| `40_navigation/lite3_navigation`（含其 launch 5 件） | 25 |
| `calibration/flat2d` | 296 |
| 顶层 2D launch（mode_navigation/mode_nav_stub/mode_nav_sim/mode_sim_teb/interactive_2d） | 5 |
| 其余随迁测试/夹具/构建/verify 同步 | 23 |
| 合计 | 355 |

`git diff --diff-filter=D HEAD` 的删除面与该清单逐行为同一集合；首轮提交时 `git status` 另含 30 个修改件、
1 个新增证据目录，不含未跟踪源码。复核后的修复提交追加 7 个修改件与本文证据日志（见 §6）。

## 3. 构建代际（目标源码干净构建）

> 2026-12-05 22:53 复核后重建：首轮代际 `1447bf02`/`693efd63` 建自 `8f575c06`，其后为修 L1 阻断 B1 调整了
> `lite3_bringup/README.md`、`nav_platform/configs/lite3/VENDOR_NAV_EVT_READINESS.md` 等落入
> `package_sources_sha256` 指纹面的文档，故按同一 builder/环境重新构建**现行代际**如下；首轮代际保留在盘上仅作历史。

| 目标 | build_key | identity sha256 | install.ready sha256 | 构建日志 |
| --- | --- | --- | --- | --- |
| `x86_sim` | `ad380e1b35f5ad47449b4c40a6100af540db9f5ea0d001f0e8c6c0f35d44b978` | `0cd6b0a3b20f9ace4453be96213fb692c53e1cecc6c445507db5651afc3b11bc` | `267a907f6bd97e4ac7066ea3c0966520dc45032a53f567df1ce8e9c7862bf571` | `r306f_build_x86_sim_after_fix.log`（`BUILD_RC=0`，sha256 `83ab5365…`） |
| `lite3` | `78cdf14718d8f6874ccb2ffd668b0c7e848a19c8639a93e6d79b869934e41c0f` | `27a9d555d26c5422b8da8f1ce6e7ae9ca9462a30a082f7874fd25bc4abd00158` | `39f0c4aae0069d430177fb4d6ecb6e074fa7dd756e9e6c32be45580582aff25e` | `r306f_build_lite3_after_fix.log`（`BUILD_RC=0`，sha256 `e8c5a77b…`） |

- 两代际 `generation` 记录：`environment_sha256=3ea6015f…`、`builder_sha256=b2f42a4b…`、
  `profiles_sha256=9f8973a4…` 一致；`package_sources_sha256` 分别为
  `6890e55b…`（x86_sim，44 包/32 roots）与 `e42147a8…`（lite3，31 包/22 roots）。
- 两代际均 `install.ready.json` 带 `identity_sha256/install_prefix/setup_sha256/python_inventory_sha256`；
  `setup_sha256=42e35f97…`、`python_inventory_sha256=f222650e…` 两代一致。
- 两次构建均由 `ros1-slam:noetic-sim-builder` 一次性容器执行，参数
  `--workspaces-root /opt/ros1-slam/workspaces --abi x86_64 --environment-sha256 3ea6015f… --jobs 8`；
  lite3 传入同一 builder 指纹（`abi` 记录为构建宿主 x86_64；Jetson/ARM 原生部署构建仍属真机前置，未在本卡声称）。
- profiles 两目标已移除 `lite3_navigation` root；`docker/Dockerfile` 自检清单与 `scripts/gen_shell_pkgs.sh`
  同步删名；x86_sim 源视图/CMakeCache 中不再出现三处 2D 名。

## 4. 安装态核验

### 4.1 退役包缺失

两代际 `install/` 树对 `lite3_navigation`、`navigation_global_planar`、`flat2d` 查找均为 0 命中；
`rospack find lite3_navigation` 在两代 install 环境下均报 `not found`。

### 4.2 x86_sim 无源码安装态真实运行（`r306f_install_probe_x86_sim_after_fix.log`，`PROBE_RC=0`）

容器仅只读挂载该代际目录，并把镜像内 `/opt/ros1-slam/ws`、`/opt/ros1-slam/navigation` 以空目录遮蔽：

- `SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`（无源码回退面）；
- `nav_msgs_ext.__file__`、`map_service.__file__`、`local_motion.__file__` 均指向该代际
  `install/lib/python3/dist-packages/`；`local_motion.base.dynamic_margin_extra(Config(), 0.3)` 实调返回 `0.075`；
- `nav_msgs_ext/MapDelta` 全类型名 `nav_msgs_ext/MapDelta`、MD5 `588bc2391d0cb7a03af347c4b9f2fc80`；
  真实 `rospy` 发布/订阅回环收到 `map_id=r306f-probe`、`base_version=7`、`delta_id=probe-1`（`PUBSUB_OK`）。

### 4.3 lite3 安装态导入（`r306f_install_probe_lite3_after_fix.log`，`PROBE_RC=0`）

同样遮蔽源码后，`nav_msgs_ext`/`map_service`/`local_motion` 均从 lite3 代际 dist-packages 导入，
`MapDelta` 类型与 MD5 同 x86_sim，`RETIRED_HITS=0`、`lite3_navigation` 不可见。

## 5. 门禁与回归

- 门禁（复核后复跑）：`GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → `SYN rc=0`（88 件）、
  `PYST rc=0`（70 件）、`GATE_RC=0`（`r306f_gate_syn_pyst_after_fix.log`，sha256 `49c5cede…`）。
- 隔离件单测（B1 修复后）：`python3 -B scripts/verify/test_v8_isolation.py` → `Ran 37 tests … OK`
  （`r306f_isolation_tests_after_fix.log`，`ISOLATION_RC=0`）；基线 `0d603a6b` 为 `2F/19E`，
  其中 2F 系 `LEGACY_SHA` 未随 R3-06C 的 `v3_isolation.sh` 改动更新，本次一并校正。
- framework 套件（容器内 unittest discover，含安装代际环境）：454 项，`failures=3, errors=5`；
  8 项全部为既有 `E_LAUNCH_TYPE: v8.fw.mux: navigation_safety/safe_cmd_vel_mux.py not in index`
  存量债，非本卡引入（`r306f_framework_tests.log`）。
- `nav_bt` 导航契约：`Ran 1 test … OK`（`r306f_nav_bt_contract.log`）——`parents[5]→parents[4]` 路径修正后通过。
- mapping 九套现跑（复核后复跑）：`verdict=PASS`, `counts PASS=9 FAIL=0 actual=9 expected=9`, `failures=[]`
  （`r306f_mapping_9sets_after_fix.log`，`MAPPING_RC=0`）。
  说明：用户目标中「八套通过、map_bundle 基线红」是 R3-03C2 之前的口径；该红态已由 R3-03C2
  夹具基准修正（8 PASS/1 FAIL 基线证据见
  `note/进度/00_专题/00_v9.1_R3-03C2_地图服务迁移_2026-12-05/r303c2_mapping_baseline.log`，
  修后 9/9 见同目录 `r303c2_mapping_after.log`）。本卡在退役后重跑仍为 9/9，未回退。
- map_service 两份测试 21 项：沿用 R3-03C2 实跑 `Ran 21 tests … OK`
  （`00_v9.1_R3-03C2_地图服务迁移_2026-12-05/r303c2_map_service_21.log`）；本卡未改 map_service 源码。
- lite3 依赖闭包（复核后复跑）：`target_workspace.py plan --target lite3` → roots=22、packages=31、
  退役包名命中 0、`cache_conflicts` 空（`r306f_plan_lite3_after_fix.json`，`PLAN_RC=0`）。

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

## 7. 独立 L1

首轮 L1 对 `8f575c06` 判 FAIL（阻断 B1 已修，见 §6）。第二次提交后由独立 unit/session 重做 L1；
被审提交与 L1 绑定见 Bridge `done` 记录；本 README、清单与全部日志随被审提交入库（报告另起
`docs(verify)` 提交）。
