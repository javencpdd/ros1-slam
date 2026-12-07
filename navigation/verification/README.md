# navigation/verification（R1-05 统一验证入口）

纯 Python 包，无 ROS 依赖。把既有测试按目标架构七类主方案＋五个子方案编目，统一执行并给出
PASS/FAIL/INVALID 判定。原测试文件、判据与返回码原址保留，本包只做编目与汇总，不替代任何既有测试。

## 用法

```bash
export PYTHONPATH=navigation/verification
python3 -m verification catalog
python3 -m verification plan integration --quick
python3 -m verification run integration --quick
python3 -m verification run local_planning --only local.execution_known_red
# 安装态：业务模块只从安装树加载，测试夹具仍读仓库
python3 -m verification verify localization --only localization.pose_contract \
  --install-prefix /opt/ros1-slam/workspaces/navigation/x86_sim/x86_64/<key>/install \
  --install-evidence /tmp/install-imports
```

退出码：0=PASS，1=FAIL（缺项、多项、重复、先败后成），9=INVALID（空集、NOT_RUN），2=用法错误。
`run` 与 `verify` 等价；`--quick` 只选集成本机可跑的套件（排除 known_red、container、未建套件），
`--only` 显式指定套件。容器专属套件（`integration.gate_chain`）在主机记 NOT_RUN，不改写原结果。

## 目录

- `verification/catalog.py`：12 个方案、61 个套件与 8 个场景（host/container/install × quick/full/explicit）的唯一编目。
- `verification/criteria.py`：每个套件的判据（原 rc、known_red、E0/E1 证据域）。
- `verification/spec.py`：把方案＋场景固化成 RunSpec（suite 集、criteria 集、超时、spec_id、install 前缀）。
- `verification/runner.py`：按 RunSpec 本机执行并记录 rc/输出/耗时；安装态把业务模块解析固定到安装树。
- `verification/evaluator.py`：期望集与实际集 1:1 比对，重复/缺项/多项即 FAIL。
- `verification/cli.py`：CLI 与 JSON 输出（含 run_spec）。
- `plans/README.md`：方案与套件对照；`criteria/README.md`：判定与红样本口径。
- `tests/test_verification.py` 与 `tests/test_install_runner.py`：编目、负控、CLI 烟测与安装态导入守卫自测。

## 边界

本包不定义新判据、不放宽原判据、不把 FAIL/NOT_RUN 记成 PASS。两处 `known_red` 均保留原红：
`local.execution_known_red` 为原 6 FAIL/3 ERROR；`local.pose_mux` 为登记的 234 项基线的第 7 个失败。

`known_red` 只作标注，汇总仍判 FAIL。E1/E2 实跑仍需容器；R1-05 只交付入口与编目，
容器全量执行属后续环境证据。

安装态（`install_*` 场景）先经 `docker/verify_install.py` 校验代际身份，再由
`scripts/verify/install_guard/sitecustomize.py` 把安装闭包内顶层模块固定解析到安装树：
测试夹具可继续读仓库，但业务模块若落回 `navigation/` 源码即 rc=97。每个套件的实际
加载路径写入 `<suite>.imports.json`，作为独立复核证据。
