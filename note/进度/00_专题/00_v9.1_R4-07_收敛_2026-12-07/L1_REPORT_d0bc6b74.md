# L1 复核 · d0bc6b74（R4-07D）

**判定：FAIL（仅第 2 项“活动面旧引用=0”不成立；其余 5 项 PASS）**

1. PASS 范围：根 README 1 行 + 7 个 R4-07 note 件（评估/README_D/evidence_d×5），无代码改动。
2. 部分 FAIL：根 README 旧链接已改 `navigation/robots/lite3_bringup`；但活动面旧引用≠0：`ws/README.md:32,57` 仍指 `src/70_bringup/lite3_bringup/…`（该目录已退出，链接悬空）；`navigation/platform/nav_platform/configs/lite3/README.md:49` 相对链接 `../../../../70_bringup/…` 未同步。README_D 第 3 行“活动面旧引用 0”表述过宽。
3. PASS 代际 `44cfd73e…`：host install 在位；build2.log `BUILD_SH_RC=0`、Built target 438；install_ready identity `314a3fec…`；evidence_d/verify_install.out `VERIFY_RC=0`（L1 未重跑容器，host 侧 `find install -name dynamics`=0、`share/{navigation_safety,lite3_bringup}` 在位可佐证）。
4. PASS 无源码探针：import_probe.log `sys_path_has_repo False`、4/4 模块取自 44cfd73e… dist-packages、`IMPORT_RC 0`，与 README_D 一致。
5. PASS 出口诚实：债 O 0/29 NOT_RUN、消息双份未裁、26 包映射未全审、新代际回归 NOT_RUN；结论“部分出口+显式 NOT_RUN”，无全闭宣称。
6. PASS 计数：`ws/src` package.xml=26，与评估表一致。

建议：修 `ws/README.md:32,57` 与 configs/lite3/README.md:49，或按 R4-07E 登记并收窄该句口径。

完整 SHA：d0bc6b74fe5a62fb4509cecd31bdfbde53dc2bcb