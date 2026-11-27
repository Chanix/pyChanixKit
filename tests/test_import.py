"""导入契约：包本身零成本，子模块按需加载，Pillow 不再是硬依赖。

用子进程验证，避免受 pytest 自身已导入模块的干扰。
"""
import subprocess
import sys
from pathlib import Path

import pytest

SRC = str(Path(__file__).resolve().parents[1] / 'src')


def run(code: str) -> str:
    r = subprocess.run(
        [sys.executable, '-c', code],
        capture_output=True, text=True,
        env={'PYTHONPATH': SRC, 'PATH': ''},
        timeout=120,
        check=False,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_导入包不加载任何子模块():
    out = run(
        'import sys, pychanixkit;'
        "print([m for m in sys.modules if m.startswith('pychanixkit.')])"
    )
    assert out == '[]'


def test_导入包不加载_Pillow_和_hashlib():
    out = run(
        "import sys, pychanixkit;"
        "print('PIL' in sys.modules, 'hashlib' in sys.modules, 'ctypes' in sys.modules)"
    )
    assert out == 'False False False'


def test_用_jsonKit_不牵连_Pillow():
    out = run(
        "import sys;from pychanixkit import jsonKit;"
        "print('PIL' in sys.modules, jsonKit.jsonify(lambda: 1)())"
    )
    assert out == 'False 1'


def test_属性访问按需加载并可缓存():
    out = run(
        "import sys, pychanixkit;"
        "fsKit = pychanixkit.fsKit;"
        "print('pychanixkit.fsKit' in sys.modules, pychanixkit.fsKit is fsKit)"
    )
    assert out == 'True True'


def test_未知属性抛_AttributeError():
    out = run(
        "import pychanixkit\ntry:\n    pychanixkit.nope\nexcept AttributeError as e:\n    print('AttributeError')"
    )
    assert out == 'AttributeError'


def test_dir_包含全部子模块():
    out = run("import pychanixkit;print(sorted(pychanixkit.__all__))")
    assert out == "['commonKit', 'fsKit', 'jsonKit', 'langKit', 'webviewKit']"


def test_同进程_未知属性与_dir():
    """子进程用例覆盖不到这里的行号，同进程再验一次（也让 coverage 记到账）。"""
    import pychanixkit

    with pytest.raises(AttributeError):
        _ = pychanixkit.not_a_module
    assert 'fsKit' in dir(pychanixkit)


def test_版本号与_pyproject_一致():
    """__version__ 来自安装元数据，必须与 pyproject 的 version 对齐（改版本号后要 uv sync）。"""
    import tomllib

    import pychanixkit

    root = Path(__file__).resolve().parents[1]
    with open(root / 'pyproject.toml', 'rb') as f:
        expected = tomllib.load(f)['project']['version']
    assert pychanixkit.__version__ == expected
