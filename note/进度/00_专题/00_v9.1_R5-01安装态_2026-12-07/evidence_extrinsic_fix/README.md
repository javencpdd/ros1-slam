# T-20261209-13 · 仿真零外参实载修复与安装态基线重跑

> 最新更新时间：2026-12-09。诊断/修复卡：修仿真 launch 的参数实载缺陷，重建代际并重跑一轮安装态基线；
> 不改判据/阈值/生产算法/目录结构，不引入 Super-LIO。只 commit 不 push。

## 0. 一句话

零外参改为 `<rosparam>` 列表后，同一转向工装、同一判据读数：**LIO 后段发散消失**
（回环误差 111.486 m → 0.065 m）、**飞点率 14.63% → 0.01%**、**首秒欠转 1.491° → 0.893°（−40%）**、
残差 0.0467 → 0.0167（−64%）。本跑证据支持**未定义外参是历史"发散/高飞点/大欠转"的主因之一**；
但这是**单跑**，且新旧代际的 faster_lio 源码版本不同（§2 第二变量），未做 2×2 隔离（L1 N1/N2）。
独立 L1 已 PASS，见 `L1_独立复核报告.md`。

## 1. 修复内容（语义不变，只改参数编码）

`m1_mapping.launch` / `m2_mapping.launch` 原用

```xml
<param name="mapping/extrinsic_R" value="[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]"/>
<param name="mapping/extrinsic_T" value="[0.0, 0.0, 0.0]"/>
```

roslaunch `type="auto"`（`roslaunch/loader.py:58-103`）对列表字面量不做 YAML 解析、**原样存字符串**；
faster_lio `nh.param<std::vector<double>>` 读不到 → 回退空 vector → `MatFromArray` 越界读，
外参是进程堆残留的未定义值（T-20261209-12 实证，见 `../evidence_offline_bag/README.md` §0）。
改为 `<rosparam>` YAML 块后参数以列表实载；R=I、T=0 的语义不变，`sim_extrinsic_zero:=false` 行为不变。

`roslaunch --dump-params` 实证（修复后为列表，修复前为引号包裹字符串）：

```
/mapping/extrinsic_R:
- 1.0
- 0.0
...
/mapping/extrinsic_T:
- 0.0
- 0.0
- 0.0
```

## 2. 代际重建

- 构建键 `05314210a484ff6f3117aa43fa6bd8b4e882f241b855afc0b87bbe9578d0c0f6`
  （源码指纹 `7aeddcb5…`；上一代 `b4dec08e…` 的为 `e04775e2…`）。**指纹差异不止两份 launch**：
  还含 faster_lio 源码——run1 代际对应 `d62fc541` 树（日志行号 311/374），新代际含
  `fac42b23`/`ff662d11`/`ec665780`（行号 314/380）。三者默认关/观测增量，静态核对行为路径应为中性
  （T-05 开关默认 false；T-10 只在 probe 区块计数；T-65 默认 `sw=1.0` 为 IEEE 精确恒等），
  但"源码/二进制不同"是客观第二变量（L1 N1/N2）。
- 构建环境：`ros1-slam:noetic-sim-builder`（root、Noetic、Python 3.8.10），
  `docker/build.sh --workspaces-root … --abi x86_64 --environment-sha256 3ea6015f…`（含 `--install`）。
- 指纹与安装物：见 `build_check.txt`（identity `f6c4941c…` 与 `install.ready.identity_sha256` 相等；
  安装的 `m2_mapping.launch` 与仓库源逐字节相同）。

## 3. 安装态基线重跑（同一转向工装）

- 工装：`scripts/verify/lio_turn_bag_run.sh`（T-20261209-04，含 `lio_t57_plane_diag.sh` →
  `m2_smoke.sh stageA`），`GEN=05314210…`、`NAV_INSTALL_PREFIX=<新代际>/install`；仓外工作根
  `/tmp/extroot`（本目录归档读数与原始 bag）。
- 外参实读回执（跑内，`extrinsic_readback.txt`）：`R_type=list, R_size=9, T_type=list, T_size=3`，
  R=I、T=0（文件为手工 `rosparam get` 采样、无参数名/时刻头；mtime 12:23:42Z、与暂存件逐字节一致，
  归属见 L1 N5）。
- 跑次：2026-12-09 12:23:20–12:25:33 UTC，rc=1（仅 A③ FAIL，见下）；`roslogs/` 为冒烟原始日志，
  `roslogs/smoke_marks.txt` 为 stdout 判定行摘录（pass=10/fail=1，L1 N4 已补档）。
- **第二变量（L1 N2）**：run1/run2 除零外参外，faster_lio 源码版本亦不同（§2）；本轮为单跑，
  "唯一变量＝外参"仅指数值配置，源版本增量未隔离。

