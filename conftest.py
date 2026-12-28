"""Pytest hooks for all benchmarks, both here and in testing/."""

import pytest


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "run_last: run after every other test in the session"
    )


def pytest_collection_modifyitems(items):
    # A stable sort: everything else keeps its order. Only the execution order
    # changes. test_anchors.py is still imported before testdg.py, which DUNE
    # needs (see testing/completeSourceInEnv.sh).
    items.sort(key=lambda item: item.get_closest_marker("run_last") is not None)
