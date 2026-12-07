# run5_diag · 安装态 P4 诊断（失败原件）

- 代际 `2d8b2700…`（identity `483169f2…`），提交基线 `4f123140`。
- 目的：给 `p4_replan.py` 增加 `/cloud_registered` 分层计数后复跑，区分 LIO 云面与建栅面。
- 实跑 21:12:38–21:18 被杀停：`/Odometry` 在注入前已发散到
  `x= -19956.87 m, y= -2812.83 m`（21:17:50 现读）；`/grid_map/occupancy` 无消息，
  `scan.log` 出现 `[rebo replan] start: -307 431 -248` 等远窗坐标与连续
  `Suddenly discovered obstacles. emergency stop!`。
- `p4.json` 为空、无判据行；未到达注入步骤（`set_model_state` 未执行），
  世界件与样张未被本跑改动。**本跑不构成 PASS/FAIL/INVALID 判定，只作失败原件保留。**
- 判读：本代际 LIO 发散使 SCAN 局部栅格链在 P4 前失效；障碍 harness 的
  分层诊断代码可保留，但需在未发散的链（或 LIO 修复后）复跑。
