# T-20261208-54 独立 L1 复核报告

- 复核单元：`T-20261208-54` Faster-LIO 更新前/后观测扩展（第四例外，默认关闭）与 4.85 m 复现
- 会话：L1 独立复核（2026-12-08 23:07 起 CST，只读，非施工者）
- 复核者：独立 L1 复核者（Qoder；未参与本卡施工）
- 被审提交：`f5af07c083ae52950c8cfc49713dd5c025f8ccb7`（"diag(T-20261208-54): 默认关闭的更新前/后观测（第四例外）——直接证实转向亏损来自测量更新而非预测"，2026-12-08 23:06:03 +0800）；父提交 `09585d889d1b4aed0835b90de695b7445f0d9598`
- 被审件锚点（提交内 blob）：README `7526a94b7cb15ee2849085073383d98c2cbc76f5`；矩阵 §14 `c1614c57644b6f3f6543502b2c1b477ed2a6889d`；note/04 `2118c61dadb8c1337485edcd2b1474a0d908e7de`；`.h`/`.cc` 改后 blob `9d39b938`/`22fb6d72`；脚本 `84f4219e`（diag）/`57a1ff87`（analysis）
- 仓态：`main` 未 push。工作区未暂存 = `evidence_scan_obs/run8_diag/scan.log`（卡外，与开工快照一致）、`evidence_update_probe/README.md` 与 `R5-01_RESULT_MATRIX.md`（**提交后修改、未提交**，mtime 23:06:53/59；不在被审提交内，本报告不将其视为交付件，见 §6.4/§8-N6）。本报告为本轮唯一仓内写入（新建）
- 临时目录：`/tmp/l1_t54/`（`recompute.py`、`replay_variants.py`、`analysis/` 重生成件、`recon/` 临时件重建）
- 硬约束：未重跑仿真；未重建代际；未改代码/证据/生产文件；未 `git add/commit/push`；实质命令均 `timeout` 包裹

## 0. 总评 — **FAIL（窄口径）**

- **成立**：改动面、note/04 登记、代际 identity/build_key/lib、构建 rc=0、跑次证据链（441 扫描、启动行、console/roslogs sha、分析逐字节可复现）、"更新是起点、预测/IMU 无责"证据链、默认关闭/生产行为不变、A④ 不作门/S3 挂账/M2 未启动。
- **不成立**：提交版 README §0/§4 与矩阵 §14 把"快照时间基线"写成**结论性归因**（"三个外部事实共同指向""决定的修复对象""候选收敛为"），与自引证据（T-52 已判固定时间偏移不成立、2.4 m 同转速放大）及本卡可复现的斜率检验矛盾——时间基线只能是**两候选之一**（见 §6，主判据 FAIL）。
- 另有 3 处数值（IMU 14–23、末端 2–5 ms、effect 234–416）、1 处复演口径、1 处 probe JSONL 偏航字段单位错误（×57.3）需订正（§5/§8）。
- 按 L1 纪律判 **FAIL**；6 条订正提交后（新 commit + 新锚点）可走增量窄口径复核并收口。

## 1. 改动面 — **PASS**

- `git diff 09585d88..f5af07c0 --name-status`：35 文件，全部在卡内与预期内——vendored 两文件（M）、`note/04`（M，+1 行第四例外）、矩阵 §14（M，+14 行追加）、`scripts/verify/lio_t54_update_{diag.sh,analysis.py}`（A）、`evidence_update_probe/{README,build.log,build.rc,generation_identity.txt,identity.json,install.ready.json,libfaster_lio.sha256}`（A）、`t54_4p85/run1/` 全部产物（A）。无删除/改名。
- `--numstat`：`.h` 7/0、`.cc` 53/0，**纯新增 60 行、0 删除**；note/04 +1、矩阵 +14，其余为证据。无其他算法/阈值/launch/判据/外参改动。
- 默认关闭成立：`.h` 内 `update_probe_en_=false`；`.cc` 内 `nh.param<bool>("debug/update_probe_en", update_probe_en_, false)`；仅 `update_probe_en_` 为真才 `open` 与 `DumpUpdateProbe`。
- 生产 yaml/launch 不含 `update_probe_en`：全仓 grep 仅命中 vendored 源、note/04、README/矩阵、diag 脚本与 mappingA.log 启动行；`navigation/**` 与 `subprojects/**` 的 `*.yaml/*.launch` 零命中。
- `run8_diag/scan.log` 未提交：不在 name-status；仍为工作区未暂存。
- 复现的 /tmp launch 注入仅 4 个参数（`debug/state_dump_en/path`、`debug/update_probe_en/path`）+ 按脚本限幅，生产 launch 源件未被写（§4）。

