# 楼梯 s020x170 踢面恢复与数据重建（T-20261213-04，2026-12-13）

> 最新更新时间：2026-12-13。按主理人方案二执行：恢复 `nist_stairs_120_s020x170` 模型 z 比例，
> 重采 PCD/bag，重建支撑面图并同步 registry/world_registry/console 资产与索引；旧数据在归档
> 核验完整后清理。只 commit 不 push；不宣称成功，按读数说话。

## 0. 结论摘要

- **几何已恢复**：`model.sdf` 两处 mesh scale `1.70 1.70 0.51` → `1.70 1.70 1.0`
  （sha `856e6ee9…`→`fd59224f…`）；新 PCD 中楼梯 z 上限 **0.55 → 1.02 m**，竖直结构高度恢复。
- **数据链已重建**：新 collection `nist_stairs_120_s020x170_20261213_222215/`（345,129 点；
  bag 外置 sha `7e978739…`；manifest/pointer/readings 齐）；支撑面图 **v2** 6 面
  0.228–1.002 m（sha `f3c18806…`）登记；registry 10 条（v1 保留追溯）；console 场景/索引同步
  （bounds z 0.339–1.746；check PASS、4 tests OK）。
- **place 未下降**：旧几何 4.37 m（T-07 单次）vs **新几何两次独立启动 11.46 / 12.39 m**；
  双稳态下单次不可归因，但**本次读数不支持“踢面恢复让水平漂移下降”**——按读数如实呈报，不宣称成功。
- **旧数据清理完成**：旧 collection `…_180449` 的 bag（sha/bytes 与 pointer 一致）、PCD、readings
  已归档到 `/home/jack/ros1-slam-archive/maps/nist_stairs_120_s020x170_20261211_180449/`
  （`replay.bag`＋`legacy_pcd/`＋`legacy_evidence/`），再从工作树删除（37 个 tracked 删除已入暂存）。
- **旧读数作废声明**：`nist_stairs_120_s020x170_recol_v1` 与 T-07 `live_s020x170`（4.37 m）基于
  压平几何，**不再参与新结论**，仅保留追溯；`note/进度/v8/` 与既有专题证据一律未动。

## 1. 改动 diff（唯一源码改动）

```
-data/maps/worlds/nist_stairs_120_s020x170/model.sdf: <scale>1.70 1.70 0.51</scale>  ×2（collision/visual）
+data/maps/worlds/nist_stairs_120_s020x170/model.sdf: <scale>1.70 1.70 1.0</scale>   ×2
```
`model.sdf` sha：`856e6ee99830a0590f06b001ea1e2cbfa2b36b10b1618f167ea8136e06837681`
→ `fd59224fc4f0d751b75baf22218a8cc2e788633d01f954f2feba561166fc3bc2`。
`.world` 文件**未改**（sha `80ed81fb…` 不变）；DAE 原件未动（OPN-05）。

## 2. install 重建判定（未重建，附依据）

- `find /opt/ros1-slam/sim_ws/install /opt/ros1-slam/workspaces -name model.sdf -path '*s020x170*'`
  → **无任何 model.sdf 副本**（模型是数据面 `data/maps/worlds/`，经 `model_path` 运行时加载）；
- 安装面只有 `.world` 文件副本，而 `.world` 未改、sha 不变；
- 容器内实载 model 的 `<scale>` 已是 `1.70 1.70 1.0`（`docker exec grep` 证据，见
  `model_change_and_install.txt`）。
- 结论：本次改动不进入 install 闭包，**无需 colcon/代际重建**；交接件 §2.2/步骤 6 的
  “重建 install”对本次改动为空操作，未执行（如有其它消费者仍走安装面数据副本，属另一议题）。

## 3. 新采集（三件绑定）

