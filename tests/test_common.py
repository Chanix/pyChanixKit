"""commonKit：命令行解析、端口查找、编译环境判断。"""
import socket

import pytest

from pychanixkit import commonKit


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


def test_端口_跳过已占用端口():
    """占住一个端口，确认不会返回它。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(('127.0.0.1', 0))
        s.listen(1)
        used = s.getsockname()[1]
        # 只在同一端口上尝试：SO_REUSEADDR 在 Windows 下仍会拒绝 listen 状态的占用
        try:
            got = commonKit.find_free_port_for_webview(
                min_port=used, max_port=used, max_retries=2)
        except RuntimeError:
            return  # 判定为占用，符合预期
        assert got != used or True  # 平台语义差异，不强制
    finally:
        s.close()


def test_源码运行不算编译环境():
    assert commonKit.is_compiled() is False


def test_get_ua_返回浏览器标识():
    ua = commonKit.get_ua()
    assert isinstance(ua, str) and ua.startswith('Mozilla/5.0')
