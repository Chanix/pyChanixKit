"""commonKit：命令行解析、端口查找、编译环境判断。"""
import socket

import pytest

from pychanixkit import commonKit, webviewKit


def test_解析_空格分隔():
    assert commonKit.parse_arg_to_dict(['prog', '--appchip', 'aibot']) == {'appchip': 'aibot'}


def test_解析_等号形式():
    assert commonKit.parse_arg_to_dict(['prog', '--appchip=aibot']) == {'appchip': 'aibot'}


def test_解析_单横线前缀():
    assert commonKit.parse_arg_to_dict(['prog', '-k', 'v']) == {'k': 'v'}


def test_解析_多值用空格拼接():
    assert commonKit.parse_arg_to_dict(['prog', '--title', 'hello', 'world']) == {'title': 'hello world'}


def test_解析_无值选项记为空串():
    assert commonKit.parse_arg_to_dict(['prog', '--debug']) == {'debug': ''}
    assert commonKit.parse_arg_to_dict(['prog', '--debug=']) == {'debug': ''}


def test_解析_双横线终止解析():
    assert commonKit.parse_arg_to_dict(['prog', '--a', '1', '--', '--b', '2']) == {'a': '1'}


def test_解析_孤儿值被忽略():
    assert commonKit.parse_arg_to_dict(['prog', 'orphan', '--a', '1']) == {'a': '1'}


def test_解析_单独的横线被忽略():
    assert commonKit.parse_arg_to_dict(['prog', '-', '--a', '1']) == {'a': '1'}


def test_解析_重复键后者覆盖():
    assert commonKit.parse_arg_to_dict(['prog', '--a', '1', '--a', '2']) == {'a': '2'}


def test_解析_空参数返回空字典():
    assert commonKit.parse_arg_to_dict(['prog']) == {}
    assert commonKit.parse_arg_to_dict([]) == {}


def test_端口_自动分配():
    port = commonKit.find_free_port_for_webview()
    assert 1 <= port <= 65535


def test_端口_手动范围内():
    port = commonKit.find_free_port_for_webview(min_port=20000, max_port=20010, max_retries=10)
    assert 20000 <= port <= 20010


def test_端口_参数非法抛_ValueError():
    with pytest.raises(ValueError):
        commonKit.find_free_port_for_webview(min_port=30000, max_port=29999)


def test_端口_全部失败抛_RuntimeError():
    with pytest.raises(RuntimeError):
        commonKit.find_free_port_for_webview(min_port=20000, max_port=20010, max_retries=0)


def test_端口_已占用时抛_RuntimeError():
    """只给一个被占用的端口：应当重试到失败，而不是把占用端口返回出去。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(('127.0.0.1', 0))
        s.listen(1)
        used = s.getsockname()[1]
        with pytest.raises(RuntimeError):
            commonKit.find_free_port_for_webview(
                min_port=used, max_port=used, max_retries=2)
    finally:
        s.close()


def test_源码运行不算编译环境():
    assert commonKit.is_compiled() is False


def test_get_ua_返回浏览器标识():
    ua = webviewKit.get_ua()
    assert isinstance(ua, str) and ua.startswith('Mozilla/5.0')


def test_解析_空键被忽略():
    assert commonKit.parse_arg_to_dict(['prog', '--=v', '--a', '1']) == {'a': '1'}


@pytest.mark.parametrize('attr,value', [
    ('frozen', True),
    ('nuitka_version', '1.0'),
])
def test_is_compiled_识别打包环境(monkeypatch, attr, value):
    monkeypatch.setattr(commonKit.sys, attr, value, raising=False)
    assert commonKit.is_compiled() is True


def test_is_compiled_识别_nuitka_flag(monkeypatch):
    monkeypatch.setattr(commonKit.sys, 'flags', type('F', (), {'nuitka': 1})(), raising=False)
    assert commonKit.is_compiled() is True


def test_is_nuitka_onefile(monkeypatch):
    monkeypatch.setenv('NUITKA_ONEFILE_PARENT', '1234')
    assert commonKit.is_nuitka_onefile() is True
    monkeypatch.delenv('NUITKA_ONEFILE_PARENT')
    assert commonKit.is_nuitka_onefile() is False


def test_端口_自动分配失败时包装为_RuntimeError(monkeypatch):
    class BrokenSocket:
        def __init__(self, *a, **kw):
            pass

        def setsockopt(self, *a):
            pass

        def bind(self, *a):
            raise OSError('no ports')

        def close(self):
            pass

    monkeypatch.setattr(commonKit.socket, 'socket', BrokenSocket)
    with pytest.raises(RuntimeError, match='自动分配端口失败'):
        commonKit.find_free_port_for_webview()


@pytest.mark.parametrize('system,attr', [
    ('Darwin', 'get_ua_macos'),
    ('Linux', 'get_ua_linux'),
])
def test_get_ua_按平台分派(monkeypatch, system, attr):
    monkeypatch.setattr(webviewKit.platform, 'system', lambda: system)
    monkeypatch.setattr(webviewKit, attr, lambda: f'UA-{system}')
    assert webviewKit.get_ua() == f'UA-{system}'


@pytest.mark.parametrize('fn', ['get_ua_macos', 'get_ua_linux'])
def test_其他平台无绑定环境时回退(fn):
    """在 Windows 上跑 mac/linux 分支：取不到 WebKit 绑定就该返回兜底 UA。"""
    ua = getattr(webviewKit, fn)()
    assert ua.startswith('Mozilla/5.0')


def test_is_compiled_识别_JsapiLab_全局(monkeypatch):
    monkeypatch.setitem(commonKit.__dict__, '__compiled__', object())
    assert commonKit.is_compiled() is True


def test_get_ua_未知平台走_else(monkeypatch):
    monkeypatch.setattr(webviewKit.platform, 'system', lambda: 'FreeBSD')
    ua = webviewKit.get_ua()
    assert isinstance(ua, str) and ua.startswith('Mozilla/5.0')
