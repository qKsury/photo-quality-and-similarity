

from importlib import import_module


def message(exc):
    return str(exc).strip() or type(exc).__name__


def module(name: str, demo: bool):
    if not demo:
        return import_module(f"core.{name}")
    if name in ("photo_quality", "similarity"):
        return import_module(f"app.demo_{name}")
    return import_module("app.demo")
