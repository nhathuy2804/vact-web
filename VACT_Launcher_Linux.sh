#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if [ -d "$SCRIPT_DIR/vact-web" ] || [ -f "$SCRIPT_DIR/vact-web/app.py" ]; then
    APP_ROOT=$SCRIPT_DIR
elif [ -d "$SCRIPT_DIR/VACT-Portable/vact-web" ] || [ -f "$SCRIPT_DIR/VACT-Portable/vact-web/app.py" ]; then
    APP_ROOT=$SCRIPT_DIR/VACT-Portable
else
    APP_ROOT=$SCRIPT_DIR/VACT-Portable
fi

PORTABLE_PYTHON_DIR=$APP_ROOT/python
UV_BIN=$PORTABLE_PYTHON_DIR/uv
UV_CACHE_DIR=$PORTABLE_PYTHON_DIR/uv-cache
UV_PYTHON_INSTALL_DIR=$PORTABLE_PYTHON_DIR/standalone
UV_PYTHON_PREFERENCE=managed
CURL_USER_AGENT=VACT-Launcher-Linux/1.0
export UV_CACHE_DIR UV_PYTHON_INSTALL_DIR UV_PYTHON_PREFERENCE
unset UV_NO_MANAGED_PYTHON

if [ -L "$PORTABLE_PYTHON_DIR" ]; then
    printf '%s\n' "Thư mục python portable không được là symlink." >&2
    exit 1
fi
if [ -L "$UV_BIN" ]; then
    printf '%s\n' "uv portable không được là symlink." >&2
    exit 1
fi

mkdir -p "$PORTABLE_PYTHON_DIR" "$UV_CACHE_DIR" "$UV_PYTHON_INSTALL_DIR"

LAUNCHER_PY=$SCRIPT_DIR/VACT_Launcher_Linux.py
BOOTSTRAP_TMP=

cleanup_bootstrap() {
    if [ -n "$BOOTSTRAP_TMP" ] && [ -d "$BOOTSTRAP_TMP" ]; then
        rm -rf "$BOOTSTRAP_TMP"
    fi
}
trap cleanup_bootstrap EXIT HUP INT TERM

download_to() {
    DL_URL=$1
    DL_DEST=$2
    DL_PARTIAL=$DL_DEST.partial
    rm -f "$DL_PARTIAL"

    if command -v curl >/dev/null 2>&1; then
        if ! curl -fsSL -A "$CURL_USER_AGENT" -o "$DL_PARTIAL" --retry 3 --connect-timeout 30 --max-time 300 "$DL_URL"; then
            rm -f "$DL_PARTIAL"
            return 1
        fi
    elif command -v wget >/dev/null 2>&1; then
        if ! wget --user-agent="$CURL_USER_AGENT" -O "$DL_PARTIAL" "$DL_URL"; then
            rm -f "$DL_PARTIAL"
            return 1
        fi
    else
        printf '%s\n' "Cần curl hoặc wget để tải uv portable; hãy cài transport hệ điều hành hoặc copy uv vào $UV_BIN." >&2
        return 1
    fi

    mv "$DL_PARTIAL" "$DL_DEST"
}

