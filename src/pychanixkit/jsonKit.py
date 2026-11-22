"""
jsonify: 将任意 Python 对象/函数返回值递归转换为 pywebview 可传递的
JSON 友好结构（dict / list / str / int / float / bool / None）。

适用场景：pywebview 的 js_api。pywebview 会自动把基础 Python 对象
转换为 JS 对象/数组，因此本模块【不做 json.dumps】，只做结构转换。
（不限于 pywebview：任何需要"对象 → JSON 友好结构"的地方都能用。）

写这个东西主要是为了偷懒，实在不想逐个对象来进行整理和转换。
做成装饰器，函数返回扔里面转换一下，就可以扔给前端JS了。
"""
from __future__ import annotations

import collections.abc
import datetime
import enum
import functools
import inspect
import uuid
from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, TypeVar

try:  # numpy 可选
    # noinspection package-requirements
    import numpy as _np

    _NUMPY_SCALAR: tuple = (_np.integer, _np.floating, _np.bool_)
    _NUMPY_ARRAY: tuple = (_np.ndarray,)
except ImportError:  # pragma: no cover
    _np = None
    _NUMPY_SCALAR = ()
    _NUMPY_ARRAY = ()

_CIRCULAR = "<circular reference>"
_DEPTH_EXCEEDED = "<max depth exceeded>"

F = TypeVar("F", bound=Callable[..., Any])


# --------------------------------------------------------------------------- #
# 内部工具
# --------------------------------------------------------------------------- #
def _safe_key(key: Any) -> str:
    """把 mapping 的 key 转成 JSON 合法的字符串 key。"""
    if isinstance(key, str):
        return key
    if isinstance(key, enum.Enum):
        return _safe_key(key.value)
    if isinstance(key, (bytes, bytearray, memoryview)):
        return bytes(key).decode("utf-8", errors="replace")
    return str(key)


def _materialize(obj: Any, max_items: int | None) -> list:
    """把迭代器/生成器物化为 list，可选限制元素数量。"""
    if max_items is None:
        return list(obj)
    out = []
    for i, item in enumerate(obj):
        if i >= max_items:
            break
        out.append(item)
    return out


# --------------------------------------------------------------------------- #
# 核心转换
# --------------------------------------------------------------------------- #
def _recursive_convert(
        obj: Any,
        _seen: set[int] | None = None,
        _depth: int = 0,
        *,
        include_private: bool = False,
        max_depth: int = 100,
        max_items: int | None = 100_000,
) -> Any:
    """把任意对象递归转换为 JSON 友好结构（dict/list/基础类型）。"""
    if _seen is None:
        _seen = set()

    # 0) 深度保护
    if _depth > max_depth:
        return _DEPTH_EXCEEDED

    # 1) 枚举优先（IntEnum/StrEnum 也是 int/str 子类，先处理以统一输出为 value）
    if isinstance(obj, enum.Enum):
        return _recursive_convert(
            obj.value, _seen, _depth + 1,
            include_private=include_private, max_depth=max_depth, max_items=max_items,
        )

    # 2) 原生基本类型
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj

    # 3) numpy（可选）
    if _NUMPY_SCALAR and isinstance(obj, _NUMPY_SCALAR):
        return obj.item()
    if _NUMPY_ARRAY and isinstance(obj, _NUMPY_ARRAY):
        return _recursive_convert(
            obj.tolist(), _seen, _depth + 1,
            include_private=include_private, max_depth=max_depth, max_items=max_items,
        )

    # 4) 循环引用
    obj_id = id(obj)
    if obj_id in _seen:
        return _CIRCULAR

    # 5) 标量类
    if isinstance(obj, (bytes, bytearray, memoryview)):
        raw = bytes(obj) if isinstance(obj, memoryview) else obj
        return raw.decode("utf-8", errors="replace")

    if isinstance(obj, (datetime.datetime, datetime.date, datetime.time)):
        return obj.isoformat()

    if isinstance(obj, datetime.timedelta):
        return obj.total_seconds()

    if isinstance(obj, Decimal):
        return float(obj)

    if isinstance(obj, Fraction):
        return float(obj)

    if isinstance(obj, (uuid.UUID, Path)):
        return str(obj)

    if isinstance(obj, complex):
        return [obj.real, obj.imag]

    if isinstance(obj, range):
        return list(obj)

    # 6) 映射
    if isinstance(obj, Mapping):
        _seen.add(obj_id)
        try:
            return {
                _safe_key(k): _recursive_convert(
                    v, _seen, _depth + 1,
                    include_private=include_private, max_depth=max_depth, max_items=max_items,
                )
                for k, v in obj.items()
            }
        finally:
            _seen.discard(obj_id)

    # 7) 命名元组（放在普通 tuple 之前，保留字段名）
    if hasattr(obj, "_asdict"):
        _seen.add(obj_id)
        try:
            # noinspection protected-member
            return _recursive_convert(
                obj._asdict(), _seen, _depth + 1,
                include_private=include_private, max_depth=max_depth, max_items=max_items,
            )
        finally:
            _seen.discard(obj_id)

    # 8) 序列 / 集合
    if isinstance(obj, (list, tuple, set, frozenset)):
        _seen.add(obj_id)
        try:
            if isinstance(obj, (set, frozenset)):
                try:
                    items = sorted(obj)
                except TypeError:
                    items = list(obj)
            else:
                items = obj
            return [
                _recursive_convert(
                    item, _seen, _depth + 1,
                    include_private=include_private, max_depth=max_depth, max_items=max_items,
                )
                for item in items
            ]
        finally:
            _seen.discard(obj_id)

    # 9) 普通对象 / __slots__
    attrs: dict[str, Any] = {}

    slots = getattr(type(obj), "__slots__", ())
    if isinstance(slots, str):
        slots = (slots,)
    for name in slots:
        if not include_private and name.startswith("_"):
            continue
        try:
            attrs[name] = getattr(obj, name)
        except AttributeError:
            pass  # slot 未赋值

    if hasattr(obj, "__dict__"):
        for name, value in vars(obj).items():
            if not include_private and name.startswith("_"):
                continue
            attrs[name] = value

    if attrs:
        _seen.add(obj_id)
        try:
            return {
                k: _recursive_convert(
                    v, _seen, _depth + 1,
                    include_private=include_private, max_depth=max_depth, max_items=max_items,
                )
                for k, v in attrs.items()
            }
        finally:
            _seen.discard(obj_id)

    # 10) 兜底
    try:
        return str(obj)
    except Exception:
        return f"<unserializable {type(obj).__name__}>"


