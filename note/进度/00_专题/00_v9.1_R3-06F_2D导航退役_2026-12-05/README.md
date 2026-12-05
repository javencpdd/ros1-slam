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

`git diff --diff-filter=D HEAD` 的删除面与该清单逐行为同一集合；`git status` 另含 30 个修改件、
1 个新增证据目录，不含未跟踪源码。

## 3. 构建代际（目标源码干净构建）

| 目标 | build_key | identity sha256 | install.ready sha256 | 构建日志 |
| --- | --- | --- | --- | --- |
| `x86_sim` | `1447bf02e9365e928285e56d95558e599684c602f35082d3462578262a4e65ea` | `00d40859e02943fe57ba2a14373cdd33092c60cf21bef330d829dd889b26d6aa` | `d4fe130dbdca7e592bd91ea2d908732f01e0695d6bcc3fbe78c49454cd5dbce8` | `logs/build_x86_sim.log`（`BUILD_RC=0`，sha256 `e3fbc7ba…`） |
| `lite3` | `693efd631218d792342948ea22f5115f00c37ce8c0ad2985170c0113cfb7d50e` | `ad72a51a7af4e84bad4bf7ba60beea3ecbfbb1c32d3bd0b2efb1b0dbd95f9166` | `52b6985d3f6044b85efb660e8a4fd31e94ecc281c94086d9d993fce99b0a5d2c` | `logs/build_lite3.log`（`BUILD_RC=0`，sha256 `4ab966de…`） |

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

### 4.2 x86_sim 无源码安装态真实运行（`logs/install_probe_x86_sim.log`，`PROBE_RC=0`）

容器仅只读挂载该代际目录，并把镜像内 `/opt/ros1-slam/ws`、`/opt/ros1-slam/navigation` 以空目录遮蔽：

- `SOURCE_TREE_PRESENT=NO`、`NAV_TREE_PRESENT=NO`（无源码回退面）；
- `nav_msgs_ext.__file__`、`map_service.__file__`、`local_motion.__file__` 均指向该代际
  `install/lib/python3/dist-packages/`；`local_motion.base.dynamic_margin_extra(Config(), 0.3)` 实调返回 `0.075`；
- `nav_msgs_ext/MapDelta` 全类型名 `nav_msgs_ext/MapDelta`、MD5 `588bc2391d0cb7a03af347c4b9f2fc80`；
  真实 `rospy` 发布/订阅回环收到 `map_id=r306f-probe`、`base_version=7`、`delta_id=probe-1`（`PUBSUB_OK`）。

### 4.3 lite3 安装态导入（`logs/install_probe_lite3.log`，`PROBE_RC=0`）

同样遮蔽源码后，`nav_msgs_ext`/`map_service`/`local_motion` 均从 lite3 代际 dist-packages 导入，
`MapDelta` 类型与 MD5 同 x86_sim；`lite3_navigation` 不可见。

## 5. 门禁与回归

- 门禁：`GATE_ONLY=SYN,PYST bash scripts/verify/run_gate_chain.sh` → `SYN rc=0`（88 件）、
  `PYST rc=0`（70 件）、`GATE_RC=0`（`logs/gate_syn_pyst.log`）。
- framework 套件（容器内 unittest discover，含安装代际环境）：454 项，`failures=3, errors=5`；
  8 项全部为既有 `E_LAUNCH_TYPE: v8.fw.mux: navigation_safety/safe_cmd_vel_mux.py not in index`
  存量债，非本卡引入（`logs/framework_tests.log`）。
- `nav_bt` 导航契约：`Ran 1 test … OK`（`logs/nav_bt_contract.log`）——`parents[5]→parents[4]` 路径修正后通过。
- mapping 九套现跑：`verdict=PASS`, `counts PASS=9 actual=9 expected=9`, `failures=[]`
  （`logs/mapping_9sets.log`，`MAPPING_RC=0`）。
  说明：用户目标中「八套通过、map_bundle 基线红」是 R3-03C2 之前的口径；该红态已由 R3-03C2
  夹具基准修正（8 PASS/1 FAIL 基线证据见
  `note/进度/00_专题/00_v9.1_R3-03C2_地图服务迁移_2026-12-05/r303c2_mapping_baseline.log`，
  修后 9/9 见同目录 `r303c2_mapping_after.log`）。本卡在退役后重跑仍为 9/9，未回退。
- map_service 两份测试 21 项：沿用 R3-03C2 实跑 `Ran 21 tests … OK`
  （`00_v9.1_R3-03C2_地图服务迁移_2026-12-05/r303c2_map_service_21.log`）；本卡未改 map_service 源码。
- lite3 依赖闭包：`target_workspace.py plan --target lite3` → roots=22、packages=31、
  退役包名命中 0、`cache_conflicts` 空；python 包含 `nav_maps`/`map_service`/`semantic_map`/`local_motion`
  （`logs/plan_lite3.json`，`plan_lite3.err` 为空）。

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

## 7. 待独立 L1

被审提交与 L1 绑定见 Bridge `done` 记录；本 README、清单与全部日志随被审提交入库（报告另起
`docs(verify)` 提交）。
