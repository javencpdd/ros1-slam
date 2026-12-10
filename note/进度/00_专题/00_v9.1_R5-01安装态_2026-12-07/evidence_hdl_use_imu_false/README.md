# HDL 仿真域 IMU 预测路径修复：固化 use_imu=false（T-20261211-01，2026-12-10/11）

> 最新更新时间：2026-12-11。唯一实质改动：`navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch`
> 的 `<arg name="use_imu">` 默认 `true`→`false`（note/04 登记）。重建诊断代际并在 P4 HDL 链上三跑复验：
> **指数发散消除、`/hdl_odom` 存活、readiness PASS ×3、三工况不因定位前置 ABORT**；
> place 如实记录（7.36–19.23 m 超限，属**仿真地图/评测口径问题，已另案**），不宣称 HDL 全修好。

## 0. 改动与代际

- 改动（唯一实质变量）：`navigation/robots/lite3_bringup/launch/mode_sim_hdl.launch`
  `<arg name="use_imu" default="true"/>` → `default="false"`（注释同步）；note/04 已于 2026-12-11 条目登记。
  不改 vendored hdl_localization 源码、不改 `lite3_localization/hdl_localization.launch` 默认值、不改其它 launch。
- launch sha256（源与安装逐字节一致）：`02b626b9c4125f44ece1efec4e94b2dc6cd97bbab0ee30dbab4e1af6e3bcf01b`
  （`cmp` 通过；见 §2）。
- 诊断代际：build_key `01c4bf83b30c4faeec317e83825438917abf0c3b0ce681d1bac8ba07e6d88651`、
  identity `dd1b33172c4932ced82c87327a8b22faecfc37a3c61917c8dfb6603d198ed839`、
  `libhdl_localization_nodelet.so` `2d517475853773df2d87316c4f74f179a3c0496b2b73bdbcae5dbc8320404d3b`、
  `libfaster_lio.so` `b1f31d92de5323074092449602a136dc7e76acba9dce620526c616daafeae5e3`、
  `liblivox_laser_simulation.so` `c7906ea2555024fb767a8ba3750a6c40cd1b75289eea3c3678baac0818c77240`。
- 构建过程：首跑 `--jobs 32` 因内存不足被 OOM 杀（`build.log`：多条 `cc1plus Killed`），清理本次失败产物后
  `--jobs 8` 重建成功（`build2.log`，0 error；install.ready 生成）。属构建过程事实，未改任何产品源码。

## 1. 复验（三次独立启动，均新起链）

| 项 | run1 | run2 | run3 |
| --- | --- | --- | --- |
| `/hdl_localization_nodelet/use_imu`（实载） | **false** | **false** | **false** |
| `/hdl_odom` 存活（echo -n1 / stdbuf hz） | ok / 9.39 Hz | ok / 9.95 Hz | ok / 10.02 Hz |
| 20 s 发散探针（place 重置后，映射平移 5.2/2.45） | 中位 **2.70**、max 3.33 m | 中位 **2.70**、max 3.43 m | 中位 **3.58**、max 5.63 m |
| 指数发散（对照 T-15 基线 6.7→568 m） | **无**（时间线平稳） | **无** | **无** |
| readiness（`/v8/local/pose` window，nodes=9 topics=5） | **PASS ×3** | **PASS ×3** | **PASS ×3** |
| place est_gt_offset（nav/obstacle/cancel） | 7.368 / 7.362 / 7.359 | 7.367 / 7.366 / 7.369 | nav `/initialpose` 发布失败*；obstacle **19.232**；cancel 7.369 |
| 三工况判定（行为面） | nav FAIL；obstacle FAIL（离线 5/5 PASS、在线 FAIL）；cancel **PASS** | nav FAIL；obstacle **PASS**（离线 5/5 + 在线 PASS）；cancel INVALID（注入前未取得非零运动） | nav FAIL；obstacle FAIL（离线 5/5 PASS、在线 FAIL）；cancel **PASS** |
| 定位前置 ABORT/INVALID | 无 | 无 | 无 |
| 定位失效（locloss） | INVALID（缺 loc_stop.json） | 同 | 同 |
| 退净 | four ports none / no procs | 同 | 同 |

\* run3 nav 的 `/initialpose` `rostopic pub -1` 超时（原始仅记「发布失败」，具体原因未落盘），place 未重置即继续——属行为/harness 偶发，
如实记录；该例 est 走旧初值（18.5），判定为行为 FAIL，不是定位前置 INVALID。

- 预备跑（`run1_v2_noprobe`，无 20 s 探针的早期驱动）曾出现 readiness FAIL：loc 以「位置跳变 >0.5 m」
  拒收 HDL 样本（post-reset 0.597 m 与后续 23.7/18.3/12.9 m 滑动）→ `/v8/local/pose window=0`。
  三跑正式版（run1/run2/run3）readiness 均 PASS；该偶发根因是 **NDT 在真实 lite3.pcd vs 合成场地的滑动**
  （地图/评测口径问题，已另案），不是 IMU 发散。
- place 7.36–19.23 m 全部 >0.15：**仿真地图/评测口径问题，已另案**（T-20261210-15 已证 0.22–7.37 m 不可重复；
  本轮 run3 obstacle 达 19.23 m，同一滑动机制）。本卡不要求 place ≤0.15，也不宣称 HDL 全修好。

## 2. 安装件一致性（逐字节）

- `install/share/lite3_bringup/launch/mode_sim_hdl.launch` sha256 = 仓库源
  `02b626b9c4125f44ece1efec4e94b2dc6cd97bbab0ee30dbab4e1af6e3bcf01b`（`cmp` 0 差异）。
- 实载参数：每跑 `rosparam list | grep use_imu` → `/hdl_localization_nodelet/use_imu`；`rosparam get` → `false`
  （`run{1,2,3}/use_imu_param.txt`）。

## 3. 目录

```
build.log                   首跑（--jobs 32，OOM 被杀；过程事实）
build2.log                  重建（--jobs 8，成功；0 error）
run1/ run2/ run3/           三次独立启动：driver.log、hdlchain.log、use_imu_param.txt、
                            divergence_ab.json/log（20 s 发散探针）、{nav,obstacle,cancel}.stdout、
                            ev/（graph.launch/log、plan/readiness/render、探针 JSON）、teardown.txt
run1_v2_noprobe/            早期无探针驱动的一次预跑（readiness 因 loc 跳变门 FAIL，过程证据）
```

## 4. 边界

- 不修 IMU 语义根因（另一张算法适配卡）；不改仿真地图/lite3.pcd/world；不改 place 判据/阈值/gate/locloss；
  不做 hdl_gate/locloss 施工（B 卡 T-20261210-16 保持 todo）；不动 two_floor/FAR/Safety/OPN-03；
  不迁移 faster_lio；不切 Super-LIO。
- 驱动脚本为容器内 /tmp 文件（`hdlfix_gate3.sh` 等），未入仓；复现命令与读数字段见各 `driver.log` 首行与证据目录。
- 本卡结论仅限：**use_imu=false 已固化、指数发散消除、三跑存活/readiness/定位前置面成立**；
  地图/评测口径与 gate/locloss 缺口仍在，R5-01 出口仍未达。