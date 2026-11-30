import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


@pytest.fixture(autouse=True)
def offline_by_default(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)

