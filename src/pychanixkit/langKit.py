from __future__ import annotations

import ctypes
import json
import locale
import logging
import os
import subprocess
import sys
import threading
from _thread import LockType

logger: logging.Logger = logging.getLogger(__name__)

_data: dict[str, str] = {}
_lock: LockType = threading.Lock()


# ---------------------------------------------------------------------------
# 语言检测
# ---------------------------------------------------------------------------

def _get_language_windows() -> str:
    """Windows：通过 API 获取当前用户界面语言，返回如 'zh_CN'。"""
    lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    return locale.windows_locale.get(lang_id, "")


def _get_language_macos() -> str:
    """macOS：读取 AppleLanguages 首选语言，返回如 'zh-Hans'。"""
    try:
        result = subprocess.run(
            ["defaults", "read", "-g", "AppleLanguages"],
            capture_output=True, text=True, check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""

    # 输出形如：
    # (
    #     "zh-Hans",
    #     en,
    #     "zh-Hant"
    # )
    for line in result.stdout.splitlines():
        token = line.strip().strip(",()").strip().strip('"')
        if token and token not in ("(", ")"):
            return token
    return ""


def _get_language_linux() -> str:
    """Linux / 其他 Unix：按优先级读取语言环境变量。"""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var)
        if val:
            # LANGUAGE 可能是 'zh_CN:en' 这样的列表，取第一个
            return val.split(":")[0]
    return ""


def get_system_language() -> str:
    """获取当前操作系统的语言原始值（各平台格式不同）。"""
    if sys.platform == "win32":
        return _get_language_windows()
    if sys.platform == "darwin":
        return _get_language_macos()
    return _get_language_linux()


# ---------------------------------------------------------------------------
# 语言解析：原始值 -> 候选键列表
# ---------------------------------------------------------------------------

DEFAULT_LANG: str = "en"

# 繁体标记：中文里出现任一即判为繁体，其余一律简体
TRADITIONAL_MARKERS: set[str] = {"hant", "tw", "hk", "mo"}


def _dedup(items: list[str]) -> list[str]:
    """保序去重。"""
    seen: set[str] = set()
    out: list[str] = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def resolve_language_candidates(raw: str,
                                default: str = DEFAULT_LANG) -> list[str]:
    """把平台原始语言值解析为按优先级排序的候选资源键列表。

    只产出候选顺序，不关心文件是否存在，由调用方按实际文件取舍。

    示例：
      'en_GB'       -> ['en_gb', 'en', default]
      'zh_TW'       -> ['zh_hant', 'zh_tw', 'zh', default]
      'zh'          -> ['zh_hans', 'zh', default]
      'ja_JP'       -> ['ja_jp', 'ja', default]
      'fr_FR'       -> ['fr_fr', 'fr', default]
      ''            -> [default]
    """
    if not raw:
        return [default]

    base = raw.split(".")[0].replace("-", "_").lower()
    parts = base.split("_")
    lang = parts[0]
    candidates: list[str] = []

    # ---- 中文：含 hant/tw/hk/mo 为繁体，其余简体 ----
    if lang == "zh":
        is_traditional = any(p in TRADITIONAL_MARKERS for p in parts[1:])
        candidates.append("zh_hant" if is_traditional else "zh_hans")
        # 地区变体（zh_tw / zh_hk / zh_cn ...），供按地区细分的语言包使用
        if len(parts) >= 2:
            candidates.append(f"zh_{parts[1]}")
        candidates.append("zh")
        candidates.append(default)
        return _dedup(candidates)

    # ---- 非中文：xx_yy -> xx -> default ----
    if len(parts) >= 2:
        candidates.append(f"{lang}_{parts[1]}")
    candidates.append(lang)
    candidates.append(default)
    return _dedup(candidates)


# ---------------------------------------------------------------------------
# 文本查找
# ---------------------------------------------------------------------------

def get_text(text: str) -> str:
    """用标签，即 "文字@位置" 的方式来进行多国语言文本的定位。

    例如 "Downloading...@dlkit:download:label1" 表示：该文本串在 dlkit 包的
    download 函数里面定义的 label1 中被使用。这样设计的目的在于能够精确定位到
    使用的位置，从而显示精准的文本内容。因某些场景中，同一个单词在不同的地方
    需要显示不同的字符串。同时，写程序代码的时候也不用担心冲突或混淆。

    为了防止错漏，本地字符串的查找使用推导的模式：

    1. 查找 "文字@位置" 对应的字符串，并返回该字符串；
    2. 查找 "文字" 对应的字符串，并返回该字符串；
    3. 直接返回 "文字"。

    写程序时，建议使用英语作为默认语言。

    Args:
        text (str): 待翻译的文本。可以是 "文字@位置" 形式，也可以是纯 "文字"。
            允许为空字符串或 None（见 Returns）。

    Returns:
        str: 命中语言包时返回对应译文；未命中时返回 `@` 之前的 "文字" 部分。
            当 `text` 为 None 时返回空字符串；当 `text` 不是 str 时返回其 str()
            形式（非 str 输入不参与查找）。

    Notes:
        - 查找受模块级锁保护，可在多线程环境下调用。
        - 若 `text` 不含 `@`，第 2 步和第 3 步等价，实现上会跳过重复查找。
    """
    if not isinstance(text, str) or not text:
        return str(text) if text is not None else ''

    with _lock:
        ret = _data.get(text)
        if ret is not None:
            return ret
        if '@' in text:
            ret = _data.get(text.split('@', 1)[0])
            if ret is not None:
                return ret
    return text.split('@', 1)[0]