check_tar_names() {
    while IFS= read -r archive_name; do
        case "$archive_name" in
            /*|\\*|[A-Za-z]:*|\\\\*|//*)
                return 1
                ;;
            ..|../*|*/..|*/../*|..\\*|*\\..|*\\..\\*|*\\../*)
                return 1
                ;;
            a/../*|a\\..\\*)
                return 1
                ;;
        esac
    done
    return 0
}

check_tar_types() {
    while IFS= read -r archive_line; do
        case "$archive_line" in
            l*|h*|c*|b*|p*|s*)
                return 1
                ;;
        esac
    done
    return 0
}

check_tar_archive() {
    TAR_CHECK=$1
    if ! tar -tzf "$TAR_CHECK" 2>/dev/null | tr '\\' '/' | check_tar_names; then
        return 1
    fi
    if ! tar -tvzf "$TAR_CHECK" 2>/dev/null | check_tar_types; then
        return 1
    fi
    return 0
}

if [ -L "$UV_BIN" ]; then
    printf '%s\n' "uv portable không được là symlink." >&2
    exit 1
elif [ -L "$PORTABLE_PYTHON_DIR" ]; then
    printf '%s\n' "Thư mục python portable không được là symlink." >&2
    exit 1
elif command -v uv >/dev/null 2>&1; then
    UV=$(command -v uv)
elif [ -x "$UV_BIN" ] && [ -f "$UV_BIN" ]; then
    UV=$UV_BIN
elif [ -f "$UV_BIN" ]; then
    chmod +x "$UV_BIN"
    UV=$UV_BIN
else
    ARCH=$(uname -m)
    case "$ARCH" in
        x86_64|amd64|X86_64|AMD64)
            UV_ARCH=x86_64
            ;;
        aarch64|arm64|AARCH64|ARM64)
            UV_ARCH=aarch64
            ;;
        *)
            printf '%s\n' "Kiến trúc không được hỗ trợ: $ARCH (chỉ amd64/x86_64 và arm64/aarch64)." >&2
            exit 1
            ;;
    esac

    UV_ASSET=uv-$UV_ARCH-unknown-linux-gnu.tar.gz
    UV_URL=https://github.com/astral-sh/uv/releases/latest/download/$UV_ASSET

    if command -v mktemp >/dev/null 2>&1; then
        BOOTSTRAP_TMP=$(mktemp -d "$PORTABLE_PYTHON_DIR/uv-bootstrap.XXXXXX")
    else
        BOOTSTRAP_TMP=$PORTABLE_PYTHON_DIR/uv-bootstrap.$$
        mkdir -p "$BOOTSTRAP_TMP"
    fi
    UV_ARCHIVE=$BOOTSTRAP_TMP/$UV_ASSET
    UV_EXTRACT_DIR=$BOOTSTRAP_TMP/extract
    mkdir -p "$UV_EXTRACT_DIR"

    printf '%s\n' "Đang tải uv portable…"
    if ! download_to "$UV_URL" "$UV_ARCHIVE"; then
        printf '%s\n' "Không tải được uv. Cần internet + curl hoặc wget; hoặc copy uv vào $UV_BIN." >&2
        exit 1
    fi

    # Verify a checksum when the release provides one, without piping downloaded content to a shell.
    CHECKSUM_FILE=$BOOTSTRAP_TMP/$UV_ASSET.sha256
    if download_to "$UV_URL.sha256" "$CHECKSUM_FILE" >/dev/null 2>&1; then
        if command -v sha256sum >/dev/null 2>&1; then
            EXPECTED=$(cut -d ' ' -f1 "$CHECKSUM_FILE" 2>/dev/null || :)
            if [ -n "$EXPECTED" ]; then
                ACTUAL=$(sha256sum "$UV_ARCHIVE" | cut -d ' ' -f1)
                if [ "$EXPECTED" != "$ACTUAL" ]; then
                    printf '%s\n' "Checksum uv không khớp." >&2
                    exit 1
                fi
            fi
        elif command -v shasum >/dev/null 2>&1; then
            EXPECTED=$(cut -d ' ' -f1 "$CHECKSUM_FILE" 2>/dev/null || :)
            if [ -n "$EXPECTED" ]; then
                ACTUAL=$(shasum -a 256 "$UV_ARCHIVE" | cut -d ' ' -f1)
                if [ "$EXPECTED" != "$ACTUAL" ]; then
                    printf '%s\n' "Checksum uv không khớp." >&2
                    exit 1
                fi
            fi
        fi
    fi

    if ! check_tar_archive "$UV_ARCHIVE"; then
        printf '%s\n' "Gói uv không an toàn hoặc không hợp lệ." >&2
        exit 1
    fi
    if ! tar -xzf "$UV_ARCHIVE" -C "$UV_EXTRACT_DIR" --no-same-owner --no-same-permissions; then
        printf '%s\n' "Không giải nén được uv." >&2
        exit 1
    fi

    UV_FOUND=
    if UV_FOUND=$(find "$UV_EXTRACT_DIR" -type f -name uv -print -quit); then
        if [ -z "$UV_FOUND" ]; then
            printf '%s\n' "Không tìm thấy uv trong gói tải về." >&2
            exit 1
        fi
    else
        printf '%s\n' "Không kiểm tra được gói uv đã giải nén." >&2
        exit 1
    fi

    if [ -L "$UV_BIN" ]; then
        printf '%s\n' "uv portable không được là symlink." >&2
        exit 1
    fi
    cp "$UV_FOUND" "$UV_BIN"
    chmod +x "$UV_BIN"
    UV=$UV_BIN
fi

exec "$UV" run --python 3.12 --no-project "$LAUNCHER_PY" "$SCRIPT_DIR" "$@"
