# L1 复核 · R5-01 安装态矩阵 · 66424173

- 被审提交：`66424173493a33dce62903ee8526d7514cd903db`
  （feat(R5-01): 安装态 12 计划矩阵 57 PASS + 三项登记红复核）。
- 审验方式：独立 L1 子代理、只读复核，2026-12-07；主代理未参与判断。
- 结论：**PASS（8/8，无阻断）**

## 清单与证据

1. **变更面 PASS**：diff 仅 7 个测试夹具、`verification/runner.py`、install guard、
   新增矩阵脚本与 note 证据；无业务算法/阈值改动；提交信息相符。
2. **矩阵 PASS**：12 计划合计 actual/expected=61/61，**57 PASS / 2 FAIL / 2 NOT_RUN**；
   全部 `install_full`、prefix 指向 `23f4d62a…/install`；对照源矩阵 58/2/1，
   逐套件唯一差异为 `integration.build_entrypoints` 转 NOT_RUN；`map_views` 两侧同因 NOT_RUN。
3. **加载路径 PASS**：59 份 `imports.json` 与 59 个实跑套件一一对应；
   `outside`/`source_business` 全空；494 个模块路径全落 install；抽查四套件一致。
4. **登记红 PASS**：execution 27 tests、3 ERROR（`E_LOCAL_SUPPORT`）、rc1=期望1；
   pose_mux 82 tests OK、rc0≠期望1；map_views R3-03 NOT_RUN。
5. **门禁 PASS**：`gate_chain`/`dev.py gate` 11 件，仅 ISO(1)、VCC(6) 非零；
   `gate_chain.txt` 头注确认二者为在册已知态/基线；其余 9 件 rc0。
6. **适配不改判据 PASS**：仅路径适配（已导入模块 `__file__`、install 断言、share 节点）；
   `evidence_source_after`：5 计划 PASS、local known-red FAIL、build_entrypoints
   在官方 `/opt/ros1-slam` 路径 PASS。
7. **诚实性 PASS**：MATRIX §3.2/§5 明示 p4_judge 仅历史根冒烟、非安装态验收；
   P4/M2/Stage A/G5/SCAN 未做，未冒充正式出口。
8. **基线 PASS**：docs 548≠537、lint 断链 36 均既有；新增 md 无链接，无新增断链。

## 非阻断

- integration/map_views 计划 verdict=INVALID 因 NOT_RUN，totals 的 INVALID 计数为 0（口径差异）。
- 2 处 `nav_platform.runtime.validation.__file__=None`（namespace 包）。
- pose_mux 原因文本“80 tests”与实跑 82 不一致，已在本复核随附提交中改为
  “82 tests OK；known_red 保留”；红状态不变。
- `integration_build_entrypoints_official.out` 缺 cwd/command 字段（直接命令记录）。

**L1 判定：PASS。**