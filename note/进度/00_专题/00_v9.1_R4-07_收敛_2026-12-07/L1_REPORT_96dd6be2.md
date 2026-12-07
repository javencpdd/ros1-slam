# L1 复核报告 · R4-07C（96dd6be2）

- 任务卡：T-20261207-36；复核方式：独立 L1，只读；日期：2026-12-07 CST
- **结论：PASS**
- Full SHA：96dd6be27921a6bf38c551508657fcebc075d37f

## 核对项

| # | 项 | 结果 |
|---|---|---|
| 1 | 范围/差异 | 两处整包 `git mv`；包内除 README(4)/health_watch(2)/__init__(2)/health_monitor(2)/两个脚本(4-6) 为路径字符串编辑外均 R100；非包改动全为路径同步（configs/manifests/provenance/catalog/README/scripts verify），无逻辑改码；`D ws/src/navigation/README.md` 与 README_C 登记一致 |
| 2 | 旧址清零 | `ws/src/navigation/safety`、`ws/src/70_bringup`、`ws/src/navigation` 均不在 HEAD/工作区；新址两包 `package.xml` 齐备 |
| 3 | 发现 | `docker/build.sh --plan` exit 0：lite3_bringup→`navigation/robots/lite3_bringup`、navigation_safety→`navigation/platform/navigation_safety`（manifest 同址），与 `evidence_c/build_plan_paths.out` 一致 |
| 4 | 运行时 | `python3 -m unittest discover`：Ran 201 tests, OK；与 `evidence_c/safety_tests.out` 一致 |
| 5 | 旧引用 | 活动面仅 `README.md:1`（已登记卡外残留）；未发现其他活动消费者 |
| 6 | 文档 | OPN-08 = 用户 2026-12-07 批准的 A+B+C+D 全签，明示"仍不对外发布"；R4-06_EXIT_ASSESSMENT 新增 §5 裁决（本地出口 + 显式 NOT_RUN，禁宣称 ABI/真机/回滚验收）；README_C 如实声明最终干净重建待 R4-07D |

## 观察（不阻断）

1. plan 输出另含 `ws/.profiles/x86_sim/src/{lite3_bringup,navigation_safety}` 条目，但该目录当前不存在——属 R4-06 代际 profile 配置路径的残留枚举，非 git 内容，待 R4-07D 干净重建自然收敛。
2. `scripts/verify/` 六脚本与 `catalog.py` 的路径更新未在本次运行对应门禁（卡未承诺），建议 R4-07D 全量门禁覆盖。

## 证据

- 上述各项均为本机独立重跑读数；与 `evidence_c/{build_plan_paths,old_refs_active,safety_tests}.out`、`migration_status.txt` 一致。
