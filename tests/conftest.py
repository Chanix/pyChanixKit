import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pychanixkit import langKit  # noqa: E402


@pytest.fixture(autouse=True)
def _restore_language_data():
    """每个用例前后隔离 langKit 的模块级 _data，避免用例互相污染。"""
    with langKit._lock:
        snapshot = dict(langKit._data)
    try:
        yield
    finally:
        with langKit._lock:
            langKit._data.clear()
            langKit._data.update(snapshot)
