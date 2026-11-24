"""langKit：语言候选解析、语言包加载顺序、文本查找。"""
import json
import pathlib

import pytest

from pychanixkit import langKit


@pytest.mark.parametrize('raw,expected', [
    ('zh', ['zh_hans', 'zh', 'en']),
    ('zh_CN', ['zh_hans', 'zh_cn', 'zh', 'en']),
    ('zh_SG', ['zh_hans', 'zh_sg', 'zh', 'en']),
    ('zh-Hans', ['zh_hans', 'zh', 'en']),
    ('zh-Hans-CN', ['zh_hans', 'zh_cn', 'zh', 'en']),
    ('zh_TW', ['zh_hant', 'zh_tw', 'zh', 'en']),
    ('zh_HK', ['zh_hant', 'zh_hk', 'zh', 'en']),
    ('zh_MO', ['zh_hant', 'zh_mo', 'zh', 'en']),
    ('zh-Hant', ['zh_hant', 'zh', 'en']),
    ('zh-Hant-TW', ['zh_hant', 'zh_tw', 'zh', 'en']),
    ('zh_XX', ['zh_hans', 'zh_xx', 'zh', 'en']),
    ('en_US', ['en_us', 'en']),
    ('en_GB', ['en_gb', 'en']),
    ('en', ['en']),
    ('ja_JP', ['ja_jp', 'ja', 'en']),
    ('ja', ['ja', 'en']),
    ('de_DE', ['de_de', 'de', 'en']),
    ('', ['en']),
    ('zh_CN.UTF-8', ['zh_hans', 'zh_cn', 'zh', 'en']),
])
def test_语言候选解析(raw, expected):
    assert langKit.resolve_language_candidates(raw) == expected


def test_自定义兜底语言():
    assert langKit.resolve_language_candidates('ja_JP', default='zh_hans')[-1] == 'zh_hans'
    assert langKit.resolve_language_candidates('', default='zh_hans') == ['zh_hans']


def test_load_from_dict_覆盖与清空():
    assert langKit.load_from_dict({'a': '1'}, need_clear=True)
    assert langKit.get_text('a') == '1'

    langKit.load_from_dict({'b': '2'})          # 追加，不清空
    assert langKit.get_text('a') == '1'
    assert langKit.get_text('b') == '2'

    langKit.load_from_dict({'c': '3'}, need_clear=True)   # 清空后只剩 c
    assert langKit.get_text('c') == '3'
    assert langKit.get_text('a') == 'a'          # 未命中返回原文


def test_load_from_dict_非字典被拒绝():
    assert langKit.load_from_dict(['not', 'a', 'dict']) is False  # type: ignore[arg-type]


def test_load_from_json_file_正常(tmp_path):
    p = tmp_path / 'zh.json'
    p.write_text(json.dumps({'hello': '你好'}, ensure_ascii=False), encoding='utf-8')
    assert langKit.load_from_json_file(str(p), need_clear=True) is True
    assert langKit.get_text('hello') == '你好'


def test_load_from_json_file_带_BOM(tmp_path):
    p = tmp_path / 'bom.json'
    p.write_bytes(b'\xef\xbb\xbf' + json.dumps({'k': 'v'}).encode('utf-8'))
    assert langKit.load_from_json_file(str(p), need_clear=True) is True
    assert langKit.get_text('k') == 'v'


@pytest.mark.parametrize('content', ['{bad json', '[1,2,3]', '"text"'])
def test_load_from_json_file_内容非法(tmp_path, content):
    p = tmp_path / 'bad.json'
    p.write_text(content, encoding='utf-8')
    assert langKit.load_from_json_file(str(p)) is False


def test_load_from_json_file_文件不存在():
    assert langKit.load_from_json_file('不存在的路径.json') is False


def test_get_text_三步查找():
    langKit.load_from_dict({
        'hello': '通用译文',
        'hello@main': '局部译文',
    }, need_clear=True)

    assert langKit.get_text('hello@main') == '局部译文'      # 1. 完整键
    assert langKit.get_text('hello') == '通用译文'           # 2. 去掉 @ 后
    assert langKit.get_text('unknown@main') == 'unknown'     # 3. 都没有 → @ 前原文
    assert langKit.get_text('unknown') == 'unknown'


