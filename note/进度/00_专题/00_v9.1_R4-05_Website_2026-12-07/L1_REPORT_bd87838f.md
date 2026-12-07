# L1 独立复核报告 · R4-05E Delta · bd87838f

- 复核对象：`bd87838ff5316560a6606b7ebac7d6af75da3946`（fix(R4-05E): __main__ 移至文件末尾，A11yTests 进入脚本入口（14/14）），父 `1cd28bb4`
- 复核日期：2026-12-07（宿主只读复核，除本报告外未落盘）
- 前次 FAIL 项：脚本入口位于 A11yTests 类定义之前，导致 `python3 web/tests/test_build.py` 不含 A11yTests

## 判定

**PASS。** 前次 FAIL 项已闭合：diff 仅将 `if __name__ == '__main__': unittest.main(verbosity=2)` 移至文件末尾（3 删 3 增），未改任何 a11y 逻辑；刷新证据 `evidence_e/test_build_a11y.out` 含 A11yTests 两例并 "Ran 14 tests ... OK"；独立重跑 `python3 web/tests/test_build.py` 得 Ran 14 tests / OK / exit 0，含 A11yTests 且负控仍 `assertRaises(SystemExit)`。门禁本体未动，干净构建 106 条 verify ok 证据（50801517）保持不变。无新增残余。

## 核验明细

| # | 判据 | 读数 | 结果 |
|---|------|------|------|
| 1 | diff 仅入口迁移 | 2 文件 10+/8-：`web/tests/test_build.py`（__main__ 由第 167 行后移至 EOF）＋证据 out 刷新；`web/build.py` 未触及 | PASS |
| 2 | 证据含 A11yTests | `test_index_and_reports_pass (__main__.A11yTests) ... ok`、`test_negative_missing_lang_alt_nav (__main__.A11yTests) ... ok` | PASS |
| 3 | 证据合计 | `Ran 14 tests in 2.824s` / `OK`（12×BuildTests＋2×A11yTests） | PASS |
| 4 | 独立重跑 | `python3 web/tests/test_build.py` → `Ran 14 tests in 2.663s` / `OK`，exit 0；负控负例仍走 SystemExit 断言 | PASS |
| 5 | 前次余项 | 门禁逻辑不变；干净树构建 106 条、`source_dirty=false`、verify ok（50801517）仍为现行证据 | PASS |

## 复跑方式

```bash
cd /home/jack/ysc-code/ros1-slam
git show --stat bd87838f
python3 web/tests/test_build.py   # 期望 Ran 14 tests ... OK
```

附注：`serve_built_dist` 用例中 `BrokenPipeError` 属测试客户端提前断连的预期噪声，不影响 14/14 与 exit 0。