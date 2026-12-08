# T-20261208-53 独立 L1 复核报告

- 复核单元：`T-20261208-53` Stage A 2.4 m 转向位置对照三跑（诊断）
- 会话：L1 独立复核（2026-12-08，只读，非施工者）
- 复核者：独立 L1 复核者（Qoder；未参与本卡施工）
- 被审提交：`9202a3b2159455c5e3e814818d43b5bcaa622d97`（"diag(T-20261208-53): 2.4m 转向位置三跑……"，2026-12-08 22:11:12 +0800）；父提交 `efbedaccfc7a00f70223848f206f42522b70d682`（T-52 三轮 L1 PASS 归档）；补充提交 `e849c30c6bd880ddadb53ae841918e4c19a70115`（仅 3 个 `run24_*/roslogs/code_ref.txt`，+21 行）
- 复核对象：`scripts/verify/lio_t53_shift_diag.sh`、`lio_t53_shift_compare.py`；`evidence_lio_turnwindow/shift24/`（README、`run24_{1,2,3}/`、compare.json）；`R5-01_RESULT_MATRIX.md` §13
- 仓态：`main` 未 push；工作区未暂存 = `evidence_scan_obs/run8_diag/scan.log`（本卡外，与开工快照一致）；本报告为本轮唯一仓内写入（新建）
- 临时目录：`/tmp/l1_t53/`（`independent.py` 自产 GT/LIO 复算、`recon.py` temp 件重建、`audit/` 重生成件、`compare.json` 重生成件）
- 硬约束：未重跑仿真；未改代码/证据/生产文件；未 `git add/commit/push`；实质命令均 `timeout` 包裹

## 1. 改动面 — **PASS**

- `git diff efbedacc..e849c30c --name-status`：71 文件，全部在卡内——矩阵 §13（M，+16 行，追加式）、`shift24/README.md`+`compare.json`+`run24_{1,2,3}/` 66 件（A）、两脚本（A）。无删除/改名。排除 R5-01 专题目录后仅剩 `scripts/verify/lio_t53_shift_{diag.sh,compare.py}`。
- 无生产/vendored 改动：`git diff efbedacc..e849c30c --name-only` 对 `launch|yaml|urdf|xacro|vendor|faster_lio|subprojects|workspaces` 仅命中证据数据文件 `faster_lio_state.jsonl`（数据输出，非代码）；`subprojects/.../m2_smoke.sh` 等工作树与源件 sha 均未变。
- `run8_diag/scan.log` 未提交：`git log efbedacc..e849c30c -- '*run8_diag*'` 零命中；仍为工作区未暂存。
- `run24_*/roslogs/` 非忽略路径：`git check-ignore -v` 对 12 个 roslogs 文件 exit=1（无规则命中）；`git ls-tree -r HEAD` 12/12 跟踪；`data_sha256.txt` 与实物 sha 逐一相符（gazebo/mapping/console 9/9）。
- HEAD 自包含：从 HEAD 内数据离线重生成 `turn_frames.json/csv` 6/6 与 `compare.json` 1/1 逐字节一致（§4），无外部依赖缺失。

## 2. 单变量与工装 — **PASS**

- 断言成立：`lio_t53_shift_diag.sh` 对 stageA 串 `S['odom'].pose.pose.position.x - sx >= 4.85` 断言 `count==1`（否则 SystemExit）后替换为 `>= 2.4`；源件 stageC 另一处为 `S['o'].pose.pose.position.x - sx >= 4.85`（`m2_smoke.sh` L631），未被触碰。
- 源件与 temp sha 复算（按脚本同一变换重建）：源 `m2_smoke/m2_gazebo/m2_mapping = 590427f5/7c1e4211/857075f8` 与 console 首部及 `code_ref.txt` `source_*` 一致；temp gazebo `3d7e53cc…`（三跑同）、mapping `51f7e9bf…/824fd6b3…/62fc94fb…`（仅 dump 路径不同）、smoke `fed0ac45…`（三跑同）均**逐字节复现**。temp smoke vs 源共 5 hunk：SIM_PKG 固定行 + 4 条 roslaunch 临时路径（stageA 2 条生效、stageC 2 条惰性，仅跑 stageA），轨迹触发改动仅 stageA `4.85→2.4` 一处；stageC 触发值原样。diff sha（`dc930e41/c92a67ee/a67b2410`）因 GNU diff 头含 mtime 不可离线复现（脚本语义 diff 已由重建覆盖，非阻断）。
- 配置一致：三跑 `meta.json` 限幅 `lin/ang=1.0/1.0`、`extrinsic_est_en=false`；`gazeboA.log` L23 均打印 `[lite3_planar_drive] loaded: … lin_accel_limit=1.000 ang_accel_limit=1.000`；代际 `4806aadd…` install 前缀（console L11–15），该代际 `identity.json` sha256=`7527e1e1…8aeeb` 且 `install.ready.json` 的 `identity_sha256` 同值（磁盘核对）。`phase_log` 三跑 out=0.5 m/s、turn=0.6 rad/s、back=0.5 m/s；GT 实际转角 176.20/178.37/176.93°（B 组 180.63/177.66/178.61°），指令同为 +180°。
- `code_ref.txt` 锚点：generator/comparator `commit=9202a3b2 blob=dcb1e43c/c7201286`、analyzer `commit=efbedacc blob=ce9492ce`，`git rev-parse` 逐一相等，与 HEAD 版一致。

