# 变更日志

本项目遵循[语义化版本](https://semver.org/lang/zh-CN/)。0.x 阶段 API 仍可能调整，
破坏性变更会在这里写明。

## [0.1.0] - 2026-11-24

首个版本。

### 新增

- `jsonKit` —— `@jsonify` 装饰器把函数返回值转成 `json.dumps` 可直接处理的结构：
  日期/时间、枚举、UUID、Path、Decimal、Fraction、bytes、set、命名元组、普通对象
  （含 `__slots__`）；循环引用与超深嵌套有占位符保护；生成器可限制元素数量。
- `langKit` —— 用 `"文字@位置"` 定位文本，按 `en → zh → zh_tw` 叠加加载语言包，
  越具体越优先；未命中时回退到原文。
- `fsKit` —— 人类可读尺寸、目录递归统计、sha256/crc32 分块校验、静默读取文本、
  把 ICO/PNG 图标转成 32 边长以内的 PNG base64。
- `commonKit` —— 命令行参数解析、查找空闲端口、判断是否运行在 Nuitka 产物中。
- `webviewKit` —— 按当前平台生成浏览器 UA（Windows 读 WebView2 版本，macOS/Linux 取系统 WebKit）。
- 完整类型注解并附带 `py.typed`，下游可直接获得类型提示。

### 说明

- 五个子模块按需加载（PEP 562）：`import pychanixkit` 不引入任何子模块，约 3 ms。
- 只有图标转换需要 Pillow：`pip install "pychanixkit[icon]"`，其余功能零第三方依赖。
- Python 3.12+，Windows / macOS / Linux。