# ---------------------------------------------------------------------------
# 语言包加载
# ---------------------------------------------------------------------------

def load_from_dict(data: dict, need_clear: bool = False) -> bool:
    """
    从 dict 加载语言包。

    适合语言包已内嵌在代码中（如 base64 解码后）或需要临时追加条目的场景。
    与 :func:`load_from_json_file` 共享同一份模块级 `_data`。

    Args:
        data (dict): 语言包内容，键为文本标签，值为译文。非 dict 会被拒绝。
        need_clear (bool, optional): 是否在加载前清空已有数据。默认为 False。
            为 False 时，新条目的同名键会覆盖旧值；为 True 时，先清空再整体替换。

    Returns:
        bool: 加载成功返回 True；`data` 不是 dict 时返回 False，且不改动现有数据。

    Notes:
        - 写入受模块级锁保护。
        - `need_clear=True` 时，清空与写入在同一把锁内完成，其他线程不会看到
          中间的空状态。
    """
    if not isinstance(data, dict):
        # noinspection unreachable-code
        logger.error('Language data must be a dict.')
        return False

    with _lock:
        if need_clear:
            _data.clear()
        _data.update(data)

    logger.debug(f'Loaded {len(data)} entries from dict.')
    return True


def load_from_json_file(file_path: str, encoding: str = 'utf-8-sig',
                        need_clear: bool = False) -> bool:
    """
    从本地 JSON 文件加载语言包。

    默认使用 'utf-8-sig' 以兼容 Windows 记事本的 BOM 格式。需要多次载入多个
    数据文件时，可先加载基础包，再加载特例包（`need_clear=False`，后者覆盖前者
    的同名键）；需要整体替换时传 `need_clear=True`。

    Args:
        file_path (str): JSON 语言包文件路径。
        encoding (str, optional): 文件编码，默认为 'utf-8-sig'。
        need_clear (bool, optional): 是否在加载前清空已有数据。默认为 False。
            语义与 :func:`load_from_dict` 一致。

    Returns:
        bool: 加载成功返回 True；文件不存在、JSON 解析失败、根节点不是对象、
            或其他 I/O 异常时返回 False。失败时现有 `_data` 保持不变
            （即使 `need_clear=True` 也不会先清空）。

    Notes:
        - 文件读取与 JSON 解析在锁外完成，只有写入 `_data` 时加锁，减少锁持有时间。
        - JSON 根节点必须是对象（dict），数组、字符串等根节点会被拒绝。
    """
    logger.debug(f'load_from_json_file {file_path}, {encoding}, {need_clear}')
    # noinspection broad-exception
    try:
        with open(file_path, encoding=encoding) as f:
            dict_from_file = json.load(f)
    except FileNotFoundError:
        logger.error(f'Language file not found: {file_path}')
        return False
    except json.JSONDecodeError:
        logger.error(f'Invalid JSON format in file: {file_path}')
        return False
    except Exception:
        logger.exception(f'Failed to load language file: {file_path}')
        return False

    if not isinstance(dict_from_file, dict):
        logger.error(f'Language file root must be a JSON object: {file_path}')
        return False

    return load_from_dict(dict_from_file, need_clear=need_clear)


def scan_language_files(lang_dir: str) -> set[str]:
    """扫描目录下所有 .json 文件，返回小写键集合（不含扩展名）。

    扫描失败（目录不存在、无权限等）时返回空集合并记录日志，不抛异常。
    """
    result: set[str] = set()
    try:
        for name in os.listdir(lang_dir):
            if name.lower().endswith(".json"):
                result.add(name[:-5].lower())
    except OSError:
        logger.exception(f'Failed to scan language dir: {lang_dir}')
    return result


# ---------------------------------------------------------------------------
# 高层入口：检测语言并加载
# ---------------------------------------------------------------------------

