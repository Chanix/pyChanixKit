from __future__ import annotations

import logging
import os
import platform
import random
import socket
import sys

logger: logging.Logger = logging.getLogger(__name__)


def parse_arg_to_dict(argv: list[str] | None = None) -> dict[str, str]:
    """解析命令行参数，支持 --key value 和 --key=value 两种形式。

    - 选项前缀支持 '-' 和 '--'；单独的 '-' 会被忽略。
    - 遇到单独的 '--' 时终止选项解析，其后的 token 全部忽略。
    - 一个选项后跟多个非选项 token 时，用空格拼接为一个值。
    - 重复 key 后者覆盖前者。
    - 无值选项记为 ''。
    - 孤儿值（前面没有 key 的 token）被忽略。
    - 不做引号解析；带空格的参数请由上层用 shlex.split 预处理。
    - 不支持短选项组合（如 -abc 视为 key 'abc'）。

    Args:
        argv (list[str] | None): 参数列表（含程序名）。为 None 时使用 sys.argv。

    Returns:
        dict[str, str]: 解析后的键值对。
    """
    tokens = (sys.argv if argv is None else argv)[1:]
    ret: dict[str, str] = {}
    i, n = 0, len(tokens)

    while i < n:
        tok = tokens[i]

        if tok == '--':
            break

        if not tok.startswith('-') or tok == '-':
            i += 1
            continue

        k = tok.lstrip('-')
        i += 1

        if not k:
            continue

        if '=' in k:
            k, _, val = k.partition('=')
            if k:
                ret[k] = val
            continue

        vals: list[str] = []
        while i < n and not tokens[i].startswith('-') and tokens[i] != '--':
            vals.append(tokens[i])
            i += 1
        ret[k] = ' '.join(vals)

    return ret


def is_compiled() -> bool:
    """
    是否在打包编译环境中运行，支持 PyInstaller 和 Nuitka。

    Returns:
        bool: 打包编译环境返回 True，源码运行返回 False。
    """
    if getattr(sys, 'frozen', False):
        return True
    if '__compiled__' in globals():
        return True
    if getattr(sys.flags, 'nuitka', 0) == 1:
        return True
    if hasattr(sys, 'nuitka_version'):
        return True
    return False


def is_nuitka_onefile() -> bool:
    """
    是否 Nuitka 单文件（onefile）模式。

    PyInstaller 的 onefile 模式不适用本函数，请用 sys._MEIPASS 判断。

    Returns:
        bool: Nuitka onefile 模式返回 True，否则 False。
    """
    return "NUITKA_ONEFILE_PARENT" in os.environ


def find_free_port_for_webview(host: str = '127.0.0.1',
                               min_port: int = 1025,
                               max_port: int | None = None,
                               max_retries: int = 20) -> int:
    """
    为 pywebview 查找一个空闲端口。

    @warning
    这是“尽力而为”的查找，不是原子操作。返回端口后到 pywebview 实际 bind
    之间，端口可能被其他进程抢走。pywebview 启动失败时应重试。
    Windows 下 SO_REUSEADDR 语义与 Linux 不同，此函数只做基础检查。

    Args:
        host (str): 绑定的地址，应与 pywebview 实际绑定的地址一致。
        min_port (int): 手动范围模式的最小端口（含）。
        max_port (int | None): 最大端口（含）。为 None 时使用 OS 自动分配。
        max_retries (int): 手动范围模式下最多尝试的端口数。

    Returns:
        int: 可用的端口号。

    Raises:
        RuntimeError: 自动分配失败，或手动范围模式重试后无可用端口。
        ValueError: min_port > max_port。
    """
    if max_port is None:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, 0))
            return s.getsockname()[1]
        except OSError as e:
            raise RuntimeError(f"操作系统自动分配端口失败: {e}") from e
        finally:
            s.close()

    if min_port > max_port:
        raise ValueError(f"最小端口 ({min_port}) 不能大于最大端口 ({max_port})")

    # 只随机抽 max_retries 个候选，不把整段端口范围铺成列表：
    # 64511 个端口时，list(range)+shuffle 约 19.6ms，random.sample 约 0.008ms
    span = max_port - min_port + 1
    candidates = random.sample(range(min_port, max_port + 1), k=max(0, min(max_retries, span)))
    tested = 0

    for port in candidates:
        tested += 1
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return port
        except OSError:
            continue
        finally:
            s.close()

    raise RuntimeError(
        f"在 {min_port}-{max_port} 范围内重试 {tested} 次后，未找到可用端口。"
    )


