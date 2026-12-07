# L1 复核 · R5-01 Stage A 安装态冒烟 · fa12e980

- 被审提交：`fa12e980d85637c8121d0884509e3a04f11e4222`
  （feat(R5-01/StageA): 冒烟脚本安装模式与安装代际实跑取证）。
- 审验方式：独立 L1 子代理、只读复核；逐件读原件，并在 `ros1-slam-sim` 容器内
  对代际 `10644a56…` 安装树做 sha256 / cmp / 独立 source 复算，2026-12-08；
  主代理未参与判断。
- 结论：**PASS（10/10，无阻断）**

## 清单与证据

1. **变更面 PASS**：`git show --name-status` 共 31 件 —— 1 件代码
   `subprojects/simulation/ws/src/lite3_gazebo_sim/verify/m2_smoke.sh`，其余 30 件
   全在 `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/`（1 件矩阵增量、
   `STAGE_A_INSTALL.md` 与 `evidence_stagea/` 全部证据）；无越界文件，
   `TASKS.md`/`HANDOFF.md`/`state.json` 未动；工作树干净。
2. **判据未改 PASS**：脚本逐行 diff 仅 35 行，全部在 setup/插件指纹块；A0–A④
   判定行、阈值（0.5m/5Hz/100Hz/1%/0.25）与 `mark()` 逐字节未变；
   `m2_exitclean_lib.sh` 不在变更集。
3. **资源件未改 PASS**：安装树 vs 源码树 `cmp` 全 0 —— `m2_gazebo.launch`、
   `m2_mapping.launch`、`worlds/m1_world.world`、`urdf/lite3_planar.urdf.xacro`
   （代际 `10644a56…/install/share/lite3_gazebo_sim` ↔ `/opt/ros1-slam/sim_ws/src/lite3_gazebo_sim`）。
4. **脚本安装分支 PASS**：`NAV_INSTALL_PREFIX` 非空时只 source
   `"$NAV_INSTALL_PREFIX/setup.bash"`（:33-37），install 分支内无任何
   `ws/devel`/`sim_ws/devel`；`GAZEBO_PLUGIN_PATH=$NAV_INSTALL_PREFIX/lib:/opt/ros/noetic/lib`
   安装优先；`_plug` 指纹按安装 lib 首查。devel 分支（:38-43）与旧版
   四行逐字一致（source ws/devel、双 URI、旧三元插件路径），另打 `MODE=devel`。
5. **安装态实跑 PASS**：`stagea_console_r2.out`/`r3.out` 均
   `MODE=install prefix=…/10644a56…/install`，rospack 四包
   （lite3_gazebo_sim/lite3_bringup/lite3_slam/livox_laser_simulation）全落安装
   share；两轮均 rc=1、`SUMMARY marks pass=10 fail=1`、`M2 SMOKE: FAIL`。
   r2/r3 读数：A0 RTF 0.441/0.436、A③ GT drift 0.496/0.487、A④ 飞点
   0.0223/0.1023（唯一 FAIL）、LIO `lio_loop` 14.665/79.425
   （`lio_gt_delta` 14.169/78.938，samples=239）；三相位 out/turn/back 全 done。
   与 `raw_run2/stageA.txt`、`raw_run3/stageA.txt` 逐字一致。
6. **安装加载路径 PASS**：`raw_run2/run3 gazeboA.log` 的 CSV 为
   `…/10644a56…/install/share/livox_laser_simulation/scan_mode/mid360-real-centr.csv`；
   launch URI 均为 `…/install/share/lite3_gazebo_sim/launch/m2_gazebo.launch`；
   r3 `[gazebo-2]` 进程行世界为 `…/install/share/lite3_gazebo_sim/worlds/m1_world.world`；
   `mappingA.log` 的 launch 为 install 件，节点
   `faster_lio_online (faster_lio/run_mapping_online)` 经安装包解析。
   安装跑证据全文无 `/devel/` 路径串（grep 零命中）。
7. **代际身份 PASS**：`install_identity.txt` 的 generation=10644a56…、
   identity=e7662526… 与代际 `install.ready.json` 一致；4 条 sha 在容器内实算
   全部相符 —— `run_mapping_online` a8a832ac…、`liblite3_planar_drive.so`
   71cc13b6…、`faster_lio_outdoor.yaml` b7caf5bd…（与源码
   `navigation/algorithms/mapping/lite3_slam/config/faster_lio_outdoor.yaml` 同 sha）、
   `mid360-real-centr.csv` aa486c66…；独立 source 该 install/setup.bash 还原出的
   `ROS_PACKAGE_PATH` 与四包 rospack 路径与身份文件逐字相同；install 为实体目录。
8. **失败单列 PASS**：首跑 `stagea_console.out` + `raw_run1/gazeboA.log` ——
   gzserver `exit code 137`、日志 `Killed`、spawn 失败；复核期实读 `ros1-slam-dev`
   容器 mem=1 GiB、cgroup `memory.events` `oom 1 / oom_kill 1`，与文档归因吻合；
   devel 轮（`stagea_console_devel.out`）与旧代际 c2e0fac6 轮
   （`stagea_console_c2e0.out`）均为 `/rslidar_points 未出`、5 PASS/1 FAIL；
   c2e0 安装树确无 `livox_laser_simulation/scan_mode`（缺扫描资源属实）。
   三次尝试均在 `STAGE_A_INSTALL.md` §2 单列、不计入判定串。
9. **文档判定一致 PASS**：`STAGE_A_INSTALL.md` §2 表与原始读数逐项一致
   （rc/A0/A①/A②/A③/A④/LIO/FAIL）；§3 明判「安装接线 PASS、Stage A 验收
   FAIL（A④）+ LIO/建图发散阻塞、退出条件=同代际复跑」；矩阵新增行
   `Stage A | FAIL（安装接线 PASS）` 数值一致，G5 改 NOT_RUN 单列，并保留
   「R5-01 未达正式出口」。未把 FAIL 洗成 PASS，无虚假正式出口。
10. **证据真实/退净 PASS**：31 件提交文件全部在盘；三份 `lite3.pcd.bak` sha256
    均为 047c72…，与 `pcd.sha256.before/after` 及容器内实物样张
    `/home/ros1-slam/data/maps/lite3.pcd` 同 sha（样张未变、备份可指认）；
    r2/r3 `exitclean.A.txt` 零残留进程、11311/11312/11313/11345 零新增监听；
    证据无占位或二次改写痕迹（`stageA.txt` 与 console 内嵌读数互核一致）。

## 非阻断

- OOM 归因的 `oom_kill=1` 未以证据文件归档（仅有文档记述与 exit 137 原始日志）；
  复核期容器实读可复现，建议后续将此 cgroup 读数抄入证据目录。
- 本轮未抓 gzserver `/proc/<pid>/maps`，「插件实载那一份」由安装优先路径 +
  install/lib 存在件（sha 与指纹行一致）+ 日志无 devel 串共同支撑，属证据强度
  可再加固项，不影响判定。
- `STAGE_A_INSTALL.md` §2「另两次环境尝试」实际列了三次跑（OOM、devel、旧代际），
  措辞计数不准，事实单列无误。
- devel 模式 `_plug` 缺省回退占位从 `ws/devel` 改为 `_dirs` 首项
  （`sim_ws/devel`），仅在指纹件全缺时的诊断行生效，不参与判定。
- 安装模式本次仅在 Stage A 实跑；脚本 stage_b/stage_c 的 launch 仍按
  `${M2_WS:-/opt/ros1-slam/ws}/src` 源码树解析，后续片若要安装态跑 B/C 需另接安装入口。

**L1 判定：PASS。**