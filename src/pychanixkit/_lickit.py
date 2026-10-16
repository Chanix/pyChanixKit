import hashlib
import logging
import os
import re
import sys
import time

import commonkit

device_id: str = ''

#
# 	获得当前运行机器的机器特征码（硬件标识）
#
# 	机器特征码由几个机器特征而来，可用的机器特征应满足下面的条件：
# 		1、与用户无关
# 		2、与操作系统无关
# 		3、硬件特征稳定不变，不容易伪造。
# 		4、多次运行不影响软件的性能。
# 		5、可以很方便的从硬件检测软件中读取，方便核对。
#
#   为了保证 win linux 等多个系统通用，因此只用了 DMI 信息中主板和系统的信息。
#       这里的通用包含两个含义：
#           1、函数通用，能够在多个操作系统运行；
#           2、同一台设备，无论什么操作系统运行后得到的值应该一致。
#   以上述信息作为种子，再加上我们自己定义的 salt，做一个消息摘要，这个消息摘要就作为硬件的硬件标识，长度定为 128 位。
#
# 	在实际使用发现，有些硬件厂商没有完全按照规范来做，导致硬件的标识是一样的。
# 	这样就导致当用户是批量购机，机器的配置完全一样的情况下，有可能出现机器特征完全一致的情况。
#       主板一致，CPU 一致，C 盘序列号一致
# 	例如用户 拾玖 的一批机器，20 多台，机器特征码都完全相同，很另人郁闷。
#   另外，存在 DMI 修改工具，导致本策略失效。
#
#   不用 CPU 的原因：同一型号的CPU，编号是相同的，用户会有更换 CPU 的需求。
#   不用 C 盘序列号的原因：用户会有换系统盘的需求。
#   不用网卡 MAC 的原因：系统可能有多网卡，计算起来麻烦，另外 MAC 也是可以修改的。
#
#
# 	我想，如果能加上 MAC 地址，应该能尽量避免，但是这里有风险。用户可以修改 MAC 地址，同时，加装网卡、虚拟网卡等情况下也比较麻烦。
# 	如果规定是第一张网卡，并加入校验，可能可以解决一部分问题，
# 		但是如果用户系统没有网卡呢？？？
# 		如果增加了网卡，要逐个网卡运算一次，效率有点低下……
# 		如果修改了机器特征的取值方法，原来使用到本模块的应用就不正常了……
# 	想来想去，在没有想到理论上完美的逻辑之前，先暂时不动了。
# 关于 CPU
#   如果限制 CPU 的话，只能限制不能更换 CPU 种类。目前的 CPU 同一个型号的序列号是相同的。
#   用户更换 CPU 也算是正常行为吧。
#   要不就放弃对 CPU 的控制？
#
# OurHardWorkByTheseWordsGuardedPleaseDontSteal.
# C:/Windows/System32/wbem/WMIC.exe
# /usr/sbin/dmidecode
# wmic csproduct get Vendor                         dmidecode -s system-manufacturer
# wmic csproduct get Name                           dmidecode -s system-product-name
# wmic csproduct get Version                        dmidecode -s system-version
# wmic csproduct get IdentifyingNumber              dmidecode -s system-serial-number
# wmic csproduct get UUID                           dmidecode -s system-uuid
# wmic baseboard get Manufacturer                   dmidecode -s baseboard-manufacturer
# wmic baseboard get Product                        dmidecode -s baseboard-product-name
# wmic baseboard get Version                        dmidecode -s baseboard-version
# wmic baseboard get SerialNumber                   dmidecode -s baseboard-serial-number
# wmic cpu get Name                                 dmidecode -s processor-version
def get_device_id() -> str:
    if device_id != '' and device_id is not None:
        return device_id

    key_system = ''
    key_board = ''
    key_cpu = ''

    os_type = sys.platform
    # ┍━━━━━━━━━━━━━━━━━━━━━┯━━━━━━━━━━━━━━━━━━━━━┑
    # │ System              │ Value               │
    # ┝━━━━━━━━━━━━━━━━━━━━━┿━━━━━━━━━━━━━━━━━━━━━┥
    # │ Linux               │ linux or linux2 (*) │
    # │ Windows             │ win32               │
    # │ Windows/Cygwin      │ cygwin              │
    # │ Windows/MSYS2       │ msys                │
    # │ Mac OS X            │ darwin              │
    # │ OS/2                │ os2                 │
    # │ OS/2 EMX            │ os2emx              │
    # │ RiscOS              │ riscos              │
    # │ AtheOS              │ atheos              │
    # │ FreeBSD 7           │ freebsd7            │
    # │ FreeBSD 8           │ freebsd8            │
    # │ FreeBSD N           │ freebsdN            │
    # │ OpenBSD 6           │ openbsd6            │
    # │ AIX                 │ aix (**)            │
    # ┕━━━━━━━━━━━━━━━━━━━━━┷━━━━━━━━━━━━━━━━━━━━━┙
    # (*) Prior to Python 3.3, the value for any Linux version is always linux2; after, it is linux.
    # (**) Prior Python 3.8 could also be aix5 or aix7; use sys.platform.startswith()
    if os_type == 'win32':
        cmd = r'C:\Windows\System32\wbem\WMIC.exe'
        key_system = \
            os.popen(f'{cmd} csproduct get Vendor,Name,Version,IdentifyingNumber,UUID').read().split('\n', 1)[1]
        key_board = \
            os.popen(f'{cmd} baseboard get Manufacturer,Product,Version,SerialNumber').read().split('\n', 1)[1]
        key_cpu = os.popen(f'{cmd} cpu get Name').read().split('\n', 1)[1]
    elif os_type == 'linux':
        cmd = '/usr/sbin/dmidecode'
        key_system = '{3}{1}{4}{0}{2}'.format(
            os.popen(f'{cmd} -s system-manufacturer').read(),
            os.popen(f'{cmd} -s system-product-name').read(),
            os.popen(f'{cmd} -s system-version').read(),
            os.popen(f'{cmd} -s system-serial-number').read(),
            os.popen(f'{cmd} -s system-uuid').read()
        )

        key_board = '{0}{1}{3}{2}'.format(
            os.popen(f'{cmd} -s baseboard-manufacturer').read(),
            os.popen(f'{cmd} -s baseboard-product-name').read(),
            os.popen(f'{cmd} -s baseboard-version').read(),
            os.popen(f'{cmd} -s baseboard-serial-number').read()
        )
        key_cpu = os.popen(
            f'{cmd} -s processor-version').read()
    else:
        pass

    key_system = re.sub(r'\s+', '', key_system.lower())
    key_board = re.sub(r'\s+', '', key_board.lower())
    key_cpu = re.sub(r'\s+', '', key_cpu.lower())

    salt = hashlib.md5(
        f'OurHardWork{key_cpu}ByTheseWordsGuarded{key_board}Please{key_system}DontSteal.'.encode(
            encoding='UTF-8')).hexdigest()

    dev_id = '{}{}{}{}'.format(
        hashlib.md5(f'{salt}{key_system}{key_board}{key_cpu}'.encode(encoding='UTF-8')).hexdigest(),
        hashlib.md5(f'{salt}{key_system}'.encode(encoding='UTF-8')).hexdigest(),
        hashlib.md5(f'{salt}{key_board}'.encode(encoding='UTF-8')).hexdigest(),
        hashlib.md5(f'{salt}{key_cpu}'.encode(encoding='UTF-8')).hexdigest(),
    )

    return dev_id


