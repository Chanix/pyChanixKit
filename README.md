# pyChanixKit

Chanix 常用的一些工具和函数，作者自用为主，不喜勿喷。

五个模块按需加载，`import pychanixkit` 本身几乎零成本。

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](pyproject.toml)

- **GitHub**：<https://github.com/Chanix/pyChanixKit>
- **Gitea**（作者局域网主力）：<http://localhost:3000/Chanix/pyChanixKit>

```bash
git clone https://github.com/Chanix/pyChanixKit.git
```

## 安装

```bash
uv add pychanixkit          # 或 pip install pychanixkit
uv sync                     # 开发：连带安装 pytest
```

## 双远程（作者自用）

本仓库同时维护两个远程：GitHub 是对外镜像，本机 Gitea 是日常主力。

| 远程 | 用途 |
|---|---|
| `origin` → 本机 Gitea | 日常 `git push`，局域网秒级 |
| `github` → GitHub | 需要对外同步时 `git push github main` |

三条纪律：

- **不要给 `github` 远程加 `-u`**——那会让 `branch.main.remote` 变成 `github`，之后裸 `git push` 就去走代理了，局域网反而不推。
- **不要 `git push --mirror github`**——会删掉远端有、本地没有的 ref。
- GitHub 访问经本机代理，代理配置写在**仓库本地**（`git config --local "http.https://github.com/.proxy" ...`），不使用全局环境变量，也不影响 Gitea。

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

## 开发

```bash
uv run pytest          # 148 个用例，约 1 秒
uv run pytest --cov    # 覆盖率报告（当前 90%，分支统计）
uv run pytest -m slow  # 真机启动基座跑一个小应用（约 16 秒，默认不跑）
```

`-m slow` 那组会用 `AYIYOYOYO_CORE` / `AYIYOYOYO_APPCHIPS` / `AYIYOYOYO_CHIP`
三个环境变量定位基座仓库和小应用，换机器时覆盖它们即可。