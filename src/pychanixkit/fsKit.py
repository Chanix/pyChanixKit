import base64
import io
import logging
from pathlib import Path

from PIL import Image

logger: logging.Logger = logging.getLogger(__name__)

# 图标转 PNG 时的最大边长
_ICON_MAX_SIDE = 128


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