device_id: str = get_device_id()


# 本地授权检查时使用的授权文件名（建议使用全路径名）
# 默认为当前目录下的 subscribe.txt
_config_lic_file = os.path.join(commonkit.app_home, 'subscribe.txt')
# 网络授权检查使用的网址
_config_lic_url = 'http://127.0.0.1/lic/check'


# 对工具进行设置
#   file        本地读取的授权文件地址，建议为绝对地址
#   url         网络验证授权API地址，一般用 http 或者 https 的
def configure(**kwargs):
    global _config_lic_file
    global _config_lic_url

    _config_lic_file = kwargs.pop('file', _config_lic_file)
    _config_lic_url = kwargs.pop('url', _config_lic_url)


# 授权码的结构
#   授权码的前几位是固定的，表明授权到期日和加密方式
#   之后是不定长的，通过这样的方式，在运营期间可以通过变换校验方式的办法来改变授权码的计算结果，防止被破解。
#   同时不影响已授权的用户
#   只需要定期更换客户端的函数，就可以了。
#   要换个方式授权也简单，增加一个加密函数然后挂接到 get_expiry_ts 里面去就可以了。
#       0-7		8	授权到期日
#       8-16		8	校验方法
#   Parameters:
#       expires		到期日（字符串 YYYYmmdd）
#       dev_id		设备编号（机器特征码）          默认为本机特征码
#       salt		盐（可缺省）                  默认随便生成一个 32 位的字符串
def _fx00000010(expires: str, dev_id: str = '', salt: str = '') -> str:
    if dev_id == '':
        dev_id = device_id
    if salt == '':
        salt = hashlib.md5(str(time.time()).encode(encoding='UTF-8')).hexdigest()

    method = '00000010'

    code1 = hashlib.md5(f'{method}|{expires}^{dev_id}|{salt}'.encode(encoding='UTF-8')).hexdigest()
    code2 = hashlib.md5(f'{method}${expires}@{dev_id}${code1}'.encode(encoding='UTF-8')).hexdigest()
    code3 = hashlib.md5(f'{method}#{expires}*{dev_id}#{code2}'.encode(encoding='UTF-8')).hexdigest()

    return f'{expires}{method}{salt}{code1}{code2}{code3}'


