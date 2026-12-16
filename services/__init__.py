"""Services for V-ACT Platform.

Lazy exports (PEP 562): avoids eagerly importing ``ai_router`` — which reads
names from the partially-initialized ``app`` module — when only a leaf module
such as ``services.pdf_normalizer`` is imported from ``app`` itself.
"""

__all__ = ["AIRouter", "CoopWebSocketManager", "coop_ws_manager"]

_LAZY = {
    "AIRouter": "services.ai_router",
    "CoopWebSocketManager": "services.coop_realtime",
    "coop_ws_manager": "services.coop_realtime",
}


def __getattr__(name):
    module_name = _LAZY.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    value = getattr(importlib.import_module(module_name), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(__all__)