- 目录：`data/maps/collections/nist_stairs_120_s020x170_20261213_222215/`
  - `scan.pcd`：sha `72498b1350f1c5e4f337469505cf1e86f6fe25358358312457112860b3e38938`，
    345,129 点，`scan_fasterlio.pcd` 同字节（`scan.pcd` 为规范副本）；`scan_accum.pcd` 体素备份。
  - `bag.pointer` → `/home/jack/ros1-slam-archive/maps/nist_stairs_120_s020x170_20261213_222215/replay.bag`
    sha `7e9787393310f4b2fb7640bbca35c098b143fa5f2b0667f26e7c3e1f98b5e805`，429.1 MB，
    62,854→本份 75,216 消息 / 10 topic（bag_info 原件在 `readings/`）。
  - `manifest.json`（`maprec/collection/v1`）：world sha `80ed81fb…`、`model_sha256` 新值、
    `map_anchor T=0,0,0.45,0,15°`、PCD/bag 全字段、代际/工具 sha。
- 动作：`back1`（转 360°→退 1 m→回 0；与旧采集同轨迹），`readings/motion.log` 记录。
- 出生位探针：GT 稳定 (0,0,0.11)（6 s 样本，采集前）。

## 4. 支撑面图 v2（唯一参数调整：裁剪到楼梯真实占位）

- 生成：`map_from_pcd.py`，`--frame-transform 0,0,0.45,0,15.0`，`--resolution 0.10 --voxel 0.03
  --z-min -0.30 --z-max 2.50 --x-min -1.8 --x-max 1.8 --y-min -1.8 --y-max 1.8
  --surface-z-min -0.10 --surface-z-max 1.10 --obstacle-min-z 1.10 --obstacle-mode surfaces
  --z-align --fill-start 0,0 --register`。
- **为何裁剪**：不裁剪时构建在 `connected_component` 处被“最低面起点”规则击穿——远处地面碎块
  `m2`（x 15–21/y −14..−10）z=−0.01116，比主地面 m0（z=−0.010989）低 0.17 mm，被判为连通起点；
  它与楼梯不相接 → 楼梯/主地面全部进 `disconnected`（`supported_surfaces` 只剩 1）。裁剪到
  楼梯真实占位 ±1.8 m 消除该远场碎块，楼梯面全部保留。**未改任何代码**；该规则脆弱性记录待另卡。
- 产物：`data/maps/generated/nist_stairs_120_s020x170_recol_v2.json`（+`_v2_task.json`/`_v2_app.yaml`），
  6 面：地面 0.0 + 踏面 **0.228 / 0.427 / 0.600 / 0.802 / 1.002 m**；sha `f3c18806…`；
  `source.uri` 含 `T=0,0,0.45,0,0.261799`（pitch 显式）。
- registry：`nist_stairs_120_s020x170_recol` v2 已登记（label `recol v2 (z-scale restored 1.0) …`），
  v1 保留追溯；总数 9→10。
- 根级 `nist_stairs_120_s020x170_support.json`（声明式支撑图）：口径依赖旧 z_scale 0.51，但**仓内无
  生成工具**（grep 仅 `lio_simreal_diff.py` 提及 z_scale）；本轮**未改**，登记为待另卡重建
  （不影响 v2 支撑图与 place 复验）。

## 5. console 同步（全部重建，不手改代际）

- `world_registry --update-shas`：17 条复算（**世界 sha 实际不变**，仅 `updated` 刷新；原因是只改了
  model.sdf，不在 .world 内——与交接件“world sha 会变”的预期不同，特此说明）。
- `build_world_scenes.py` 全量：17 场景重建（16 份仅时间戳；`nist_stairs_120_s020x170` bounds
  z **0.173–0.89 → 0.339–1.746**，与踢面恢复一致）；`worlds.json` 索引重建。
  （console 场景器按 DAE 原始顶点×sdf scale，**不含 DAE 节点 scale 0.59**——这是既有口径，
  与 Gazebo 实际占位 x/y ±1.003 的差异属既有问题，未在本卡修。）
- `build_maps_index.py` 重生成 `maps.json`；`world_registry --check` **PASS**（17 worlds/2 maps/16 stacks）；
  `test_world_registry.py` **4 tests OK**（`console_sync_check.txt`）。

## 6. place 新旧并列（pair_tol=0.02；gt_shift=0；同 HDL 参数）

