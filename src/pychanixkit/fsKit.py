import base64
from pathlib import Path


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
