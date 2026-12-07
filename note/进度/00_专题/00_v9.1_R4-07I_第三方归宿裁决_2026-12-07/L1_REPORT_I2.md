# L1 复核 · R4-07I-2（3df45407 + 854cc309 + 332491bb；证据 eb3b8619）

**判定：PASS**

- 被审提交：`3df45407fe832fd653d1e303f78a89e0c4629fd6`（迁移/数据面/物化）、`854cc309854f36559ea338b544ac04d46d07c761`（build-key 允许 data 面链接）、`332491bbfd9c636caee13132dd1913a69b859ef0`（失效链接经 source_view 解析）；证据提交 `eb3b8619d8caeaf777b0c504cf6655538ed3a27f`（= 当前 HEAD，仅 evidence_i2 14 件文档）。
- 基线口径：`README_I2.md` 称基线 `924b1d6c`；`3df45407^` 实为 `9b193673`（924b1d6c 之子，仅改 `README_I1.md` 2 行，docs-only）。日志区间 `3df45407^..332491bb` 恰为上述 3 件实现提交，无夹带。
- 复核方式：独立只读 L1，未参与施工；宿主侧静态核验，**未跑 docker/gzserver/roscore**；所有命令带 `timeout`。除本报告外未写入任何文件，复核前后 `git status --short` 均为空。
- 日期：2026-12-07。

## 1. 工作树与提交面（核项 1）

```text
git status --short                      → 空
git log --oneline 3df45407^..332491bb  → 恰 3 行：
  332491bb fix(R4-07I-2): 安装物化对失效链接经 source_view 解析
  854cc309 fix(R4-07I-2): build-key 允许指向 data 面的包内链接并吸收目标内容
  3df45407 refactor(R4-07I-2): 建图/定位迁 vendored 与 mapping；CSV/map 归数据面；安装物化
```

- `3df45407` diff 面仅：迁移 rename、6 CSV + map.pcd 归位、10 件新登记文档、活跃引用（registry 2 manifest + provenance_core、SENSOR_ODOMETRY_INVENTORY、v_fd_h_name_contract.sh、lite3_slam/README、ws/README、.gitignore 中 tbb 旧路径、a6_ndt_recovery_live_smoke.py）；`854cc309`/`332491bb` 仅动 `scripts/build/target_workspace.py` + 其单测。`eb3b8619` 仅新增 evidence_i2。
- `332491bb` 树中 `ws/src/(10_slam|20_localization)/` 前缀文件数 = **0**。

## 2. 同字节（核项 2）