# --------------------------------------------------------------------------- #
# 装饰器（支持 @jsonify 和 @jsonify(...) 两种写法）
# --------------------------------------------------------------------------- #
# @overload
# def jsonify(func: F, /) -> F: ...
#
#
# @overload
# def jsonify(
#         func: None = None,
#         *,
#         include_private: bool = False,
#         max_depth: int = 100,
#         max_items: int | None = 100_000,
# ) -> Callable[[F], F]: ...
#
#
def jsonify(
        func: F | None = None,
        *,
        include_private: bool = False,
        max_depth: int = 100,
        max_items: int | None = 100_000,
):
    """pywebview js_api 装饰器。

    把函数返回值递归转成 JSON 友好结构（dict/list/基础类型），
    不做 json.dumps —— pywebview 会自动完成到 JS 的转换。

    支持两种写法：
        @jsonify
        def f(): ...

        @jsonify(include_private=True, max_depth=50)
        def f(): ...

    支持同步函数、async 函数、生成器函数（生成器会被物化）。

    例子：
    class Api:
        @jsonify
        def get_user(self):
            return User(...)

        @jsonify
        async def fetch(self):
            return await something()

    class Api:
        @jsonify(include_private=True)          # 连 _private 属性也输出
        def get_user(self):
            return User(...)

        @jsonify(max_depth=10, max_items=1000)  # 更严格的上限
        def list_big(self):
            return huge_iterator()

    class Api:
        @jsonify(max_items=5)                   # 最多取前 5 个，防无限生成器挂死
        def numbers(self):
            for i in range(1_000_000):
                yield i
    # JS 端拿到 [0, 1, 2, 3, 4]
    """

    def decorator(fn: F) -> F:
        convert_kwargs = dict(
            include_private=include_private,
            max_depth=max_depth,
            max_items=max_items,
        )

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args, **kwargs):
                result = await fn(*args, **kwargs)
                if isinstance(result, collections.abc.Iterator):
                    result = _materialize(result, max_items=max_items)
                return _recursive_convert(result, **convert_kwargs)

            return async_wrapper  # type: ignore[return-value]

        if inspect.isgeneratorfunction(fn):
            @functools.wraps(fn)
            def gen_wrapper(*args, **kwargs):
                return _recursive_convert(
                    _materialize(fn(*args, **kwargs), max_items=max_items),
                    **convert_kwargs,
                )

            return gen_wrapper  # type: ignore[return-value]

        @functools.wraps(fn)
        def sync_wrapper(*args, **kwargs):
            result = fn(*args, **kwargs)
            if isinstance(result, collections.abc.Iterator):
                result = _materialize(result, max_items=max_items)
            return _recursive_convert(result, **convert_kwargs)

        return sync_wrapper  # type: ignore[return-value]

    # 无参用法：@jsonify
    if func is not None:
        return decorator(func)

    # 带参用法：@jsonify(...)
    return decorator
