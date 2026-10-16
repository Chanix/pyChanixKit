import hashlib
from binascii import b2a_hex, a2b_hex

from Crypto.Cipher import AES

__default_salt = 'CryptKit by Chanix'


def md5(plain_text: str) -> str:
    return hashlib.md5(plain_text.encode(encoding='UTF-8')).hexdigest()


# 加密函数，如果text不足16位就用空格补足为16位，
# 如果大于16当时不是16的倍数，那就补足为16的倍数。
def encrypt_str(plain_text: str, password: str) -> str:
    bytes_plain_text = plain_text.encode('utf-8')
    # 这里密钥key 长度必须为16（AES-128）,
    # 24（AES-192）,或者32 （AES-256）Bytes 长度
    # 目前AES-128 足够目前使用
    length = 16
    count = len(bytes_plain_text)
    if count < length:
        add = (length - count)
        # \0 backspace
        # text = text + ('\0' * add)
        bytes_plain_text = bytes_plain_text + ('\0' * add).encode('utf-8')
    elif count > length:
        add = (length - (count % length))
        # text = text + ('\0' * add)
        bytes_plain_text = bytes_plain_text + ('\0' * add).encode('utf-8')

    cryptor = AES.new(md5(f'{password}|{__default_salt}').encode('utf-8'), AES.MODE_ECB)

    # 因为AES加密时候得到的字符串不一定是ascii字符集的，输出到终端或者保存时候可能存在问题
    # 所以这里统一把加密后的字符串转化为16进制字符串
    return b2a_hex(cryptor.encrypt(bytes_plain_text)).decode('utf-8')


# 解密后，去掉补足的空格用strip() 去掉
def decrypt_str(cipher_text: str, password: str) -> str:
    cryptor = AES.new(md5(f'{password}|{__default_salt}').encode('utf-8'), AES.MODE_ECB)
    plain_text = cryptor.decrypt(a2b_hex(cipher_text))
    # return plain_text.rstrip('\0')
    return bytes.decode(plain_text, 'utf-8').rstrip('\0')


if __name__ == '__main__':
    passwd = 'keyskeyskeyskeys'
    data = '123456789098765'
    e = encrypt_str(data, passwd)  # 加密
    d = decrypt_str(e, passwd)  # 解密
    print("加密:", e)
    print("解密:", d)
