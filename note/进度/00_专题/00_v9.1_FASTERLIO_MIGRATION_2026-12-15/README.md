# faster_lio 内迁与建图算法同构（T-20261215-01，2026-12-15）

> 总说明书 `note/进度/00_专题/交接给qoder_建图算法同构与去v8-lite3改名_2026-12-15.md` §3。
> 本卡只做位置迁移与同构登记；不改算法、参数、话题、包名（T-03/04 另卡）。

## 0. 结论

- `faster_lio` 源树 81 件自仓外归档**移动**到 `navigation/algorithms/mapping/faster_lio/`；
  迁移前后逐件 sha256 **81/81 相等**；仓内 blob 复核 **80/80 相等**（`PROVENANCE.md` 按四节骨架重写，
  不入比对；`.gitattributes * -text` 保 4 个 CRLF 文件字节）。
- 仓外 git 记删除提交 `b72ba9c`；`navigation/vendored/10_slam/faster_lio` 已不在树（`10_slam` 仅剩 README），
  pin 基线 `--report`：snapshot 3662 → tree 3581（removed=81、added=0、modified=0，符合迁移预期）。
- 同构：与 `super_lio/` 同层；`PROVENANCE.md` 四节骨架（0 落位/1 元数据/2 补丁清单/3 逐件 sha256）；
  既有补丁 `61cc5fe9`/`fac341f2`/`d26c7fa1`/`a9654d58`/`4cd26c36` 原文保留。
- `faster_lio_adapter` 边界与参数契约未动；机器/仿真 yaml 未改。
- plan：`lite3` 32 包、`x86_sim` 45 包，`faster_lio` 路径＝`navigation/algorithms/mapping/faster_lio`，
  无重复/缺包（`plan_build.txt`）。
- 容器内 lite3 全量 `-j4`：**rc=0**，214 targets/0 error，`run_mapping_online` 由新树产出
  （`lite3_build.log`、`faster_lio_bin.txt`）。
- 启动回归（新树构建视图，隔离 master 11316）：rospack 解析到 `/outws/.profiles/lite3/src/faster_lio`；
  `/faster_lio_online` 起、`/common/imu_topic=/livox/imu`、外参原值、`/lite3/liveness/m1_slam` **1.000 Hz**；
  SIGINT 后仅 `/rosout`（`startup_smoke.txt`）。无传感器输入，只作启动面回归，不作里程计/精度读数。

## 1. 验收表

| 判据 | 读数 |
| --- | --- |
| 81 件迁入、仓外移出 external_roots | 迁入 81；仓外 git `b72ba9c` 删除；plan 无重复包 |
| 逐文件 sha 对表 | **81/81** 迁移对表相等；仓内 blob 80/80（PROVENANCE 重写除外） |
| PROVENANCE 四节骨架＋§3 表＋补丁保留 | 四节齐；80 行 sha 表；五条补丁原文 |
| mapping/ 下与 super_lio 同层；adapter 不动 | `faster_lio/`、`faster_lio_adapter/`、`super_lio/` 并排；adapter 零 diff |
| plan lite3/x86 rc=0 且仓内解析 | 32/45，路径＝`navigation/algorithms/mapping/faster_lio` |
| 容器内构建 | lite3 全量 rc=0（214/0），二进制在位 |
| 启动/smoke | 节点起停＋参数＋心跳 1 Hz（无传感器面，如实标注） |
| 历史零回改；04 登记；证据落盘 | note 历史未改；04 追加 T-01 段；本目录 |

## 2. 活面同步（旧外部路径清零）

- `registry/data/manifests/manifest_odometry_faster_lio.json`、`registry/data/provenance_core.json`
  的 faster_lio `source/uri` 改仓内表述（PROVENANCE 指针＋闭包）。
- `navigation/platform/nav_platform/configs/lite3/SENSOR_ODOMETRY_INVENTORY.md:19` 路径改仓内。
- `navigation/README.md` 包索引新增 `faster_lio` 行。
- 旧路径残留仅 `faster_lio/PROVENANCE.md` 的历史迁移注记（允许）；计数见 `live_refs.txt`。

## 2.1 L1 F1 订正（审 c597bf72 后）

- 迁入树的上游示例 `config/*.yaml` 含 `extrinsic_T` 字面值，被单源扫描误判为第二生产来源（基线 9/9 OK，
  本提交 8/9）。已给 `navigation/algorithms/mapping/{faster_lio,super_lio}/` 两棵上游树加扫描豁免
  （本仓运行时不消费其示例 config；生产仍只认 `robots/*/config/mapping/*`），阳性对照未削弱；9/9 OK。

## 3. 未做/边界

- 未重建镜像：新镜像 `a1a86ddd199a` 内 `thirdparty/navigation/vendored/10_slam/faster_lio` 仍是旧拷贝；
  后续卡重建镜像时以仓内树为准（本卡容器构建已用宿主挂载 shadow 掉该旧拷贝）。
- pin 基线未重生成：仓外树少 81 件，`--verify` 将 rc=5，属预期；需要时另卡按新快照重建。
- 未跑完整 Stage A（需 x86_sim 全量构建）；启动面回归已给读数。
