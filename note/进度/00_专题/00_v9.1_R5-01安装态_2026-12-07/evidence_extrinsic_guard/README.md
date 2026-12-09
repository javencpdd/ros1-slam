# T-20261210-02 · 节点侧外参参数健壮性校验（第三方 faster_lio 改动，L2）

> 最新更新时间：2026-12-10。本卡为第三方源码改动（note/04 **第十例外**，经主理人令）：
> 外参装载处增加类型/长度/有限值校验，非法参数**显式 ERROR 并退出**，不得静默产生未定义外参。
> 不改匹配/预测/滤波/阈值/under 口径；不搬目录。只 commit 不 push。

## 0. 一句话

`mapping/extrinsic_T/R` 非法（字符串/缺项/长度不符/非有限）时，节点现在 `LOG(ERROR)` 并
**rc=1 退出**（`InitROS` 返回 false、online 入口检查）；新增 `mapping/allow_fallback_extrinsic`
（默认 false），仅显式 true 时回退 R=I、T=0 并打 WARNING；启动 INFO 打印外参尺寸与实值。
正反控 5 例全部按预期（含 NaN 也穿透参数服务器、被有限值校验拦下）。

## 1. 改动（仅参数装载/初始化路径）

- `src/laser_mapping.cc`：
  - 新增文件内助手 `ExtrinsicValid(v, n)`（长度 + `std::isfinite`）与 `ExtrinsicToString`；
  - `LoadParams`：`nh.param<std::vector<double>>` 的**返回值**参与判定（读失败＝字符串/缺项），
    长度 T=3/R=9、全有限；非法时 `LOG(ERROR)`，`mapping/allow_fallback_extrinsic=true` 才回退
    R=I、T=0（WARNING），否则 `return false`；合法与回退后均 `LOG(INFO) "[extrinsic] T(3)=[…] R(9)=[…]"`；
  - `InitROS`：`if (!LoadParams(nh)) return false;`（此前忽略返回值）；
  - `LoadParamsFromYAML`：同长度/有限值校验（无回退，非法即 `return false`），并打印实值。
- `app/run_mapping_online.cc`：`InitROS` 失败时 `ROS_ERROR(...); return 1;`（此前忽略返回值继续跑）。
- `include/laser_mapping.h`：**未改**（`InitROS` 本就是 bool）。
- 源码前后 sha256：见 `src_sha.txt`（`.cc` `070d4472…→2082ab74…`、online `e5bae064…→bc3ffbca…`、
  `.h` 不变 `1ba6f6cf…`）。
- 台账：`note/04_配置改动diff.md` **第十例外**（2026-12-10，T-20261210-02）已登记行为、前后 sha、
  build_key/identity/lib 指纹与回滚法。

## 2. 诊断代际

`build_key 8139fc4786570d10d4efddb5f9503113b844ad903e1ef8b68efd0cc72e52eb3b`
（源码指纹 `f71e9228…`，env `3ea6015f…`），builder 镜像 `ros1-slam:noetic-sim-builder` 全量构建
（438 targets、0 error）；`identity.json sha256=39cb9f21…`＝`install.ready.identity_sha256`，
`libfaster_lio.so` `b52e7030…`、`run_mapping_online` `1e4b0001…`。详见 `build_check.txt`。

## 3. 正反控（独立 master:11331，节点单独起，每例 10 s 后抓读数再退净）

