#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if [ -d "$SCRIPT_DIR/vact-web" ] || [ -f "$SCRIPT_DIR/vact-web/app.py" ]; then
    APP_ROOT=$SCRIPT_DIR
else
    APP_ROOT=$SCRIPT_DIR/VACT-Portable
fi

PORTABLE_PYTHON_DIR=$APP_ROOT/python
UV_BIN=$PORTABLE_PYTHON_DIR/uv
UV_CACHE_DIR=$PORTABLE_PYTHON_DIR/uv-cache
UV_PYTHON_INSTALL_DIR=$PORTABLE_PYTHON_DIR/standalone
export UV_CACHE_DIR UV_PYTHON_INSTALL_DIR

LAUNCHER_PY=$SCRIPT_DIR/VACT_Launcher_Linux.py
PY_VERSION_CHECK='import sys, tkinter; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)'

if command -v python3.12 >/dev/null 2>&1; then
    if python3.12 -c "$PY_VERSION_CHECK" >/dev/null 2>&1; then
        exec python3.12 "$LAUNCHER_PY" "$SCRIPT_DIR" "$@"
    fi
fi

if command -v python3 >/dev/null 2>&1; then
    if python3 -c "$PY_VERSION_CHECK" >/dev/null 2>&1; then
        exec python3 "$LAUNCHER_PY" "$SCRIPT_DIR" "$@"
    fi
fi

if command -v uv >/dev/null 2>&1; then
    UV=$(command -v uv)
elif [ -x "$UV_BIN" ]; then
    UV=$UV_BIN
else
    printf '%s\n' "Cần Python 3.12 với tkinter, uv, hoặc thư viện Tk hệ thống (python3-tk); hãy cài curl/wget hoặc uv để cung cấp runtime." >&2
    exit 1
fi

exec "$UV" run --python 3.12 --no-project "$LAUNCHER_PY" "$SCRIPT_DIR" "$@"
