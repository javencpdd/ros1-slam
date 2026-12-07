# L1 复核报告 · R4-05B · 代码提交 aaf32bc5

- 复核时间：2026-12-07 CST（独立复核，只读；宿主 jack 落盘）
- 代码提交：`aaf32bc57e6fea89aec622f4e0d849baa23fe535`（feat(R4-05B): 构建摘要输出 source_dirty）
- 证据提交：`6a6d9f88`（evidence_b 六件）
- 工作区：`/home/jack/ysc-code/ros1-slam`，复核开始 `git status` 干净

## 结论：PASS

逐项读数：

1. 范围：aaf32bc5 仅改 `web/build.py` 1 行（stdout 摘要加 `source_dirty` 字段），与其提交信息一致；R4-05B 功能链为 360980dd＋b383bf06＋aaf32bc5。`git ls-files web` 确认 build.py／release_whitelist.json／serve.py／tests/test_build.py／tests/test_serve.py 均被跟踪（web/* 忽略规则下强制加入）。备注：web/README.md 因检索词未覆盖未单独核对跟踪态（构建产物中 web 面 13 条含之）。
2. 代码（通读 build.py／serve.py）：配置模式拒绝对路径与 `..`；collect 逐分量查符号链接、resolve 逃逸、非普通文件；fnmatchcase 执行 exclude／deny；required 缺失即 SystemExit；构建写 `<out>.tmp`→verify(tmp)→删旧 `.prev`→out 改名为 prev→tmp 原子改名为 out（失败回滚 prev→out）；异常 rmtree(tmp) 不触碰既有产物；manifest files 按路径排序、`sort_keys` 序列化，`source_dirty` 仅统计白名单文件＋build.py＋whitelist 的 `git status --porcelain`（含未跟踪）。serve.py `--root` 与白名单/符号链接門禁复用同一 resolve_rel。
3. 本机复跑：`test_build.py` 8/8 OK（2.2s）；`test_serve.py` 6/6 OK（0.55s），与 evidence_b/test_build.out、test_serve_regression.out 一致（证据中 BrokenPipe 栈为测试客户端提前断开，用例仍 ok）。
4. 复现构建（env -i，临时 out）：两次均 count=111、source_dirty=false、source_commit=6a6d9f88；manifest sha256 两次同为 `fad511f798fa04c9ce5231c347ae1d87503dff8272a1318b3d595cbbf9505c29`；`--verify` ok；`.prev` 保留。构成：web 13（assets 11＋index＋README）、docs 10、tooling 46、ws 34、subprojects 5、docker 2、根 README 1。与 evidence determinism.out（run1=run2）方法一致；sha 差异仅因 HEAD 前进（证据时为 aaf32bc5）。
5. 负控：required=['nope.md'] → rc=1，seed 目录仅存 sentinel.txt（无 .tmp 残留）；篡改 web/index.html 后 verify rc=1（hash/size 不符）；web/assets 注入符号链接 → rc=1「拒绝符号链接」，out 未创建。`--root dist` 服务：/web/ 200、/web/index.html 200、/note/ 404、/manifest.json 404，与 evidence_b/serve_dist.out 一致（其另测 traversal 404、/scripts/… 404）。
6. 边界：白名单 exclude 仍含 build.py／publish.sh／serve.py／whitelist／tests／dist，deny 含 .git／.env*／*secret*／*credential*／*.key／*.pem；无 Docker/ROS 依赖（env -i 构建成功）；提交链内无发布动作，发布/白名单仍属 OPN-08 待决（专题目录内无 OPN-08 正文引用，按待办口径维持 pending）。

非阻断观察：verify 的「未登记文件」检查按文件名排除所有层级 `manifest.json`（嵌套同名文件会被豁免，当前构建面不触发）。

## 总评

PASS。8/8、6/6 测试通过；111 条 manifest 确定性复现；verify 正负控与原子切换符合设计；离线 dist 服务守卫正确；发布仍待 OPN-08。