# T-20261209-05 · 修复 A（valid_corr 拒绝清选择位）默认关闭 · A/B 诊断

- 卡：`.ai/tasks/T-20261209-05.md`｜负责人 `qoder`｜代次 1｜基线 `fafbba54`
- 授权：主理人 2026-12-09 批准“A 默认关闭开关＋三跑”
- 性质：第三方行为例外第 7 例——`debug/valid_corr_clear_en=false` 默认关；true 时 `valid_corr` 失败即清 `point_selected_surf_`；不改阈值/预测/更新/其他匹配语义
- 代际：`a8a8e75b69f3f68d4e02f1dd9aba5a8e51f0e91c593b4a2366aec6f025eee0e5`（identity `ac5f6cf0…`、`libfaster_lio.so` `fc5b5112…`）
- 跑次：A/B 交替各三跑（A=关、B=开），原 4.85 m Stage A

## 0. 结论

**修复 A 机制生效，但不是修复：首秒负航向未减小，整段反而更差；默认关保留，不进入 Stage A 晋级。**

- 机械生效：B 组 `gp.fix_a=1`，`stale` 由 A 组 600/669/629 降至 **131/104/57**，`cleared` 515–569；effect 397.7→331.2（−66.6，约 −17%）。
- 首秒 Σd_yaw：A −2.019/−1.357/−2.105（均值 **−1.827**）→ B −2.340/−2.015/−3.435（均值 **−2.597**）；**按配对 3/3 更负**（B1<A1、B2<A2、B3<A3）；B2 −2.015 仍落在 A 区间内，但均值与配对方向一致，不是改善。
- 首秒 Σgn_step：A −1.014 → B −0.977（几乎不变），而 Σd 更负 ⇒ 被清掉的陈旧对应并未承担首秒负修正的主量，几何偏置仍在。
- 匹配质量：残差绝对均值 **0.0519→0.0715（+38%）**；effect −17%；整段 `lio_loop` 44.99→**60.60 m**、飞点率 6.9%→**11.4%**；三对逐跑 B 的回环、飞点均更差。
- `stale` 未清到 0（57–131）：上游 `std::vector<bool>` 在 `par_unseq` 下按位写竞争，清位写可能丢失；此为上游竞争残留，不是开关未生效（`fix_a=1`、cleared>0 已证）。

**判定：修复 A 单独不足以修复转向负航向，且因减少约 17% 匹配而恶化整段轨迹；符合“只见匹配减少/更差”分支。默认 false 保留；下一步转有效对应几何（B：地图滞后/法向/鲁棒权重），须另行裁定。**

## 1. 观测扩展与开关（第七例外）

- 参数：`debug/valid_corr_clear_en=false`（默认）；true 时在 `ObsModel` 的 `valid_corr` 失败分支置 `point_selected_surf_[i]=false` 并记 `cleared_flag_`。
- `gp` 增 `fix_a`（0/1）与 `cleared` 计数；其余门控分解同 T-58。
- 代码：`.h` +3、`.cc` +14/−1；默认路径行为不变。sha256 与代际见 `note/04_配置改动diff.md` 第七例外。
- 开关只经 `/tmp` mapping 副本根级 `<param>` 注入，生产 launch/yaml 未改。

## 2. 两轮尝试（必须披露）

- **attempt1（无效，保留）**：注入 `value="1"`，roslaunch 定型为 int，节点 `param<bool>` 读取失败回退 false——B 组 `fix_global=1` 但 `gp.fix_a=0`、`stale` 仍在 600 量级。该轮只证明布尔注入坑，不作为 A/B 证据；六跑原件压缩为 `attempt1_bool_typing/attempt1_raw.tar.gz`（13 MB），驱动日志/汇总同目录。
- **attempt2（有效）**：注入 `value="true"/"false"`；六跑 `fix_global` 与 `gp.fix_a` 逐跑一致（A=0，B=1）。下表均为 attempt2。

## 3. 六跑读数（A=关 B=开，交替）

| 跑 | fix | 首秒 Σd_yaw | Σgn_step | effect | res_abs | stale | cleared | lio_loop | fly | A③ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 | 0 | −2.019 | −1.269 | 394.1 | 0.0634 | 600 | 0 | 20.083 | 0.0036 | 0.573 FAIL |
| B1 | 1 | −2.340 | −1.008 | 327.5 | 0.0735 | 131 | 546 | 31.938 | 0.0852 | 0.703 FAIL |
| A2 | 0 | −1.357 | −0.466 | 399.1 | 0.0507 | 669 | 0 | 78.583 | 0.1143 | 0.658 FAIL |
| B2 | 1 | −2.015 | −0.738 | 340.8 | 0.0607 | 104 | 515 | 88.088 | 0.1343 | 0.521 FAIL |
| A3 | 0 | −2.105 | −1.308 | 400.0 | 0.0416 | 629 | 0 | 36.301 | 0.0881 | 0.812 FAIL |
| B3 | 1 | −3.435 | −1.185 | 325.2 | 0.0803 | 57 | 569 | 61.785 | 0.1219 | 0.531 FAIL |

分组（均值）：Σd A **−1.827**（−2.105…−1.357）/ B **−2.597**（−3.435…−2.015）；Σgn A −1.014 / B −0.977；effect 397.7 / 331.2；res 0.0519 / 0.0715；`lio_loop` 45.0 / 60.6 m；fly 6.9% / 11.4%。

## 4. 判定细节

- **是否超过 A 组波动**：B 的 Σd 按配对 3/3 更负（B2 −2.015 仍在 A 区间内），均值 −2.597 vs −1.827；不成立改善；B 的 effect 三跑全部低于 A；`lio_loop` 与飞点三对逐跑均更差。
- **是否仅匹配减少**：不只是数量——残差 +38%，整段回环/飞点同向恶化；清除陈旧点没有换回更干净的几何，反而少了 17% 约束。
- **与 T-58 一致**：首秒有效对应自身 −1.705°（43%），清掉陈旧点（T-58 −2.060°/52% 的按帧求和口径）后总 Σd 未降，说明首秒亏损不能由陈旧点单独解释；A③ 六跑均 FAIL，A④ 仅 A1 PASS、其余五跑 FAIL（A④ 不作稳定门）。
- **A④ 不作稳定门**；本卡不启动 fix-on 的 Stage A 三轮（未满足“可重复改善”前提），M2 未启动。

## 5. 边界与下一步

- 生产默认 `valid_corr_clear_en=false`；launch/world/阈值/判据/安装代际未改；开关仅 `/tmp`。
- 下一步（须裁定）：有效对应几何（B）——地图滞后/对应时间基线、法向估计或鲁棒权重，每项单变量、默认关闭先行；本卡不再改行为。
- S3 直行 0.180 m 挂账；M2 未启动；只 commit 不 push。

## 6. 文件

- `{A1,B1,A2,B2,A3,B3}/`：`update_probe.jsonl`、`analysis/`、`faster_lio_state.jsonl`、`cloud/`、`roslogs/`（gazebo/mapping/stageA + sha）、`console.out`、`params.txt`、`fix_param.txt`、`run.rc`
- `ab_summary.json`、`ab_driver.out/rc`、`build_t59.log/rc`、`identity.json`、`install.ready.json`、`generation_identity.txt`、`libfaster_lio.sha256`
- `attempt1_bool_typing/`（无效轮压缩原件 + 驱动日志/汇总）
- 工装：`scripts/verify/lio_t59_fix_diag.sh`、`lio_t59_fix_run.sh`、`lio_t59_fix_ab.sh`、`lio_t59_fix_summary.py`；沿用 `lio_t54_update_analysis.py`