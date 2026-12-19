# pyChanixKit

Chanix 的 Python 工具箱：JSON 友好序列化、多语言文本、文件与校验和、WebView UA 探测。

[![CI](https://github.com/Chanix/pyChanixKit/actions/workflows/ci.yml/badge.svg)](https://github.com/Chanix/pyChanixKit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/Chanix/pyChanixKit/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://github.com/Chanix/pyChanixKit/blob/main/pyproject.toml)

A small Python toolkit for me(Chanix) only: JSON-friendly serialization, i18n text lookup, filesystem helpers,
and WebView user-agent detection.

## 安装

```bash
pip install pychanixkit            # 核心功能，零第三方依赖
pip install "pychanixkit[icon]"    # 需要图标转换时（引入 Pillow）
```

尚未发布到 PyPI 时，可以直接从 GitHub 装：

```bash
pip install git+https://github.com/Chanix/pyChanixKit.git
```

或直接在本地：
```bash
uv add -e /home/Chanix/pyChanixKit.git
```


## 特性

- **轻**：五个子模块按需加载（PEP 562），`import pychanixkit` 约 3 ms，不拖 Pillow、不读注册表。
- **零依赖**：核心功能只用标准库；只有图标转换需要 Pillow，做成可选 extra。
- **有类型**：公开 API 全带注解，随包提供 `py.typed`。
- **可预期**：不做隐式降级——不支持的输入明确返回 `None` 并记日志，而不是抛意外异常。

## 快速开始

```python
from datetime import datetime

from pychanixkit import jsonKit

@jsonKit.jsonify
def status():
    return {'when': datetime.now(), 'tags': {1, 2, 3}}

status()   # {'when': '2026-11-24T10:00:00', 'tags': [1, 2, 3]}
```

## 模块

### `jsonKit` —— 对象转 JSON 友好结构

把一个函数的返回值（或任意嵌套对象）转换成 `json.dumps` 能直接处理的结构：
日期/时间、枚举、UUID、Path、Decimal、bytes、set、命名元组、普通对象都会转成合适的形式，
循环引用和超深嵌套有占位符保护。

```python
from pychanixkit import jsonKit

@jsonKit.jsonify
def api_status():
    return {'when': datetime.now(), 'items': {1, 2, 3}}

api_status()   # {'when': '2026-11-24T10:00:00', 'items': [1, 2, 3]}
```

带参数形式：`@jsonKit.jsonify(max_depth=5, max_items=100, include_private=False)`。

### `fsKit` —— 文件与目录

```python
from pychanixkit import fsKit

fsKit.len2str4human(1536)            # '1.50 KB'
fsKit.sizeof_in_str4human('build')   # '128.40 MB'（目录递归累加）
fsKit.sha256('a.bin')                # 分块计算，64 位十六进制
fsKit.crc32('a.bin')                 # 8 位十六进制
fsKit.read_text_quietly('a.txt')     # 读取失败/编码不符返回 None，不抛异常
fsKit.icon_to_png_base64('a.ico')    # ICO/PNG → PNG base64（多帧取最大，超 128 缩到 128）
```

> Pillow 只在 `icon_to_png_base64` 里延迟导入，不做图标转换就不需要安装它。

### `langKit` —— 多语言文本

用 `"文字@位置"` 定位字符串，查找顺序：完整键 → `@` 之前的部分 → 原文。

```python
from pychanixkit import langKit

langKit.init_language('locales')              # 按系统语言加载，返回实际语言
langKit.init_language_as('zh_CN', 'locales')  # 强制指定
langKit.get_text('Quit@webview')              # '退出'
langKit.get_text('Unknown')                   # 'Unknown'（未命中回原文）
```

语言包是 `{标签: 译文}` 的 JSON；同一语言按 `en → zh → zh_tw` 叠加加载，越具体越优先。

### `commonKit` —— 杂项

```python
from pychanixkit import commonKit

commonKit.parse_arg_to_dict(sys.argv)   # {'appchip': 'aibot', 'debug': ''}
commonKit.find_free_port_for_webview()  # 让 OS 分配空闲端口
commonKit.is_compiled()                 # 是否运行在 Nuitka 产物中
```

### `webviewKit` —— 浏览器 UA

```python
from pychanixkit import webviewKit

webviewKit.get_ua()   # 与当前系统匹配的浏览器 UA
```

Windows 从注册表读出本机 Edge（WebView2 运行时）的主版本号，让 UA 里的 Chrome 版本跟真实内核一致；
macOS / Linux 向系统 WebKit 索取真实 userAgent；都取不到时退回固定串，**任何情况都不抛异常**。

需要单独调用某个平台的实现时，用 `get_ua_windows()` / `get_ua_macos()` / `get_ua_linux()`。

## 兼容性

- Python 3.12 及以上
- Windows / macOS / Linux；与平台相关的只有几处：`webviewKit` 的 UA 探测、`fsKit` 的
  默认图标扩展名（`.ico` / `.icns` / `.png`）
- Windows 的 UA 依赖读取注册表里的 WebView2 版本，读不到就退回固定版本号

## 开发

```bash
uv sync                 # 依赖 + 开发工具（pytest / ruff / mypy）
uv run pytest           # 149 个用例，约 2 秒
uv run pytest --cov     # 覆盖率（当前 90%，含分支）
uv run pytest -m slow   # 真机启动 ayiyoyoyo 基座跑一个小应用（约 16 秒，默认跳过）
uv run ruff check src tests
uv run mypy
```

`-m slow` 那组用 `AYIYOYOYO_CORE` / `AYIYOYOYO_APPCHIPS` / `AYIYOYOYO_CHIP`
三个环境变量定位基座仓库和小应用。

## 许可

MIT，见 [LICENSE](https://github.com/Chanix/pyChanixKit/blob/main/LICENSE)。
