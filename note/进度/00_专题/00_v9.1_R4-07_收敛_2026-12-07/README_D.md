# R4-07D 最终重建与出口评估（2026-12-07）

- 任务卡 `T-20261207-37`；根 `README.md` 旧 `lite3_bringup` 链接改 `navigation/robots/lite3_bringup`；活动面旧引用 0。
- 重建：`docker run … noetic-sim-builder bash docker/build.sh --workspaces-root … --abi x86_64 --environment-sha256 3ea6015f…` → `BUILD_SH_RC=0`，438 targets，代际 `44cfd73e…`（`evidence_d/build2.log`）。
- 安装：`identity_sha256=314a3fec…`，`verify_install` `VERIFY_RC=0`，`dynamics=0`，`share/{navigation_safety,lite3_bringup}` 存在（`evidence_d/`）。
- 无源码加载：tmpfs 遮蔽 `/opt/ros1-slam`，四模块均从 `44cfd73e…/install/lib/python3/dist-packages` 导入（`import_probe.log`，`IMPORT_RC 0`）。
- 出口与残余见 `R4-07_EXIT_ASSESSMENT.md`。
