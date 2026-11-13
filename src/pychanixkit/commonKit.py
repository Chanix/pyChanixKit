import random
import socket
import sys
import os

def parse_arg_to_dict(argv: list[str] | None = None) -> dict[str, str]:
    """解析命令行参数，支持 --key value 和 --key=value 两种形式。

    - 选项前缀支持 '-' 和 '--'。
    - 遇到单独的 '--' 时终止选项解析，其后的 token 全部视为值/位置参数。
    - 一个选项后跟多个非选项 token 时，用空格拼接为一个值。
    - 重复 key 后者覆盖前者。
    - 无值选项记为 ''。
    - 孤儿值（前面没有 key 的 token）被忽略。
    """
    tokens = (sys.argv if argv is None else argv)[1:]
    ret: dict[str, str] = {}
    i, n = 0, len(tokens)

    while i < n:
        tok = tokens[i]

        # 终止符：'--' 之后不再解析为选项
        if tok == '--':
            i += 1
            while i < n:
                # 这里按需处理位置参数；当前策略：忽略
                i += 1
            break

        if not tok.startswith('-'):
            i += 1                       # 孤儿值：忽略
            continue

        k = tok.lstrip('-')
        i += 1

        if '=' in k:                     # --key=value
            k, _, val = k.partition('=')
            if k:
                ret[k] = val
            continue

        vals = []                        # --key value1 value2 ...
        while i < n and not tokens[i].startswith('-') and tokens[i] != '--':
            vals.append(tokens[i])
            i += 1
        if k:
            ret[k] = ' '.join(vals)

    return ret

# 当前运行是否编译过
def is_compiled() -> bool:
    """
    是否在打包编译环境中运行，支持 pyinstaller 和 nuitka。

    :return: 如果是打包编译过的返回 True，否则返回 False。
    :rtype: bool
    """
    # 如何判断当前被编译过了？
    #       pyinstall       getattr(sys, 'frozen', False) = True
    #       nuitka          '__compiled__' in globals()
    # if_frozen = getattr(sys, 'frozen', False)
    # if_nuitka = '__compiled__' in globals()
    # Nuitka 编译后的程序会在 sys.flags 中添加 nuitka 标志，值为 1：
    #       is_nuitka = getattr(sys.flags, 'nuitka', 0) == 1
    # Nuitka 会向 sys 模块注入版本信息属性 nuitka_version：
    #       is_nuitka = hasattr(sys, 'nuitka_version')
    # Nuitka 会在编译后的模块中设置 __compiled__ 字典，包含编译元数据（如 nuitka_version）：
    return ('__compiled__' in globals()) or (getattr(sys, 'frozen', False))


def is_onefile() -> bool:
    """
    是否打包编译环境后的单文件模式，仅支持 nuitka。

    :return: 如果是单文件模式返回 True，否则返回 False。
    :rtype: bool
    """
    # TODO 当前只验证了 win 系统
    # onefile 模式下 nuitka 会创建系统环境变量：
    # NUITKA_ONEFILE_PARENT : 父进程号（就是 onefile 打包文件的进程号，这个进程解压文件到临时目录，并开启子进程执行真正的可执行文件）
    # NUITKA_ONEFILE_DIRECTORY : onefile 打包文件的目录路径
    return "NUITKA_ONEFILE_PARENT" in os.environ


def find_free_port_for_webview(host: str = '127.0.0.1', min_port: int = 1025, max_port: int | None = None,
                               max_retries: int = 20) -> int:
    """专为 pywebview 定制的空闲端口查找器"""

    # 1. 自动分配模式（最推荐：速度快、100%由OS保障无冲突）
    if max_port is None:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # 允许端口在快速释放后立刻被 pywebview 重复绑定
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, 0))
            port = s.getsockname()[1]
            return port
        except OSError as e:
            raise RuntimeError(f"操作系统自动分配端口失败: {e}")
        finally:
            s.close()  # 必须关闭，交给 pywebview 重新绑定

    # 2. 手动指定范围模式
    if min_port > max_port:
        raise ValueError(f"最小端口 ({min_port}) 不能大于最大端口 ({max_port})")

    total_range = max_port - min_port + 1
    actual_retries = min(max_retries, total_range)
    tested_ports = set()

    while len(tested_ports) < actual_retries:
        port = random.randint(min_port, max_port)
        if port in tested_ports:
            continue
        tested_ports.add(port)

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return port
        except OSError:
            continue
        finally:
            s.close()  # 测试成功也必须关闭

    raise RuntimeError(f"在 {min_port}-{max_port} 范围内重试 {actual_retries} 次后，未找到可用端口。")
