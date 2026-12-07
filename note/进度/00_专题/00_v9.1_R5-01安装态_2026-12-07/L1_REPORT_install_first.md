# L1 复核 · R5-01 安装态首卡 · 2d4f4dbe

- 被审提交：`2d4f4dbed052e31be786fb3c2d6f45980db862ee`
  （feat(R5-01): 安装态回归运行器与 HEAD 正式代际代表用例）。
- 审验方式：独立 L1 子代理、只读复核 + 临时目录复跑，2026-12-07；主代理未参与判断。
- 结论：**PASS（8/8，无阻断）**

## 清单与证据

1. **变更面 PASS**：24 文件全在 `navigation/verification/`、`note/`、`scripts/verify/`；
   提交信息与内容相符。
2. **代际 PASS**：`23f4d62a…` 存在；identity `cb0afd77…`、environment `3ea6015f…`；
   install.ready 一致；install 内 symlink=0、share 47 包；容器复跑 `verify_install.py` rc=0。
3. **影响判定 PASS**：`96f51657^..96f51657` 仅 L1 文档；`40afbdd2..HEAD` 入闭包仅
   `nav_platform` 的 `paths.py`、`test_execution.py`、m2 smoke；README 与
   `source_impact.txt` 一致（docker-compose、catalog、v_tf 不在闭包）。
4. **守卫与 runner PASS**：安装态 PYTHONPATH 不含业务源码；顶层模块强制安装解析；
   同名 `ros_node` 按套件所属包选择；atexit 落 `imports.json`，越界 `os._exit(97)`；
   容器内 38 项自测 OK。
5. **代表证据 PASS**：platform smoke `ok=true`、checks 6/6、`repo_source_visible=false`；
   定位/局部规划 verdict PASS rc=0；两个 `imports.json` `outside=[]`、`source_business=[]`，
   关键模块 `__file__` 均在 install；`nosource_probe.out` 15 包落 install、
   CSV sha256 `aa486c66…553`。
6. **复跑 PASS**：`r5_install_probe.sh --generation … --evidence /tmp/…` 三条 rc=0。
7. **诚实性 PASS**：README §4 明列未含 12 计划全量、M2/P4/Stage A/G5、SCAN install 启动
   与三项红复核；lite3 仅 x86_64 构建目标登记、ARM NOT_RUN。
8. **基线 PASS**：lint 断链 36、docs 548≠537 为既有；本提交文档无新增断链。

## 非阻断

- `docker-compose.yml` 属范围但 README“其余提交”未点名；`source_impact.txt` 已列。
- 套件 cwd 仍在源码树 sys.path 内，由守卫 + `source_business` 检查兜底，证据为空。

**L1 判定：PASS。**