def test_get_text_边界输入():
    langKit.load_from_dict({}, need_clear=True)
    assert langKit.get_text('') == ''
    assert langKit.get_text(None) == ''  # type: ignore[arg-type]
    assert langKit.get_text(123) == '123'  # type: ignore[arg-type]


def _write_packs(tmp_path):
    packs = {
        'en.json': {'hello': 'Hello', 'only_en': 'Only EN'},
        'zh.json': {'hello': '你好', 'only_zh': '只有中文'},
        'zh_tw.json': {'hello': '你好（繁）'},
        'zh_cn.json': {'hello': '你好（简）'},
    }
    for name, content in packs.items():
        (tmp_path / name).write_text(
            json.dumps(content, ensure_ascii=False), encoding='utf-8')
    return str(tmp_path)


def test_init_language_按系统语言叠加(tmp_path, monkeypatch):
    d = _write_packs(tmp_path)
    monkeypatch.setattr(langKit, 'get_system_language', lambda: 'zh_TW')

    langKit.load_from_dict({}, need_clear=True)
    assert langKit.init_language(d) == 'zh_tw'
    assert langKit.get_text('hello') == '你好（繁）'   # 最具体者胜出
    assert langKit.get_text('only_zh') == '只有中文'   # 回落到 zh
    assert langKit.get_text('only_en') == 'Only EN'    # 回落到 en


def test_init_language_as_强制指定(tmp_path, monkeypatch):
    d = _write_packs(tmp_path)
    monkeypatch.setattr(langKit, 'get_system_language', lambda: 'zh_TW')

    langKit.load_from_dict({}, need_clear=True)
    assert langKit.init_language_as('zh_CN', d) == 'zh_cn'
    assert langKit.get_text('hello') == '你好（简）'


def test_init_language_as_无对应包时回退(tmp_path):
    d = _write_packs(tmp_path)
    langKit.load_from_dict({}, need_clear=True)
    assert langKit.init_language_as('ja_JP', d) == 'en'
    assert langKit.get_text('hello') == 'Hello'


def test_init_language_as_空字符串走兜底(tmp_path):
    d = _write_packs(tmp_path)
    langKit.load_from_dict({}, need_clear=True)
    assert langKit.init_language_as('', d) == 'en'


def test_缺少兜底包时仍能工作(tmp_path):
    (tmp_path / 'zh.json').write_text(json.dumps({'a': '甲'}), encoding='utf-8')
    langKit.load_from_dict({}, need_clear=True)
    assert langKit.init_language_as('zh_CN', str(tmp_path)) == 'zh'
    assert langKit.get_text('a') == '甲'


def test_lang_dir_为_None_只解析不加载():
    langKit.load_from_dict({}, need_clear=True)
    assert langKit.init_language_as('zh_TW', None) == 'zh_hant'
    assert langKit.get_text('hello') == 'hello'


def test_scan_language_files_目录不存在返回空():
    assert langKit.scan_language_files('不存在的目录') == {}


def test_scan_language_files_大小写不敏感(tmp_path):
    (tmp_path / 'zh_CN.json').write_text('{}', encoding='utf-8')
    got = langKit.scan_language_files(str(tmp_path))
    assert got == {'zh_cn': 'zh_CN.json'}


def test_真实语言包样例文件():
    """tests/fixtures/zh_cn_sample.json 是仓库里真实存在的语言包格式。"""
    p = pathlib.Path(__file__).parent / 'fixtures' / 'zh_cn_sample.json'
    assert langKit.load_from_json_file(str(p), need_clear=True) is True
    assert langKit.get_text('Quit@webview') == '退出'   # 精确命中
    assert langKit.get_text('Quit') == 'Quit'          # 无 "Quit" 键 → 原文


def test_系统语言检测返回字符串():
    assert isinstance(langKit.get_system_language(), str)


def test_load_from_json_file_非_UTF8_内容返回_False(tmp_path):
    p = tmp_path / 'gbk.json'
    p.write_bytes('{"k": "中文"}'.encode('gbk'))
    assert langKit.load_from_json_file(str(p)) is False


def test_scan_language_files_读取失败时返回空(tmp_path, monkeypatch):
    def boom(_):
        raise PermissionError('denied')

    monkeypatch.setattr(langKit.os, 'listdir', boom)
    assert langKit.scan_language_files(str(tmp_path)) == {}
