import base64
import hashlib
import io
import logging
import sys
import zlib
from pathlib import Path

from PIL import Image

logger: logging.Logger = logging.getLogger(__name__)

# 图标转 PNG 时的最大边长
_ICON_MAX_SIDE = 128

EXT_ICON: str = {
    'win32': 'ico',
    'darwin': 'icns',
}.get(sys.platform, 'png')

EXT_BIN: str = {
    'win32': 'exe',
    'darwin': 'bin',
}.get(sys.platform, 'bin')


def crc32(filename: str, chunk_size: int = 64 * 1024) -> str:
    """
    计算指定文件的 crc32 校验和
    """
    checksum = 0
    with open(filename, 'rb') as f:
        while chunk := f.read(chunk_size):
            checksum = zlib.crc32(chunk, checksum)
    return f"{checksum & 0xffffffff:08x}"


def sha256(filename: str, chunk_size: int = 64 * 1024) -> str:
    """
    计算指定文件的 sha256 校验和
    """
    h = hashlib.sha256()
    with open(filename, 'rb') as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def len2str4human(length: int) -> str:
    """
    将文件的字节数长度转换为人类可读的字符串
    """
    suffixes = ['', 'K', 'M', 'G', 'T', 'P', 'E', 'Z', 'Y']
    suffix_index = 0

    while length >= 1024 and suffix_index < len(suffixes) - 1:
        length /= 1024.0
        suffix_index += 1

    return f'{length:.2f} {suffixes[suffix_index]}B'


def sizeof(path: str) -> int:
    """
    获取指定文件或者目录的大小（字节数）
    """
    path_obj: Path = Path(path)
    if path_obj.is_file():
        # 如果是文件，返回文件大小
        return path_obj.stat().st_size
    elif path_obj.is_dir():
        # 如果是目录，递归计算所有文件的总大小
        total_size = 0
        for sub_path in path_obj.rglob('*'):  # rglob 递归地遍历目录
            if sub_path.is_file():
                total_size += sub_path.stat().st_size
        return total_size
    else:
        # 如果路径不存在或不是文件也不是目录，抛出异常
        raise ValueError(f"The specified path {path} does not exist or is not a file or directory.")


def sizeofInStr4human(path: str) -> str:
    """
    获取指定文件或者目录的大小（类可读字符串）
    """
    return len2str4human(sizeof(path))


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

    Args:
        icon_path (Path | str): ICO 或 PNG 文件路径。

    Returns:
        str | None: PNG 的 base64 字符串；文件不存在、格式不支持或读取失败返回 None。
    """
    path = Path(icon_path)
    if not path.is_file():
        return None

    # PNG 直接读字节，避免无意义的重新编码
    if path.suffix.lower() == '.png':
        try:
            return base64.b64encode(path.read_bytes()).decode('ascii')
        except OSError as e:
            logger.warning(f'Read PNG failed [{path}]: {e}')
            return None

    try:
        img: Image.Image = Image.open(path)
        img.load()

        # ICO 多帧时取最大帧
        sizes = img.info.get('sizes')
        if sizes is not None:
            sizes_list = list(sizes)
            max_size = max(sizes_list, key=lambda s: s[0] * s[1])
            img = img.getimage(max_size)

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
