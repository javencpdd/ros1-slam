"""兼容薄转发：契约真身已迁至 navigation/interfaces（R1-02）。

保留原 validate.py 的 API 与 CLI；旧调用方零改动。
只消费已安装的 navigation-interfaces；没装就 ImportError，不搜索仓库源码。
"""
import sys
from pathlib import Path

from navigation_interfaces.validator import *  # noqa: F401,F403
from navigation_interfaces.validator import __all__  # noqa: F401

# 旧测试直接调用私有 helper（_walk 等）；薄转发保留原名，避免行为/测试改动。
from navigation_interfaces.validator import (  # noqa: E402,F401
    _walk, _type_ok, _same, _resolve, _find_key, _pre_map, _reachable, _manifest_named_ports)

if __name__ == '__main__':
    from navigation_interfaces.validator import main
    sys.exit(main(sys.argv))
