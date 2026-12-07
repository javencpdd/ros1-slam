# T-33 L1 独立复核报告（C16Handler 消费逐点 time，授权 A）

- 被审提交：`eae1b1723ddbc68f6fd7d3499c7287e6a197ff93`（父提交 `6ab26bc6`，当前 HEAD 即被审提交，工作树干净）
- 任务卡：`.ai/tasks/T-20261208-33.md`（基线 `6ab26bc6`）
- 方式：独立只读复核。git 原件、证据逐件复算、`docker exec r5-builder` 内安装件/代际文件只读复算；未改仓库、未跑仿真、未写正式出口。
- 范围说明：本报告不改判据、不代签 done。

## 总评：FAIL（阻断 B1/B2，均为登记/证据文档缺陷）

代码、构建、安装、Stage A 实跑与原始证据面全部通过；唯一不通过的是两处文档事实/登记完整性：
note/04 第二例外未按卡片要求登记前后 sha（B1）；READING 运行时间窗把容器 UTC 标成 CST，差 8 h（B2，同类错误在前轮 L1 已判 FAIL 并由 T-32 订正过）。
两项均为可补正文档缺陷，修正不需要重编、重跑或改代码。

## 逐项检查表

| # | 判据 | 实查证据 | 结论 |
|---|---|---|---|
| 1 | diff 仅 C16 分支+note/04+证据；C16 只新增 0 删除；无其它 vendored/launch/yaml | `git show --stat eae1b172`：120 文件、+84418/−1；非证据文件仅 3 件＝`pointcloud_preprocess.cc`(+35/−0)、`note/04_配置改动diff.md`(2+/1−)、`LIO_CAUSE.md`(+15)；源码 hunk 仅 C16Handler 内一段新增，旧 leishen 路径与 `curvature=0` 未动 | PASS（代码面） |
| 1b | note/04 含第二例外/授权号/前后 sha/范围 | note/04:3 有"第二例外（主理人授权 T-20261208-33，方案 A）"、文件与行为范围、`C16SelfMaskHit 与其余字节不变`；**无前后 sha**（`grep e1b7279b\|32b3160a note/04` 零命中） | **FAIL → B1** |
| 2 | 工作树/基线源码 sha 与证据一致 | 工作树与 `git show eae1b172:` 均 `e1b7279b…bd50`＝`source_sha_final.txt`；`git show 6ab26bc6:` 为 `32b3160a…4507`＝`source_sha_before.txt`；`source_sha_after.txt` 的 `ea95c0b1…` 属已废弃候选代际，READING §1 已说明恢复 | PASS |
| 3 | 构建/安装身份 | `build_final.rc=0`；`build_final.log:3554` 有 `pointcloud_preprocess.cc.o` 编译行，尾部 install 路径为 `f54652f5…`；`install_identity_final.txt` identity `797c0b1a…` 经容器复算＝代际 `identity.json` sha256（一致）；install `libfaster_lio.so=5e4ec9bf…`、`run_mapping_online=2f8084c5…` 容器复算一致；旧代际 `6e2319fc…` 为 `8d76dcfa…`/`b7fef38a…`，确与新款不同；候选代际 `d26be9c5…` 的 `9a096c5e…`/`6594ad48…`/identity `1a6a30ca…` 亦与 `install_identity.txt` 一致；容器内构建源 `e1b7279b…` | PASS |
| 4 | Stage A 三跑读数 | `final{1,2,3}.rc=1`；console：A④ `0.1515/0.1398/0.1182 FAIL`，`lio_loop 199.657/148.731/113.173`，`gt_loop 0.488/0.492/0.492`，`SUMMARY marks pass=10 fail=1`，退净三项 PASS；`MODE=install …/f54652f5…/install`，四个 rospack 包均落该代际；READING 表与 console 逐值一致 | PASS（读数面）；时间标注见 B2 |
| 5 | 逐点 time 复算 | `cloud_time.jsonl`：final1 297 帧、final2 290、final3 294；逐帧 `time_nonzero==total`（297/297、290/290、294/294 全非零）；min/max＝0.006180/0.094395、0.006440/0.094515、0.005980/0.094195，与 READING 一致；逐帧跨度中位 0.0658/0.0656/0.0658，匹配"0.0656–0.0658"；`point_step=32`、`time_field=float32` | PASS |
| 6 | C16 运行路径实载与非零 curvature 论证 | 三跑 `mappingA.log` 均有 `lidar_type 4`、`Using C16 Lidar`、`[C13-乙] 盒生效回执…只覆盖 C16Handler`；`In num` 2727–2747（约 2734）。adapter 布局 x0/y4/z8/int16/time20/ring24、step32，与 `velodyne_ros::Point` 注册字段一致；`has_time` 由字段名确定性触发，`fromROSMsg` 成功由非零 `In num` 反证，故"curvature 被写入非零"逻辑链成立；READING 明示未加临时探针，未过度声称 | PASS（附 O1/O3） |
| 7 | turn 契约与"turn 后发散" | `turn_contract.json`：末端（锚点15°）663.094/411.731/383.670 m；首达 0.15 m 25.461/27.697/25.556 s，turn 起点 24.804/25.815/24.430 s，`after_turn_start=true`；与 READING 一致。未宣称 LIO 改善（READING §5/§7 明示"不构成改善证据""A 不足"） | PASS（附 O2） |
| 8 | 声称边界与候选披露 | 无"LIO 已修复/正式出口 PASS"；未改判据/阈值/launch/yaml/参数；`d26be9c5` 四跑在 READING §6 标为"候选、已废弃重建、补充证据"，并说明误删 `Eigen::Vector3d pt_vec;` 死变量行及恢复；最终提交源码 0 删除可证已恢复；run1–3 rc 以"未捕获"如实入表 | PASS |
| 9 | 作用域 | 提交 120 文件＝3 个非证据件（均在卡片 4 项作用域内）+117 个 `evidence_lio_c16/` 证据；无 `R5-01_RESULT_MATRIX.md`、无 `R5-01_EXIT_ASSESSMENT.md`；无其它 vendored/launch/yaml | PASS |
| 10 | 证据完整性 | `sha256sums.txt` 116 条＝目录内 116 个被登记文件（除自身），集合差为空；`LC_ALL=C sha256sum -c` 116/116 OK；run1–3 未捕获 rc 已披露，run4 rc=1 有原件 | PASS |