## 3. GT 核实 — **PASS**

自产复算（直接读 `gt/imu/cmd.jsonl`，不复用施工代码；onset=GT yaw rate>0.05 rad/s 连续 2 帧，运动起点=cmd `out` 相位墙钟经 imu 映射）：

| 跑 | onset(s) | 转向位置(m) | 转向窗 x 位移(m) | 稳态角速度(°/s) | 0.5 rad/s 上升(s) |
|---|---:|---:|---:|---:|---:|
| run24_1 | 21.561 | 2.4478 | 0.0897 | 33.41 | 0.46 |
| run24_2 | 20.496 | 2.4422 | 0.0918 | 33.41 | 0.46 |
| run24_3 | 22.265 | 2.4478 | 0.0897 | 33.41 | 0.46 |
| B1/B2/B3 | 26.843/27.004/26.141 | 4.8878/4.8896/4.9054 | 0.0884/0.0931/0.0893 | 33.41 | 0.46 |

- 与 README §2 表、`compare.json` 逐值相符（README 取 2.448/2.442/2.448 m、0.090/0.092/0.090 m）；“起始 x=0、应 2.44–2.45 m”成立，4.85 m 组同法复核通过。
- 矩阵 §13 把三跑写作 `2.442/2.448/2.448`（排序列举而非 run 序，B 组却按 run 序）——数值全对，仅排序口径，列非阻断建议。

## 4. 逐帧与对照 — **FAIL（1 项数值）**，其余 PASS

- 重生成逐字节比对：`lio_t52_turn_frames.py`（HEAD=efbedacc 版）对三跑产出 `turn_frames.json/csv` **6/6 与提交件逐字节一致**（CSV 11361/11275/10087 B，CR=0）；`lio_t53_shift_compare.py` 重生成 `compare.json` **逐字节一致**（numpy 1.21.5）。提交件可复现。
- 数值锚点逐值命中：首秒 LIO−gyro **−11.21 / −15.73 / −6.02°**（高精度 −11.2066/−15.7307/−6.0188；B 组 −1.69/−2.83/−2.31°，精确 −1.6868/−2.8327/−2.3075）；首异常帧 **+0.120/+0.085/+0.179 s**（yaw −0.7708/−0.5475/−0.7495、resid −0.5015/−0.3593/−0.3175、effect 372/376/364，norm 0.0337/0.0670/0.0573）；0.10/0.15 m **0.618/0.591/0.473 s**（后者越线 yaw −7.62/−7.39/−4.48°）；gyro−GT **+0.0087/−0.1490/+0.0063°（≤0.15°）**；`lio_loop=17.406/18.260/83.031`、A④ `0.0000/0.0123/0.1035`（console）。README 表内三角顺序（0.120/0.085/0.179 等按 run 序）与正文排序列举均一致。
- 对照与丢帧：B 区间 **[−2.83,−1.69]**、首异常 **[0.145,0.232]**、0.15 m **[0.849,1.467]** 与 `compare.json` 一致；B console `lio_loop=46.160/40.970/53.325`（→“41–53”）、A④ 9.22/8.23/3.39%（→“3.4–9.2%”）成立。丢帧（cloud header 间隔 >0.15 s）**2/25/28** 与 `cloud/meta.json` 一致；三跑首异常帧（21.681/20.581/22.444 s）均不落在任何 gap 窗内；“与亏损无单调关系（丢帧最多的 run24_3 亏损最小）”成立。effect 转前中位 317/321/316、转窗中位 378/379/343（min 330/327/251）、首异常帧 364–376 全部命中；“匹配不饥饿”成立。
- **必须订正（主判据）**：README §0 L14 与 §3 表 L56 写“越线时 yaw …（4.85 m **−3.4..−5.4°**）”“| 0.15 m 时 yaw | **−3.4..−5.4°** |”，已提交 B 组 audit 的 0.15 m 越线帧 yaw_err 实为 **−1.9996/−2.8142/−3.9573°（区间 −2.0..−4.0°）**（B1–B3 `first_pos_015_frame`，dt 0.926/0.849/1.467，norm 0.1623/0.1593/0.1578；独立插值复算 −1.82/−2.79/−3.83，同区间）；含 T52_A（4.85 m，−3.8674°）亦只到 −3.9°。即便按 T-52 已订正前的 raw `qyaw` 口径也只给 −2.59/−3.41/−5.23，仍无 −3.4..−5.4。2.4 m 侧 −4.5..−7.6° 与 audit 完全相符。结论“更大”在正确区间下仍成立（−4.5<−2.0、−7.6<−4.0），但所引 4.85 m 区间属**数值/口径不一致**，按 L1 纪律判 FAIL。
- 精度订正（同批）：README §0/§4 与矩阵 §13 的“放大 **3.6–5.5×**”上界应为 **5.6×**（最大 15.7307/2.8327=5.553，四舍五入 5.6；下界 6.0188/1.6868=3.568→3.6 正确）。结论“三跑全部越出原组区间、显著敏感”不受影响。提交标题中的“5.5”属历史信息，可在订正提交说明中注明，不必改史。

