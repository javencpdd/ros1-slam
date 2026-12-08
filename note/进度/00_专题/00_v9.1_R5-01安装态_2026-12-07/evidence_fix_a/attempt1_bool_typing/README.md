# T-59 attempt1（无效，保留原件）

- 日期：2026-12-09；代际 a8a8e75b（同一诊断代际）。
- 缺陷：`lio_t59_fix_diag.sh` 将开关注入为 `value="1"/"0"`，roslaunch 定型为 int，
  节点 `nh.param<bool>` 读取失败回退 false。B 组 `fix_global=1` 但 `gp.fix_a=0`、
  `stale` 仍 ~600，与 A 组无差别。
- 处理：修正为 `value="true"/"false"` 并重跑（attempt2 为正式证据）。
  本轮六跑原件压缩于 `attempt1_raw.tar.gz`（含 A1..B3 的 probe/analysis/console/params），
  驱动日志 `ab_driver.out/rc`、汇总 `ab_summary.json` 同目录；不作为 A/B 结论依据。
