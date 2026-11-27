import base64
import io
import logging
import os
import sys
import zlib
from pathlib import Path
from typing import Any

logger: logging.Logger = logging.getLogger(__name__)

# 图标转 PNG 时的最大边长
_ICON_MAX_SIDE = 128

# 哈希/校验计算的分块大小
_HASH_CHUNK_SIZE = 64 * 1024

# 当前平台的图标扩展名
EXT_ICON: str = {
    'win32': '.ico',
    'darwin': '.icns',
}.get(sys.platform, '.png')

EXT_BIN: str = {
    'win32': '.exe',
    'darwin': '.bin',
}.get(sys.platform, '.bin')


def _iter_chunks(filename: Path | str, chunk_size: int):
    """按块读取文件内容，供各校验和函数复用。"""
    with Path(filename).open('rb') as f:
        while chunk := f.read(chunk_size):
            yield chunk


def crc32(filename: Path | str, chunk_size: int = _HASH_CHUNK_SIZE) -> str:
    """
    计算指定文件的 CRC32 校验和。

    Args:
        filename (Path | str): 文件路径。
        chunk_size (int): 分块大小，默认 64KB。

    Returns:
        str: 8 位小写十六进制字符串。

    Raises:
        FileNotFoundError: 文件不存在。
        OSError: 读取失败。
    """
    checksum = 0
    for chunk in _iter_chunks(filename, chunk_size):
        checksum = zlib.crc32(chunk, checksum)
    return f"{checksum & 0xffffffff:08x}"


def sha256(filename: Path | str, chunk_size: int = _HASH_CHUNK_SIZE) -> str:
    """
    计算指定文件的 SHA-256 校验和。

    Args:
        filename (Path | str): 文件路径。
        chunk_size (int): 分块大小，默认 64KB。

    Returns:
        str: 64 位小写十六进制字符串。

    Raises:
        FileNotFoundError: 文件不存在。
        OSError: 读取失败。
    """
    import hashlib  # 用时再导入：hashlib 会拉起 _hashlib 扩展，约 80ms

    h = hashlib.sha256()
    for chunk in _iter_chunks(filename, chunk_size):
        h.update(chunk)
    return h.hexdigest()


def len2str4human(length: int) -> str:
    """
    将字节数转换为人类可读的字符串（如 '1.50 MB'）。

    Args:
        length (int): 字节数，负数按 0 处理。

    Returns:
        str: 带单位的字符串，保留两位小数。
    """
    if length < 0:
        length = 0

    suffixes = ['', 'K', 'M', 'G', 'T', 'P', 'E', 'Z', 'Y']
    suffix_index = 0
    value = float(length)

    while value >= 1024 and suffix_index < len(suffixes) - 1:
        value /= 1024.0
        suffix_index += 1

    return f'{value:.2f} {suffixes[suffix_index]}B'


def sizeof(path: Path | str) -> int:
    """
    获取指定文件或目录的大小（字节数）。

    目录只统计文件内容总和，不含目录自身元数据；符号链接不跟随，
    指向文件的符号链接按链接本身大小计入；无权限的子项跳过并记 warning。

    Args:
        path (Path | str): 文件或目录路径。

    Returns:
        int: 字节数。

    Raises:
        FileNotFoundError: 路径不存在。
    """
    path_obj = Path(path)

    if path_obj.is_file():
        return path_obj.stat().st_size

    if path_obj.is_dir():
        # os.scandir 递归：每个目录项只 stat 一次，比 os.walk 后再 stat 少一半系统调用
        total = 0
        stack: list[Path | str] = [path_obj]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as entries:
                    for entry in entries:
                        try:
                            if entry.is_symlink():
                                # 符号链接不跟随，按链接自身大小计入
                                total += entry.stat(follow_symlinks=False).st_size
                            elif entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=False):
                                total += entry.stat(follow_symlinks=False).st_size
                        except OSError as e:
                            logger.warning(f'sizeof stat failed [{entry.path}]: {e}')
            except OSError as e:
                logger.warning(f'sizeof scandir failed [{current}]: {e}')
        return total
    raise FileNotFoundError(f'Path not found: {path}')


