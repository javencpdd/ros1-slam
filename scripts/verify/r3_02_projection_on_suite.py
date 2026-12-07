#!/usr/bin/env python3
"""诊断用：把受控接触投影**临时**打开后跑 local_planner 全量测试。

用途只有一个——证明 10 项红测的根因确实是"估计位姿关联窗"，并量化投影修好了几项。
它不修改任何测试文件、不修改产品默认值（默认仍为关闭）：
运行时只改 dataclass 字段默认，进程结束即失效。

用法：
  python3 scripts/verify/r3_02_projection_on_suite.py
"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCAL = ROOT / 'navigation/algorithms/planning/local/spatial/local_native'
sys.path.insert(0, str(LOCAL))
sys.path.insert(0, str(LOCAL / 'tests'))

import local_native as native  # noqa: E402


def enable_projection():
    """把 __init__ 的默认值改成 True（只在本进程内），不改字段定义、不改产品代码。"""
    import functools
    original = native.Config.__init__

    @functools.wraps(original)
    def patched(self, *args, **kwargs):
        kwargs.setdefault('contact_projection_enabled', True)
        original(self, *args, **kwargs)

    native.Config.__init__ = patched
    return native.Config().contact_projection_enabled


def main():
    enable_projection()
    loader = unittest.TestLoader()
    suite = loader.discover(str(LOCAL / 'tests'))
    runner = unittest.TextTestRunner(verbosity=0, stream=open('/dev/null', 'w'))
    result = runner.run(suite)
    payload = {
        'projection_enabled_for_run_only': True,
        'product_default_unchanged': ('contact_projection_enabled' in
                                      native.Config.__dataclass_fields__
                                      and native.Config.__dataclass_fields__[
                                          'contact_projection_enabled'].default is False),
        'ran': result.testsRun,
        'failures': len(result.failures),
        'errors': len(result.errors),
        'failed_cases': sorted({case.id().split('.')[-1]
                                for case, _ in result.failures + result.errors}),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
