import logging
import math
import os
import time
import urllib
import webview

import PySimpleGUI as sg
from langkit import get_text as _L

loading_html = """
<html>
<head>
    <style>
        body {
            font-family: Consolas, Monaco, monospace;
            font-size: 9px;
            background-color: lightgrey;
        }

        progress[value] {
            /* Reset the default appearance */
            margin-top: 0.8em;
            margin-bottom: 0.8em;
            -webkit-appearance: none;
            appearance: none;

            width: 400px;
            height: 15px;
        }

        progress[value]::-webkit-progress-bar {
            background-color: #eee;
            border-radius: 2px;
            box-shadow: 0 2px 5px rgba(0, 0, 0, 0.25) inset;
        }
    </style>
</head>

<body>
    <script>
        function set_caption(caption) {
            document.getElementById('caption').innerText = caption;
        }
        function set_process_bar(v) {
            document.getElementById('progress_bar').setAttribute('value', Math.min(v, 100));
        }
        function set_info(info) {
            document.getElementById('info').innerText = info;
        }
        function set_detail(detail) {
            document.getElementById('detail').innerText = detail;
        }
    </script>
    <div style="margin: 1em;" class="pywebview-drag-region">
        <div><label id="caption">&nbsp;</label></div>
        <div><label id="detail">&nbsp;</label></div>
        <div><progress id="progress_bar" max="100" value="0"></div>
        <div><span id="info">&nbsp;</span></div>
    </div>
</body>

</html>
"""
logger = logging.getLogger(__name__)


class ui_base:
    def __init__(self, url, filename):
        self._url = url
        self._filename = filename
        self._start_ts = time.time()

    def on_receive(self, block_num=1, block_size=1, total_size=None):
        """
         block_num  : int, optional
             到目前为止传输的块 [default: 1].
         block_size : int, optional
             每个块的大小  [default: 1].
         total_size : int, optional
             文件总大小 . 如果[default: None]保持不变.
         """
        pass

    def on_complete(self):
        pass

    def on_error(self, e: Exception):
        pass

    def on_destroy(self):
        pass

    def on_start(self):
        pass


class ui_none(ui_base):
    pass


class ui_cli(ui_base):
    pass


class ui_gui(ui_base):
    def __init__(self, url, filename, caption):
        layout = [
            [sg.Text(caption, key='label_info')],
            [sg.Text(f'{url}', key='label_1')],
            [sg.ProgressBar(100, orientation='h', size=(60, 10), key='progressbar')],
            # [sg.Text('', key='label_3')],
            [sg.Text(_L('Connecting...@dlkit'), key='label_4')],
        ]
        self._window: sg.Window = sg.Window('', layout, no_titlebar=True, keep_on_top=True)
        # 这里做个缓存，避免多次调用效率降低。
        self.__text_label_4 = _L('File Length: {}, Downloaded: {}%, Speed: {}/S@dlkit')

        super().__init__(url, filename)

    def on_receive(self, block_num=1, block_size=1, total_size=None):
        precent = min(100, block_size * block_num * 100 / total_size)
        self._window['progressbar'].UpdateBar(int(precent))

        self._window['label_4'].update(
            value=self.__text_label_4.format(
                f'{pybyte(total_size):>8}',
                f'{int(block_size * block_num * 100 / total_size): >3d}',
                f'{pybyte((block_size * block_num) / (time.time() - self._start_ts)):>8}'
            ))

    def on_complete(self):
        self._window.hide()
        pass

    def on_error(self, e: Exception):
        logging.warning(str(e))

    def on_destroy(self):
        self._window.close()

    def on_start(self):
        event, values = self._window.read(timeout=10)


class ui_webview(ui_base):
    def __init__(self, url, filename, caption):
        self._window = webview.create_window(
            '',
            html=loading_html,
            width=880,
            height=190,
            confirm_close=False,
            hidden=False,
            on_top=True,
            frameless=True,
            draggable=True,
        )

        self._window.evaluate_js(f'set_caption("{caption}");')
        self._window.evaluate_js(f'set_info("{_L("Connecting...@dlkit")}");')

        # 这里做个缓存，避免多次调用效率降低。
        self.__text_info = _L('File Length: {}, Downloaded: {}%, Speed: {}/S@dlkit')

        super().__init__(url, filename)

    def on_receive(self, block_num=1, block_size=1, total_size=None):
        precent = min(100, block_size * block_num * 100 / total_size)
        info = self.__text_info.format(
            f'{pybyte(total_size):>8}',
            f'{int(block_size * block_num * 100 / total_size): >3d}',
            f'{pybyte((block_size * block_num) / (time.time() - self._start_ts)):>8}'
        )
        self._window.evaluate_js(f'set_process_bar({precent});')
        self._window.evaluate_js(f'set_info("{info}");')

        logging.debug(f'webview receive! {precent} {info}')

    def on_complete(self):
        self._window.hide()
        pass

    def on_error(self, e: Exception):
        logging.warning(str(e))

    def on_destroy(self):
        self._window.hide()
        self._window.destroy()

    def on_start(self):
        self._window.show()


