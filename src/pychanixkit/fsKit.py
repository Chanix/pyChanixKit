import base64
from pathlib import Path
from PIL import Image


def read_file_in_base64(path: Path | str) -> str:
    """
    把指定文件读取为 base64 字符串。

    Args:
        path: 文件路径。

    Returns:
        base64 编码的字符串（不含 data URL 前缀）。

    Raises:
        FileNotFoundError: 文件不存在。
        OSError: 读取失败。
    """
    return base64.b64encode(Path(path).read_bytes()).decode('ascii')


def icon_to_png_base64(icon_path: str) -> str | None:
    """
    读取 ICO / PNG 图标，转为 PNG base64。

    @info
    WebKitGTK 对某些合法 ICO 的解码有 bug（悬停重绘空白），
    统一转 PNG 后前端显示，规避平台差异。

    多帧 ICO 取最大帧，超过 128 时等比缩到 128（不放大），
    兼顾清晰度和 base64 体积。

    Args:
        icon_path (str): ICO 或 PNG 文件路径。

    Returns:
        str | None: PNG 的 base64 字符串；文件不存在或读取失败返回 None。

    @since 25.5.1.1
    """
    import base64
    import io

    path = Path(icon_path)
    if not path.is_file():
        return None

    # PNG 直接读字节，避免无意义的重新编码
    if path.suffix.lower() == '.png':
        return base64.b64encode(path.read_bytes()).decode('ascii')

    # ICO 读最大帧转 PNG
    img: Image.Image = Image.open(path)
    sizes = img.info.get('sizes')
    if sizes is not None:
        sizes_list = list(sizes)
        max_size = max(sizes_list, key=lambda s: s[0] * s[1])
        img = img.getimage(max_size)  # type: ignore[attr-defined]
    else:
        img = img.convert('RGBA')

    if img.mode != 'RGBA':
        img = img.convert('RGBA')

    # 限制最大边长 128，等比缩放，不放大
    max_side = 128
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return base64.b64encode(buf.getvalue()).decode('ascii')