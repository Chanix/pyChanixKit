import os.path
import re
import socket
import sys
import time
import urllib.request

import PySimpleGUI as sg


# 当前是否运行于编辑后的可执行文件状态
def is_compiled():
    # 如何判断当前被编译过了？
    #       pyinstall       getattr(sys, 'frozen', False) = True
    #       nuitka          '__compiled__' in globals()
    # if_frozen = getattr(sys, 'frozen', False)
    # if_nuitka = '__compiled__' in globals()
    return (getattr(sys, 'frozen', False)) or ('__compiled__' in globals())


# 检查端口是否已经被占用
def is_port_in_use(port, host='127.0.0.1'):
    # s = None
    # try:
    #     s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    #     s.settimeout(1)
    #     s.connect((host, int(port)))
    #     return True
    # except socket.error:
    #     return False
    # finally:
    #     if s:
    #         s.close()

    try:
        with socket.socket() as sock:
            sock.bind((host, port))
            return False
    except:
        return True


# 随机获取一个可用端口
def get_random_port_for_listen():
    start_port = 50000
    for i in range(10000):
        if is_port_in_use(start_port + i) is False:
            return start_port + i


# ------------------------------------------------------------------------------------------------------------------
# 设置 PySimpleGUI theme
# ------------------------------------------------------------------------------------------------------------------
sg.theme('SystemDefault1')
sg.set_options(font=('Tahoma', 9))

os_platform: str = re.sub("[0-9]", "", sys.platform)

app_home: str = os.path.dirname(os.path.realpath(sys.argv[0]))
app_filename: str = os.path.basename(sys.argv[0])
app_filepath: str = os.path.join(app_home, app_filename)
app_start_timestamp: float = time.time()


def get_free_port():
    sock = socket.socket()
    sock.bind(('', 0))
    ip, port = sock.getsockname()
    sock.close()
    return port


if __name__ == '__main__':
    ts_start = time.time()
    print(is_port_in_use(3434, '0.0.0.0'))
    ts_end = time.time()
    print(ts_end - ts_start);

    # ts_start = time.time()
    # print(get_free_port())
    # ts_end = time.time()
    # print(ts_end - ts_start);
    pass