def get_ua_windows() -> str:
    """
    生成 Windows 上的浏览器 UA 字符串。

    从注册表读取本机 Edge（也就是 WebView2 运行时）的主版本号，让 UA 里的
    Chrome 版本与真实内核一致；注册表里取不到时退回 130。

    Returns:
        str: 形如 "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ... Chrome/130.0.0.0 Safari/537.36"。
    """
    import winreg

    major_version = '130'  # 兜底主版本号
    guid = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    reg_paths = [
        rf'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{guid}',
        rf'SOFTWARE\Microsoft\EdgeUpdate\Clients\{guid}',
    ]

    found = False
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        if found:
            break
        for path in reg_paths:
            try:
                with winreg.OpenKey(root, path) as key:
                    val, _ = winreg.QueryValueEx(key, 'pv')
                    if isinstance(val, str) and val:
                        first_part = val.split('.')[0]
                        if first_part.isdigit():
                            major_version = first_part
                            found = True
                            break
            except OSError:
                continue

    return (
        f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        f'AppleWebKit/537.36 (KHTML, like Gecko) '
        f'Chrome/{major_version}.0.0.0 Safari/537.36'
    )


def get_ua_macos() -> str:
    """
    生成 macOS 上的浏览器 UA 字符串。

    优先向系统 WebKit 索取真实的 userAgent（需要 PyObjC 的 WebKit 模块），
    取不到时退回固定的 Safari 串。只在 macOS 上有意义。

    Returns:
        str: 浏览器 UA；任何异常都退回固定串，不抛异常。
    """
    fallback_ua = (
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
        'AppleWebKit/605.1.15 (KHTML, like Gecko)'
    )
    try:
        import WebKit

        wv = WebKit.WKWebView.alloc().initWithFrame_configuration_(
            ((0, 0), (0, 0)), WebKit.WKWebViewConfiguration.alloc().init()
        )
        ua = wv.valueForKey_('userAgent')
        return str(ua) if ua else fallback_ua
    except Exception:
        return fallback_ua


def get_ua_linux() -> str:
    """
    生成 Linux 上的浏览器 UA 字符串。

    优先从 WebKitGTK 读取真实 userAgent（gi 绑定的 WebKit2，依次试 4.1 / 4.0），
    取不到时退回固定的 Ubuntu x86_64 串。只在 Linux 上有意义。

    Returns:
        str: 浏览器 UA；任何异常都退回固定串，不抛异常。
    """
    fallback_ua = (
        'Mozilla/5.0 (X11; Ubuntu; Linux x86_64) '
        'AppleWebKit/605.1.15 (KHTML, like Gecko)'
    )
    try:
        import gi

        for ver in ('4.1', '4.0'):
            try:
                gi.require_version('WebKit2', ver)
                break
            except ValueError:
                continue
        from gi.repository import WebKit2

        ua = WebKit2.Settings.new().get_user_agent()
        return ua if ua else fallback_ua
    except Exception:
        return fallback_ua


def get_ua() -> str:
    """
    按当前平台返回浏览器 UA 字符串。

    给 pywebview 之类需要 UA 的组件用：Windows 从注册表凑出 Edge 版本，
    macOS / Linux 向系统 WebKit 索取，未知平台用固定的 Chrome 串兜底。

    Returns:
        str: 与当前平台匹配的浏览器 UA；任何情况下都不抛异常。
    """
    system = platform.system()

    if system == 'Windows':
        base_ua = get_ua_windows()
    elif system == 'Darwin':
        base_ua = get_ua_macos()
    elif system == 'Linux':
        base_ua = get_ua_linux()
    else:
        base_ua = (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/130.0.0.0 Safari/537.36'
        )

    return base_ua
