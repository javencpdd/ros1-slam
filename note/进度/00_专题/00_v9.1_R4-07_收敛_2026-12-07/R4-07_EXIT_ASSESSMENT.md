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
| 第三方消息双份（CustomMsg/CustomPoint） | **不做+理由（2026-12-07）** | ROS 包消息按包分发：livox 驱动与仿真插件各自包内必须具备同名 msg 才能构建/运行，跨包复用须改造第三方包；内容对齐（blob 相同），按 OPN-05 不改第三方原件，故保留双份、不做合并 |
| `ws/src` 剩余 26 包目标映射 | **已全审（R4-07I 终版）** | 25 包迁入新址、`deeprobotics_local_height_map` 退役；逐包去向见 [`R4-07I_EXIT.md`](../00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/R4-07I_EXIT.md) §2 |
| `ws/src/90_platform` 空目录 | 已清 | 2026-12-07 移除（无文件，不入 git） |
| 旧兼容入口可回退 | 部分 | 目录层面已可回退（git 历史）；启动别名/文档入口未全测 |
| 新代际回归门禁 | NOT_RUN | 未在 44cfd73e 上跑全套 verification/回归矩阵（留 R5-01 全链回归） |
| ARM/真机、部署回滚 | NOT_RUN | 见 R4-06 出口评估；需目标环境 |

## 3. 结论建议

认定 **“R4-07 路径收敛与最终源码重建完成”**：两处历史悬置包完成迁移，活动面旧引用清零，最终源码干净重建与安装/无源码加载复验通过；债 O 29/29 逐项签认（2026-12-07），第三方消息双份按包分发登记“不做+理由”，ws/src 26 包归属矩阵落盘。余留为**受管事项**而非 R4-07 未完成：C 类 8 项变更待单项授权、`T-20261123-01` 形式关闭由 R5-02 执行、BLD-T06 真机/ARM 与 R5 全量回归按各自包执行。R5-01 需以 44cfd73e 为真实运行身份。

## 4. 残余与后继

1. **R4-07E**：29 项债 O 逐项表（处理/不做+理由）、消息双份裁定、ws/src 26 包映射、空目录清理。
2. **R5-01**：以 44cfd73e 为实载身份跑全链回归（06 七类方案与全部合法组合），全分母与退净。
3. R4-06 评估中的 BLD-T02/03/07/11 负控包与 R4-07E 一并补。

## 5. R4-07I 增量终版（2026-12-07）

R4-07I 五片（I-1 驱动、I-2 建图/定位与数据、I-3 SCAN、I-4 库与反例退役、I-5 清空复验）全部收口后，
本评估的遗留项按终版更新：

- 第三方与保留自研包归位 `navigation/vendored|robots|algorithms`，主仓 `ws/src` 物理清空；
- 6 份 `scan_mode` CSV 与 HDL `map.pcd` 归 `data/` 数据面并实测加载；
- 干净检出双目标重建、无源码安装态探针、R5 58/61 与 C4 13/13 复验通过；
- 26 包逐包去向、唯一性与旧入口读数见
  [`R4-07I_EXIT.md`](../00_v9.1_R4-07I_第三方归宿裁决_2026-12-07/R4-07I_EXIT.md)。

R4-07 出口三项判据（29 项已处理、无重复源码、旧入口退出）至此成立；余项（C 类授权、
R5-01 安装态全量矩阵与最终门禁、R5-02/R5-03）按主线继续。