def pybyte(size: float, dot: int = 2):
    size = float(size)
    format = f'%.{dot}f'

    # 位 比特 bit
    if 0 <= size < 1:
        human_size = f'{format % round(size / 0.125, dot)} b'
    # 字节 字节 Byte
    elif 1 <= size < 1024:
        human_size = f'{format % round(size, dot)}  B'
    # 千字节 千字节 Kilo Byte
    elif math.pow(1024, 1) <= size < math.pow(1024, 2):
        human_size = f'{format % round(size / math.pow(1024, 1), dot)} KB'
    # 兆字节 兆 Mega Byte
    elif math.pow(1024, 2) <= size < math.pow(1024, 3):
        human_size = f'{format % round(size / math.pow(1024, 2), dot)} MB'
    # 吉字节 吉 Giga Byte
    elif math.pow(1024, 3) <= size < math.pow(1024, 4):
        human_size = f'{format % round(size / math.pow(1024, 3), dot)} GB'
    # 太字节 太 Tera Byte
    elif math.pow(1024, 4) <= size < math.pow(1024, 5):
        human_size = f'{format % round(size / math.pow(1024, 4), dot)} TB'
    # 拍字节 拍 Peta Byte
    elif math.pow(1024, 5) <= size < math.pow(1024, 6):
        human_size = f'{format % round(size / math.pow(1024, 5), dot)} PB'
    # 艾字节 艾 Exa Byte
    elif math.pow(1024, 6) <= size < math.pow(1024, 7):
        human_size = f'{format % round(size / math.pow(1024, 6), dot)} EB'
    # 泽它字节 泽 Zetta Byte
    elif math.pow(1024, 7) <= size < math.pow(1024, 8):
        human_size = f'{format % round(size / math.pow(1024, 7), dot)} ZB'
    # 尧它字节 尧 Yotta Byte
    elif math.pow(1024, 8) <= size < math.pow(1024, 9):
        human_size = f'{format % round(size / math.pow(1024, 8), dot)} YB'
    # 千亿亿亿字节 Bront Byte
    elif math.pow(1024, 9) <= size < math.pow(1024, 10):
        human_size = f'{format % round(size / math.pow(1024, 9), dot)} BB'
    # 百万亿亿亿字节 Dogga Byte
    elif math.pow(1024, 10) <= size < math.pow(1024, 11):
        human_size = f'{format % round(size / math.pow(1024, 10), dot)} NB'
    # 十亿亿亿亿字节 Dogga Byte
    elif math.pow(1024, 11) <= size < math.pow(1024, 12):
        human_size = f'{format % round(size / math.pow(1024, 11), dot)} DB'
    # 万亿亿亿亿字节 Corydon Byte
    elif math.pow(1024, 12) <= size:
        human_size = f'{format % round(size / math.pow(1024, 12), dot)} CB'
    # 负数
    else:
        raise ValueError('{}() takes number than or equal to 0, but less than 0 given.'.format(pybyte.__name__))

    return human_size


def download_file(**kwargs):
    url: str = kwargs.pop('url', None)
    if url is None:
        raise IOError('download_file() error, url not set!')

    file_name: str = kwargs.pop('file_name', os.path.basename(url))
    if file_name is None:
        return None, 'download_file() error, file_name not set!'

    caption: str = kwargs.pop('caption', _L('Downloading...@dlkit'))
    ui_mode: str = kwargs.pop('ui_mode', 'noui')

    match ui_mode:
        case 'gui':
            ui: ui_base = ui_gui(url, file_name, caption)
        case 'webview':
            ui: ui_base = ui_webview(url, file_name, caption)
        case 'cli':
            ui: ui_base = ui_cli(url, file_name)
        case _:
            ui: ui_base = ui_none(url, file_name)

    try:
        ui.on_start()
        urllib.request.urlretrieve(url, filename=file_name, reporthook=ui.on_receive)
        ui.on_complete()
        return os.path.abspath(file_name)
    except Exception as e:
        ui.on_error(e)
        raise IOError(e)
    finally:
        ui.on_destroy()


if __name__ == '__main__':
    sg.set_options(font=('Tahoma', 9))
    logging.basicConfig(level=logging.DEBUG)

    filename = 'R:/aaa.tmp'
    # url = 'http://update.combinecluster.com/packages/win/smartmontools-7.3-1.tar.gz'
    url = 'https://dldir1.qq.com/qqfile/qq/PCQQ9.7.6/QQ9.7.6.28989.exe'
    # url = f'http://update.CombineCluster.com/update/win/CombineGuiDemo.exe.gz'
    # url = 'http://dl.combinecluster.com/CombineFullFarmer.exe.7z'
    # url = 'http://update.combinecluster.com/update/win/CombineGuiDemo.exe.gz'

    aaa = download_file(url=url, file_name=filename, ui_mode='gui')
    print(aaa)