## 2. note/04 第四例外与代际 identity — **PASS**

- 改前/改后 sha 与实物逐字节一致：`git show 09585d88:<.h>`=`008a47ba…c6b7`、提交版=`9d39b938…2191`；`.cc` 改前=`f7fa5c25…2afd`、改后=`22fb6d72…a086`——与 note/04 第四例外行逐一相等；且等于第三例外"改后"值（第三→第四沿革一致）。"仅新增 60 行、0 删除"属实（7+53）。
- `install.ready.json`：`identity_sha256=d31602bc9cec…0e1a`；`identity.json` 实物 sha256 同值（byte-identical 于代际盘 `workspaces/navigation/x86_sim/x86_64/59a89280…/identity.json`，diff 为空）。`generation_identity.txt`=`d31602bc… 42e35f97…`，后者=`install.ready.setup_sha256`。
- `build_key` 自产复算：取 `identity.generation` 去掉 `build_key` 的 `json.dumps(sort_keys=True)` → sha256=`59a89280aa6c…b9ef`，与记录值、install 前缀一致。
- `libfaster_lio.so` 实物存在且 sha256=`0012285571ae…ae40`=`libfaster_lio.sha256`。环境 sha `3ea6015f…`、builder/profiles 与 4806aadd 代际相等（identity 对照）。
- 与 4806aadd 对比（faster_lio 侧）：4806aadd 库 `d30bb0e0…` 无 `update-probe` 字符串；本代际库含 4 条 probe 字符串；git 史 `a004b613..f5af07c0` 对 faster_lio 仅本提交一处改动 ⇒ "faster_lio 仅多本观测"成立（代际级括注见 §8-N1）。

## 3. 构建与默认路径 — **PASS**

- `build.rc`=`rc=0`；`build.log`（5547 行）含 `Building CXX object faster_lio/src/CMakeFiles/faster_lio.dir/laser_mapping.cc.o` → `Built target faster_lio`；其余 error 级文本仅为 hdl_localization 的 format-security 警告，不影响 rc。
- 探针启动行在 `run1/roslogs/mappingA.log` L1–L2：`[state-dump] enabled -> …`、`[update-probe] enabled -> …/update_probe.jsonl`；`lidar_type 4`、C16 回执、`In num` 行 441 条与 probe 441 条一一对应。
- 默认路径行为：`update_probe_en_` 假时不开文件、不调 `DumpUpdateProbe`、不写盘；唯一无条件新增为 `state_ikfom state_pre = kf_.get_x();`（纯状态拷贝、无赋值/副作用；非阻断 N2）。生产 yaml/launch 未含开关，默认不写盘成立。

## 4. 跑测与自产复算 — **PASS**

- **分析逐字节可复现**：以提交内 `scripts/verify/lio_t54_update_analysis.py`（blob `57a1ff87`）对提交内 `run1` 重生成到 `/tmp/l1_t54/analysis`，`update_analysis.json` 与 `update_turn.csv` 与提交件 **diff 为空**（numpy 1.21.5）。
- 跑次结构：probe 441 条（seq 0–440，stamp 3.1407–47.1345）、odom 441 条且 stamp 与 probe **逐条相等（max|Δ|=0.000000）**、state dump 441 条、mapping log `In num` 441 条；cloud 468 帧（多出 27 帧为 LIO 启动前）。
- 工装单变量与 /tmp 件逐字节重建：生产源件 sha=`7c1e4211/857075f8/590427f5`（与本仓 `subprojects/.../lite3_gazebo_sim` 实物相等，与 console 首部 source 行相等）；按 `lio_t54_update_diag.sh` 同一变换重建 temp 件 → gazebo `3d7e53cc…`、mapping `5fd2ae62…`、smoke `79729656…`，与 `console.out` 记录**逐字节相等**（mapping 注入仅 4 个 param）。点云探针按脚本起于 `/tmp` 外路径，pid 56865/56885 与 kill 清单一致。
- 证据自洽：`roslogs/data_sha256.txt` 3/3 与实物 sha 相符；console `SMOKE_LIO lio_loop=53.556 m gt_loop=0.874 lio_gt_delta=52.682`、`A③ 0.874 FAIL`、`A④ 0.0881 FAIL`、`SUMMARY pass=9 fail=2`。probe 首异常帧 effect/res_n 与 mapping log 同帧 `downsamp 484 effect num : 406` 一致。
- 时间基线事实核：cloud `t_max` 0.0709–0.1000 s（中位 0.0820，468/468 time 非零），probe stamp 与最近的 `end_calc=hdr+t_max` 差中位 0.000 ms、最大 5.42 ms（441/441）⇒ `lidar_end_time_=header+t_max` 属实；代码分支与 README 描述一致（但 "time=0 回退 0.1 s" 有误，见 §6.3）。

