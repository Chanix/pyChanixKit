import json
import logging

logger: logging.Logger = logging.getLogger(__name__)

_data: dict = {}


def get_text(text: str) -> str:
    """用标签，即 “文字@位置” 的方式来进行多国语言文本的定位。
      例如 "Downloading...@dlkit:download:label1" 表示：该文本串，在 dlkit 包的 download 函数里面定义的 label1 中被使用。
    这样设计的目的在于能够精确定位到使用的位置，从而显示精准的文本内容。
      因某些场景中，同一个单词在不同的地方需要显示不同的字符串。
      同时，写程序代码的时候也不用担心冲突或混淆。
    为了防止错漏，本地字符串的查找使用推导的模式：
      1、查找 “文字@位置” 对应的字符串，并返回该字符串；
      2、查找 “文字” 对应的字符串，并返回该字符串；
      3、直接返回 “文字”；
    写程序时，建议使用英语作为默认语言。
    """
    ret = _data.get(text, None)
    if ret is None:
        text_before_at = text.split("@", 1)[0]
        ret = _data.get(text_before_at, None)
        if ret is None:
            ret = text_before_at

    return ret


def load_from_json_file(file_path: str, encoding: str = 'utf-8-sig', need_clear: bool = False):
    """从本地 JSON 文件加载语言包。

    默认使用 'utf-8-sig' 以兼容 Windows 记事本的 BOM 格式。

    need_clear 指定是否将原来的数据清空。如果不清空，则新装载会替换原来的。利用这个特性可以多次载入多个数据文件。
        例如：先装载基本，然后装载特例。
    """
    logger.debug(f'load_from_json_file {file_path}, {encoding}, {need_clear}')

    try:
        with open(file_path, encoding=encoding) as f:
            dict_from_file: dict = json.load(f)

        if need_clear:
            _data.clear()

        _data.update(dict_from_file)

    except FileNotFoundError:
        logger.error(f'Language file not found: {file_path}')
    except json.JSONDecodeError:
        logger.error(f'Invalid JSON format in file: {file_path}')
    except Exception:
        # 使用 exception 会自动记录完整的报错堆栈信息
        logger.exception(f'Failed to load language file: {file_path}')

    return False


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)-15s %(levelname)s %(threadName)s: %(message)s',
        force=True,
    )

    # load_from_file('D:\projects_python\CombineCluster\.res\lang\zh_CN.json')

    _data['this is a text'] = '这是一行字符串'
    _data['this is a text@somewhere'] = '特殊指定的字符串'

    print(get_text('this is a text@somewhere'))
    print(get_text('this is a text'))
    print(get_text('Text without defined@somewhere'))
    print(get_text('Text without defined'))
