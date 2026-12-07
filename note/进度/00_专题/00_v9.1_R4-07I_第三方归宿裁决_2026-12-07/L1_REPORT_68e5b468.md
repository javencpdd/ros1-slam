# L1 复核 · 68e5b468（R4-07I-1 驱动 5 包迁出 ws/src）

**判定：PASS**

- 被审提交：`68e5b46881d0aeb361e94cbc1bf4536759ed5239`（父提交 `e08ab43160d384b0757fad168f101850590bce05`，与任务卡基线一致；被审提交即当前 HEAD）。
- 复核方式：独立只读复核（未参与施工）；全部读数为本会话实跑，除本报告外未改动任何文件。复核时工作树干净（`git status`：无文件要提交）。
- 日期：2026-12-07。

## 1. 变更面（核项 1）

- `git show --stat 68e5b468`：179 件。`git diff --name-status` 分类：**153 R100**（全部 100% 相似 rename）、**8 M**、**18 A**。
- 153 件 rename 覆盖迁前 `ws/src/00_drivers/` 全部 153 个受控文件（5 包目录：lite3_drivers 7 件 → `navigation/robots/drivers/lite3_drivers`；其余 146 件 → `navigation/vendored/00_drivers/`）。git 对 lite3 显示 `{ws/src => navigation/robots/drivers}/lite3_drivers/...` 系 rename 同后缀识别，父树实际位置为 `ws/src/00_drivers/lite3_drivers`。
- 8 M 恰为预期：`tooling/build/profiles.json`、`scripts/verify/premap_check.sh`、`scripts/verify/pyst_face.txt`、`ws/README.md`、`navigation/platform/nav_platform/configs/lite3/` 4 件（GAIT_PARAM_CONTRACT.md、SENSOR_ODOMETRY_INVENTORY.md、VENDOR_NAV_EVT_READINESS.md、gait_param_contract.yaml.template）。
- 18 A：两新根内 6 件登记文档（5 包 `PROVENANCE.md` + `navigation/vendored/00_drivers/README.md`）、`navigation/vendored/README.md`、`evidence_i1/` 11 件。
- `git diff --stat 68e5b468^ 68e5b468 -- . ':!note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07'`：168 件，全部落在上述预期路径，无越界件。
- 被审提交从 `ws/src` 只移除 `00_drivers`，其余 `10_slam/20_localization/30_3rd/30_perception` 未动；`ws/src/00_drivers` 目录在提交后不存在。

## 2. 同字节（核项 2）

独立逐件比对（脚本遍历 `git ls-tree -r` 两棵树，按 00_drivers→vendored / lite3_drivers→robots/drivers 映射）：

```text
old_total: 153 new_total: 159
RESULT: renamed_checked=153 same_blob=153 diff_blob=0 missing=0
new_files_not_from_old（仅 6 件）:
  + navigation/robots/drivers/lite3_drivers/PROVENANCE.md
  + navigation/vendored/00_drivers/README.md
  + navigation/vendored/00_drivers/{livox_ros_driver2,lslidar_driver,lslidar_msgs,message_transformer}/PROVENANCE.md
```

- 文件模式同步核验：153/153 mode 一致（`100755` 可执行位 7 件保留），0 失配。
- `git show <rev>:<path> | git hash-object --stdin` 抽查三对全同：
  - `lslidar_driver/src/input.cc`：父 `f2053f8d…` ＝子 `f2053f8d…`
  - `livox_ros_driver2/launch_ROS1/msg_MID360s.launch`：父 `0f6a8e2a…` ＝子 `0f6a8e2a…`
  - `lite3_drivers/CMakeLists.txt`：父 `824fea53…` ＝子 `824fea53…`
- `evidence_i1/pre_blobs.tsv`（153 行）/`post_blobs.tsv`（160 行）与 git 逐行哈希比对：pre 对父树 0 失配，post 对当前提交 0 失配。

## 3. profiles 覆盖键与两端解析（核项 3）

- `tooling/build/profiles.json` diff 仅一行：`"00_drivers/livox_ros_driver2"` → `"navigation/vendored/00_drivers/livox_ros_driver2": "package_ROS1.xml"`（旧键已移除，全仓 scripts/tooling/docker 无旧键残留）。
- 宿主（Python 3.10.12）实跑：
  - `python3 scripts/build/target_workspace.py plan --target lite3` → **rc=0，30 包**；livox `manifest=/…/navigation/vendored/00_drivers/livox_ros_driver2/package_ROS1.xml`，`path` 在新根。
  - `--target x86_sim` → **rc=0，43 包**；同上，manifest 与路径均在新根。
