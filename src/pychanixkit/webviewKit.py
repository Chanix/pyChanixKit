import platform
import threading
from typing import Any


def get_ua_windows() -> str:
    """
    生成 Windows 上的浏览器 UA 字符串。

    从注册表读取本机 Edge（也就是 WebView2 运行时）的主版本号，让 UA 里的
    Chrome 版本与真实内核一致；注册表里取不到时退回 130。

    Returns:
        str: 形如 "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ... Chrome/130.0.0.0 Safari/537.36"。
    """
    import winreg

    # 非 Windows 平台的 typeshed 里 winreg 没有成员定义；本函数只在 Windows 上被调用
    reg: Any = winreg

    major_version = '130'  # 兜底主版本号
    guid = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    reg_paths = [
        rf'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{guid}',
        rf'SOFTWARE\Microsoft\EdgeUpdate\Clients\{guid}',
    ]

    found = False
    for root in (reg.HKEY_LOCAL_MACHINE, reg.HKEY_CURRENT_USER):
        if found:
            break
        for path in reg_paths:
            try:
                with reg.OpenKey(root, path) as key:
                    val, _ = reg.QueryValueEx(key, 'pv')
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
    # WKWebView 是 AppKit/WebKit 对象，只能在主线程创建；JSAPI 调用可能发生在工作线程，
    # 在工作线程创建会直接触发 SIGILL 崩溃。此时直接返回兜底 UA，避免整个进程崩溃。
    if threading.current_thread() is not threading.main_thread():
        return fallback_ua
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