| 几何/运行 | init dxy | median | p95 | max | signed dx / dy |
| --- | --- | --- | --- | --- | --- |
| **旧几何**（T-07 `live_s020x170`，单次） | 0.017 | **4.3684** | 11.597 | 11.9357 | +5.193±4.019 / −1.896±2.189 |
| **新几何** run1（`newgeom_s020x170`） | 0.1319 | **11.4619** | 14.9754 | 15.2450 | +8.383±5.383 / −0.568±4.335 |
| **新几何** run2（`newgeom_s020x170_run2`） | 0.0509 | **12.3915** | 13.5709 | 14.0232 | +9.481±4.680 / −0.044±2.892 |

- 对照背景：`nist_stairs_120` 双稳态 8.48 / 0.33 m（未改该世界）。
- **判读**：两次新几何都明显大于旧单次；**没有读数支持“踢面恢复降低水平漂移”**。考虑到楼梯场景已知
  双稳态，单/两次读数不足以断言“几何变差导致更差”，但可以明确：**本步未见改善**。
- 辅助读数（同口径 r≤3 m）：竖直高度上限 0.55→1.02 m；z>0.15 点数占比 32.4%→30.2%、
  z>0.5 点数 8,202→3,790、近场总点数 69,811→17,165（近场密度差异大，比例不可直接对比）——
  几何确实变高，但**place 未受益**。

## 7. 旧数据清理与归档核验

- 归档完整：旧 pointer sha `0c5d47ea…` / bytes `321,224,319` 与
  `/home/jack/ros1-slam-archive/maps/nist_stairs_120_s020x170_20261211_180449/replay.bag` **逐项一致**。
- 旧 PCD 另存：`legacy_pcd/scan.pcd` sha `fbfeba82…`（345k 旧点云，z max 0.55）、
  `scan_accum.pcd` sha `0ada7cbf…`；旧 readings/manifest/pointer 存 `legacy_evidence/`。
- 工作树删除：旧 collection 37 个 tracked 文件删除已入暂存；未追踪 PCD/日志一并移除。
  `note/进度/v8/` 与既有专题证据未动。T-02 的 B 组图属于 `nist_stairs_120` collection（非本目录），不受影响。

## 8. 边界与状态

- 未改 DAE 原件、`nist_stairs_120` 世界、生产代码、判据/阈值/score；`map_name` 默认仍未设；
  bag 外置不入 Git；R5-01 出口仍「未达」（运行级 NOT_RUN 不变）。
- 待另卡：`connected_component` 最低面起点脆弱性；根级声明式 support 图重建；console 场景
  忽略 DAE 节点 scale 0.59 的既有口径问题。

## 9. 证据清单

```
model_change_and_install.txt   model diff/shas/世界 sha/install 副本核查/容器实载 scale
mapgen_v2_final_stdout/stderr  支撑面图 v2 生成原件（含 rejected/disconnected 读数）
mapgen_v2_stdout/stderr        首版（未裁剪）生成原件（1 面，留作参数取证）
support_v2_meta.txt            v2 sha/面/levels/source.uri
console_sync_check.txt         world_registry check/test/bounds
place_newgeom/ place_newgeom_run2/   新几何两次实时 place（run/hdl/gazebo/logger/est_gt_log/analysis）
place_old_new.txt              新旧 place 并列读数
（旧 collection 原件与 PCD：/home/jack/ros1-slam-archive/maps/nist_stairs_120_s020x170_20261211_180449/）
```

## 10. L1 注记（2026-12-13）

- 独立 L1：**PASS**（审 65aafc38；N 项非阻断）。核心复算：model diff/两处 scale、v2 支撑图宿主重生成逐字节同 sha、
  未裁剪 1 面且楼梯 disconnected、m2 低 0.17 mm、place 全表自算一致、旧归档 sha/bytes 实测一致。
- 订正/披露：
  - `data/maps/README.md` 的更新超出卡面白名单（卡 scope 未列 README），但它是 data/maps 目录索引，若不改会留下
    旧 collection/v1 现役的错误索引；保留并在此披露（L1 记为 N）。
  - 新 collection `readings/hdl_verify.rc`/`probe.rc` 由 pending 改为 0（两次实时 place 正常结束、analysis 已生成）。
  - `scan_fasterlio.pcd` 未入 Git（仅 `scan.pcd` 规范副本与 `scan_accum.pcd` 备份入库），与既有 collection 口径一致。
  - `run2` logger 计数与 JSON 差 1 帧（与 T-07 N5 同型），不影响读数。