- 干净检出：`git checkout-index -a --prefix=/tmp/l1_i1_clean/` 物化（仅索引内文件）。核验：`ws/src/00_drivers` 不存在、`ws/src/CMakeLists.txt` 不存在、livox 目录仅 `package_ROS1.xml/package_ROS2.xml`（**无本地 package.xml**）。
- `import scripts/build/target_workspace`，`navigation_source=/tmp/l1_i1_clean/navigation`、workspace=`/tmp/l1_i1_clean/ws`：
  - lite3：**rc=0，30 包**，livox manifest=`…/navigation/vendored/00_drivers/livox_ros_driver2/package_ROS1.xml`，lite3_drivers 落 `navigation/robots/drivers/lite3_drivers`。
  - x86_sim：**rc=0，43 包**，livox manifest 同上。（x86_sim 需带 CLI 默认 `--extra-source subprojects/simulation/ws/src`，否则 `lite3_gazebo_sim` root 缺失报 PlanError——CLI main() 已自动补该默认 extra，属既定行为，非缺陷。）
  - lslidar_driver/lslidar_msgs 迁移后不在两端闭包（`moved_not_selected`，与 evidence 一致）。
- `python3 scripts/build/test_target_workspace.py`：**Ran 36 tests … OK**（与 README_I1 声称一致）。

## 4. 新代际与仅安装树探针（核项 4）

- 代际目录 `workspaces/navigation/x86_sim/x86_64/916f4e27aab94e537c01488f57e5f533bba1df63427bc7d5d7b0f5aad4f3ffdd/` 存在；`identity.json` 的 `build_key` ＝ `916f4e27…`（与目录名一致）；`profiles_sha256=25e3df1f6d469b6fe4e461b7b36616d1989b93d9f8dedef9f6f5cd28665f11f2` 与 `sha256sum tooling/build/profiles.json`（68e5b468 版）**逐字节相同**，证明该代际按新覆盖键解析。
- `install.ready.json`：`identity_sha256=08b757e43d399253dd356109cc7d2e65196b1ff70226dd25a6e8535270a0a1fb`，与声称一致；install/setup.bash mtime 16:36、install 完成 16:45、提交 16:47，时序自洽。
- `build_summary.txt`：`make install -j4` ＋ `BUILD_RC=0`；`build.log` 尾部 `BUILD_RC=0`，日志内含 43 包 whitelist（含 livox_ros_driver2/message_transformer/lite3_drivers）与 1886 处 916f 代际路径，无实质 error（仅 CMake pthread 探测、ROS_ERROR 宏定义等常规噪声）。
- 自行复跑仅安装树探针（新起临时容器，只挂 `install/` 到同编译前缀，`-e ROS_HOME=/tmp/roshome`，不挂任何源码）：

```text
ROS_PACKAGE_PATH=<gen>/install/share:/opt/ros/noetic/share   ← 仅安装树，未含源码
lite3_drivers / livox_ros_driver2 / message_transformer / nav_platform / nav_bt
  → 全部落 <gen>/install/share/...（rospack find 五发五中）
<gen>/install/share/lite3_bringup/launch/mode_mapping.launch 存在（LITE3_BRINGUP_LAUNCH_EXISTS）
python3 -c 'import nav_platform, local_motion'
  → __file__ = <gen>/install/lib/python3/dist-packages/{nav_platform,local_motion}/__init__.py
```

- 探针同时复现缺陷：`<gen>/install/share/livox_ros_driver2/launch_ROS1` 不可解析（LIVOX_LAUNCH_BROKEN）；`roslaunch --files lite3_drivers 01_sensors.launch` 因 `launch_ROS1/msg_MID360s.launch` 缺失失败（与 `01_sensors.launch:7` 的 `$(find livox_ros_driver2)/launch_ROS1/msg_MID360s.launch` 对应）。

## 5. 缺陷诚实性（核项 5）

- 916f 代际：`readlink` → `../../../../../../../navigation/vendored/00_drivers/livox_ros_driver2/launch_ROS1`，`test -e` **resolves: NO**。
- 旧代际 44cfd73e…：`readlink` → `../../../../../../../ws/src/00_drivers/livox_ros_driver2/launch_ROS1`，`test -e` **resolves: NO**（该相对链 7 级 `..` 落 `workspaces/` 而非仓根，迁前即坏，确属既有缺陷、非本迁移引入）。
- 根因旁证：代际 `src/` 视图中覆盖包 `livox_ros_driver2/` 为逐条目符号链接（`ls -la <gen>/src/livox_ros_driver2/` 各条目指向源码），`install(DIRECTORY launch_ROS1/ ...)` 将链接原样搬入安装树。
- `README_I1.md` §4 如实登记「既有、非本迁移引入、阻断 I-2 无源码启动项、需另片修复（本卡不越界改 scripts/build）」；`install_probe.out` 明写 `LIVOX_LAUNCH_BROKEN`，**未**把安装态启动写成通过。判定：诚实，无粉饰。

