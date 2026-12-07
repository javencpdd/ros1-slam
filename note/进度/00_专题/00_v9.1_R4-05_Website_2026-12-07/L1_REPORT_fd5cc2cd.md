# L1 独立复核报告 · R4-05D（T-20261207-31）

- 复核对象（代码）：`fd5cc2cd5dc856bea637eb4c8c10c45a680d93d0`
- 证据提交：`46b8ff398557f0809f73d590dfd4cf288a28f237`
- 复核时间：2026-12-07；复核方式：只读、本机 fresh 复跑

## 结论：PASS

**PASS · 设计门禁已 fail-closed（缺 verifier 即 SystemExit、rc=1、不落产物），测试 12/12，构建 112 条且 `--verify` 全量 ok，出口评估无正式发布宣称。** 唯一发现为文档级小瑕疵：出口评估第 8 行引用的 `L1_REPORT_R4-05D.md` 与实际报告名 `L1_REPORT_fd5cc2cd.md` 不一致（悬空引用，需回填更正；不影响 PASS）。

## 复核要点

1. 提交范围合规：仅 `web/build.py`（`return 'skipped'` → 缺失即 `raise SystemExit`）、`web/tests/test_build.py`（+4 行缺脚本用例）、`note/…/R4-05_EXIT_ASSESSMENT.md`（34 行）；未越出 web/** 与 R4-05 note 目录。
2. fresh 测试：`timeout 180 python3 web/tests/test_build.py` → `Ran 12 tests … OK`，与 `evidence_d/test_build.out` 一致。
3. 负控：`build.py --root /tmp/emptyroot_x` → rc=1，输出「设计核验脚本缺失（scripts/ops/verify_design_baseline.py），拒绝构建」，`/tmp/x` 未生成；与 `evidence_d/fail_closed.out` 一致。
4. 正控：`env -i` 构建 rc=0，`count=112`、`source_dirty=false`、`whitelist_sha256=e07c4d2c…`（与 `evidence_d/build.out` 相同，仅 source_commit 因工作区 HEAD=46b8ff39 而不同，属预期）；`--verify /tmp/l1_d` → `{"ok": true, "count": 112}`，rc=0，与 `verify.out` 一致。
5. 出口评估抽查：T01（serve/env-i 构建）、T04（伪造 formal／缺 NOT_RUN 拒收用例、报告页 7 处 NOT_RUN 实测吻合）、T06（symlink/deny/越界用例）、T07（确定性/--verify/source_dirty）均有测试与实测支撑；L1 报告文件 `L1_REPORT_{28fc4663,aaf32bc5,aebd80bb}.md` 存在，三个提交均可解析；截图提交 `e8b0f072` `cat-file -e` 通过；OPN-08 明确列为待签，第 28 行明确「不执行、不宣称」正式发布——无过度宣称。

## 发现（Finding）

- F1（低）：`R4-05_EXIT_ASSESSMENT.md` 第 8 行引用 `L1_REPORT_R4-05D.md`，实际应指向本文件 `L1_REPORT_fd5cc2cd.md`；建议随下一提交更正引用名。

## 复核 SHA（完整）

- 代码：`fd5cc2cd5dc856bea637eb4c8c10c45a680d93d0`
- 证据：`46b8ff398557f0809f73d590dfd4cf288a28f237`
- 截图：`e8b0f072`（短 SHA，`git cat-file -e` 通过）