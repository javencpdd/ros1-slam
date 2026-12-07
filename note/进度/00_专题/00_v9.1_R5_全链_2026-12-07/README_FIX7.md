# R5-01I integration 套件同步（2026-12-07）

- build_entrypoints：`GAZEBO_PLUGIN_PATH` 自 `739ff89d` 移入 `docker/runtime_env.sh`；viz.sh 自 R4-02 起转发 `subprojects/visualization/launchers/viz.sh`。测试改为断言 runtime_env 的 sim_ws 优先序，以及 sim.sh/真身 viz launcher source runtime_env。
- framework 计数：53/44/9（R2-06 +3，R3-06F 删除 manifest_nav2d_dwa/nav2d_teb −2）；cli real 44。套件 pythonpath 补 6 路径。
- 证据：`verify integration --quick` → **PASS 7/7**；build_entrypoints 11/11 OK。
- 边界：仅同步已退役/迁移事实，不放宽判据；正式 R5 仍安装态全量。