## 5. 数值锚点逐项 — **FAIL（3 处数值 + 1 处口径）**

| 锚点 | 提交版 | 自产复算 | 判定 |
|---|---|---|---|
| 零点 | 26.317 | 26.317（cmd 26.240） | PASS |
| 首个 post 异常 | 26.545；pre −0.359 / post −0.641 / d_yaw −0.282 / effect 406 / 残差绝对均值 0.049 | 26.54542 / −0.35913 / −0.64090 / −0.28177 / 406 / 0.04939 | PASS |
| onset..+1 | Σd_yaw −2.92°（10 帧） | −2.920（n=10；mean effect 400.4→400；mean res_abs 0.0503→0.050） | PASS |
| 26.36–26.76 五帧 | −2.26° | 26.3557–26.756 五帧 −2.2579（逐帧全负） | PASS |
| +1..+3 | −1.81°；pre −3.69 / post −3.78；effect 299 | −1.812；−3.691/−3.782；299.2 | PASS |
| baseline | pre +0.236/MAD 0.240；post +0.268/0.237 | 同值 | PASS |
| gyro−GT | 首秒 −0.227；cmd→onset −0.01；+1..+3 −0.09 | −0.227 / −0.010 / −0.093（T-53 同法 trapz body yaw rate） | PASS |
| 复演差 | −0.02..−0.22°/扫描（§3 L41）/ ≤0.22°/扫描（§0 L11、矩阵 L241） | 仅"转窗首秒 + 样本间积分（丢两端 ≤5 ms 边界段）"得 −0.215..−0.016；全窗（含边界、逐样本指数映射）为 −0.008..+0.058（转窗 +0.008..+0.024）；样本间口径全跑 −0.277..+0.048 | **口径订正 C5** |
| 每扫描 IMU 样本 | 14–23（转窗 18–23） | imu.jsonl 窗口 **(prev,cur]：15–25**（中位 20）；转窗 26.317–28.317 **18–23 正确**；mapping log `v_imu.size` 16–26（初始化帧 12）、均值 **20.99≈21** | **数值订正 C2** |
| 末端距扫描结束 | 2–5 ms | **0.035–4.995 ms**（中位 2.61；转窗首秒 1.74–4.50；内部 IMU 最大间隙 6.0 ms 一处，13.95 s） | **数值订正 C3** |
| 每扫描 effect | 234–416（§2 L32） | 全程 **69–441**（首帧初始化 69）；t≥10 s 187–441；转窗 294–415；转前中位 389 | **数值订正 C4** |
| probe 条数/启动行 | 441、有启动行 | 441；mappingA.log L2 有 | PASS |
| cloud t_max | 0.071–0.100 s | 0.0709–0.1000（中位 0.0820） | PASS |
| 残差绝对均值 | ~0.05 m | 全跑中位 0.0472（首秒 0.0503；residuals_ 含未匹配点零值，口径为降采样点均值） | PASS（旁注） |

## 6. 结论边界与引用 — **FAIL（主判据）**

