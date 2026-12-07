# L1 独立复核报告 · R5-01G（T-20261207-47）

- 复核对象：commit `d479ece09aff815eb5c018de4d0fb99b3ec02952`（fix(R5-01G): safety velocity_limit/framework/gates 路径修复；safety 15/15）
- 复核方式：独立 L1，只读代码/证据，主机（host）写本报告
- 结论：**PASS**
- 复核日期：2026-12-07

## 1. 改动面核对（通过）

`git show --stat d479ece0` 仅 3 个文件：

| 文件 | 性质 |
|---|---|
| `navigation/verification/verification/catalog.py` | +8/−4，仅三类 Suite 的 cwd/pythonpath 声明 |
| `note/进度/.../README_FIX5.md` | 新增，修复说明 |
| `note/进度/.../evidence_fix/safety_after_fix.json` | 新增，证据 |

- 无测试文件、无断言改动；catalog 变更仅为路径/依赖声明（velocity_limit cwd → `navigation/platform/navigation_safety/tests` 且 pythonpath 补包根；framework 增 `nav_platform/src`、`interfaces`、`trajectory_validation`、`geometry`；gates 保留 `robots/gait` 并增 `nav_platform/src`、`interfaces`）。
- 所有 pythonpath 均为扁平字符串元组，无嵌套元组等畸形条目；`ast.parse` 语法通过。

## 2. 重跑复核（通过）

命令（仓库根，host）：

```
PYTHONPATH=navigation/verification python3 -B -m verification verify safety --quick
```

- 退出码 0，`verdict: PASS`，计数 `PASS 15 / FAIL 0 / INVALID 0 / NOT_RUN 0`（actual=expected=15）。
- 与 `evidence_fix/safety_after_fix.json` 逐项比对：counts 一致、`run_spec.spec_id` 一致（`safety:host_quick:105461f95be1`）、15 个 suite 状态映射完全一致。

## 3. 路径存在性（通过）

对三个 suite 用 ast 提取 cwd 与 pythonpath 逐项 `os.path.isdir` 校验，全部存在：
`navigation/platform/navigation_safety/tests`、`navigation/platform/nav_platform/src`、`navigation/interfaces`、`navigation/algorithms/common/trajectory_validation`、`navigation/algorithms/common/geometry`、`navigation/robots/gait` 等。

## 4. README_FIX5 表述核对（通过）

README_FIX5 如实声明：仅路径/依赖声明修复；正式 R5 出口仍按安装态全量执行，未以本次 host quick 通过替代正式验收。表述与改动实际范围一致。

## 5. 边界

- 本 L1 仅确认 host quick 口径下 safety 15/15 与证据一致，不构成正式 R5 出口结论。
- 三态通道：本次复核为 PASS，入串有效。