## 5. 边界与措辞 — **PASS**

- 明确“2.4 m 同时改变建图范围/运动历史（effect 转前 ~316 vs ~400）”：§4、§6 均写明；“只证‘敏感’，不定位具体几何因子”“不能把坐标与地图/历史分开、B 也不能据此排除”均在 §0/§4/§6；矩阵 §13 边界行同义。
- A④ 未当稳定门：§0 明写“仅 run1 A④<1% 但 LIO 仍 17 m，A④ 不能当稳定门”；矩阵同。
- S3 0.180 m 继续挂账、M2 未启动、生产 launch/URDF/yaml/插件默认值/外参/判据未改：README §6 与矩阵 §13 边界行齐备。
- 2.4 m 仅诊断：README 首部与 §0/§4/§6、矩阵 §13 均注明“不作验收”。

## 6. 脚本质量 — **PASS（2 条非阻断）**

- `lio_t53_shift_diag.sh`：只对 `/tmp` 副本设限幅（gazebo）/dump（mapping）/触发距离（smoke），`diff -u` 生成 diff 并 `sha256sum` 打印源件+temp+diff；不写生产路径；点云探针输出到证据目录属既定采集；`T53_DRY` 自检分支存在。
- `lio_t53_shift_compare.py`：只读（open 读入 + `--out` 写出）；B 组锚定 `evidence_lio_armB/runB{1,2,3}` 与 `B{1,2,3}/turn_frames.json`，口径与 T-52 一致（`Ry(15°)` 左乘、onset 0.05 连续 2 帧、运动前固定对齐）。
- 非阻断：① 脚本头 usage（L7）仍写 `DIAG_SCRIPT=…/lio_t52_turn_diag.sh`，应为 `lio_t53_shift_diag.sh`（README §5 已正确）；② README §5 “代码/临时件只记 sha，见各 `roslogs/code_ref.txt`”——temp/diff sha 实际在 `console.out` 首部，`code_ref.txt` 只记工具 commit/blob 与源件 sha，建议措辞改为“源件 sha 见 code_ref.txt，temp/diff sha 见 console 首部”。

## 7. 结论

- **总评：FAIL（窄口径，文档数值层）**，绑定被审提交 `9202a3b2` + `e849c30c`。证据/数据/可复现/单变量/边界层均通过；唯 README §0 L14 与 §3 表 L56 的 4.85 m “0.15 m 时 yaw −3.4..−5.4°”与已提交 B 组 audit 不符（应为 **−2.0..−4.0°**），另“3.6–5.5×”上界应为 5.6×。上述两项订正后结论方向（敏感、放大 ≥3.6×、三跑越出原区间、A④ 不作门、边界不变）全部保留，可提交二轮 L1。
- 必须订正（可执行）：
  1. `shift24/README.md` L14：`（4.85 m −3.4..−5.4°）` → `（4.85 m −2.0..−4.0°）`；L56 表行：`| 0.15 m 时 yaw | −3.4..−5.4° |` → `| 0.15 m 时 yaw | −2.0..−4.0° |`（依据：B1–B3 `first_pos_015_frame.yaw_err_deg = −1.9996/−2.8142/−3.9573`，与 2.4 m 同 Ry 口径；“更大”判定不变）。
  2. “放大 3.6–5.5×” → “3.6–5.6×”（README §0/§4、矩阵 §13；精确 3.568–5.553）。
- 非阻断建议：矩阵/README 的 4.85 m “effect 384–400” 系含 T52_A（pre=400）的口径，B1–B3 为 384–399，建议注一句；GT 转向位置 `2.442/2.448/2.448` 可改 run 序或注明排序；脚本头 usage 与 §5 temp-sha 指针见 §6；`compare.json` 内含绝对 run 路径，逐字节复现以同仓库路径为前提（本轮已满足）。
- 自产复算入口：`/tmp/l1_t53/independent.py`（GT/LIO−gyro/放大倍数）、`/tmp/l1_t53/recon.py`（temp 件 sha 重建）、`/tmp/l1_t53/audit/`、`/tmp/l1_t53/compare.json`（重生成件）。