| 控 | 参数形态 | 期望 | 实读 | 判定 |
| --- | --- | --- | --- | --- |
| pos | 正确列表（R=I 9 项、T=0 3 项） | 启动并打印实值 | `[extrinsic] T(3)=[0, 0, 0] R(9)=[1, 0, 0, 0, 1, 0, 0, 0, 1]`；节点存活；0 条 `[ mapping ]` | **PASS** |
| neg_string | 旧写法 `<param value="[…]">`（字符串） | ERROR 并退出 | `get_T=0 get_R=0 T_size=0 R_size=0` → ERROR「拒绝启动」；`process has died … exit code 1`；节点不在 rosnode list；0 条 `[ mapping ]` | **PASS** |
| neg_len | T 只有 2 项 | ERROR 并退出 | `get_T=1 get_R=1 T_size=2 R_size=9` → ERROR；exit code 1；无节点；0 条 `[ mapping ]` | **PASS** |
| neg_nan | T 含 `.nan`（可穿透参数服务器） | ERROR 并退出 | `T_size=3 R_size=9` 但 ERROR（有限值校验命中）；exit code 1；无节点；0 条 `[ mapping ]` | **PASS** |
| fallback | 字符串 + `mapping/allow_fallback_extrinsic=true` | WARNING 回退 R=I/T=0 并启动 | ERROR → WARNING「回退 R=I、T=0」→ INFO `T(3)/R(9)`；节点存活 | **PASS** |

- 日志：`controls/<ctl>.log`（roslaunch 原始输出）与 `<ctl>.summary.txt`（读数摘录）。
- 负控的「不进入匹配循环」由「进程在初始化即退出 + 无 `[ mapping ]` + rosnode list 无该节点」三点共同证明。
- launch 变体为 `/tmp` 派生件（按 P-302 不把 `.launch` 复制进 note）：pos＝仓库 `m2_mapping.launch`；
  neg_string＝把 `<rosparam>` 块换回旧 `<param value="[…]">`；neg_len＝`mapping/extrinsic_T: [0.0, 0.0]`；
  neg_nan＝`mapping/extrinsic_T: [.nan, 0.0, 0.0]`；fallback＝neg_string 加
  `<param name="mapping/allow_fallback_extrinsic" value="true"/>`。
- L1 附注（N1/N2/N3）：N1 负控 `<ctl>.summary.txt` 的「died」栏在原生成时空（采数竞态），
  已按原始 `.log` 补扫追加「died/exit」行；N2 pos/fallback 的原始 `.log` 无代际路径行，
  代际归属由 `*.summary.txt` 的进程路径（含 `8139fc47…`）与 `controls/*.log` 的 neg 死亡行承担；
  N3 旁带行为：`InitROS` 改为检查 `LoadParams` 返回值后，**未知 lidar_type 也从「继续跑」变为「拒启」**
  （`LoadParams` 本就返回 false，此前被忽略；属 fail-closed，未改任何合法路径）。

## 4. 边界

- 只动参数装载/初始化路径与 online 入口的返回值检查；未改匹配/预测/滤波/阈值/算法参数，
  未动 `under` 口径与判据，未搬目录。
- 合法参数路径行为与改前一致（仅多一行 INFO）；行为差异只出现在**非法参数**情形：
  由「越界未定义」变为「拒绝启动（或显式回退）」。
- 回滚：还原 `laser_mapping.cc` 与 `app/run_mapping_online.cc` 即可（头文件未动）。

## 5. 复现

```bash
# 构建（宿主）
docker run --rm -v "$PWD":/opt/ros1-slam -w /opt/ros1-slam ros1-slam:noetic-sim-builder \
  bash -lc 'bash docker/build.sh --workspaces-root /opt/ros1-slam/workspaces --abi x86_64 \
    --environment-sha256 3ea6015f45e4d526053bc7e83f118e12f33eddd3e42edba1a5f476a080393a86'
# 正反控（容器内；独立 master:11331，source 新代际 install 后 roslaunch 各变体，10 s 取读数）
```

## 6. 目录

```
README.md           本文件
src_sha.txt         源码前后 sha256
build_check.txt     代际 identity/install.ready/lib 指纹与构建口令
controls/           5 例 roslaunch 原始日志 + 读数摘录
code_ref.txt        被审提交与 blob 绑定（提交后回填）
L1_独立复核报告.md   独立子会话复核（源码/台账/代际/正反控一致性）
```