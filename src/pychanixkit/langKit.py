from __future__ import annotations

import json
import logging
import threading

logger: logging.Logger = logging.getLogger(__name__)

_data: dict[str, str] = {}
_lock = threading.Lock()


def get_text(text: str) -> str:
    """用标签，即 "文字@位置" 的方式来进行多国语言文本的定位。

    例如 "Downloading...@dlkit:download:label1" 表示：该文本串在 dlkit 包的
    download 函数里面定义的 label1 中被使用。这样设计的目的在于能够精确定位到
    使用的位置，从而显示精准的文本内容。因某些场景中，同一个单词在不同的地方
    需要显示不同的字符串。同时，写程序代码的时候也不用担心冲突或混淆。

    为了防止错漏，本地字符串的查找使用推导的模式：

    1. 查找 "文字@位置" 对应的字符串，并返回该字符串；
    2. 查找 "文字" 对应的字符串，并返回该字符串；
    3. 直接返回 "文字"。

    写程序时，建议使用英语作为默认语言。

    Args:
        text (str): 待翻译的文本。可以是 "文字@位置" 形式，也可以是纯 "文字"。
            允许为空字符串或 None（见 Returns）。

    Returns:
        str: 命中语言包时返回对应译文；未命中时返回 `@` 之前的 "文字" 部分。
            当 `text` 为 None 时返回空字符串；当 `text` 不是 str 时返回其 str()
            形式（非 str 输入不参与查找）。

    Notes:
        - 查找受模块级锁保护，可在多线程环境下调用。
        - 若 `text` 不含 `@`，第 2 步和第 3 步等价，实现上会跳过重复查找。
    """
    if not isinstance(text, str) or not text:
        return str(text) if text is not None else ''

    with _lock:
        ret = _data.get(text)
        if ret is not None:
            return ret
        if '@' in text:
            ret = _data.get(text.split('@', 1)[0])
            if ret is not None:
                return ret
    return text.split('@', 1)[0]


def load_from_dict(data: dict, need_clear: bool = False) -> bool:
    """
    从 dict 加载语言包。

    适合语言包已内嵌在代码中（如 base64 解码后）或需要临时追加条目的场景。
    与 :func:`load_from_json_file` 共享同一份模块级 `_data`。

    Args:
        data (dict): 语言包内容，键为文本标签，值为译文。非 dict 会被拒绝。
        need_clear (bool, optional): 是否在加载前清空已有数据。默认为 False。
            为 False 时，新条目的同名键会覆盖旧值；为 True 时，先清空再整体替换。

    Returns:
        bool: 加载成功返回 True；`data` 不是 dict 时返回 False，且不改动现有数据。

    Notes:
        - 写入受模块级锁保护。
        - `need_clear=True` 时，清空与写入在同一把锁内完成，其他线程不会看到
          中间的空状态。
    """
    if not isinstance(data, dict):
        logger.error('Language data must be a dict.')
        return False
    with _lock:
        if need_clear:
            _data.clear()
        _data.update(data)
    logger.debug(f'Loaded {len(data)} entries from dict.')
    return True


def load_from_json_file(file_path: str, encoding: str = 'utf-8-sig',
                        need_clear: bool = False) -> bool:
    """
    从本地 JSON 文件加载语言包。

    默认使用 'utf-8-sig' 以兼容 Windows 记事本的 BOM 格式。需要多次载入多个
    数据文件时，可先加载基础包，再加载特例包（`need_clear=False`，后者覆盖前者
    的同名键）；需要整体替换时传 `need_clear=True`。

    Args:
        file_path (str): JSON 语言包文件路径。
        encoding (str, optional): 文件编码，默认为 'utf-8-sig'。
        need_clear (bool, optional): 是否在加载前清空已有数据。默认为 False。
            语义与 :func:`load_from_dict` 一致。

    Returns:
        bool: 加载成功返回 True；文件不存在、JSON 解析失败、根节点不是对象、
            或其他 I/O 异常时返回 False。失败时现有 `_data` 保持不变
            （即使 `need_clear=True` 也不会先清空）。

    Notes:
        - 文件读取与 JSON 解析在锁外完成，只有写入 `_data` 时加锁，减少锁持有时间。
        - JSON 根节点必须是对象（dict），数组、字符串等根节点会被拒绝。
    """
    logger.debug(f'load_from_json_file {file_path}, {encoding}, {need_clear}')
    try:
        with open(file_path, encoding=encoding) as f:
            dict_from_file = json.load(f)
    except FileNotFoundError:
        logger.error(f'Language file not found: {file_path}')
        return False
    except json.JSONDecodeError:
        logger.error(f'Invalid JSON format in file: {file_path}')
        return False
    except Exception:
        logger.exception(f'Failed to load language file: {file_path}')
        return False

    if not isinstance(dict_from_file, dict):
        logger.error(f'Language file root must be a JSON object: {file_path}')
        return False

    return load_from_dict(dict_from_file, need_clear=need_clear)


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)-15s %(levelname)s %(threadName)s: %(message)s',
        force=True,
    )

    load_from_dict({
        'this is a text': '这是一行字符串',
        'this is a text@somewhere': '特殊指定的字符串',
    })

    print(get_text('this is a text@somewhere'))
    print(get_text('this is a text'))
    print(get_text('Text without defined@somewhere'))
    print(get_text('Text without defined'))
