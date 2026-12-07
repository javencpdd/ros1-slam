# L1 Report · R4-06A x86 代际重建（70ec22d2）

审查人：qoder（独立 L1）；工作区 `/home/jack/ysc-code/ros1-slam`；只读复核。

## 结论：PASS（3 处证据未背书，已列）

1. `git show --stat 70ec22d2`：8 文件 +5615 行，全部在 `note/进度/00_专题/00_v9.1_R4-06_Build_2026-12-07/`（README、build1.log、evidence_a×4、evidence_host×2），无代码/资产改动。注本提交。
2. 代际 `7a73a0dd…` 实物：`install.ready.json` identity_sha256=`c8c112b5…`、setup_sha256=`42e35f97…`、python_inventory=`f222650e…`；install 下 dynamics 目录数=0（全树 find 0 命中）；旧代际 `f8253936…` 的 `install/share/lite3_gazebo_sim/dynamics` 存在，对照成立。
3. builder 容器内重跑 `docker/verify_install.py /opt/ros1-slam/workspaces/…/7a73a0dd…/install`（仓只读挂载）：VERIFY_RC=0，与 evidence_a/verify_install.out 一致。注：该脚本要求绝对前缀，相对路径按设计 exit 2。
4. 无源码探针重跑（`--mount type=tmpfs,destination=/opt/ros1-slam`，仅 workspaces→/gen 只读）：sys_path_has_repo False、repo_ws_present False；map_service/elevation/support_map/v8_grid 4/4 `__file__` 均在该 install 前缀下；IMPORT_RC 0，与 evidence_a/import_probe.log 逐行一致。
5. build1.log：BUILD_SH_RC=0；"Built target" 计数=438，与 README 一致；三枚 sha256 与 README 声明一致。
6. 宿主证据：console_test.out=5 个 OK；viz_test.out="OK 3 tests"。

## 未背书声明

- README“Lab 4/6/3”：evidence_host 仅有 console_test.out、viz_test.out，无 lab 输出文件，本提交下该声明无证据。
- Console 逐套件数（10/3/4/2/17）未见于产物，console_test.out 仅 5 个裸 OK。
- evidence_a/verify_install.out 仅 3 行 entrypoint 文本，未记录 rc；verify_rc=0 仅由本次重跑确认。

## 复核 SHA（完整）

70ec22d22c3a5e3435204fcdbf35f1b73d254a94