def init_language(lang_dir: str | None = None,
                  fallback_lang: str = DEFAULT_LANG,
                  encoding: str = 'utf-8-sig') -> str:
    """检测系统语言，按实际存在的文件加载语言包。

    加载顺序：
      1. 兜底语言包（`fallback_lang`，默认 'en'），保证任何文本都有基础译文；
      2. 候选列表中第一个实际存在的语言包（`need_clear=False`），覆盖兜底包
         中的同名键。

    例如系统为英式英语、目录中有 `en.json` 和 `en_gb.json`：
      - 先加载 `en.json`
      - 再加载 `en_gb.json`
    这样 `en_gb.json` 缺失的键自动回落到 `en.json`。

    Args:
        lang_dir (str | None): 语言包目录。为 None 时只解析语言、不加载文件，
            返回候选列表中的第一项（不保证该文件存在），适合调用方自行决定
            加载方式。
        fallback_lang (str): 兜底语言键，默认 'en'。
        encoding (str): JSON 文件编码，默认 'utf-8-sig'。

    Returns:
        str: 实际加载的语言键（候选列表中第一个存在文件的键）；若候选都
            不存在则返回 `fallback_lang`。`lang_dir=None` 时返回候选列表第一项。
    """
    raw = get_system_language()
    candidates = resolve_language_candidates(raw)
    logger.info(f'System language raw={raw!r}, candidates={candidates}')

    if lang_dir is None:
        return candidates[0]

    base_dir = lang_dir.rstrip('/\\')
    existing = scan_language_files(base_dir)
    logger.debug(f'Available language files: {sorted(existing)}')

    # 1. 兜底语言包
    if fallback_lang in existing:
        load_from_json_file(os.path.join(base_dir, f'{fallback_lang}.json'),
                            encoding=encoding)
    else:
        logger.warning(f'Fallback language pack missing: {fallback_lang}.json')

    # 2. 候选列表中第一个存在的包（跳过兜底本身，避免重复加载）
    for cand in candidates:
        if cand == fallback_lang:
            continue
        if cand in existing:
            load_from_json_file(os.path.join(base_dir, f'{cand}.json'),
                                encoding=encoding)
            return cand

    logger.info(f'No candidate language pack found, using fallback: {fallback_lang}')
    return fallback_lang


# ---------------------------------------------------------------------------
# 自测
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)-15s %(levelname)s %(threadName)s: %(message)s',
        force=True,
    )

    # ---- 候选列表验证 ----
    cases = [
        ("zh",          ["zh_hans", "zh", "en"]),
        ("zh_CN",       ["zh_hans", "zh_cn", "zh", "en"]),
        ("zh_SG",       ["zh_hans", "zh_sg", "zh", "en"]),
        ("zh-Hans",     ["zh_hans", "zh_hans", "zh", "en"]),   # 去重后同下
        ("zh-Hans-CN",  ["zh_hans", "zh_hans", "zh", "en"]),   # 去重后同下
        ("zh_TW",       ["zh_hant", "zh_tw", "zh", "en"]),
        ("zh_HK",       ["zh_hant", "zh_hk", "zh", "en"]),
        ("zh_MO",       ["zh_hant", "zh_mo", "zh", "en"]),
        ("zh-Hant",     ["zh_hant", "zh_hant", "zh", "en"]),
        ("zh-Hant-TW",  ["zh_hant", "zh_hant", "zh", "en"]),
        ("zh_XX",       ["zh_hans", "zh_xx", "zh", "en"]),
        ("en_US",       ["en_us", "en", "en"]),
        ("en_GB",       ["en_gb", "en", "en"]),
        ("en_AU",       ["en_au", "en", "en"]),
        ("en",          ["en", "en"]),
        ("ja_JP",       ["ja_jp", "ja", "en"]),
        ("ja",          ["ja", "en"]),
        ("de_DE",       ["de_de", "de", "en"]),
        ("ru_RU",       ["ru_ru", "ru", "en"]),
        ("fr_FR",       ["fr_fr", "fr", "en"]),
        ("",            ["en"]),
    ]
    print('候选列表验证:')
    ok = True
    for raw_case, expected in cases:
        got = resolve_language_candidates(raw_case)
        # 期望值手工写了未去重的中间态，这里用去重后比较更稳妥
        expected_dedup = _dedup(expected)
        status = 'OK  ' if got == expected_dedup else 'FAIL'
        if got != expected_dedup:
            ok = False
        print(f'  [{status}] {raw_case!r:14} -> {got} (期望 {expected_dedup})')
    print('全部通过\n' if ok else '存在失败用例\n')

    # ---- 文本查找验证 ----
    load_from_dict({
        'this is a text': '这是一行字符串',
        'this is a text@somewhere': '特殊指定的字符串',
    })

    print(get_text('this is a text@somewhere'))
    print(get_text('this is a text'))
    print(get_text('Text without defined@somewhere'))
    print(get_text('Text without defined'))

    # ---- 语言检测 ----
    raw = get_system_language()
    candidates = resolve_language_candidates(raw)
    print(f'\n系统语言原始值: {raw!r}')
    print(f'候选资源键:     {candidates}')