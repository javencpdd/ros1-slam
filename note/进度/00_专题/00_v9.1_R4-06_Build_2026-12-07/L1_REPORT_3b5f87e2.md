# L1 独立复核 · R4-06B · 3b5f87e2（T-20261207-33）

- 复核对象：commit 3b5f87e2（docs R4-06B 矩阵＋实载探针＋出口评估）
- 日期：2026-12-07（宿主写入，jack）

## 核验项

1. 范围：note-only，4 件（评估/README_B/两探针日志），+78 行，全在本专题目录内。PASS
2. 实载声称逐条对上日志：repo_ws_present=no；rospack/PYTHONPATH 均在 `…/7a73a0dd…/install/` 代际；NODE_ALIVE=yes；cmdline=install/lib/navigation_maps_service/map_cache_node.py；maps_install_prefix_lines=0、map_service_lines=0 如实记录；README_B 自述限制并转引 import 探针 4/4（import_probe.log 四模块 True、IMPORT_RC 0）。PASS
3. 矩阵有据：Navigation VERIFY_RC=0；Viz 3/3；Console 5 套件 10/3/4/2/17 全 OK；Lab 宿主/目标各 3 OK（4/6/3 与 OK 行结构一致）；Web 引 R4-05 既有 L1 证据（112 产物）。PASS
4. 出口诚实：T03/T05/T06/T07/T10=NOT_RUN，T02/T08/T09/T11/T12=部分；结论"本地出口+显式 NOT_RUN"明拒 ABI/真机/回滚声称；本代际 Gazebo NOT_RUN 同行披露。无过度声称。

观察项（不阻断）：Web 行未复跑，纯引用 R4-05；Lab 计数仅按 OK 行结构核对。

## 结论

**PASS**。完整 SHA：`3b5f87e2b1b090d2268aaf474181d29adea3cf66`。