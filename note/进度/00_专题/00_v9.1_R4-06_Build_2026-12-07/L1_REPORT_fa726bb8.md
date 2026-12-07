# L1 独立复核报告 · R4-06D 目标闭包负控补验

- 提交：fa726bb8cc186727207c155e22937d6c30001fd4（full SHA）
- 任务：T-20261207-52
- 复核人：独立 L1（替换前次停滞代理）
- 结论：**PASS**
- 日期：2026-12-07

## 复核项

1. 提交面：仅 note 文档——README_G.md（+11）、R4-06_EXIT_ASSESSMENT.md（+4）、evidence_g/ 下 7 个证据文件（neg_rc.txt、neg_dup_root.out、neg_empty_roots.out、neg_m20.out、neg_missing_root.out、neg_nosuch_root.out、neg_plan_clean.out）。无代码改动。✓
2. evidence_g/neg_rc.txt 实读：empty_roots rc=2、m20 rc=2、plan_clean rc=2、nosuch rc=2（missing_root/dup_root rc=0 亦照录）。✓
3. 快速抽复验（仅不存在根，不跑 docker）：复制 tooling/build/profiles.json 至 /tmp，向 x86_sim roots 追加 `no_such_pkg_zz`，执行
   `target_workspace.py plan --target x86_sim --workspace ws --profiles /tmp/profiles_zz.json --workspaces-root "$PWD/workspaces" --abi x86_64 --environment-sha256 3ea6015f...393a86`
   输出 `[target-build] target root missing/ignored: no_such_pkg_zz`，RC=2，与证词一致。✓
4. README_G 诚实性：第 9 行明示移除 nav_platform 为 rc=0、42 包的显式根集变小（配置面变更，**非**负控失败）；第 10 行明示重复根 rc=0、43 包被循环去重，登记为配置卫生观察；第 11 行将重复根未拒绝记入残余。表述不夸大为拒绝。✓

## 残余

- 重复根未拒绝为提示级缺口，已在 README_G 记入残余，不影响本切片判定。

判定：PASS（fa726bb8cc186727207c155e22937d6c30001fd4）。