# 读取本地授权文件，返回授权码
#   file_to_read 指定要读取的文件，如果没有指定，那么使用默认值 lic_file 指定。
#   本函数一定有返回值，无论读取是否成功，都会返回一个字符串。
#   失败或者意外情况下，返回 ''
def _get_lic_from_file(file_to_read=''):
    if file_to_read == '':
        file_to_read = _config_lic_file

    lic_code = ''
    try:
        with open(file_to_read, 'r') as f:
            lic_code = f.read()
    except Exception as e:
        return None

    return lic_code


# ----------------------------------------------------------------------------------------------------------------------
# 获取授权到期日的时间戳
# ----------------------------------------------------------------------------------------------------------------------
#   获取本机器的注册码
#   校验注册码是否合法
#   返回注册码的到期日（时间戳），无授权或者授权已到期则返回 0 或 负数
# ----------------------------------------------------------------------------------------------------------------------
def get_expiry_ts(lic_check=None):
    lic_check = _get_lic_from_file() if lic_check is None else lic_check

    if lic_check is None:
        logging.warning('Invalid lic code, could not be None.')
        return -1

    # 先通过一些简单的逻辑判断，把明显到期或者不合法的字符串过滤掉。
    # 尽量减少验证授权码的计算，从而提升效率。
    #   授权码长度一定大于 16 位。
    if len(lic_check) < 16:
        logging.warning('Invalid lic code, length < 16')
        return -1

    #   授权码中记录的时间已经到了
    #       这里比较的是本地时间，涉及到时区，无所谓了，最多多给用户几天也就是了。
    str_expires = lic_check[0:8]
    if int(time.strftime("%Y%m%d", time.localtime())) > int(str_expires):
        logging.warning(f'lic code expires: {str_expires}.')
        return -2

    lic_right = ''
    match lic_check[8:16]:
        case "00000010":
            if len(lic_check) == 144:
                lic_right = _fx00000010(str_expires, device_id, lic_check[16:48])
            else:
                return -101
        case _:
            return -301

    if lic_right != lic_check:
        return -999

    return int(time.mktime(time.strptime(f'{str_expires} 235959', "%Y%m%d %H%M%S")))


device_id: str = get_device_id()

# if __name__ == '__main__':
#     print(get_device_id())
