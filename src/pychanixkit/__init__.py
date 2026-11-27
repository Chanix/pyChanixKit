"""pyChanixKit —— Chanix 的 Python 工具箱。

五个模块按需加载（PEP 562）：`import pychanixkit` 本身几乎零成本，
只有真正访问某个模块时才导入它，避免「用 jsonKit 也要装 Pillow」。

    from pychanixkit import fsKit, jsonKit, langKit, commonKit, webviewKit

    @jsonKit.jsonify
    def api(self):
        return {...}
"""

from importlib import import_module
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _dist_version

__all__ = ["commonKit", "fsKit", "jsonKit", "langKit", "webviewKit"]

try:
    __version__ = _dist_version("pychanixkit")
except PackageNotFoundError:  # 源码树里未经安装直接 import 时
    __version__ = "0.0.0+unknown"


def __getattr__(name: str):
    """按需导入子模块（PEP 562）。"""
    if name in __all__:
        module = import_module(f'.{name}', __name__)
        globals()[name] = module  # 缓存，后续访问不再走 __getattr__
        return module
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


def __dir__() -> list[str]:
    return sorted(set(list(globals()) + __all__))


