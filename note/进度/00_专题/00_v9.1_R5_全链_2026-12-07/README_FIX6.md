# R5-01H navigation 套件路径与安全包索引修复（2026-12-07）

- 现象：navigation app/bt_assembly/bt_swap FAIL：app/bt 缺 `nav_platform/src`、`nav_maps` 等路径；bt_swap 失败的 `E_LAUNCH_TYPE/FILE` 源于安全包迁移后 `package_index.json` 的 navigation_safety 条目仍只列旧脚本/launch。
- 修复：三套件 pythonpath 增 `nav_platform/src`、`interfaces`、`maps/nav_maps`、`trajectory_validation`、`geometry`、`robots/gait`；`package_index.json` 的 navigation_safety 条目按当前包实物重建（launches 4、files 3、executables 4）。
- 结果：`verify navigation --quick` → **PASS 5/5**（`evidence_fix/navigation_after_fix.json`）。
- 边界：fixture/index 同步，不改判据；正式 R5 仍安装态全量。