## 6. 引用与登记（核项 6）

- `premap_check.sh:50` 改用 `navigation/robots/drivers/lite3_drivers/launch/01_sensors.launch`（目标存在）；`pyst_face.txt:33` 改用同根 `scripts/sim_adapter.py`（目标存在，被 run_gate_chain.sh 作为面清单消费）。
- nav_platform `configs/lite3/` 4 件仅路径替换：`message_transformer/src/{ros2qnx,qnx2ros,sensor_checker}.cpp` 指向新根（三文件均在新根存在）。
- `ws/README.md` 两处链接 `../navigation/robots/drivers/lite3_drivers/README.md`、`../navigation/vendored/00_drivers/` 均可解析，无悬空。
- PROVENANCE 与 git log 对拍：
  - livox「导入 13746ff6」＝`v4.1 雷达翻案补丁施工：mid360 驱动链+SDK2 副本+launch 勘误`；`git log 13746ff6..68e5b468^ -- ws/src/00_drivers/livox_ros_driver2` 命中 0，支撑「无后续上游源码改动提交」。
  - message_transformer「5836fe4c 补丁」＝真机 3D 导航离线准备提交，`ros2qnx.cpp` +204 行（心跳/移动模式/步态指令常量），与描述相符。
  - lite3_drivers「项目壳 + 72002831 安装规则」＝`fix(drivers): 补 lite3_drivers 安装规则，安装态建图链首次跑通`，该提交对 CMakeLists +11 行，相符。
  - lslidar 两包「f09a2ccd 初始化导入」「4cd26c36 清缓存」均与提交内容相符（后者确为移除 lslidar_msgs 下 googletest 构建缓存等 306 件）。
  - livox「本地 package.xml 为等价副本（被 Git 忽略）」：工作树该 ignored 文件与 `package_ROS1.xml` `cmp` 逐字节相同，成立。
- 旧路径残留扫描（排除 note/、.git、evidence）：活跃配置/脚本中 **0 处**；仅剩三类非活跃残留——`citation_known_pseudo_reds.tsv`（R173/R426 在册例外，本提交未触碰）、各 `PROVENANCE.md`/`README` 的历史自述、`archive/architecture/algorithm-swap.md` 存档引文。与 README_I1 §5 登记一致。

## 非阻断备注

1. `README_I1.md` §1 自计数小误：正文写「迁后 159 件、新增仅 6 份登记文档」，但其 `post_blobs.tsv` 实为 160 行（额外含 `navigation/vendored/README.md`），括号列举实际为 7 份新文档（5 PROVENANCE + 2 README）。两新根内确为 6 件，实质核验不受影响，建议下轮顺带订正口径。
2. 开发工作树存在 gitignored 的 `navigation/vendored/00_drivers/livox_ros_driver2/package.xml`（与 package_ROS1.xml 同字节，PROVENANCE 已注明）；干净检出不依赖它，plan 在纯净树上已实测通过。
3. 容器镜像内残留旧版 `/opt/ros1-slam/ws`（image build 产物，Dec 3），本次仅安装树探针的 `ROS_PACKAGE_PATH` 已核验只含 install/share 与 /opt/ros/noetic，探针结论不受污染。
4. 安装树 `launch_ROS1` 缺陷按卡边界留给 I-2 前专项修复片；I-2「无源码启动」项在修复前不可开展，与本卡声明一致。

## 附：关键复跑命令

```bash
git show --stat 68e5b468
git diff --stat 68e5b468^ 68e5b468 -- . ':!note/进度/00_专题/00_v9.1_R4-07I_第三方归宿裁决_2026-12-07'
python3 scripts/build/target_workspace.py plan --target lite3   # rc=0, 30 pkgs
python3 scripts/build/target_workspace.py plan --target x86_sim # rc=0, 43 pkgs
git checkout-index -a --prefix=/tmp/l1_i1_clean/ && python3 - <<'PY'  # module plan on clean tree, 双端 rc=0
import sys; sys.path.insert(0,'scripts/build'); import target_workspace as tw
tw.plan('/tmp/l1_i1_clean/ws','lite3','tooling/build/profiles.json',navigation_source='/tmp/l1_i1_clean/navigation')
tw.plan('/tmp/l1_i1_clean/ws','x86_sim','tooling/build/profiles.json',['/tmp/l1_i1_clean/subprojects/simulation/ws/src'],navigation_source='/tmp/l1_i1_clean/navigation')
PY
python3 scripts/build/test_target_workspace.py                  # 36 tests OK
# 容器仅安装树探针（-v <gen>/install:<gen>/install:ro -e ROS_HOME=/tmp/roshome）见 §4 读数
```