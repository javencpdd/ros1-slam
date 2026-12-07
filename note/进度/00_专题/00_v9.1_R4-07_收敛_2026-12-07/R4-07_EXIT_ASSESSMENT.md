# R4-07 物理目录收敛出口评估（2026-12-07）

- 依据：`施工计划.md` R4-07 行；前置 R4-06（本地出口）与 R3-06（已收口）。
- 切片：A 清单首扫 `6c884abf`（L1 PASS）；B 旧引用 19 脚本同步 `c4cc3aa6`（L1 PASS）；C safety/bringup 归属迁移 `96dd6be2`（L1 PASS）；D 本片：根 README 同步、最终源码干净重建与复验。

## 1. 已完成

- **归属迁移**：`navigation_safety`→`navigation/platform/navigation_safety`；`lite3_bringup`→`navigation/robots/lite3_bringup`；`ws/src/navigation` 与 `ws/src/70_bringup` 目录退出；safety 201 项测试 OK。
- **路径收敛**：19 个回归/verify 脚本 local_planner 引用改新址；活动面 `ws/src/navigation/safety|ws/src/70_bringup/lite3_bringup` 引用 = 0（含 ws/README、configs、root README；旧脚手架脚本退役）；`ws/src/80_algorithm` 两个目录（regression/verify）引用 = 0。
- **最终源码干净重建**：代际 `44cfd73e…`（包源变更后新 key），`BUILD_SH_RC=0`、Built target 438；`install.ready.identity_sha256=314a3fec…`；`verify_install` rc=0。
- **安装闭包**：install 无 `dynamics`；`share/navigation_safety`、`share/lite3_bringup` 存在。
- **无源码加载**：遮蔽 `/opt/ros1-slam` 的容器内，`map_service/elevation/support_map/v8_grid` 4/4 从该代际 dist-packages 导入，`IMPORT_RC=0`。

## 2. 未完成/显式 NOT_RUN

| 项 | 状态 | 说明 |
| --- | --- | --- |
| 债 O 29 项逐项"已处理/不做+理由" | **已签认（2026-12-07）** | 主理人逐项签认（`R4-07_DEBT_O_SIGNOFF.md`）：已处理（含替代方式）/不做+理由齐备；C 类变更待单项授权 C-01～C-08；C-09/C-10 补充签认为“不做+保护边界”；卡形式关闭入 R5-02 |
| 第三方消息双份（CustomMsg/CustomPoint） | 未裁 | livox 驱动 vs 仿真插件同 blob；需决定复用或登记分离理由 |
| `ws/src` 剩余 26 包目标映射 | 未全审 | drivers/slam/localization/3rd/perception/bringup 内包仍需逐包确认"保留或迁移" |
| `ws/src/90_platform` 空目录 | 未清 | 无文件，待最终清理片 |
| 旧兼容入口可回退 | 部分 | 目录层面已可回退（git 历史）；启动别名/文档入口未全测 |
| 新代际回归门禁 | NOT_RUN | 未在 44cfd73e 上跑全套 verification/回归矩阵（留 R5-01 全链回归） |
| ARM/真机、部署回滚 | NOT_RUN | 见 R4-06 出口评估；需目标环境 |

## 3. 结论建议

建议认定 **“路径收敛与最终源码重建完成，R4-07 仍为部分出口 + 显式 NOT_RUN”**：两处历史悬置包已完成迁移，活动面旧引用清零，最终源码干净重建与安装/无源码加载复验通过；债 O 29 项、第三方消息双份与 ws/src 剩余包映射未逐项销项，不得宣称 R4-07 全闭。R5-01 全链回归需在 44cfd73e 代际上执行并以其为真实运行身份。

## 4. 残余与后继

1. **R4-07E**：29 项债 O 逐项表（处理/不做+理由）、消息双份裁定、ws/src 26 包映射、空目录清理。
2. **R5-01**：以 44cfd73e 为实载身份跑全链回归（06 七类方案与全部合法组合），全分母与退净。
3. R4-06 评估中的 BLD-T02/03/07/11 负控包与 R4-07E 一并补。
