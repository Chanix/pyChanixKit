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

def test_目录统计_子目录不可读时跳过并继续(tmp_path, monkeypatch):
    (tmp_path / 'ok.bin').write_bytes(b'1234')
    (tmp_path / 'denied').mkdir()
    (tmp_path / 'denied' / 'x.bin').write_bytes(b'999999')

    real_scandir = fsKit.os.scandir

    def fake_scandir(path):
        if str(path).endswith('denied'):
            raise PermissionError('access denied')
        return real_scandir(path)

    monkeypatch.setattr(fsKit.os, 'scandir', fake_scandir)
    assert fsKit.sizeof(tmp_path) == 4          # 只统计可读部分，不抛异常


PNG_MAGIC = bytes([0x89]) + b'PNG'

def test_图标_ICO_转_PNG_并缩到_128(tmp_path):
    pytest.importorskip('PIL')
    from PIL import Image

    src = tmp_path / 'big.ico'
    Image.new('RGBA', (256, 256), (0, 128, 255, 255)).save(src, format='ICO', sizes=[(256, 256)])

    got = fsKit.icon_to_png_base64(src)
    assert got is not None
    raw = base64.b64decode(got)
    assert raw[:4] == PNG_MAGIC                      # 输出确实是 PNG
    out = tmp_path / 'out.png'
    out.write_bytes(raw)
    with Image.open(out) as im:
        assert im.size == (128, 128)                 # 超过 128 时等比缩到 128


def test_图标_小_ICO_不放大(tmp_path):
    pytest.importorskip('PIL')
    from PIL import Image

    src = tmp_path / 'small.ico'
    Image.new('RGBA', (16, 16), (255, 0, 0, 255)).save(src, format='ICO', sizes=[(16, 16)])

    got = fsKit.icon_to_png_base64(src)
    assert got is not None
    out = tmp_path / 'out.png'
    out.write_bytes(base64.b64decode(got))
    with Image.open(out) as im:
        assert im.size == (16, 16)                   # 不放大


def test_图标_多帧_ICO_取最大帧(tmp_path):
    pytest.importorskip('PIL')
    from PIL import Image

    src = tmp_path / 'a.ico'
    Image.new('RGBA', (256, 256), (0, 128, 255, 255)).save(
        src, format='ICO', sizes=[(16, 16), (32, 32), (256, 256)])

    got = fsKit.icon_to_png_base64(src)
    assert got is not None
    out = tmp_path / 'out.png'
    out.write_bytes(base64.b64decode(got))
    with Image.open(out) as im:
        assert im.size == (128, 128)                 # 取 256 那帧再缩到 128


def test_图标_只支持_ico_和_png(tmp_path):
    """契约：其他格式（含 BMP/JPG/ICNS）返回 None 并记 warning，不做隐式转换。"""
    f = tmp_path / 'a.bmp'
    f.write_bytes(b'BM' + bytes(100))
    assert fsKit.icon_to_png_base64(f) is None


def test_图标_损坏的_ICO_返回_None(tmp_path):
    f = tmp_path / 'broken.ico'
    f.write_bytes(b'not really an icon')
    assert fsKit.icon_to_png_base64(f) is None


def test_图标_大写扩展名也能识别(tmp_path):
    f = tmp_path / 'A.PNG'
    f.write_bytes(PNG_1PX)
    assert fsKit.icon_to_png_base64(f) is not None
