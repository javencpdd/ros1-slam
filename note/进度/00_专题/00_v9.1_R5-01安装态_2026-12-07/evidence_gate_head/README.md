# 门禁 HEAD 复跑（2026-12-07 17:17–17:18）

- 目的：响应 `L1_REPORT_final.md` 非阻断②——`b638d61a` 触及 `syn_face` 内脚本，
  门禁需在 HEAD 复跑。
- 环境：容器 `ros1-slam-dev`（用户 `ros1-slam`），仓 HEAD `0d61f617`；
  该容器 `navigation` 为只读挂载。
- `dev_gate_head_attempt1_ro.out`：首跑 PYST rc=123——只读挂载下 `py_compile` 写
  `__pycache__` 被拒（OSError EROFS），不是语法失败；逐件明细见
  `pyst_attempt1_detail.out`（26 个文件）。
- `dev_gate_head.out`：设 `PYTHONPYCACHEPREFIX=/tmp/pycache` 重跑；11 件，
  非零 2 件 ISO(rc=1)、VCC(rc=6) 均为在册读数，其余 9 件 rc=0；
  PYST 被检 69 件全过。
- `head_identity.txt`：运行时代与跑后 HEAD 记录（跑后仅新增文档提交）。