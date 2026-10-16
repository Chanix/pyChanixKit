import getopt
import gzip
import json
import logging
import os.path
import shutil
import sys
import time

import PySimpleGUI as sg
import commonkit
import dlkit
import requests
from langkit import get_text as _L

# 版本信息下载地址
_config_url_check: str = 'http://127.0.0.1/$[bin]_$[platform]-$[stamp].json'
# 更新文件下载地址
_config_url_download: str = 'http://127.0.0.1/$[platform]/$[bin]-$[version].gz'
# 本地下载临时目录
_config_dir_download: str = '.update'
# 检查版本时的重试次数
_config_check_max_retries: int = 3
# 当前本地版本
_config_local_version: str = '0.0.0.0'
# 用户交互方式
_config_ui_mode: str = 'noui'


def configure(**kwargs) -> None:
    global _config_url_check
    global _config_url_download
    # global _config_dir_download
    global _config_check_max_retries
    global _config_local_version
    global _config_ui_mode

    _config_url_check = kwargs.pop('url_check', _config_url_check)
    _config_url_download = kwargs.pop('url_download', _config_url_download)
    # _config_dir_download = kwargs.pop('dir_download', _config_dir_download)
    _config_check_max_retries = kwargs.pop('check_max_retries', _config_check_max_retries)
    _config_local_version = kwargs.pop('local_version', _config_local_version)
    _config_ui_mode = kwargs.pop('ui_mode', _config_ui_mode)


def get_server_version(ui_mode=_config_ui_mode) -> str | None:
    server_version = None

    url = _config_url_check
    url = url.replace('$[platform]', commonkit.os_platform)
    url = url.replace('$[bin]', commonkit.app_filename)
    url = url.replace('$[stamp]', str(int(time.time() / 300)))

    try:
        logging.debug(f'Getting version information from {url}')
        # timeout=(3.05, 27) 元组，第一个是 connect，第二个是 read
        resp = None
        for i in range(_config_check_max_retries):
            try:
                resp = requests.get(url, timeout=(10, 10))
                break
            except Exception as e:
                # if (i > _config_check_max_retries):
                #     raise IOError(f'Getting version error, max-retry reached. {str(e)}')
                logging.warning(f'Getting version error, retry {i}. {str(e)}')
                time.sleep(0.2)

        if resp.status_code != 200:
            raise IOError(f'Getting version error, server return {resp.status_code}')

        server_version = json.loads(resp.text.strip()).get('version', None)
    except Exception as e:
        logging.warning(f'get_server_version Error, return None. {str(e)}')
        server_version = None

    logging.debug(f'Get version from server : {server_version}')
    return server_version


