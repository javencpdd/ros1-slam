# L1 复核 · b7bfb6de（R4-07D 最终 delta 复核）

**判定：PASS**（两轮 FAIL 的三条悬空链接已全部闭合；残余旧链为前两轮未列的迁移遗留，非本 delta 引入，另列观察）

1. PASS 范围：`2e590f5a`＋`b7bfb6de` 仅动 2 文件——`ws/README.md`（2 行改 `../navigation/robots/lite3_bringup/...`）与 `navigation/platform/nav_platform/configs/lite3/README.md`（先修相对深度为 `../../../../robots/...`，再改纯文本历史注记「历史入口；当前 bringup launch 集无此文件」）；共 4 改 1 注，无代码/配置语义改动。
2. PASS lite3_bringup 悬空链接＝0：自写检查器（按所在文件目录解析、剔除 fenced 码块）扫全仓 tracked 文档，含 `lite3_bringup` 的链接 9 条＝仓内相对 5 条（`README.md:47`、`ws/README.md:32`/`:57`、`docker/foxglove/README.md:63`×2）全部落点存在；另 4 条为 `note/计划书v9.1/` 内钉定 commit 的 https 外链，不计悬空。87c41774 报告所 FAIL 的 3 条（ws/README:32、:57、configs:49）逐条复验通过；configs 该行已无任何文件链接。
   旧路径 grep（`70_bringup/lite3_bringup|ws/src/navigation/safety`）＝0：口径为 tracked 且剔 `note/`、`archive/`（冻结历史与退役镜像，按「历史证据不回改」纪律）；ignored 生成物（`workspaces/` 安装树内 44cfd73e 等旧版 README 副本、`.ai/`、`.workbuddy/`、`logs/`）不计。残留仅存于历史记录（`note/` 169 文件）与上述生成物。
3. PASS ws/README 修正链接 L32→`navigation/robots/lite3_bringup/launch/`、L57→`.../README.md` 均存在；configs 该行不再链接不存在文件。
   观察（非本 delta，前两轮 FAIL 均未列、本轮未动）：ws/README 另有 6 条 `src/navigation/safety/*` 旧链（L18/21/41/56/58；ws/src/navigation 已不存在，安全包现于 `navigation/platform/navigation_safety`），configs README 另有 6 条迁移旧深度链（note 路径、`framework/paths.py`、`navigation/safety` mux、`registry.template.json`）。建议入 R4-07 残余清单另裁。
4. PASS 先证未变：44cfd73e 代际（`BUILD_SH_RC=0`，438 targets，d0bc6b74 报告）；`evidence_d/verify_install.out` `VERIFY_RC=0`；import_probe 4/4 模块取自 44cfd73e dist-packages、`sys_path_has_repo False`、`IMPORT_RC 0`；`scripts/gen_shell_pkgs.sh` 退役 fail-closed 未变（`bash -n` rc=0；实跑 rc=2 且输出 `[retired]`）。

完整 SHA：b7bfb6deabd8a4ba4a9fc496520857f9438aa028