# T-20261208-35 · 第二轮独立 L1 复核报告（只读）

> 复核者：L1 第二轮新 session（只读仓库，仅写本文件；未改仓库、未跑仿真）
> 复核时间：2026-12-08 08:24 CST（容器 UTC 00:24Z）
> 被审：实现/证据提交 `3b74f18e`（含 12 计划矩阵 57/2/2 与 M2 四工况证据）
> 订正：`458a052f`（L1 首轮订正退净进程记录、61 套件与夹具口径）
> 首轮结论：FAIL，唯一阻断 B1（teardown_check.txt 无进程清零记录）

## 0. 总评

**PASS（无阻断）。** 首轮唯一阻断 B1 已闭合：`teardown_check.txt` 现含
`--- process check 2026-12-08T00:23:21Z` 段与 `processes-clear`，且经当前容器
（`docker exec ros1-slam-sim`）实测五项点名进程全无、11537/11345 无监听。
首轮已通过的回归项经证据实物抽查未破坏。本轮新增非阻断观察 4 条（见 §4），
均不影响本卡三态判定。本报告不代表正式出口签发，不代签 done。

## 1. B1 闭合结论：CLOSED

订正后 `evidence_runtime_f54652f5/teardown_check.txt` 全文（4 行）：

```
2026-12-08T00:14:02Z
ports-clear
--- process check 2026-12-08T00:23:21Z
processes-clear
```

- 含首轮要求的 `--- process check` 段与 `processes-clear` 标记：确认。
- 时间戳合理性：00:23:21Z 距订正提交 `458a052f`（08:23:32 CST=00:23:32Z）11 秒、
  距本轮复核约 1 分钟，为订正时在活动容器上的实时复检；与 00:14:02Z ports-clear
  前后衔接、单调递增，无矛盾。
- 当前容器实测（`docker exec ros1-slam-sim`，2026-12-08T00:24Z）：
  - `ps` 全表中无 gzserver/gzclient/rosmaster/roslaunch/app_runner/run_mapping_online
    （grep rc=1）；
  - `ss -ltn` 无 11537、11345 监听（grep rc=1）；`ss` 本体工作正常（有其它端口输出）。
- 与文档声称对齐：`MATRIX_INSTALL_f54652f5.md` §3 所称"11537/11345 无监听；
  无残留 gzserver/rosmaster/roslaunch/app_runner/run_mapping_online 进程"在点名
  五项范围内成立。

**B1 判：闭合。** 附非阻断观察 O1–O4（§4）。

## 2. 订正提交范围核验：符合

- `git show 458a052f --stat`：恰 3 文件 3 insertions/2 deletions——
  `MATRIX_INSTALL_f54652f5.md`（+3/-1）、`evidence_runtime_f54652f5/teardown_check.txt`（+2）、
  `manifest_f54652f5.sha256`（teardown 条目哈希 33b058ab→b3d498bc 1 行）。
  无其它文件、无证据目录删改。
- 父提交 `git rev-parse 458a052f^` = `3b74f18ed792…`，订正基于被审实现提交，
  未夹带新实现。

## 3. 文档订正核验

| 项 | 结论 |
| --- | --- |
| "60 套件"→"61 套件" | 已改（基线一致性段）；与 `matrix_summary.json` 逐计划 expected 求和=61、totals 57+2+2=61 一致 |
| 夹具口径声明 | 已新增："测试用例文件本身按允许范围从仓库 `/opt/harness` 读取（夹具），被测业务模块、节点与运行资源只从安装树解析；import 守卫以 `outside=[]/source_business=[]` 区分二者" |
| 口径实物佐证 | `scripts/verify/r5_install_matrix.sh:37` `-v "$REPO":/opt/harness:ro`（只读挂载仓库）；`red_local_execution_known_red.out` stderr 显示 test 文件在 `/opt/harness/...`，traceback 业务模块 `planner_core.py` 在 `<f54652f5>/install/lib/lite3_local_planning/` —— 声明与实物一致 |

## 4. 回归抽查表（首轮通过项未破坏）

