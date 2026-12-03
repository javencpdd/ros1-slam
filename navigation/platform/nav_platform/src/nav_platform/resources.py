"""包资源定位：manifest、graph、fixture、launch 等非 Python 资源的唯一入口。

源码树与安装态两种布局都用同一判据：
  1) 已安装：rospkg 解析到的包目录（<install>/share/nav_platform）；
  2) 源码树：本文件上跳两级（src/nav_platform → nav_platform）。
不按固定层数猜仓根，也不读环境变量以外的东西。
"""
from pathlib import Path


def package_root():
    """返回包根：安装态用 rospkg 结果，源码树用本文件上跳两级。

    只吞「没有 rospkg」和「rospkg 找不到包」这两种预期情况；其它异常照常抛出，
    免得把配置错误伪装成"路径可用"。
    """
    try:
        import rospkg
    except ImportError:
        rospkg = None
    if rospkg is not None:
        try:
            path = rospkg.RosPack().get_path("nav_platform")
        except Exception:
            path = None
        if path:
            return Path(path)
    return Path(__file__).resolve().parents[2]


def fixtures_dir(*parts):
    return package_root().joinpath("framework", "fixtures", *parts)


def configs_dir(*parts):
    return package_root().joinpath("configs", *parts)
