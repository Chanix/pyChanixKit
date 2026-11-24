"""jsonKit：对象 → JSON 友好结构的转换规则。

这是 toolkit 里分支最多、最纯的一块，测试价值最高。
"""
import asyncio
import datetime
import enum
import json
import uuid
from collections import namedtuple
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from pychanixkit.jsonKit import jsonify


class Color(enum.Enum):
    RED = 'red'


class Number(enum.IntEnum):
    ONE = 1


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self._secret = 'hidden'


PointNT = namedtuple('PointNT', 'x y')


@pytest.mark.parametrize('value', [None, True, False, 0, 42, -1, 3.14, '', 'text'])
def test_原生基础类型透传(value):
    assert jsonify(lambda: value)() == value


def test_枚举转值():
    assert jsonify(lambda: Color.RED)() == 'red'
    assert jsonify(lambda: Number.ONE)() == 1


def test_日期时间转_isoformat():
    assert jsonify(lambda: datetime.date(2026, 12, 12))() == '2026-12-12'
    assert jsonify(lambda: datetime.time(8, 30, 15))() == '08:30:15'
    assert jsonify(lambda: datetime.datetime(2026, 12, 12, 8, 30, 15))() == '2026-12-12T08:30:15'
    assert jsonify(lambda: datetime.timedelta(seconds=90))() == 90.0


def test_数值类转_float():
    assert jsonify(lambda: Decimal('1.5'))() == 1.5
    assert jsonify(lambda: Fraction(3, 2))() == 1.5


def test_二进制转字符串():
    assert jsonify(lambda: b'hello')() == 'hello'
    assert jsonify(lambda: bytearray(b'hi'))() == 'hi'
    assert jsonify(lambda: memoryview(b'yo'))() == 'yo'
    # 非法 UTF-8 用替换字符，不抛异常
    assert jsonify(lambda: b'\xff')() == '\ufffd'


def test_uuid_和_path_转字符串():
    u = uuid.UUID('12345678-1234-5678-1234-567812345678')
    assert jsonify(lambda: u)() == str(u)
    assert jsonify(lambda: Path('C:/tmp/a.txt'))() == str(Path('C:/tmp/a.txt'))


def test_complex_转实虚部数组():
    assert jsonify(lambda: complex(1, 2))() == [1.0, 2.0]


def test_range_转列表():
    assert jsonify(lambda: range(3))() == [0, 1, 2]


def test_set_排序输出():
    assert jsonify(lambda: {3, 1, 2})() == [1, 2, 3]
    # 不可比较元素退化为原顺序，不抛异常
    got = jsonify(lambda: {1, 'a'})()
    assert sorted(map(str, got)) == ['1', 'a']


def test_命名元组保留字段名():
    assert jsonify(lambda: PointNT(1, 2))() == {'x': 1, 'y': 2}


def test_普通对象转字典_默认不含私有属性():
    assert jsonify(lambda: Point(1, 2))() == {'x': 1, 'y': 2}


def test_普通对象_include_private():
    assert jsonify(include_private=True)(lambda: Point(1, 2))() == {
        'x': 1, 'y': 2, '_secret': 'hidden',
    }


def test_映射的键统一转成字符串():
    got = jsonify(lambda: {1: 'a', Color.RED: 'b', b'k': 'c'})()
    assert got == {'1': 'a', 'red': 'b', 'k': 'c'}


def test_循环引用安全():
    a = {'name': 'a'}
    a['self'] = a
    got = jsonify(lambda: a)()
    assert got == {'name': 'a', 'self': '<circular reference>'}


def test_同一对象出现两次不算循环引用():
    shared = {'v': 1}
    got = jsonify(lambda: {'x': shared, 'y': shared})()
    assert got == {'x': {'v': 1}, 'y': {'v': 1}}


def test_深度超限返回占位符():
    deep = {'a': {'b': {'c': {'d': 1}}}}
    got = jsonify(max_depth=2)(lambda: deep)()
    # max_depth=2 表示最多展开两层容器，第三层直接给占位符
    assert got['a']['b']['c'] == '<max depth exceeded>'


def test_生成器物化_并受_max_items_限制():
    def gen(n):
        for i in range(n):
            yield i

    assert jsonify(lambda: gen(3))() == [0, 1, 2]
    assert jsonify(max_items=3)(lambda: gen(100))() == [0, 1, 2]


def test_无参装饰器与带参装饰器等价():
    @jsonify
    def one():
        return {'a': 1}

    @jsonify()
    def two():
        return {'a': 1}

    assert one() == two() == {'a': 1}


def test_异步函数():
    @jsonify
    async def fetch():
        return {'ok': True, 'when': datetime.date(2026, 1, 1)}

    assert asyncio.run(fetch()) == {'ok': True, 'when': '2026-01-01'}


def test_生成器函数直接装饰():
    @jsonify(max_items=2)
    def nums():
        yield from range(10)

    assert nums() == [0, 1]


@pytest.mark.parametrize('value', [
    {'a': [1, 2, {3: b'x'}]},
    Point(1, 2),
    PointNT(1, 2),
    Color.RED,
    {'t': datetime.datetime(2026, 1, 1), 'n': Decimal('2.5')},
    [range(3), {1, 2}],
])
def test_转换结果一定能被_json_dumps(value):
    assert json.dumps(jsonify(lambda: value)()) is not None


def test_不可序列化对象兜底为字符串():
    class Weird:
        def __str__(self):
            raise RuntimeError('nope')

    got = jsonify(lambda: Weird())()
    assert got == '<unserializable Weird>'


def test_max_items_为_None_时不截断():
    assert jsonify(max_items=None)(lambda: iter(range(5)))() == [0, 1, 2, 3, 4]


def test_slots_对象():
    class SlotOnly:
        __slots__ = ('a', 'b', '_hidden')

        def __init__(self, a):
            self.a = a
            self._hidden = 'x'
            # b 故意不赋值：未赋值的 slot 应被跳过而不是抛异常

    assert jsonify(lambda: SlotOnly(1))() == {'a': 1}
    assert jsonify(include_private=True)(lambda: SlotOnly(1))() == {'a': 1, '_hidden': 'x'}


def test_异步函数返回迭代器时物化():
    @jsonify
    async def fetch():
        return (i for i in range(3))

    assert asyncio.run(fetch()) == [0, 1, 2]