| # | 检查项 | 实测（证据实物/容器） | 判定 |
| --- | --- | --- | --- |
| R1 | 12 计划 57/2/2 | `matrix_summary.json`：plans=12，PASS 57/FAIL 2/NOT_RUN 2/INVALID 0，expected 求和=61 | PASS |
| R2 | 59 份 imports 守卫 | `find *.imports.json`=59；逐份 JSON 解析 `outside=[]` 且 `source_business=[]`（违例 0） | PASS |
| R3 | execution 已知红 | `Ran 27 tests`、`FAILED (errors=3)`、rc=1；3 ERROR 均 `E_LOCAL_SUPPORT` 且从代际 install 加载 `planner_core.py`；登记原文"6 FAIL/3 ERROR"保留不销红 | PASS |
| R4 | pose_mux 82 OK 仍红 | `Ran 82 tests ... OK`、rc=1（expected 保持 1） | PASS |
| R5 | M2 四例 ok=true | 四份 `result.json` ok=true；读数逐项吻合：normal gt_distance 0.0037/tol 0.15/last_1s_disp 0/outside_active 0；obstacle box_frames 81/penetration 0/min 0.216/after_clear 0；cancel ack_latency 0.043/201 采样·0 非零/replay 0/new_task 0.2634；locloss v@kill+1s 0/recovery_10s 0/bt_failed_record false/末命令 0 | PASS |
| R6 | identity 797c0b1a | `evidence_lio_c16/install_identity_final.txt` identity_sha256=797c0b1a…，install_prefix 指向 f54652f5…；与文档一致 | PASS |
| R7 | libfaster_lio 5e4ec9bf | 容器内现算 `<f54652f5>/install/lib/libfaster_lio.so` = `5e4ec9bf9f631699…`，与文档 5e4ec9bf… 一致 | PASS |
| R8 | manifest 一致 | `sha256sum -c --quiet manifest_f54652f5.sha256`：289 条全过，rc=0，0 失败；含更新后 teardown（b3d498bc）、matrix_summary（41d1f4bc）、runner_console（7b186dd1）、normal/obstacle/cancel/locloss result.json 抽查 ≥5 全符 | PASS |

## 5. 边界核验：仍成立

- Stage A 本代际单跑 FAIL（A④ 0.1182/0.1398/0.1515，lio_loop 113.2/148.7/199.7 m），
  文档 §4 与 `R5-01_EXIT_ASSESSMENT.md` 补记口径一致；
- P4 HDL、G5、独立多层 two_floor 未跑（阻塞写明）、SCAN 障碍仍受 LIO 转向发散影响；
- "本卡不改判据、阈值、生产件；FAIL 原件保留；不写正式出口" 声明在；EXIT_ASSESSMENT
  结论"R5-01 未达正式出口"未变。**边界成立。**

## 6. 非阻断观察

- **O1（记录自解释性）**：`processes-clear` 未附执行命令/进程模式清单，读者无法从记录
  反推检查范围；建议 runner 落盘时写入实际 grep -E 模式与输出行数。
- **O2（共享容器辅助节点残留）**：`ros1-slam-sim` 现驻留 16 个非点名 ROS 辅助进程：
  f54652f5 M2 四例各自遗留 1×robot_state_publisher + 1×static_transform_publisher
  （启动 00:03–00:09Z，日志 UUID bb3cd142/f0ac0b40/5ac491be/94cb5e88 分别对应
  normal/obstacle/cancel/locloss_r1 的 runtime_identity），另有 21:23Z 一组来自
  ee805c… 代际 scan 线的 relay/rostopic/scan_arrival_monitor。均不属点名五项，故不
  推翻 B1 闭合与本卡声明；但"processes-clear"只应理解为点名范围内清零，建议
  `m2_loop_runner.sh` 第 79–80 行 pkill 列表补 robot_state_publisher/
  static_transform_publisher/topic_tools relay 或按 roslaunch 进程树清理。
- **O3（行文时间戳合并）**：文档 §3 以 00:14:02Z 引整段退净记录，而进程检查实际在
  00:23:21Z；文件自身分列两时间戳、无篡改痕迹，建议 prose 单列"进程复检 00:23:21Z"。
- **O4（生成自动化缺位）**：仓库内无可生成 `teardown_check.txt` 的脚本（grep
  ports-clear/processes-clear 无生成器），该文件为手工落盘；本轮由文件内时间戳与
  容器实时状态双向佐证其真实性，但建议纳入 runner 自动生成以闭环。

## 7. 绑定与签署

- 被审实现/证据：`3b74f18e`（矩阵 57/2/2、M2 四工况、identity 797c0b1a、libfaster_lio 5e4ec9bf）
- 订正：`458a052f`（teardown 进程段、61 套件、夹具口径；父提交 3b74f18e）
- 复核基线：HEAD `458a052f`，证据根
  `note/进度/00_专题/00_v9.1_R5-01安装态_2026-12-07/`
- **总评 PASS，阻断项：无。** 非阻断观察 O1–O4 供后续 runner 加固参考。
- 本报告为 L1 独立复核意见，不代签 done，不构成正式出口。
## 复核绑定（归档补记，2026-12-08）

- 实现/证据提交：`3b74f18ed792b1e234c0ad9390ab965e6e35da9c`
- 订正提交：`458a052fc14431212bf1e47caa5154e64c234161`
- 复核后补记：辅助节点清理（teardown_check.txt `--- auxiliary cleanup`）不改变上文 PASS 结论。

本补记不改变上文结论，仅补全 SHA 供 Bridge 绑定。