独立脚本：`git ls-tree -r 3df45407^` 与 `git ls-tree -r 332491bb` 按映射逐件比对（faster_lio→`navigation/vendored/10_slam/`；pcd2grid→`navigation/algorithms/mapping/`；20_localization/*→`navigation/vendored/20_localization/`；scan_mode/*.csv→`data/third_party_profiles/`；hdl data/map.pcd→`data/maps/hdl_localization_map.pcd`）：

```text
pre_mapped=3175  controlled_post=3185
same_blob=3174  changed=1  missing=0
CHANGED ws/src/20_localization/hdl_localization/launch/hdl_localization.launch
     -> navigation/vendored/20_localization/hdl_localization/launch/hdl_localization.launch
```

- 与 `evidence_i2/blob_compare.txt` 首行（`pre=3175 post=3185 same_blob=3174 changed=1 missing=0`）完全一致。
- 唯一改动件 diff：新增 `<arg name="globalmap_pcd" default="$(find hdl_localization)/data/map.pcd"/>` 注释 1 行 + `param name="globalmap_pcd"` 改由该 arg 取值（共 +2/-1 语料行），即 README §1 登记的那一处，无其他植入。
- 受控面新增件独立重建为 10 件，与 `blob_compare.txt` 的 10 行 EXTRA 集合一致（vendored 2 份 README、6 包 PROVENANCE、`data/third_party_profiles/README.md`、`hdl_localization/data/map.pcd` 指针链接）。

## 3. 数据面（核项 3）

`sha256sum data/third_party_profiles/*.csv data/maps/hdl_localization_map.pcd`：7/7 与 `data_sha256.txt` 逐字节相同（avia `39c63d50…`、horizon `5faa1a5b…`、mid360-real-centr `aa486c66…`、mid40 `fd094cd9…`、mid70 `1d1aa2ec…`、tele `534b3cac…`、map.pcd `a54b84b5…`）。

- 6 CSV 字节合计 = **152,841,025 B**（stat 逐件求和复核）；map.pcd = 32,752,512 B。
- 指针解析：`livox_laser_simulation/scan_mode -> ../../../../../../data/third_party_profiles`、`hdl_localization/data/map.pcd -> ../../../../../data/maps/hdl_localization_map.pcd`，`readlink -f` 均落仓内数据面。

## 4. 构建单测（核项 4）

`cd scripts/build && python3 -B -m unittest test_target_workspace` → **Ran 42 tests … OK**（0.253s）。物化/指纹新增用例在位：`test_external_file_and_dir_links_become_copies`、`test_broken_external_link_is_fatal`、`test_data_plane_link_allowed_and_content_sensitive` 等。

## 5. 安装产物（核项 5）

代际 `workspaces/navigation/x86_sim/x86_64/ba68e43a8030412f4317ba62f8ccb91e58241e90e9de86ad16ee91557ce3c3a5`：

- `find install -type l | wc -l` = **0**；`install.ready.json` 的 `identity_sha256` = `fd6a83b57f88d85e2afe7c6e21cdfa2808b5055e6b8ed312aa71e9030e0edd63`，与 `sha256sum identity.json` 相同；`install/setup.bash` 与 `python_packages.sha256` 键在位。
- `install/share/livox_laser_simulation/scan_mode` 为**实目录**（非链接），6 个 CSV 哈希逐一等于数据面（另含 README.md 副本）；`install/share/livox_ros_driver2/launch_ROS1/msg_MID360s.launch` 在位（I-1 缺口闭合）。
- `install/materialized.symlinks.txt` 两行（scan_mode←数据面、launch_ROS1←vendored/00_drivers）与 `install_audit.txt` 逐字一致；`install/staged_libs.sha256` 23 件（含 hdl 库，见备注 3）。

## 6. 两端 plan（核项 6）

```text
python3 scripts/build/target_workspace.py plan --target lite3    → rc=0，30 包
python3 scripts/build/target_workspace.py plan --target x86_sim  → rc=0，43 包
```

- 两份 plan 与 `evidence_i2/plan_lite3.json` / `plan_x86.json` **对象级全等**；`fast_gicp/faster_lio/hdl_global_localization/hdl_localization/ndt_omp` 的 `path` 全部落在 `navigation/vendored/…` 新根；plan 文本中 `ws/src/10_slam`、`ws/src/20_localization` 出现 0 次。
- x86_sim 仍含 `subprojects/simulation/ws/src` 7 包（lite3_description、lite3_gazebo_sim、livox_laser_simulation、local_sensing_node、map_generator、mockamap、v8_simulation）——既有仿真目标构成，与本次迁移无关（备注 4）。

## 7. FD-H 契约（核项 7）

`LC_ALL=C bash navigation/algorithms/localization/lite3_localization/verify/v_fd_h_name_contract.sh`：

```text
FDH VERDICT: PASS=8 FAIL=0 ABSENT=1（活体面按设计未跑，不计入通过数）
```

N1–N8 全 PASS，含 N6 第三方零越界（六处第三方树 git 改动=0）、N8 阴性对照有分辨力；ABSENT 为活体面，未冒充通过。

## 8. 诚实性核验（核项 8）

`README_I2.md` §6 登记的三条既有缺口逐条复现/对证：

1. **hdl_localization 上游无 install() 规则**：`grep -nE 'install\(' navigation/vendored/20_localization/hdl_localization/CMakeLists.txt` 命中 0；`install/share/hdl_localization/` 仅 cmake/msg/package.xml（无 launch、无 data）。如实登记，未粉饰。
2. **registry teb 红**：宿主侧复跑 `registry/test_registry.py`（`PYTHONPATH=navigation/interfaces`）→ 21 测 1 ERROR：`E_PROV_UNKNOWN_ID: provenance_core.json 引用未注册组件 v8.controller.teb_adapter`，即 **20/21**，与 README §6.2 一致；属既有红，本卡未改。
3. **裸 gzserver FATAL**：`gazebo_plugin_probe.out` 明载 CSV 读入（install 树路径、`data size:800000`）后 `[FATAL] … You must call ros::init() before creating the first NodeHandle`；README 只把它当「CSV 读路径证据」，未写成通过。

- 原始探针对拍：`/tmp/gzprobe5.out` 与 evidence `gazebo_plugin_probe.out` 逐字节同（含时间戳 1796635192.50…），证据为原件拷贝，非重写。
- `hdl_map_load_probe.out`：`GLOBALMAP width=1436367 height=1 frame=map step=32`；数据面 PCD 头 `POINTS 2046776`——发布云经 nodelet 降采样，量级自洽（探针命令行未落盘，见备注 5）。
- 容器 R5 引用：`verify_mapping_container_full.out` = `PASS 9 / expected 9 / FAIL 0 / NOT_RUN 0, verdict PASS`；`verify_localization_container_full.out` = `PASS 7 / expected 7 / verdict PASS`；`environment=container`。本会话未复跑容器（无 docker），仅核对已提交输出与其计数自洽，与迁移前 58/61 基线的两项一致。

## 非阻断备注

1. `pre_blobs.tsv`/`post_blobs.tsv` 对 3 个含空格文件名（`fast_gicp/thirdparty/Eigen/.gitlab/…/Bug Report.md` 等）截成 `Bug`/`Feature`/`Merge`；sha 仍等于真实 blob（已用 `git ls-tree` 对拍），仅登记件排版瑕疵，不影响 3174/1/0 结论。
2. `README_I2.md` §1 把 `data/maps/README.md` 列为「新增登记件」，但该件被 `.gitignore` 的 `data/maps/*` 忽略、未入任何提交（`git cat-file -e HEAD:data/maps/README.md` 失败；仅存在于本机工作树）。洁净检出无此件，建议加否定规则补交或删该表述。
3. `README_I2.md` §6.1 括注「nodelet 库、launch、data 不进安装树」措辞不准：`install/lib/` 实含 `libhdl_localization_nodelet.so`、`libglobalmap_server_nodelet.so`（由 `stage_missing_install_libs` 自 devel 载入，`target_workspace.py:542-551/710-714`，见 `staged_libs.sha256`）；launch 与 data 确不在安装树，上游无 `install()` 的主缺口成立。
4. x86_sim plan 含 `subprojects/simulation` 7 包属既有目标构成；本次 plan 相等性以 evidence 原件对拍为准，无回归迹象。
5. 容器两份 R5 输出无 generation/时间戳绑定，且未独立复跑；地图探针仅存一行结果、未存命令行，属取证深度限制，已在正文按「引用」而非「复跑」记。
6. 基线号：README 写 `924b1d6c`，实际父提交 `9b193673`（docs-only 订正，差 1 文件 2 行）；建议下轮统一口径。

## 附：关键复跑命令

```bash
git status --short && git log --oneline 3df45407^..332491bb
python3 - <<'PY'   # 映射逐件 blob 比对：same=3174 changed=1 missing=0
# git ls-tree -r 3df45407^ / 332491bb + 映射（见正文 §2）
PY
sha256sum data/third_party_profiles/*.csv data/maps/hdl_localization_map.pcd
cd scripts/build && python3 -B -m unittest test_target_workspace        # 42 OK
find workspaces/navigation/x86_sim/x86_64/ba68e43a*/install -type l | wc -l   # 0
python3 scripts/build/target_workspace.py plan --target lite3            # rc=0, 30
python3 scripts/build/target_workspace.py plan --target x86_sim          # rc=0, 43
LC_ALL=C bash navigation/algorithms/localization/lite3_localization/verify/v_fd_h_name_contract.sh
cd navigation/platform/nav_platform/registry && \
  PYTHONPATH=/home/jack/ysc-code/ros1-slam/navigation/interfaces python3 -B test_registry.py  # 20/21
```