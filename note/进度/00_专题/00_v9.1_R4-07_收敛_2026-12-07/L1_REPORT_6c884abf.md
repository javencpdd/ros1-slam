# L1 独立复核 · R4-07A · 6c884abf

- 结论：**PASS**（含 1 观察项；只读复算，未改源码）
- 提交：`6c884abf798dddb4d42c5576b59c822b698fbbe3`（docs(R4-07A): 目录收敛首扫）

| # | 清单声称 | 复核实测 |
| --- | --- | --- |
| 1 | 仅 note 变更 | 1 文件、+32 行：`R4-07_CLOSURE_INVENTORY.md`，一致 |
| 2 | 28 / 18 包 | `find ws/src -name package.xml`=28；`find navigation -name package.xml`=18；`ws/src/navigation` 仅 1 包（safety）。一致 |
| 3 | 90_platform 空；safety 无对侧 | `ws/src/90_platform` 存在且 0 文件；`ws/src/navigation/safety` 实存（CMakeLists/config/launch）；顶层 `navigation/` 有 platform、无 safety。一致 |
| 4 | 两对消息 blob 相同 | 两对均为 `91f044b2828dc36c320fbb86cfeef40b5f466df7` / `34719b2e259bb0b388728787883a674e6fa124c7`；空文件组按噪声排除成立 |
| 5 | 旧路径 31 文件 1/14/14/1/1 | 复算完全一致；其中含字面 `ws/src/80_algorithm` 22 文件＝regression 13＋scripts/verify 8＋web 1；`ws/src/80_algorithm` 不存在（ls 失败）。一致 |
| 6 | 不过度声称 | S1–S4 均为待裁/后继片提案；明示 29 项债 O 未全映射、仅扫描基线；提交无代码改动。成立 |

观察项（不阻断）：文中「13 个脚本 + 3 个 test」的 test 拆分未精确复现——带该路径且 test 命名的文件实测 2 个（`a45_3d_test.py` 已含于 13；`scripts/verify/test_task_chain_ros.py`）。建议 S1 改为「13 回归 + 受影响脚本共 16 处导入面」或补列 test 清单三项。全库含 `80_algorithm/v8_algorithm/local_planner` 链 20 文件，功能性债判断成立。

复核 SHA：`6c884abf798dddb4d42c5576b59c822b698fbbe3`