1. **"更新是起点、预测/IMU 无责"证据链成立**：逐扫描 `d_yaw=post−pre` 为负且累积；`pre` 与全窗 IMU 复演差 ≤0.058°/扫描（"滤波器相同积分"成立）；首帧 pre_err −0.359 由前一帧 post_err −0.341 + 复演 −0.02 继承；gyro−GT 首秒仅 −0.227°（对比更新侧 −2.92°）。该主干 PASS。
2. **时间基线被写成结论（不成立）**：提交版 README §0 L15"三个外部事实共同指向扫描时间基线"、§4 L46"修复对象：…时间基线"、矩阵 L242"候选收敛为扫描时间基线"，而：
   - T-52 已判"**固定时间基线偏移解释也不成立**"（`time` 全 0、deskew 关的 `2d8b2700` 对照同样首秒 −3.04/−2.69°，且 0.3 vs 0.6 rad/s 相近）——全零 time 时 `lidar_mean_scantime_=0.0`（laser_mapping.h:147），`SyncPackages` 走 else 分支得 `end=header`、无时间偏移、无 deskew，亏损照旧 ⇒ 时间基线非必要因；
   - 2.4 m 放大 3.6–5.6× 发生在**同一 0.6 rad/s 转速**下——与固定时间偏移的速率比例预测矛盾，属地图/几何（T-53 已注明不能与运动历史分离），提交版把它列为时间基线支持证据系**反向引用**；
   - 自产斜率检验（提交内 probe 数据，26.317–31.9 s，n=56）：`d_yaw ~ 扫描内转角` **slope=+0.104、截距 −0.531°、corr=+0.25**（steady 27–31.9 s：slope +0.141、截距 −0.646、corr 0.12；turn_frames 子集 sweep>2：slope +0.073、截距 −0.368、corr 0.09）。纯 0.08–0.1 s/0.1 s 扫描偏移应给出 |slope|≈0.8–1 且负相关；实测近乎率无关的负截距 ⇒ §0 ③"云落后状态 ~2.7°/扫描"与实测每扫描 −0.1..−0.9° 不符。
   - 结论边界应为：更新层为起点（成立）；**匹配内部至少两候选**——(a) 时间基线/deskew、(b) 扫描-地图对应/几何，需 `/tmp` 单变量 A/B 分离；§6 L77"最有证据的修复候选"是正确口径，§0/§4 须与之对齐。
3. **"time=0 回退 0.1 s"与代码不符**：`lidar_mean_scantime_` 初值 0.0，全零 time 时不更新（0<0 不成立走 else），`end=header`；"回退 0.1 s"仅在某次非零扫描已把均值抬到 ~0.1 的混合序列成立。§4 L47 该括注须改。
4. **工作区未提交改动**：`evidence_update_probe/README.md`、矩阵 §14 于提交后 23:06:53/59 被改为"两候选 + 斜率检验"版本（未提交，blob `0a3a5b04`/`694c0a97`），内容与本节订正方向重合且其斜率读数可复现（见上）；但不在被审提交内、无锚点，不能作为 f5af07c0 的交付依据，也不改变本轮 FAIL 判定。
5. **"须先核准/未实施"成立**：§4 L48"属第三方行为变更，须先核准"、矩阵"未核准前不改行为"；`snapshot_scan` 全仓零实现。deskew 开/关引用（`2d8b2700` 天然对照）本身恰当，但需注明"非严格单变量"并撤销其与时间基线的绑定（§8-N3）。

## 7. 纪律边界 — **PASS**

- 观测默认关、生产 yaml/launch/外参/判据未改；本跑仅在 `/tmp` 副本开启（已逐字节重建核验）；A④ 仅 smoke、未当稳定门；S3 0.180 m 挂账、M2 未启动、单跑复现定位由 T-52/T-53 承担跨跑一致性（README §6、矩阵 §14 边界行齐备）；`run8_diag/scan.log` 未动。

## 8. 必须订正清单（逐条可执行）

**阻断收口（6 条）**