def check_and_download() -> None:
    # 下载下来的更新包，解压后，应该的可执行文件名称
    update_file = os.path.join(commonkit.app_home, _config_dir_download, commonkit.app_filename)
    # 检查是否已经有下载下来的新版本可执行文件。
    # 如果没有，说明当前正常状态，那么进行更新检查、下载等处理
    # 如果有，说明当前刚升级完成，或者升级出现了问题，因此将其删除掉，恢复到正常环境。
    if os.path.exists(update_file):
        logging.debug('There is new version file in update dir, try to delete it.')
        try:
            os.remove(update_file)
        except Exception as e:
            logging.warning('remove updated file err')
    else:
        window: sg.Window = None
        server_version: str = None

        match _config_ui_mode:
            case 'gui':
                layout = [
                    [sg.Text(_L('Checking update, please wait...'), key='label_info')],
                ]
                window: sg.Window = sg.Window('', layout, no_titlebar=True)
                window.read(timeout=10)
                server_version = get_server_version()
                window.close()
            case _:
                server_version = get_server_version()

        # 获取错误或者不需要更新
        if server_version is None or server_version == '' or server_version == _config_local_version:
            return

        try:
            logging.info('Update needed!')

            # 创建下载需要用到的目录
            dir_update_download = os.path.join(commonkit.app_home, _config_dir_download)
            try:
                os.makedirs(dir_update_download)
            except FileExistsError as e:
                logging.debug(f'目录已存在 {dir_update_download}。')

            url = _config_url_download
            url = url.replace('$[platform]', commonkit.os_platform)
            url = url.replace('$[bin]', commonkit.app_filename)
            url = url.replace('$[version]', server_version)

            file_update_download = os.path.join(dir_update_download, f'{os.path.basename(url)}')

            logging.debug(f'Start to download, {url} ===> {file_update_download}')
            dlkit.download_file(url=url, file_name=file_update_download, ui_mode='gui',
                                caption=_L('Downloading update {}...@updatekit'.format(server_version)))

            gzfile_name = os.path.join(file_update_download)
            gzunzip2_name = os.path.join(dir_update_download, commonkit.app_filename)
            logging.debug(f'Start to gunzip {gzfile_name} to {gzunzip2_name}')
            with gzip.open(gzfile_name, 'rb') as f_in:
                with open(gzunzip2_name, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)

            logging.debug(f'Remove file {gzfile_name}')
            os.remove(gzfile_name)

            logging.debug(f'Call {gzunzip2_name} --update')
            # TODO
            # TODO os.startfile 只支持 win, linux 和 mac 下的需要额外的工作！！！
            os.startfile(gzunzip2_name, arguments='--update')

            sys.exit(0)

        except Exception as e:
            logging.warning(f'ERROR update, ignored. {str(e)}')


def run() -> None:
    # 非打包环境，忽略更新。
    if not commonkit.is_compiled():
        return

    logging.debug('Checking argv, if has -u --update ...')
    match commonkit.os_platform:
        case 'win':
            do_win()
        case _:
            logging.warning('auto update in this platform not done yet!!!')


def do_win():
    # 如果当前可执行文件被传入了 -u 或者 --update 参数
    #   说明本次运行的可执行文件是被下载到 .update 的新版程序，只是不在原来（正确）的位置上。
    #   因此：
    #       1、将当前的可执行文件覆盖复制到原来旧版的位置，这样原来的位置就是新版程序了；
    #       2、运行原来位置的可执行文件（已经被覆盖成新版的可执行文件了）
    #       3、退出当前运行的程序
    if_args_has_update = False
    if_args_has_update = False
    update_arg_value = None
    try:
        opts, argv = getopt.getopt(sys.argv[1:], 'huv', ['help', 'update', 'version'])
    except getopt.GetoptError:
        return

    for opt, arg in opts:
        if opt in ("-u", "--update"):
            logging.debug(f'have --update para! arg is [{arg}]')
            if_args_has_update = True
            update_arg_value = arg
            break

    if if_args_has_update:
        # ---------------------------------------------------------------------------------------------------------------
        # There is -u --update in system argv, copy(overwrite) myself to the original exe.
        # ---------------------------------------------------------------------------------------------------------------
        # wait few seconds, get some time let caller to exit or the exe will be locked, can not been copied.
        time.sleep(0.5)

        now_bin = commonkit.app_filepath
        target_bin = os.path.join(commonkit.app_home, '..', commonkit.app_filename)

        logging.debug(f"Overwrite file: {now_bin} ===> {target_bin}")
        attempts = 0
        success = False
        while attempts < 15 and not success:
            try:
                shutil.copyfile(now_bin, target_bin)
                success = True
            except Exception as e:
                logging.warning(f'copy myself error {attempts}')
                time.sleep(0.3)
                attempts = attempts + 1

        if not success:
            logging.warning(f'Can not copy {now_bin} to {target_bin}, update fail, ignored.')
            return

        logging.debug(f"run new version====> {target_bin}")
        # Run new exe from original path.
        # TODO os.startfile only for win!!!
        os.startfile(f'{target_bin}')
        sys.exit(0)
    else:
        # ---------------------------------------------------------------------------------------------------------------
        # There is no -u --update in system argv, do normal update.
        # ---------------------------------------------------------------------------------------------------------------
        check_and_download()