## 发现问题

### 阻断（B）

- **B1 · note/04 未登记前后 sha（卡片验收第 4 条未满足）**
  证据：`note/04_配置改动diff.md:3` 仅有授权号、文件/行为范围，无 sha；`grep e1b7279b|32b3160a note/04` 零命中。sha 实际存在但只在证据文件（`source_sha_before.txt=32b3160a…`、`source_sha_final.txt=e1b7279b…`，另 `source_sha_after.txt=ea95c0b1…` 属废弃候选）。卡片原文要求"note/04 登记第二例外（授权/前后 sha/范围）"。
  处置：在该行补 `32b3160a… → e1b7279b…`（前后 sha）即可；纯登记补正，不需重跑。

- **B2 · READING 运行时间窗时区标错 8 小时**
  证据：`evidence_lio_c16/READING.md:3` 写"23:31–23:44 CST 最终三跑"。实查：`final1/meta.json phase_log[0].wall=1796686318.065` → 2026-12-07 23:31:58 UTC ＝ 2026-12-08 07:31:58 CST；`final3_console.out` mtime 2026-12-08 07:37:36 +0800、`final3.rc` 07:37:43 +0800、`READING.md` 07:44:51 +0800；容器 `date` 为 UTC、宿主为 CST。即该窗真实为 **23:31–23:44 UTC（07:31–07:44 CST）**，三跑本身 07:31–07:37 CST，07:44 为证据收尾。
  影响：读数不受影响，但这是前轮 L1 判 FAIL、T-32 专门订正过的同类事实错误，属证据身份/时间线失真。
  处置：改为"23:31–23:44 UTC（＝2026-12-08 07:31–07:44 CST）"。

