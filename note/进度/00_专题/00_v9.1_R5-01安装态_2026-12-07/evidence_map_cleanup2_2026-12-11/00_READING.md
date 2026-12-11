# 地图 PCD 面清空与消费者退役（T-20261211-05，2026-12-11）

> 最新更新时间：2026-12-11。主理人裁定：真机图可再采集；受管仿真图先退役消费者后清空；
> maps 面清空（含第三方样例），证据副本保留。结果：**全仓仅剩 1 份 PCD 证据副本**；
> 启动默认改必传、registry 移除 PCD 派生条目、PCD 组合删除；悬空生成件/测试保留为 fail-closed 并列出。

## 0. 结果

| 项 | 结果 |
| --- | --- |
| 删除台账 | `legacy_deleted_manifest2.csv`（删前生成，21 项：sha/POINTS/字节/mtime/分类/理由/消费者；含 14 张 gitignore 资产） |
| 删除范围 | 真机 4（lite3、lite3_1007、polished、real_lite3_20261103/lite3）+ 受管仿真 9 + 第三方 6（imports 2、ndt_omp 2、hdl_localization_map、venue_prior_185k）+ vendored 符号链接 1 + 生成物 scans.pcd 1 |
| 清空后 | 全仓 PCD 仅 `note/…/R3-01/ramp_band/ramp_scan10_multi.pcd`（sha `f1529958…` 不变）；`data/maps` 0 张、`data/imports` 0 张 |
| 消费者退役 | 三处 `map_name` **删默认、必传**（mode_sim_hdl/m2_hdl/lite3_localization hdl_localization）；registry.json 11→5、template 6→5（仅留非 PCD 派生）；`combos/m1_{synth,slam}.json` 删除 |
| 悬空保留 | `generated/*.json` 的 `pcd://` 源、adapters 测试（m1_world_synth_v1）、nav_platform `fixtures/map_combos` 副本、m2_smoke Stage C、faster_lio_sim 注释——清单 `consumers_retired.txt`，均 fail-closed |
| 证据副本 | `ramp_band/ramp_scan10_multi.pcd` sha 前后不变（`f1529958…`） |

## 1. 目录

```
legacy_deleted_manifest2.csv  21 项删除台账（删前；data/maps 面另有 ignored 副本）
reference_scan2.txt           17 个名字的引用普查原始输出
delete_rm.txt                 rm -v 逐件删除记录
combos_rm.txt                 PCD 组合删除记录
consumers_retired.txt         launch 默认 diff、registry 变更、combos 删除、悬空清单
```

## 2. 边界

- 第三方 vendored 数据文件（ndt_omp 2、hdl_localization/data/map.pcd 链接）按主理人明确裁定一并清除，
  属对「第三方原样保留」的**当次例外**（tracked 文件可 git 恢复；见台账 sha）。
- 生成件/应用/测试未被删除：其 `pcd://` 源已悬空，运行期 fail-closed；待新图到位后按 README 标准重生成。
- 不改判据/阈值；R5-01 出口仍「未达」。
