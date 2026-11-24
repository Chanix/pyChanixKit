# 待办 / 已知问题

记录 2026-11-24 那次工程评估里发现、但当时决定暂不处理的问题。按"是否影响自用"排序，
每条都写清了改法和当时不做的原因，避免以后重复讨论。

现状基线：26 个公开函数（docstring 26/26）、148 个快速用例、90% 分支覆盖、
2 个真机冒烟用例、`import pychanixkit` 2.8ms。

---

## P0 — 真影响使用，合计约 15 分钟

### 1. `pillow` 声明为硬依赖，实际只有图标转换需要

- 现状：`pyproject.toml` 的 `dependencies = ["pillow>=13.0.0"]`，但代码里已经把
  `from PIL import Image` 延迟到 `fsKit.icon_to_png_base64()` 内部。结果是代码层面
  Pillow 可选，安装层面仍强制——任何只想用 `jsonKit` 的人都要装 100MB 的 Pillow。
- 改法：

  ```toml
  dependencies = []
  [project.optional-dependencies]
  icon = ["pillow>=13.0.0"]
  ```

- **连锁影响**：`ayiyoyoyo-core` 用到图标（JsapiTray），它的 pyproject 得改成
  `pychanixkit[icon]`，否则打包后图标转换静默失效（缺 Pillow 时
  `icon_to_png_base64` 返回 `None` 并记一条 warning，不抛异常）。
- 当时不做的原因：用户判断"其他不动了"。

### 2. 包里没有 `__version__`

- 现状：`hasattr(pychanixkit, '__version__')` → `False`。版本号只存在于
  `pyproject.toml`，运行期拿不到，排查线上问题时无法自证版本。
- 改法（3 行，加到 `__init__.py`）：

  ```python
  from importlib.metadata import version
  __version__ = version("pychanixkit")
  ```

  或直接写常量，避免打包环境下的元数据读取差异。

### 3. `requires-python = "~=3.12.0"` 挡住了 3.13

- 现状：`~=` 只放行 3.12.x。若没有刻意限定（比如依赖了 3.12 才有的语法），
  应改成 `>=3.12`，否则新环境装不上。
- 注意：改之前确认没有用到 3.13 移除的 API。

### 4. ~~四个 UA 函数没有 docstring~~ ✅ 已修（a81f7aa）

---

## P1 — 要公开发布（PyPI / GitHub）才需要

### 5. 打包元数据不全

`pyproject.toml` 缺 `authors`、`[project.urls]`（Homepage/Repository）、
`classifiers`、`keywords`。PyPI 页面这几栏会是空白。

### 6. 无 CHANGELOG，版本号长期停在 0.1.0

仓库已有 17 次提交但版本未动。若对外发布，需要一个版本策略
（哪怕只是"每次破坏性改动升 minor"）和变更日志。

### 7. 无 CI

本机直连 GitHub 会挂死，GitHub Actions 实际跑不起来。替代方案：
用 `pre-commit` 本地跑 `ruff check` + `pytest`（快速用例 1 秒，成本可接受）。

### 8. ruff / mypy 规则没入库

`.ruff_cache` 说明 IDE 里跑过 ruff，但仓库没有 `[tool.ruff]` 配置——
规则随 IDE 设置飘，换机器行为就变了。加十来行配置即可固化。

### 9. `uv.lock` 未跟踪

当前 `git status` 显示 `uv.lock` 是 untracked（历史上就如此）。若想让开发环境
可复现（pytest / pytest-cov 版本固定），应该提交它；若不想，就写进 `.gitignore`
明确掉，别一直挂着。

---

## P2 — 记录备查，不建议动

### 10. `jsonKit._recursive_convert` 153 行 / `jsonify` 90 行

是纯类型分发的长函数，圈复杂度高但每条分支都直观。拆成
`_convert_mapping` / `_convert_sequence` / `_convert_object` 未必更好读，
技术债很低。**只有在需要新增大量类型支持时**再考虑拆。

### 11. 模块名是驼峰（`fsKit` / `langKit` / `commonKit` / `jsonKit`）

违反 PEP 8（模块应全小写）。改成 `fs_kit` 会让 `ayiyoyoyo-core` 里所有
`from pychanixkit import fsKit` 断掉，属于纯破坏性变更，**不改**。

### 12. 没有属性测试 / 变异测试

`jsonKit` 是最适合 `hypothesis` 的一块（任意对象转换完必须能 `json.dumps`）。
变异测试（mutmut）能回答"断言是否真的在咬人"，但成本高。都属于锦上添花。

### 13. 10% 未覆盖的分支全是平台绑定代码

macOS `WebKit.WKWebView` 取 UA、Linux `gi.repository.WebKit2`、mac/linux 语言检测、
Windows 注册表未命中分支、`numpy` 可选分支。**不要**为了数字去 mock 系统 API——
那会把测试变成"验证我的 mock"。

### 14. GUI 行为没有测试覆盖

`tests/smoke/` 只断言"进程存活 + 无 Traceback"。窗口尺寸/置顶/托盘/拖拽这类
改坏了测试全绿。动过 GUI 相关代码后必须手工开小应用看。

### 15. 性能契约只有一条被断言保护

`test_import.py` 用 `'PIL' not in sys.modules` 锁住了"不许把 Pillow 拉回导入路径"。
但 `find_free_port` 的 `random.sample`、`sizeof` 的 `scandir`、`get_text` 的不加锁
这三处优化**没有任何断言保护**，改回旧写法测试仍然全绿。若在意，可以加宽松阈值的
基准测试（注意时间类断言在慢机器上容易假红）。

---

## 已经做完的（别重复做）

- 子模块懒加载（PEP 562）、`hashlib`/`PIL`/`ctypes` 延迟导入 → `import` 325ms → 2.8ms
- `find_free_port` 19.6ms → 0.38ms；`get_text` 0.33µs → 0.20µs；`sizeof` 改 scandir
- 删除 `langKit` 内 110 行 `__main__` 打印式自测，内容搬进 `tests/`
- `sizeofInStr4human` → `sizeof_in_str4human`（旧名保留别名）
- 首个测试套件 + 覆盖率 + 真机冒烟；README 补齐四个模块用法
