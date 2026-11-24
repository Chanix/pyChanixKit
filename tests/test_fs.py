"""fsKit：尺寸格式化、目录统计、校验和、文本读取、图标转换。"""
import base64
import sys

import pytest

from pychanixkit import fsKit

# 1×1 透明 PNG
PNG_1PX = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAE'
    'hQGAhKmMIQAAAABJRU5ErkJggg=='
)


@pytest.mark.parametrize('value,expected', [
    (0, '0.00 B'),
    (1, '1.00 B'),
    (1023, '1023.00 B'),
    (1024, '1.00 KB'),
    (1536, '1.50 KB'),
    (1024 ** 2, '1.00 MB'),
    (1024 ** 3, '1.00 GB'),
    (-1, '0.00 B'),
])
def test_人类可读尺寸(value, expected):
    assert fsKit.len2str4human(value) == expected


def test_目录统计_文件(tmp_path):
    f = tmp_path / 'a.txt'
    f.write_bytes(b'12345')
    assert fsKit.sizeof(f) == 5


def test_目录统计_空目录(tmp_path):
    d = tmp_path / 'empty'
    d.mkdir()
    assert fsKit.sizeof(d) == 0


def test_目录统计_嵌套累加(tmp_path):
    (tmp_path / 'a').mkdir()
    (tmp_path / 'a' / 'b').mkdir()
    (tmp_path / 'x.bin').write_bytes(b'1234')
    (tmp_path / 'a' / 'y.bin').write_bytes(b'123456')
    (tmp_path / 'a' / 'b' / 'z.bin').write_bytes(b'12')
    assert fsKit.sizeof(tmp_path) == 12


def test_目录统计_路径不存在(tmp_path):
    with pytest.raises(FileNotFoundError):
        fsKit.sizeof(tmp_path / 'nope')


def test_sizeof_in_str4human_与_len2str_一致(tmp_path):
    f = tmp_path / 'a.bin'
    f.write_bytes(b'x' * 2048)
    assert fsKit.sizeof_in_str4human(f) == '2.00 KB'


def test_旧名仍可用(tmp_path):
    f = tmp_path / 'a.bin'
    f.write_bytes(b'x' * 2048)
    assert fsKit.sizeofInStr4human(f) == fsKit.sizeof_in_str4human(f)


def test_校验和_已知向量(tmp_path):
    f = tmp_path / 'hello.txt'
    f.write_bytes(b'hello')
    assert fsKit.sha256(f) == '2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824'
    assert fsKit.crc32(f) == '3610a686'


def test_校验和_大文件分块(tmp_path):
    f = tmp_path / 'big.bin'
    f.write_bytes(b'ab' * 100_000)
    assert fsKit.sha256(f, chunk_size=1024) == fsKit.sha256(f)


def test_读取_base64(tmp_path):
    f = tmp_path / 'a.bin'
    f.write_bytes(b'hello')
    assert base64.b64decode(fsKit.read_file_in_base64(f)) == b'hello'


def test_read_text_quietly_成功(tmp_path):
    f = tmp_path / 'a.txt'
    f.write_text('中文 ok', encoding='utf-8')
    assert fsKit.read_text_quietly(f) == '中文 ok'


def test_read_text_quietly_带_BOM(tmp_path):
    f = tmp_path / 'bom.txt'
    f.write_bytes(b'\xef\xbb\xbfhello')
    assert fsKit.read_text_quietly(f) == 'hello'


def test_read_text_quietly_文件不存在(tmp_path):
    assert fsKit.read_text_quietly(tmp_path / 'nope.txt') is None


def test_read_text_quietly_编码不符返回_None(tmp_path):
    f = tmp_path / 'gbk.txt'
    f.write_bytes('中文'.encode('gbk'))
    assert fsKit.read_text_quietly(f) is None


def test_图标_PNG_直通(tmp_path):
    f = tmp_path / 'a.png'
    f.write_bytes(PNG_1PX)
    got = fsKit.icon_to_png_base64(f)
    assert got is not None
    assert base64.b64decode(got) == PNG_1PX


def test_图标_文件不存在(tmp_path):
    assert fsKit.icon_to_png_base64(tmp_path / 'nope.png') is None


def test_图标_不支持的格式(tmp_path):
    f = tmp_path / 'a.txt'
    f.write_text('not an icon', encoding='utf-8')
    assert fsKit.icon_to_png_base64(f) is None


def test_图标_扩展名常量与平台匹配():
    expected = {'win32': '.ico', 'darwin': '.icns'}.get(sys.platform, '.png')
    assert fsKit.EXT_ICON == expected