- **C1 归因边界**：README §0 L15、§4 L46–47 与矩阵 §14 L242 重写为"更新层为起点（已证）；匹配内部偏差源未分离，至少两候选 (a) 扫描时间基线/deskew（快照 vs header+t_max；deskew 按合成 offset 旋转）与 (b) 扫描-地图对应/几何（2.4 m 同转速放大、地图范围/历史调制）"，删除"三个外部事实共同指向/修复对象=时间基线/候选收敛为"；写入斜率检验读数（slope +0.10、截距 −0.53°/扫描、corr 0.25；steady corr 0.12）与 T-52"固定时间偏移不成立"的引用；保留"须先核准、未实施"。
- **C2 IMU 样本数**：README §0 L13、§3 L41、矩阵 L241"14–23"→"**15–25（转窗 18–23；mapping 日志 v_imu 16–26、均值 21）**"。
- **C3 末端距**：同三处"末端距扫描结束 2–5 ms"→"**≤5 ms（0.035–4.995 ms，中位 ~2.6 ms）**"。
- **C4 effect 区间**：README §2 L32"每扫描 effect 234–416"→"**effect 69–441（首帧初始化 69；t≥10 s 187–441；转窗 294–415）**"。
- **C5 复演口径**：README §0 L11/§3 L41、矩阵 L241 的"≤0.22°/扫描 / −0.02..−0.22°"须注明窗口与积分口径，或改引全窗值"**−0.008..+0.058°/扫描（转窗 +0.008..+0.024）**"；样本间口径全跑为 −0.277..+0.048，不得写作全程区间。
- **C6 probe 偏航字段**：JSONL `pre_yaw_deg/post_yaw_deg/d_yaw_deg` 实为 ZYX euler（camera_init）再乘 180/π，即**真值 ×57.3**（`SO3ToEuler` 已乘 57.3 得"度"），且未作 Ry(15°) 对齐、不可与 GT 直比（RAW 首异常帧 d_yaw=−15.54° vs 分析 −0.282°）。订正：README §1 L20 与矩阵 L238/L243 注明"该三字段仅原始记录、×57.3、未对齐，权威 d_yaw 取 analysis 的 q 基复算"；代码修正（÷57.3）与重登记 note/04/重建建议并入下一卡，不阻断本卡证据链。

**非阻断（6 条）**

- **N1** "与 4806aadd 相比只多本观测"限定到 faster_lio 侧：两代际 `libfaster_lio.so` 仅差观测属实，但代际间 sim 插件库不同（`65f8b6a8`→`31baac83`，含路径/重建因素）。
- **N2** 默认路径非"零 compute"：`state_ikfom state_pre = kf_.get_x();` 无条件执行（纯拷贝）；可加 `if (update_probe_en_)` 包裹或在 note/04 注明。
- **N3** README §0 L15 ② 补 T-53 原注"不能把坐标与地图/历史分开"；deskew 对照（`2d8b2700`）注明"天然对照、非严格单变量"。
- **N4** `run1/roslogs/` 缺 `code_ref.txt`（生成器/分析器 commit+blob），与 T-52/T-53 惯例不一致；建议补锚 f5af07c0 的 `84f4219e/57a1ff87`。
- **N5** diag 脚本头 usage L7 仍指 `lio_t52_turn_diag.sh`，应为 `lio_t54_update_diag.sh`。
- **N6** 工作区 README/矩阵未提交改动应提交（锚定新 blob 后走增量复核）或回退，避免提交面与工作区长期漂移。

## 9. 复现锚点附录

- 复算：`python3 scripts/verify/lio_t54_update_analysis.py --run <run1> --out /tmp/l1_t54/analysis` → JSON/CSV 与提交件逐字节一致。
- 代际：`identity.json` sha256=`d31602bc…`；`build_key` 复算 `59a89280…`；`libfaster_lio.so` 实物 `00122855…`；`install.ready.json`/`identity.json` 与代际盘文件 diff 为空。
- temp 件重建（按提交脚本同变换）：`3d7e53cc…/5fd2ae62…/79729656…` = console 记录；源件 `7c1e4211…/857075f8…/590427f5…` = 本仓实物。
- 自产统计：IMU 14–23→15–25、末端 2–5→0.035–4.995 ms、effect 234–416→69–441、复演全窗 −0.008..+0.058、slope 检验 +0.104/−0.531（n=56）、gyro−GT −0.227/−0.010/−0.093、effect 首异常 406 与 log 同帧（downsamp 484）。
- 本轮仅新建本报告；未重跑仿真、未重建代际、未改代码/证据/生产文件、未 git 写操作。