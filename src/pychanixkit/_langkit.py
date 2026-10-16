import logging
import json

logger = logging.getLogger(__name__)

__data: dict = {}


def load_from_file(file_path: str):
    logging.debug(f'load from {file_path}')
    global __data

    try:
        __data = {}
        with open(file_path, encoding='UTF-8') as f:
            __data = json.load(f)
    except Exception as e:
        print(f'{str(e)}')


def add_from_file(file_path: str):
    logging.debug(f'load from {file_path}')
    global __data

    try:
        with open(file_path, encoding='UTF-8') as f:
            __data.update(json.load(f))
    except Exception as e:
        print(f'{str(e)}')


# 用 文字@位置 的方式来进行多语言文本的定位
#   例如 "Downloading...@dlkit:download:label1" 表示：
#   这行文字，用在 dlkit 包的 download 函数里面定义的 label1 中。
# 这样的用意是为了能够精确定位到使用的位置，从而能够显示需要的东西。因为在某些场景中，同一个单词（意思）在不同的地方需要显示不同的字符串。
#   另外在写程序的时候也不用担心冲突或混淆
# 为了方式错漏，本地字符串的查找使用推导的模式：
#   1、查找 文字@位置
#   2、查找 文字@
#   3、返回 文字
# 写程序时，建议使用英语作为默认语言。
def get_text(text: str) -> str:
    ret = __data.get(text, None)
    if ret is not None:
        return ret

    # if ret is not None:
    #     logging.debug(f'{text.split("@", 1)[0]}@')
    #     return ret

    text_brfore_at = text.split("@", 1)[0]
    if ret is not None:
        logging.debug(f'{text_brfore_at}')
        return ret

    logger.debug(f'langkit get_text not found. --> {text}  {text_brfore_at}')
    return text_brfore_at


if __name__ == '__main__':
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)-15s %(levelname)s %(threadName)s: %(message)s',
        force=True,
    )

    load_from_file('D:\projects_python\CombineCluster\.res\lang\zh_CN.json')

    print(get_text('this is a text'))
