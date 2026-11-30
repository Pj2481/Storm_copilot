import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import importlib.util

import pytest


def pytest_ignore_collect(collection_path, config):
    # Terminal/geo tests need pandas/streamlit/plotly; skip them when those
    # optional UI dependencies are not installed (e.g. lightweight CI).
    needs = {'test_data.py': ('pandas', 'shapely'),
             'test_satellite.py': ('pandas', 'plotly'),
             'test_storm_copilot.py': ('pandas', 'plotly'),
             'test_ui.py': ('streamlit',)}
    modules = needs.get(collection_path.name, ())
    if any(importlib.util.find_spec(m) is None for m in modules):
        return True
    return None


@pytest.fixture(autouse=True)
def offline_by_default(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)

