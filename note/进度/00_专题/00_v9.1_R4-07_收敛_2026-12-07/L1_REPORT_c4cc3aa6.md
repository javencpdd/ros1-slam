# L1 独立复核 · R4-07B（T-20261207-35）

- 提交：`c4cc3aa69ea7cb796db140680fe2f90e2ad3dd62`（完整 SHA）
- 复核时间：2026-12-07 · 只读复核，工作区干净

## 结论：PASS

1. **范围**：28 文件＝19 路径替换脚本＋2 探针删 representation 入口＋库存/README_B＋5 证据件；仅限 regression/**、scripts/verify/**、R4-07 note 目录。
2. **纪律**：逐文件 diff 均为字面路径替换（a5_v8x1_stop_smoke 3 处、reference_wiring manifest 3 串），无逻辑变化；`git grep 'ws/src/80_algorithm'` 于两目录＝0；替换脚本恰 19。
3. **语义**：新目标含 local_native.py/evaluate.py/ros_node.py；py_compile 全过（COMPILE_OK）；import 探针 IMPORT_OK 且源文件均来自新路径；unittest `--help` 退出 0，输出与 help_smoke.out 一致。
4. **证据**：compile.out/import.out/help_smoke.out/old_refs_remaining.count(=0) 与实测一致。
5. **note 声明**：库存 S1 已改为「13 回归 + 7 个 verify」；web/note 历史引用未动（现存 note 159、web 2、archive 2，属有意保留）。

## 观察（不影响结论）

- 该目录现共 20 文件引用新路径：`scripts/verify/r3_02_route_v1_wire_probe.py` 在 c4cc3aa6^ 即已是新路径（前序迁移），故 py_compile 实跑 20 文件，本次替换仍为 19。
- 库存「7 个 verify」与本次替换 6 个＋route_v1 1 个合计 7 对得上；README_B「13 regression + 6 verify」口径并行成立。
- 未发现被遗漏的可执行消费方；`navigation/algorithms/perception/semantic/README.md` 仍含旧路径，系文档、作用域外。