def sizeof_in_str4human(path: Path | str) -> str:
    """
    获取指定文件或目录的大小（人类可读字符串）。

    Args:
        path (Path | str): 文件或目录路径。

    Returns:
        str: 形如 "1.50 KB" 的字符串。

    Raises:
        FileNotFoundError: 路径不存在。
    """
    return len2str4human(sizeof(path))


# 兼容旧名（驼峰写法），新代码请用 sizeof_in_str4human
sizeofInStr4human = sizeof_in_str4human


def read_file_in_base64(path: Path | str) -> str:
    """
    把指定文件读取为 base64 字符串。

    Args:
        path (Path | str): 文件路径。

    Returns:
        str: base64 编码的字符串（不含 data URL 前缀）。

    Raises:
        FileNotFoundError: 文件不存在。
        OSError: 读取失败。
    """
    return base64.b64encode(Path(path).read_bytes()).decode('ascii')


def icon_to_png_base64(icon_path: Path | str) -> str | None:
    """
    读取 ICO / PNG 图标，转为 PNG base64。

    WebKitGTK 对某些合法 ICO 的解码有 bug（悬停重绘空白），
    统一转 PNG 后前端显示，规避平台差异。

    多帧 ICO 取最大帧，超过 128 时等比缩到 128（不放大），
    兼顾清晰度和 base64 体积。

    仅支持 ICO 和 PNG；ICNS 等格式请先用 icnsutil 转换，本函数返回 None。

    Args:
        icon_path (Path | str): ICO 或 PNG 文件路径。

    Returns:
        str | None: PNG 的 base64 字符串；文件不存在、格式不支持或读取失败返回 None。
    """
    path = Path(icon_path)
    if not path.is_file():
        return None

    suffix = path.suffix.lower()
    if suffix not in ('.png', '.ico'):
        logger.warning(f'Unsupported icon format [{path}], only .ico/.png supported')
        return None

    # PNG 直接读字节，避免无意义的重新编码
    if suffix == '.png':
        try:
            return base64.b64encode(path.read_bytes()).decode('ascii')
        except OSError as e:
            logger.warning(f'Read PNG failed [{path}]: {e}')
            return None

    try:
        from PIL import Image  # 用时再导入：Pillow 只在图标转换时需要

        img: Any = Image.open(path)
        img.load()

        # ICO 多帧时取最大帧
        if img.format == 'ICO':
            sizes = img.info.get('sizes')
            getimage = getattr(img, 'getimage', None)
            if sizes and callable(getimage):
                sizes_list = list(sizes)
                max_size = max(sizes_list, key=lambda s: s[0] * s[1])
                img = getimage(max_size)

        if img.mode != 'RGBA':
            img = img.convert('RGBA')

        # 限制最大边长 128，等比缩放，不放大
        if max(img.size) > _ICON_MAX_SIDE:
            img.thumbnail((_ICON_MAX_SIDE, _ICON_MAX_SIDE),
                          Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        img.save(buf, format='PNG')
        return base64.b64encode(buf.getvalue()).decode('ascii')

    except Exception as e:
        logger.warning(f'Icon convert failed [{path}]: {e}')
        return None


def read_text_quietly(file: Path | str, encoding: str = 'utf-8-sig') -> str | None:
    """
    从文件中读取字符串，出现任何问题返回 None
    Args:
        file: 文件路径名
        encoding: 编码格式，默认为 utf-8-sig

    Returns:
        文件字符串内容或 None
    """

    try:
        return Path(file).read_text(encoding=encoding)
    except OSError:
        return None
    except UnicodeDecodeError as e:
        logger.warning(f'Failed to decode event js [{file}]: {e}')
        return None