| 读数 | run1（`b4dec08e…`，外参未定义） | run2（`05314210…`，外参钉死） | 变化 |
| --- | --- | --- | --- |
| 外参实载 | 字符串→空 vector→越界（未定义） | list 9/3，R=I、T=0 | 修复 |
| 闭环 out/turn/back | 全 done | 全 done | — |
| A① 点云 / A② IMU | 9.9 / 200.0 Hz | 10.0 / 200.0 Hz | — |
| **A④ 飞点率** | **14.63%** | **0.01%** | 约 1/1460 |
| **LIO 回环误差** `lio_gt_delta` | **111.486 m**（lio_loop 112.216 / gt 0.730） | **0.065 m**（lio_loop 0.736 / gt 0.672） | 发散消失 |
| A③ 漂移 | 0.730（=gt_drift 0.730） | 0.672（=gt_drift 0.672） | 场景回程非归零 |
| 首秒 under（T-54 口径，onset+1 s） | **1.491°** | **0.893°** | −40.1% |
| Σgn_step | −0.763° | −0.368° | −51.8% |
| mean_effect | 404.2 | 420.4 | +4.0% |
| mean_res_abs | 0.0467 | 0.0167 | −64.2% |
| 首异常帧 | 25.97464 s | 25.44768 s | — |
| mapping 行 / Too few / No Effective | 431 / 0 / 0 | 430 / 0 / 0 | — |

判读：
1. **A③ 在两个跑次都等于 `gt_drift`**（0.672/0.730）——`drift`/`gt_drift` 同取真值源
   `/sim/odom_gt` 与 `/gazebo/model_states`（`m2_smoke.sh:211,280-281`），两值相等是口径使然、非巧合；
   该口径量的是回程未精确归零的场景属性，不是 LIO 误差；LIO 真实回环误差看
   `SMOKE_LIO lio_gt_delta`（run2 0.065 m）。是否调整 A③ 口径属判据改动，本卡不做（L1 N3）。
2. 残余欠转（0.893°，约为转向指令的 3.6%）在干净外参下仍然存在，但比历史读数小一个档；
   T-62 的"deskew 仅 −13.6%"等结论需在新基线上复评（本卡不做）。
3. 结论方向：修复后此跑无发散/低飞点，配合 T-20261209-12 的同二进制敏感度（零外参 1.26° vs
   工厂外参 2.45°），支持外参为主因之一；**不能**单独归因（单跑＋源版本增量，L1 N2）。
   T-50～T-65 的历史绝对读数仍按矩阵 §0 限定使用。

## 3.1 L1 复核与附注

- 独立 L1 报告：`L1_独立复核报告.md`（qoder-L1 独立子会话，只读、从原始件复算；**PASS**，无 blocking）。
- L1 N8（无法从归档件独立复算的读数）：`fly_ratio`（需点云载荷）、`gt_drift` 的 model_states 侧、
  `marks pass/fail`（已补 `roslogs/smoke_marks.txt`）、`lio_loop` 精确值（smoke 的 lio_hist 起止点在 cmd
  边界之外，只复算到 0.720）、`package_sources_sha256`（未重放 build plan）。上述均以 run 内落盘原件
  与暂存件逐字节一致为佐证。
- L1 N9：`analysis/update_analysis.json` 的 `run` 字段写 `/tmp/extrinsic_fix/run2_analysis`（指向 run2
  capture/probe 的软链目录），与 `meta.json` 的 `/tmp/extroot/...` 属暂存路径命名差异，不影响读数。

## 4. 对历史结论的影响

`R5-01_RESULT_MATRIX.md` 已加 §0「证据限定：仿真外参实载未定义」，§6/§7/§9–§25 标题带标记；
历史读数与判定未改。本卡修复消除该缺陷对**后续**跑次的影响，不追溯重算历史值。

## 5. 残留

- 节点侧外参尺寸校验（属第三方 `faster_lio` 改动）：需 `note/04` 第十例外登记与作用域扩充，
  未获批准前不做（任务卡条件项）。
- 本卡只重跑一轮基线（单跑），不做 3+3；A/B 晋级仍须按判据另行安排。

## 6. 复现

```bash
# 重建（宿主）
docker run --rm -v "$PWD":/opt/ros1-slam -w /opt/ros1-slam ros1-slam:noetic-sim-builder \
  bash -lc 'bash docker/build.sh --workspaces-root /opt/ros1-slam/workspaces \
    --abi x86_64 --environment-sha256 3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86'
# 基线（容器内；输出落仓外 /tmp/extroot）
export ROS_MASTER_URI=http://127.0.0.1:11313
T58_ROOT=/tmp/extroot GEN=05314210… RUN_NAME=run2 bash scripts/verify/lio_turn_bag_run.sh
# T-54 口径分析：run 目录需含 update_probe.jsonl + odom/gt/imu/cmd.jsonl（本目录 capture/）
python3 scripts/verify/lio_t54_update_analysis.py --run <run_dir> --out <run_dir>/analysis
```

## 7. 目录

```
README.md                 本文件
build_check.txt           新代际 identity/install.ready/安装 launch/lib 指纹 + 构建口令
extrinsic_readback.txt    跑内外参实读（list 9/3）
run_summary.json          基线读数与 run1 对照
meta.json / run.rc        跑次元信息与返回码
update_probe.jsonl        T-54 更新探针（430 帧）
faster_lio_state.jsonl    卡 B 状态 dump
capture/                  odom/gt/imu/cmd/cloud_time jsonl
analysis/                 T-54 口径 update_analysis.json + update_turn.csv
roslogs/                  mappingA/stageA/gazeboA/exitbase/exitclean/pcd sha
turn_raw.bag              原始转向 bag（72 MB，复放用）
```