### 非阻断（O）

- **O1 · "与 VelodyneHandler 的 `time_scale_` 同口径"表述不严谨**
  `READING.md:15`。生产 `faster_lio_outdoor.yaml:40` 的 `time_scale: 0.001` 且 C16 分支不消费该键；`pointcloud_preprocess.h:127` 默认亦 `1e-3`。`*1000` 与授权一致、也与 T-29 诊断临时覆盖 `time_scale=1000`（`evidence_lio_velodyne/temp_diff.txt:8`）等价，但不宜写成与生产 `time_scale_` 同值。建议改为"与 T-29 诊断用 `time_scale=1000` 同口径；生产 yaml 该键对 C16 不消费"。

- **O2 · `LIO_CAUSE.md:140` 丢了"锚点 15°"限定**
  原文"LIO 仍在 turn 后约 0.7–1.9 s 首达 0.15 m"。三跑 `turn_contract.json` 的**未加锚点**首达 0.15 m 实际在 turn 前（16.376/17.063/16.460 s，误差 0.1565–0.1639 m）；只有锚点 15° 校正后才落在 turn 后。READING 表头已写明锚点，LIO_CAUSE 摘要建议补同一限定，避免读者误读为原始轨迹在 turn 后才越界。

- **O3 · "curvature 非零"为间接推断**
  证据链为"字段存在（adapter/cloud_time）+ 分支确定性 + `In num` 非零反证解析成功 + 逐点 time 全非零"，逻辑成立且 READING §3 自曝"未加临时探针"；但无逐点 curvature 直采样本。属可接受推断，建议后续如需钉死可加一次性只读探针。

- **O4 · note/04 "两个许可的第三方源码改动之一 / 第二例外"计数口径未说明**
  基线 note/04 已登记 C13＝乙 的 `pointcloud_preprocess.cc` 厂商 fork 改动（`note/04:841`），`PROVENANCE.md:6` 还记有 `61cc5fe9` 的 curvature 归零。此处"第二例外"按卡片用语可以成立（文件级口径），但"两个许可"易与上述改动混淆，建议注明计数口径（是否按文件、是否含 C13＝乙/61cc5fe9）。

- **O5 · 候选代际文件名/引注**
  `source_sha_before.txt` 注释把 `3df45407`（该文件末次改动提交）写成 "HEAD"（基线 HEAD 实为 `6ab26bc6`），sha 值本身正确且已加订正注；`install_identity.txt` 为候选 `d26be9c5` 身份但文件名未标 candidate，靠 READING §6 区分。均属可读性。

## 对 eae1b172 的绑定结论

- 代码→构建→安装→实跑链已闭合：提交 blob `e1b7279b…` ＝工作树＝容器构建源；`build_final.rc=0` 且编译行在册；安装件 `5e4ec9bf…`/`2f8084c5…` 容器复算与证据一致，且与旧代际 `8d76dcfa…` 不同；代际 `f54652f5…`、identity `797c0b1a…`（＝代际 `identity.json` sha256）在册；final1–3 console 均 `MODE=install` 指向该代际。
- 实现符合授权 A：有 `time` 时 `curvature=time*1000`、保留 `C16SelfMaskHit`；无 `time` 时旧路径与 `curvature=0` 原样；对 C16Handler 只增 35 行、0 删除；未改 launch/yaml/判据/阈值。
- Stage A 三跑确为 FAIL（A④ 11.82–15.15%、lio_loop 113.2–199.7 m、末端 383.6–663.1 m），"A 不足"结论与证据一致；未越界宣称 LIO 修复或正式出口。
- **结论：eae1b172 的代码与实跑证据可绑定、可复核；但因 B1/B2 两项登记/证据文档缺陷，本 L1 不能给 PASS，不能签 done。** 补正 note/04 前后 sha 与 READING 时区后（建议新提交，不重编不重跑），可复核转 PASS。