"""集成冒烟：真的把 ayiyoyoyo 基座立起来，跑一个 appchip，确认不崩。

默认不跑（`addopts = -m 'not slow'`）。手动执行：

    uv run pytest -m slow              # 用它默认的小应用
    AYIYOYOYO_CHIP=aibot uv run pytest -m slow

路径默认按作者机器上的布局，换机器时用环境变量覆盖：

    AYIYOYOYO_CORE=/path/to/ayiyoyoyo-core
    AYIYOYOYO_APPCHIPS=/path/to/ayiyoyoyo-appchips
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

CORE = Path(os.environ.get('AYIYOYOYO_CORE', r'D:/projects_pycharm/ayiyoyoyo-core'))
APPCHIPS = Path(os.environ.get('AYIYOYOYO_APPCHIPS', r'D:/projects_pycharm/ayiyoyoyo-appchips'))
CHIP = os.environ.get('AYIYOYOYO_CHIP', 'example-tray')
ALIVE_SECONDS = int(os.environ.get('AYIYOYOYO_SMOKE_SECONDS', '8'))

ERROR_MARKERS = ('Traceback', 'ModuleNotFoundError', 'ImportError', 'SyntaxError')


@pytest.fixture(scope='module')
def core_env():
    entry = CORE / 'src' / 'ayiyoyoyo.py'
    if not entry.is_file():
        pytest.skip(f'找不到基座入口：{entry}')

    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join([
        str(CORE / 'src'),
        str(Path(__file__).resolve().parents[2] / 'src'),
    ])
    return entry, env


def core_python() -> str:
    """优先用基座仓库自己的虚拟环境（它才装了 proxy_tools / bottle 等依赖）。"""
    for rel in ('.venv/Scripts/python.exe', '.venv/bin/python', 'venv/Scripts/python.exe'):
        candidate = CORE / rel
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def run_chip(entry, env, chip: str) -> tuple[bool, str]:
    """启动小应用，等 ALIVE_SECONDS 秒后结束，返回 (是否存活, 输出)。"""
    proc = subprocess.Popen(
        [core_python(), str(entry), '--appchip', chip, '--is_debug', ''],
        cwd=str(CORE / 'appdata'), env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding='utf-8', errors='replace',
    )
    try:
        time.sleep(ALIVE_SECONDS)
        alive = proc.poll() is None
    finally:
        if proc.poll() is None:
            proc.kill()
        out = proc.communicate()[0] or ''
    return alive, out


def test_基座能起来并跑住(core_env):
    entry, env = core_env
    alive, out = run_chip(entry, env, CHIP)

    errors = [line for line in out.splitlines() if any(m in line for m in ERROR_MARKERS)]
    assert not errors, '启动过程有异常：\n' + '\n'.join(errors[:10])
    assert alive, f'小应用 {CHIP} 在 {ALIVE_SECONDS} 秒内退出了，输出：\n{out[-2000:]}'


def test_指定不存在的小应用_显示错误页而不崩溃(core_env):
    """清单缺号时基座装载内置的 __error__ 提示页继续运行，而不是崩溃退出。"""
    entry, env = core_env
    alive, out = run_chip(entry, env, 'definitely-not-a-chip')

    assert 'Traceback' not in out, '装载失败不应抛未捕获异常：\n' + out[-1500:]
    assert alive, '基座应当继续运行并显示错误提示页，实际退出了'
