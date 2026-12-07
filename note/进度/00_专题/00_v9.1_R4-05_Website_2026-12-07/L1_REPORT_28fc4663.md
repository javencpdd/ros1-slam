# L1 独立评审报告 · 28fc4663

- 任务：T-20261207-28（plan R4-05A，代次 1，基线 e2d122a6）
- 提交：`28fc4663` feat(R4-05A): serve.py 防穿越/符号链接逃逸；目录列表关闭；白名单正负控测试 6/6
- 评审方式：只读独立复核（不采信提交者自述，独立起服实测）
- 评审日期：2026-12-07
- 结论：**PASS**

## 1. 提交范围（--stat 4 文件）

```
.../evidence_a/test_serve.out                  |  17 ++++
web/README.md                                  |  11 +++
web/serve.py                                   |  60 +++++++++++--
web/tests/test_serve.py                        | 100 +++++++++++++++++++++
```

与任务卡作用域逐项对齐：`web/serve.py`、`web/tests`、`web/README.md`、
`note/进度/00_专题/00_v9.1_R4-05_Website_2026-12-07`（仅 evidence_a/test_serve.out）。无越界。
`web/tests/test_serve.py` 经 `git ls-files` 确认已入库跟踪（`git check-ignore` 无输出，force-add 生效）。

## 2. 代码复核（web/serve.py）

- `resolve_rel`：`unquote` 恰一次 → `split('?')` → `lstrip('/')`；空串返回 None；
  `PurePosixPath` 拒绝 absolute 与任一 `''`/`'.'`/`'..'` 分量；逐分量 `is_symlink()`（lstat）
  拒绝路径链上任意符号链接；末端 `resolve()` 后 `relative_to(ROOT)`，`ValueError/OSError` 归 None。
- `allowed` 以 `resolve_rel` 的规约结果做白名单判定，不再对原始路径做前缀匹配 → 修复前提交
  `allowed('/web/../note/x.md')` 前缀匹配为真的缺陷已闭。
- `_gate`：白名单外 404；文件不存在 404；目录无 `index.html` 404（目录列表关闭）。
- `do_GET` 与 `do_HEAD` 均先过 `_gate`，两法对称。

## 3. 自动化测试（实际运行）

`timeout 60 python3 web/tests/test_serve.py` → `Ran 6 tests ... OK`（0.559s）。
与 `evidence_a/test_serve.out`（6/6 OK，0.582s）一致；用例覆盖：正向面、note/源码 404、
`.%2e%2e`/`..%2f`/`./../` 穿越、符号链接逃逸、目录无 index、HEAD/GET 对称。

## 4. 独立黑盒探针（127.0.0.1:8971，curl 实测原始状态码）

| 请求 | 状态码 |
|---|---|
| `GET /web/` | 200 |
| `GET /web/README.md` | 200，`text/markdown; charset=utf-8` |
| `GET /note/%E8%BF%9B%E5%BA%A6/README.md` | 404 |
| `GET --path-as-is /web/../note/%E8%BF%9B%E5%BA%A6/README.md` | 404 |
| `GET --path-as-is /web/%2e%2e/note/%E8%BF%9B%E5%BA%A6/README.md` | 404 |
| `GET /web/assets/`（无 index.html） | 404 |
| `HEAD /web/README.md` | 200 |

服务进程测试后已终止。

## 5. 负控有效性（前提交 28fc4663^）

`git show 28fc4663^:web/serve.py`：旧 `allowed()` 仅 `unquote` + `lstrip('/')` 后做
`startswith` 前缀匹配，无 resolve、无分量校验、无符号链接检查。故
`/web/../note/x.md` 在旧代码下判定为 True 并会被 `SimpleHTTPRequestHandler.translate_path`
折叠 `..` 后送出白名单外文件——负控用例在旧提交上成立（新增测试有区分力）。

## 6. 判定

PASS。防穿越、符号链接逃逸、目录列表关闭三项目标均经代码审阅、自动化 6/6 与独立黑盒探针
三重证据闭合；改动面与任务卡作用域一致，无越界。
- 被审提交（全）：`28fc4663d6caa3e4f98f684c8403a20660772664`（qoder 补记，供 Bridge 绑定核验）
