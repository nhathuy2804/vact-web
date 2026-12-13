import base64
import fnmatch
import ipaddress
import json
import math
import os
import platform
import queue
import re
import secrets
import shutil
import signal
import socket
import sqlite3
import stat
import subprocess
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Callable, Iterable, Mapping, Sequence

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk
except Exception:  # pragma: no cover - Tk is optional at import time
    tk = None  # type: ignore[assignment]
    filedialog = None  # type: ignore[assignment]
    messagebox = None  # type: ignore[assignment]
    simpledialog = None  # type: ignore[assignment]
    ttk = None  # type: ignore[assignment]


CLOUD_FOLDER_NAME = "VACT-Data"
DEFAULT_STORAGE_MODE = "dropbox"
STORAGE_MODES = ("local", "dropbox", "onedrive", "gdrive")

MANAGED_ENV_KEYS = (
    "SECRET_KEY",
    "SITE_PASSWORD",
    "ADMIN_PASSWORD",
    "DATABASE_URL",
)
DATABASE_URL_VALUE = "sqlite:///./vact.db"
ADMIN_USERNAME_KEY = "ADMIN_USERNAME"
ADMIN_USERNAME_VALUE = "admin"
MIN_PASSWORD_LENGTH = 5
REDACTED = "[REDACTED]"

COPY_EXCLUDES = frozenset(
    {
        # Runtime + source-control dirs; name matching applies recursively, as in the original launcher.
        "venv",
        ".venv",
        ".env",
        "vact.db",
        "vact.db.prev",
        "vact.db.pull",
        "vact.db-wal",
        "vact.db-shm",
        "__pycache__",
        ".git",
        "python",
        "rclone",
        "VACT-Portable",
        "graphify-out",
        # Data which must survive repo updates.
        "rclone.conf",
        "oauth_client.json",
        "storage_mode.txt",
        "vact_server.log",
        "vact.db.pull",
        "vact.db.prev",
        # Launcher files are copied separately from launcher_dir, not from a repo checkout.
        "VACT_Launcher.bat",
        "Chay_VACT.bat",
        "VACT_Launcher_Linux.sh",
        "VACT_Launcher_Linux.py",
        "VACT_Launcher_Linux.desktop",
        "V-ACT Web.desktop",
        "vact-web.desktop",
    }
)


REPO_ZIP_URL = "https://github.com/nhathuy2804/vact-web/archive/refs/heads/main.zip"
RCLONE_LATEST_URL = "https://api.github.com/repos/rclone/rclone/releases/latest"
RCLONE_FALLBACK_VERSION = "v1.76.0"
RCLONE_FALLBACK_URL = ""  # Filled after architecture helpers are defined.
RCLONE_USER_AGENT = "VACT-Launcher-Linux/1.0"
RCLONE_DOWNLOAD_TIMEOUT = 30
UV_LATEST_DOWNLOAD_URL = "https://github.com/astral-sh/uv/releases/latest/download/"
DOWNLOAD_CHUNK_SIZE = 64 * 1024
DOWNLOAD_TIMEOUT = 60

PYTHON_VERSION_CHECK = "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)"


@dataclass(frozen=True)
class StorageProfile:
    key: str
    label: str
    remote_type: str
    remote_name: str
    needs_client_id: bool
    complex: bool
    default: bool


@dataclass(frozen=True)
class Paths:
    app_root: Path
    web_dir: Path | None = None
    python_root: Path | None = None
    embedded_python_dir: Path | None = None
    portable_uv: Path | None = None
    venv_dir: Path | None = None
    python_exe: Path | None = None
    rclone_dir: Path | None = None
    rclone_exe: Path | None = None
    rclone_conf: Path | None = None
    oauth_client_file: Path | None = None
    env_file: Path | None = None
    db_file: Path | None = None
    log_file: Path | None = None
    storage_mode_file: Path | None = None

    def __post_init__(self):
        app_root = Path(self.app_root)
        web_dir = app_root / "vact-web" if self.web_dir is None else Path(self.web_dir)
        python_root = app_root / "python" if self.python_root is None else Path(self.python_root)
        embedded_python_dir = (
            python_root / "standalone" if self.embedded_python_dir is None else Path(self.embedded_python_dir)
        )
        portable_uv = python_root / "uv" if self.portable_uv is None else Path(self.portable_uv)
        venv_dir = app_root / "venv" if self.venv_dir is None else Path(self.venv_dir)
        python_exe = venv_dir / "bin" / "python" if self.python_exe is None else Path(self.python_exe)
        rclone_dir = app_root / "rclone" if self.rclone_dir is None else Path(self.rclone_dir)
        rclone_exe = rclone_dir / "rclone" if self.rclone_exe is None else Path(self.rclone_exe)
        rclone_conf = rclone_dir / "rclone.conf" if self.rclone_conf is None else Path(self.rclone_conf)
        oauth_client_file = (
            rclone_dir / "oauth_client.json" if self.oauth_client_file is None else Path(self.oauth_client_file)
        )
        env_file = web_dir / ".env" if self.env_file is None else Path(self.env_file)
        db_file = web_dir / "vact.db" if self.db_file is None else Path(self.db_file)
        log_file = app_root / "vact_server.log" if self.log_file is None else Path(self.log_file)
        storage_mode_file = (
            app_root / "storage_mode.txt" if self.storage_mode_file is None else Path(self.storage_mode_file)
        )

        object.__setattr__(self, "app_root", app_root)
        object.__setattr__(self, "web_dir", web_dir)
        object.__setattr__(self, "python_root", python_root)
        object.__setattr__(self, "embedded_python_dir", embedded_python_dir)
        object.__setattr__(self, "portable_uv", portable_uv)
        object.__setattr__(self, "venv_dir", venv_dir)
        object.__setattr__(self, "python_exe", python_exe)
        object.__setattr__(self, "rclone_dir", rclone_dir)
        object.__setattr__(self, "rclone_exe", rclone_exe)
        object.__setattr__(self, "rclone_conf", rclone_conf)
        object.__setattr__(self, "oauth_client_file", oauth_client_file)
        object.__setattr__(self, "env_file", env_file)
        object.__setattr__(self, "db_file", db_file)
        object.__setattr__(self, "log_file", log_file)
        object.__setattr__(self, "storage_mode_file", storage_mode_file)


class OperationCancelled(Exception):
    pass


_PROFILES = (
    StorageProfile(
        key="local",
        label="Lưu local (không đồng bộ Cloud)",
        remote_type="",
        remote_name="",
        needs_client_id=False,
        complex=False,
        default=False,
    ),
    StorageProfile(
        key="dropbox",
        label="Cloud: Dropbox (mặc định, dễ dàng, có thể đăng nhập bằng Google)",
        remote_type="dropbox",
        remote_name="vactcloud",
        needs_client_id=False,
        complex=False,
        default=True,
    ),
    StorageProfile(
        key="onedrive",
        label="Cloud: OneDrive (Microsoft)",
        remote_type="onedrive",
        remote_name="vactcloud",
        needs_client_id=False,
        complex=False,
        default=False,
    ),
    StorageProfile(
        key="gdrive",
        label="Cloud: Google Drive (phức tạp, KHÔNG khuyến khích - cần tự tạo Client ID)",
        remote_type="drive",
        remote_name="gdrive",
        needs_client_id=True,
        complex=True,
        default=False,
    ),
)

_SHORT_LABELS = {
    "local": "Local (không Cloud)",
    "dropbox": "Dropbox",
    "onedrive": "OneDrive",
    "gdrive": "Google Drive",
}


def storage_profiles() -> tuple[StorageProfile, ...]:
    return _PROFILES


def get_storage_profile(mode: str) -> StorageProfile:
    for profile in _PROFILES:
        if profile.key == mode:
            return profile
    return next(profile for profile in _PROFILES if profile.default)


def get_storage_label(mode: str) -> str:
    profile = get_storage_profile(mode)
    return _SHORT_LABELS.get(profile.key, profile.label)


def get_rclone_remote_name(mode: str) -> str:
    remote_name = get_storage_profile(mode).remote_name
    return remote_name or "vactcloud"


def cloud_remote_path(filename: str, mode: str) -> str:
    remote = get_rclone_remote_name(mode)
    return f"{remote}:{CLOUD_FOLDER_NAME}/{filename}"


def load_storage_mode(mode_file: Path) -> str:
    try:
        mode = Path(mode_file).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError, ValueError):
        return DEFAULT_STORAGE_MODE
    return mode if mode in STORAGE_MODES else DEFAULT_STORAGE_MODE


def save_storage_mode(mode_file: Path, mode: str) -> None:
    selected = mode if mode in STORAGE_MODES else DEFAULT_STORAGE_MODE
    mode_file = Path(mode_file)
    mode_file.parent.mkdir(parents=True, exist_ok=True)
    mode_file.write_text(selected, encoding="utf-8")


def resolve_app_root(script_dir: Path) -> Path:
    script_dir = Path(script_dir)
    web_dir = script_dir / "vact-web"
    if (web_dir / "app.py").is_file() or web_dir.is_dir():
        return script_dir
    return script_dir / "VACT-Portable"


def _default_paths() -> Paths:
    script_dir = Path(__file__).resolve().parent
    return Paths(app_root=resolve_app_root(script_dir))


def get_python_exe(paths: Paths | None = None) -> Path | None:
    if paths is None:
        paths = _default_paths()
    python_exe = paths.python_exe or (Paths(app_root=paths.app_root).python_exe)
    if python_exe.is_file() and os.access(python_exe, os.X_OK):
        return python_exe
    return None


def _generate_secret_key() -> str:
    random_36_bytes = secrets.token_bytes(36)
    encoded = base64.b64encode(random_36_bytes).decode("ascii")
    return encoded.replace("+", "x").replace("/", "x").replace("=", "x")


def _password_is_valid(password: str) -> bool:
    return isinstance(password, str) and len(password) >= MIN_PASSWORD_LENGTH


def _format_dotenv_value(value: str) -> str:
    if value == "":
        return ""
    if re.fullmatch(r"[^\s#\"'\\=:]+", value):
        return value
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    )
    return '"' + escaped + '"'


def _render_managed_assignment(key: str, value: str) -> str:
    rendered_value = _format_dotenv_value(value) if key in {"SITE_PASSWORD", "ADMIN_PASSWORD"} else value
    return f"{key}={rendered_value}"


def _line_starts_key(line: str, key: str) -> bool:
    return re.match(rf"^\s*{re.escape(key)}\s*=", line) is not None


def set_env_file(env_file: Path, example_file: Path, site_password: str, admin_password: str) -> None:
    if not _password_is_valid(site_password) or not _password_is_valid(admin_password):
        raise ValueError("Cả 2 mật khẩu phải có ít nhất 5 ký tự!")

    env_file = Path(env_file)
    example_file = Path(example_file)

    source_file = None
    try:
        if env_file.exists():
            source_file = env_file
        elif example_file.exists():
            source_file = example_file
    except OSError:
        raise ValueError("Không thể kiểm tra file .env; không ghi thay đổi.") from None

    source_lines = []
    if source_file is not None:
        try:
            source_text = source_file.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError, ValueError):
            raise ValueError("Không thể đọc file .env; không ghi thay đổi.") from None
        source_lines = source_text.split("\n") if source_text else []

    replacements = {
        "SECRET_KEY": _generate_secret_key(),
        "SITE_PASSWORD": site_password,
        "ADMIN_PASSWORD": admin_password,
        "DATABASE_URL": DATABASE_URL_VALUE,
    }

    output_lines = []
    seen_managed_keys = set()
    admin_username_present = False

    for line in source_lines:
        if _line_starts_key(line, ADMIN_USERNAME_KEY):
            admin_username_present = True

        managed_key = next((key for key in MANAGED_ENV_KEYS if _line_starts_key(line, key)), None)
        if managed_key is None:
            output_lines.append(line)
            continue
        if managed_key in seen_managed_keys:
            continue
        output_lines.append(_render_managed_assignment(managed_key, replacements[managed_key]))
        seen_managed_keys.add(managed_key)

    for key in MANAGED_ENV_KEYS:
        if key not in seen_managed_keys:
            output_lines.append(_render_managed_assignment(key, replacements[key]))
    if not admin_username_present:
        output_lines.append(f"{ADMIN_USERNAME_KEY}={ADMIN_USERNAME_VALUE}")

    output_text = "\n".join(output_lines) + "\n"
    temporary_name = None
    try:
        env_file.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{env_file.name}.",
            suffix=".tmp",
            dir=str(env_file.parent),
        )
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as temporary_file:
            temporary_file.write(output_text)
        os.replace(temporary_name, env_file)
        temporary_name = None
    except (OSError, ValueError):
        raise ValueError("Không thể ghi file .env; không ghi thay đổi.") from None
    finally:
        if temporary_name is not None:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass


_SENSITIVE_KEY_NAMES = frozenset(
    {
        "password",
        "passwd",
        "pass",
        "pwd",
        "secret",
        "secret_key",
        "site_password",
        "admin_password",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "token_type",
        "token_uri",
        "auth_uri",
        "client_id",
        "client_secret",
        "private_key",
        "private_key_id",
        "api_key",
        "apikey",
        "key",
        "authorization",
        "proxy_authorization",
        "auth",
        "credential",
        "credentials",
        "service_account_credentials",
        "service_account_file",
        "shared_key",
        "sas_url",
        "session",
        "session_id",
        "session_secret",
        "cookie",
        "cookies",
        "device_id",
    }
)

_SENSITIVE_QUERY_NAMES = _SENSITIVE_KEY_NAMES.union(
    {"code", "sig", "signature", "oauth_token", "jwt", "state"}
)


def _is_sensitive_key(key: str, sensitive_names: frozenset[str] = _SENSITIVE_KEY_NAMES) -> bool:
    normalized = key.strip().strip('"').strip("'").lower().replace("-", "_").replace(".", "_")
    if normalized in sensitive_names:
        return True
    return any(normalized.endswith("_" + sensitive_name) for sensitive_name in sensitive_names)


def _replace_value_with_redaction(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return '"' + REDACTED + '"'
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return "'" + REDACTED + "'"
    return REDACTED


def _scrub_key_value(match: re.Match[str]) -> str:
    key = match.group("key")
    if not _is_sensitive_key(key):
        return match.group(0)

    value = match.group("value")
    if key.lower() == "authorization" and value.lower() in {"bearer", "basic"}:
        rest = match.string[match.end() :]
        if rest[:1].isspace() and rest.lstrip(" \t").startswith(REDACTED):
            return match.group(0)

    return match.group("prefix") + _replace_value_with_redaction(value)


def _scrub_json_double(match: re.Match[str]) -> str:
    if not _is_sensitive_key(match.group("key")):
        return match.group(0)
    return match.group("prefix") + '"' + REDACTED + '"'


def _scrub_json_single(match: re.Match[str]) -> str:
    if not _is_sensitive_key(match.group("key")):
        return match.group(0)
    return match.group("prefix") + "'" + REDACTED + "'"


def _scrub_escaped_json_double(match: re.Match[str]) -> str:
    if not _is_sensitive_key(match.group("key")):
        return match.group(0)
    return match.group("prefix") + match.group("open") + REDACTED + match.group("close")


def _scrub_nested_json_strings(value: str) -> str:
    decoder = json.JSONDecoder()
    output = []
    index = 0
    while index < len(value):
        character = value[index]
        if character == '"' and (index == 0 or value[index - 1] != "\\"):
            try:
                decoded, end = decoder.raw_decode(value, index)
            except ValueError:
                decoded = None
            if isinstance(decoded, str):
                scrubbed_inner = scrub_diagnostic(decoded)
                if scrubbed_inner != decoded:
                    output.append(json.dumps(scrubbed_inner, ensure_ascii=False))
                    index = end
                    continue
        output.append(character)
        index += 1
    return "".join(output)


def _scrub_bearer_basic(match: re.Match[str]) -> str:
    if match.group("value") == REDACTED:
        return match.group(0)
    return match.group("scheme") + " " + REDACTED


def _scrub_url_userinfo(match: re.Match[str]) -> str:
    return match.group("scheme") + REDACTED + "@"


def _scrub_url_query_value(match: re.Match[str]) -> str:
    key = match.group("key")
    if not _is_sensitive_key(key, _SENSITIVE_QUERY_NAMES):
        return match.group(0)
    return match.group("prefix") + REDACTED


_JSON_DOUBLE_RE = re.compile(
    r'(?P<prefix>"(?P<key>[A-Za-z0-9_.-]+)"\s*:\s*)"(?P<value>(?:\\.|[^"\\])*)"',
    re.IGNORECASE,
)
_JSON_SINGLE_RE = re.compile(
    r"(?P<prefix>'(?P<key>[A-Za-z0-9_.-]+)'\s*:\s*)'(?P<value>(?:\\.|[^'\\])*)'",
    re.IGNORECASE,
)
_ESCAPED_JSON_DOUBLE_RE = re.compile(
    r'(?P<prefix>\\"(?P<key>[A-Za-z0-9_.-]+)\\"\s*:\s*)'
    r'(?P<open>\\")(?P<value>.*?)(?P<close>\\")',
    re.IGNORECASE,
)
_KEY_VALUE_RE = re.compile(
    r"(?<![A-Za-z0-9_])"
    r"(?P<prefix>(?P<key>[A-Za-z0-9_.-]+)\s*(?P<delimiter>=|:)\s*)"
    r"(?P<value>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|[^\s,;&#]+)",
    re.IGNORECASE,
)
_BEARER_BASIC_RE = re.compile(r"\b(?P<scheme>Bearer|Basic)[ \t]+(?P<value>[^\s,;&]+)", re.IGNORECASE)
_URL_USERINFO_RE = re.compile(r"\b(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*://)[^/@\s]+@")
_URL_QUERY_RE = re.compile(
    r"(?P<prefix>(?:^|[?&])(?P<key>[A-Za-z0-9_.-]+)=)(?P<value>[^&#\s]*)",
    re.IGNORECASE,
)


def _json_escaped_forms(secret: str) -> set[str]:
    forms = {secret}
    try:
        forms.add(json.dumps(secret, ensure_ascii=False)[1:-1])
    except (TypeError, ValueError):
        pass
    try:
        forms.add(json.dumps(secret, ensure_ascii=True)[1:-1])
    except (TypeError, ValueError):
        pass
    forms.discard("")
    return forms


def scrub_diagnostic(
    text: object,
    extra_secrets: Iterable[str] = (),
    max_chars: int | None = None,
) -> str:
    try:
        raw = "" if text is None else (text if isinstance(text, str) else str(text))
    except Exception:
        return _truncate(REDACTED, max_chars)

    try:
        known_secrets = []
        if extra_secrets is not None:
            for secret in extra_secrets:
                if isinstance(secret, str) and secret:
                    known_secrets.append(secret)

        replacement_forms = []
        for secret in known_secrets:
            for form in _json_escaped_forms(secret):
                replacement_forms.append(form)
        replacement_forms.sort(key=len, reverse=True)

        scrubbed = raw
        for form in replacement_forms:
            scrubbed = scrubbed.replace(form, REDACTED)

        scrubbed = _scrub_nested_json_strings(scrubbed)
        scrubbed = _ESCAPED_JSON_DOUBLE_RE.sub(_scrub_escaped_json_double, scrubbed)
        scrubbed = _JSON_DOUBLE_RE.sub(_scrub_json_double, scrubbed)
        scrubbed = _JSON_SINGLE_RE.sub(_scrub_json_single, scrubbed)
        scrubbed = _BEARER_BASIC_RE.sub(_scrub_bearer_basic, scrubbed)
        scrubbed = _URL_USERINFO_RE.sub(_scrub_url_userinfo, scrubbed)
        scrubbed = _URL_QUERY_RE.sub(_scrub_url_query_value, scrubbed)
        scrubbed = _KEY_VALUE_RE.sub(_scrub_key_value, scrubbed)

        return _truncate(scrubbed, max_chars)
    except Exception:
        return _truncate(REDACTED, max_chars)


def _truncate(value: str, max_chars: int | None) -> str:
    if max_chars is None:
        return value
    if max_chars <= 0:
        return ""
    return value[:max_chars]


DIAGNOSTIC_LIMIT = 500
_PROCESS_POLL_INTERVAL = 0.05
_PROCESS_KILL_WAIT = 5.0
_SIGKILL = getattr(signal, "SIGKILL", signal.SIGTERM)


@dataclass
class ProcessResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass
class RemoteFileStatus:
    exists: bool
    is_error: bool
    exit_code: int
    detail: str
    path: str


def _check_cancelled(cancel_event: threading.Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise OperationCancelled() from None


def _is_cancelled(cancel_event: threading.Event | None) -> bool:
    return cancel_event is not None and cancel_event.is_set()


def _finite_timeout(value: object, default: float = 0.0) -> float:
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        try:
            result = float(default)
        except (TypeError, ValueError, OverflowError):
            result = 0.0
    if not math.isfinite(result):
        return 0.0
    return max(0.0, result)


def sqlite_checkpoint(db_path: Path) -> bool:
    db_path = Path(db_path)
    checkpoint_ok = False
    conn = None
    try:
        if not db_path.exists():
            return False
        conn = sqlite3.connect(db_path, timeout=10)
        row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if row is not None:
            busy = int(row[0])
            log_frames = int(row[1])
            checkpointed_frames = int(row[2])
            checkpoint_ok = busy == 0
            if log_frames >= 0 and checkpointed_frames < log_frames:
                checkpoint_ok = False
    except Exception:
        checkpoint_ok = False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                checkpoint_ok = False
    return checkpoint_ok


def remove_sqlite_wal_files(db_path: Path, fail_on_error: bool = False) -> None:
    db_path = Path(db_path)
    sidecars = [Path(str(db_path) + "-wal"), Path(str(db_path) + "-shm")]
    for sidecar in sidecars:
        try:
            sidecar.unlink()
        except FileNotFoundError:
            pass
        except Exception:
            if fail_on_error:
                raise
        if not fail_on_error:
            continue
        try:
            still_exists = os.path.lexists(sidecar)
        except (OSError, ValueError):
            still_exists = True
        if still_exists:
            raise OSError("Could not remove SQLite sidecar") from None


def wal_left(db_path: Path) -> bool:
    wal_path = Path(str(Path(db_path)) + "-wal")
    try:
        return os.path.lexists(wal_path) and wal_path.stat().st_size > 0
    except (OSError, ValueError):
        return False


def _remove_quietly(path: Path) -> None:
    try:
        path.unlink()
        return
    except FileNotFoundError:
        return
    except Exception:
        pass
    try:
        if path.is_dir() and not path.is_symlink():
            path.rmdir()
    except Exception:
        pass


def _pull_cleanup_status(tmp_db: Path) -> str:
    try:
        pull_remains = os.path.lexists(tmp_db)
    except (OSError, ValueError):
        pull_remains = True
    return "`.pull` may remain" if pull_remains else "`.pull` removed"


def _report(
    status: Callable[[str], None] | None,
    message: str,
    extra_secrets: Iterable[str] = (),
) -> None:
    if status is None:
        return
    try:
        status(scrub_diagnostic(message, extra_secrets=extra_secrets, max_chars=DIAGNOSTIC_LIMIT))
    except Exception:
        pass


def pull_cloud_db(
    db_file: Path,
    remote_source: str,
    remote_db: str,
    run_rclone: Callable[[Sequence[str]], int],
    cancel_event: threading.Event | None = None,
    status: Callable[[str], None] | None = None,
) -> bool:
    db_file = Path(db_file)
    tmp_db = Path(str(db_file) + ".pull")
    try:
        return _pull_cloud_db(db_file, remote_source, remote_db, run_rclone, cancel_event, status)
    except OperationCancelled:
        _remove_quietly(tmp_db)
        raise


def _pull_cloud_db(
    db_file: Path,
    remote_source: str,
    remote_db: str,
    run_rclone: Callable[[Sequence[str]], int],
    cancel_event: threading.Event | None,
    status: Callable[[str], None] | None,
) -> bool:
    tmp_db = Path(str(db_file) + ".pull")
    backup_db = Path(str(db_file) + ".prev")
    wal_path = Path(str(db_file) + "-wal")
    shm_path = Path(str(db_file) + "-shm")
    checkpoint_ok: bool | str = "not_applicable"
    context = f" remote_source={remote_source} remote_db={remote_db}"

    def fail(message: str, pull_cleanup: bool = False) -> bool:
        _remove_quietly(tmp_db)
        if pull_cleanup:
            message = message + " " + _pull_cleanup_status(tmp_db)
        _report(status, message + context)
        return False

    # 1. Protect any checkpointed current DB before downloading a replacement.
    _check_cancelled(cancel_event)
    try:
        current_db_exists = db_file.exists()
    except (OSError, ValueError) as exc:
        return fail(f"Cloud pull checkpoint failed; current DB inspection failed: {scrub_diagnostic(exc)}")
    if current_db_exists:
        try:
            checkpoint_ok = sqlite_checkpoint(db_file)
        except OperationCancelled:
            raise
        except Exception as exc:
            _remove_quietly(tmp_db)
            _report(status, f"Cloud pull checkpoint failed: {scrub_diagnostic(exc)}" + context)
            return False
        if not checkpoint_ok:
            return fail("Cloud pull checkpoint failed; current DB + WAL/SHM + `.prev` retained; no replacement.")

    # 2. Download only to a fresh temporary DB after verifying stale `.pull` removal.
    _check_cancelled(cancel_event)
    _remove_quietly(tmp_db)
    try:
        if os.path.lexists(tmp_db):
            return fail(
                "Cloud pull failed; stale `.pull` removal attempted; current DB + WAL/SHM + `.prev` retained;",
                pull_cleanup=True,
            )
    except (OSError, ValueError) as exc:
        return fail(f"Cloud pull failed; temporary pull inspection failed: {scrub_diagnostic(exc)}")

    try:
        rclone_rc = run_rclone(["copyto", remote_source, str(tmp_db)])
    except OperationCancelled:
        raise
    except Exception as exc:
        try:
            _check_cancelled(cancel_event)
        except OperationCancelled:
            raise
        return fail(f"Cloud pull download failed; current DB + WAL/SHM + `.prev` retained: {scrub_diagnostic(exc)}")

    if rclone_rc != 0:
        return fail("Cloud pull download failed; current DB + WAL/SHM + `.prev` retained;", pull_cleanup=True)
    try:
        pull_is_file = tmp_db.is_file()
        pull_size = tmp_db.stat().st_size if pull_is_file else 0
    except (OSError, ValueError) as exc:
        return fail(
            f"Cloud pull download verification failed: {scrub_diagnostic(exc)}; current DB retained;",
            pull_cleanup=True,
        )
    if not pull_is_file:
        return fail(
            "Cloud pull download failed; `.pull` missing or not a file; current DB + WAL/SHM + `.prev` retained;",
            pull_cleanup=True,
        )
    if pull_size == 0:
        return fail("Cloud pull download failed; `.pull` is empty; current DB + WAL/SHM + `.prev` retained;", pull_cleanup=True)

    # 3. Preserve checkpointed current DB, replacing any older backup.
    _check_cancelled(cancel_event)
    try:
        current_db_exists = db_file.exists()
    except (OSError, ValueError) as exc:
        return fail(f"Cloud pull backup failed; current DB inspection failed: {scrub_diagnostic(exc)}")
    if current_db_exists:
        try:
            shutil.copy2(db_file, backup_db)
        except OperationCancelled:
            raise
        except Exception as exc:
            return fail(
                "Cloud pull backup failed; current DB + WAL/SHM retained; any prior or partial `.prev` retained; "
                f"no replacement. checkpoint_ok={checkpoint_ok}; {scrub_diagnostic(exc)}"
            )

    # 4. Remove stale WAL/SHM only after checkpoint, verified pull, and backup.
    _check_cancelled(cancel_event)
    try:
        remove_sqlite_wal_files(db_file, fail_on_error=True)
    except OperationCancelled:
        raise
    except Exception as exc:
        return fail(
            "Cloud pull WAL/SHM cleanup failed; checkpointed current DB + remaining sidecars + `.prev` retained; "
            f"no replacement; {scrub_diagnostic(exc)}",
            pull_cleanup=True,
        )
    try:
        sidecar_remains = os.path.lexists(wal_path) or os.path.lexists(shm_path)
    except (OSError, ValueError) as exc:
        return fail(f"Cloud pull WAL/SHM verification failed; no replacement; {scrub_diagnostic(exc)}", pull_cleanup=True)
    if sidecar_remains:
        return fail("Cloud pull WAL/SHM cleanup failed; required sidecar remains; no replacement;", pull_cleanup=True)

    # 5. Atomically replace the verified remote DB; never remove current DB first.
    _check_cancelled(cancel_event)
    try:
        os.replace(tmp_db, db_file)
    except OperationCancelled:
        raise
    except Exception as exc:
        try:
            current_verified = db_file.is_file()
        except Exception:
            current_verified = False
        return fail(
            "Cloud pull replacement failed; current DB not intentionally removed; "
            f"current_db_verified={current_verified}; checkpointed current DB + `.prev` retained; "
            f"WAL/SHM were removed after checkpoint; no rollback; {scrub_diagnostic(exc)}",
            pull_cleanup=True,
        )

    # Cancellation cannot undo an already completed replacement; report that honestly.
    try:
        _check_cancelled(cancel_event)
    except OperationCancelled:
        _remove_quietly(tmp_db)
        _report(
            status,
            "Cloud pull cancelled; replacement already completed; current DB is replacement; "
            "`.prev` retains checkpointed current DB if it existed; no rollback; " + _pull_cleanup_status(tmp_db) + context,
        )
        raise

    _report(status, "Cloud pull replacement completed; `.prev` retained; no post-pull checkpoint; " + _pull_cleanup_status(tmp_db) + context)
    return True


def rclone_argv(rclone_exe: Path, rclone_conf: Path, args: Sequence[str]) -> list[str]:
    return [
        str(Path(rclone_exe)),
        "--config",
        str(Path(rclone_conf)),
        *(str(arg) for arg in args),
    ]


def _scrub(text: object, extra_secrets: Iterable[str] = ()) -> str:
    return scrub_diagnostic(text, extra_secrets=extra_secrets, max_chars=DIAGNOSTIC_LIMIT)


def _append_nested_sensitive_values(value: object, output: list[str]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, str) and item and _is_sensitive_key(str(key)):
                output.append(item)
            _append_nested_sensitive_values(item, output)
    elif isinstance(value, list):
        for item in value:
            _append_nested_sensitive_values(item, output)


def _rclone_extra_secrets(rclone_conf: Path) -> list[str]:
    secrets_found: list[str] = []
    try:
        lines = Path(rclone_conf).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except (OSError, ValueError, UnicodeError):
        return []

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith((";", "#")) or stripped.startswith("["):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if not _is_sensitive_key(key):
            continue
        secret_value = value.strip()
        if not secret_value:
            continue
        secrets_found.append(secret_value)
        if len(secret_value) >= 2 and secret_value[0] == secret_value[-1] and secret_value[0] in {"'", '"'}:
            secrets_found.append(secret_value[1:-1])
        if key.strip().lower() == "token":
            try:
                _append_nested_sensitive_values(json.loads(secret_value), secrets_found)
            except (TypeError, ValueError, json.JSONDecodeError):
                pass

    return [secret for secret in secrets_found if secret]


def _scrubbed_process_result(
    result: ProcessResult,
    extra_secrets: Iterable[str],
    preserve_stdout: bool = False,
) -> ProcessResult:
    secrets_failed = False
    secrets_seen: list[object] = []

    def tracked_extra_secrets():
        nonlocal secrets_failed
        try:
            if extra_secrets is not None:
                for secret in extra_secrets:
                    secrets_seen.append(secret)
                    yield secret
        except Exception:
            secrets_failed = True
            raise

    scrubbed_stdout = scrub_diagnostic(
        result.stdout,
        extra_secrets=tracked_extra_secrets(),
        max_chars=None if preserve_stdout else DIAGNOSTIC_LIMIT,
    )
    if secrets_failed:
        return ProcessResult(returncode=int(result.returncode), stdout=REDACTED, stderr=REDACTED)

    scrubbed_stderr = scrub_diagnostic(
        result.stderr,
        extra_secrets=secrets_seen,
        max_chars=DIAGNOSTIC_LIMIT,
    )
    return ProcessResult(returncode=int(result.returncode), stdout=scrubbed_stdout, stderr=scrubbed_stderr)


def server_command(python_exe: Path) -> list[str]:
    return [
        os.fspath(python_exe),
        "-m",
        "uvicorn",
        "app:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
    ]


def _read_env(env_file: Path) -> dict[str, str]:
    """Read dotenv assignments without logging or exposing their values."""
    try:
        source = Path(env_file).read_text(encoding="utf-8-sig", errors="replace")
    except (OSError, ValueError, UnicodeError):
        return {}

    values: dict[str, str] = {}
    for raw_line in source.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = raw_value.strip()
        if len(value) >= 2 and value[0] == value[-1] == '"':
            value = value[1:-1]
            value = (
                value.replace("\\n", "\n")
                .replace("\\r", "\r")
                .replace('\\"', '"')
                .replace("\\\\", "\\")
            )
        elif len(value) >= 2 and value[0] == value[-1] == "'":
            value = value[1:-1]
        values[key] = value
    return values


def _close_quietly(resource: object) -> None:
    try:
        close = getattr(resource, "close", None)
        if callable(close):
            close()
    except Exception:
        pass


MAX_STREAM_PENDING = 4096

_INCOMPLETE_KEY_ASSIGN_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?P<key>[A-Za-z0-9_.-]+)\s*(?P<delimiter>=|:)\s*\Z",
    re.IGNORECASE,
)
_TRAILING_KEY_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?P<key>[A-Za-z0-9_.-]+)\s*\Z",
    re.IGNORECASE,
)
_VALUE_TERMINATORS = frozenset(" \t\r\n\v\f,;&#")


def _could_start_sensitive_key(token: str) -> bool:
    normalized = token.lower().replace("-", "_").replace(".", "_")
    if _is_sensitive_key(token):
        return True
    sensitive_names = {name.lower() for name in _SENSITIVE_KEY_NAMES}
    return any(name.startswith(normalized) or ("_" + name).startswith(normalized) for name in sensitive_names)


def _key_value_closed_at_end(value: str) -> bool:
    return len(value) >= 2 and value[0] in {'"', "'"} and value[-1] == value[0]


def _incomplete_sensitive_match(text: str):
    for match in _KEY_VALUE_RE.finditer(text):
        if match.end("value") != len(text):
            continue
        if not _is_sensitive_key(match.group("key")):
            continue
        if _key_value_closed_at_end(match.group("value")):
            continue
        return match

    assign_match = _INCOMPLETE_KEY_ASSIGN_RE.search(text)
    if assign_match is not None and _is_sensitive_key(assign_match.group("key")):
        return assign_match

    trailing_key = _TRAILING_KEY_RE.search(text)
    if trailing_key is not None and _could_start_sensitive_key(trailing_key.group("key")):
        return trailing_key
    return None


def _rest_after_dropped_value(chunk: str, quote: str) -> str | None:
    if quote:
        close = chunk.find(quote)
        if close == -1:
            return None
        return chunk[close + 1 :]
    for index, character in enumerate(chunk):
        if character in _VALUE_TERMINATORS:
            return chunk[index:]
    return None


class _StreamingScrubber:
    """Scrub known secrets split across output chunks while bounding pending data."""

    def __init__(self, extra_secrets: Iterable[str] = ()) -> None:
        self.secrets = [secret for secret in (extra_secrets or []) if isinstance(secret, str) and secret]
        self.forms = sorted(
            {form for secret in self.secrets for form in _json_escaped_forms(secret) if form},
            key=len,
            reverse=True,
        )
        known_max = max((len(form) for form in self.forms), default=0)
        self.max_pending = max(MAX_STREAM_PENDING, known_max + MAX_STREAM_PENDING)
        self.pending = ""
        self.drop_sensitive_value = False
        self.drop_quote = ""

    def _holdback_len(self, text: str) -> int:
        longest = 0
        if not self.forms:
            return 0
        max_len = max(len(form) for form in self.forms)
        for length in range(1, min(max_len - 1, len(text)) + 1):
            if any(len(form) > length and text.endswith(form[:length]) for form in self.forms):
                longest = length
        return longest

    def _scrubbed(self, value: str) -> str:
        try:
            return scrub_diagnostic(value, extra_secrets=self.secrets, max_chars=None)
        except Exception:
            return REDACTED

    def _try_drop_overlong_sensitive_value(self) -> str | None:
        if len(self.pending) <= self.max_pending:
            return None
        match = _incomplete_sensitive_match(self.pending)
        if match is None:
            return None

        prefix = match.groupdict().get("prefix") or match.group(0)
        value = match.groupdict().get("value") or ""
        safe_prefix = self._scrubbed(self.pending[: match.start()])
        output = safe_prefix + prefix + REDACTED
        self.pending = ""
        self.drop_sensitive_value = match.groupdict().get("value") is not None
        self.drop_quote = value[:1] if value[:1] in {'"', "'"} else ""
        return output

    def _emit_safe(self) -> str:
        safe_len = len(self.pending) - self._holdback_len(self.pending)
        if safe_len <= 0:
            return ""

        region = self.pending[:safe_len]
        incomplete = _incomplete_sensitive_match(region)
        if incomplete is not None:
            safe_len = min(safe_len, incomplete.start())
        if safe_len <= 0:
            return ""

        scrubbed = self._scrubbed(self.pending[:safe_len])
        self.pending = self.pending[safe_len:]
        return scrubbed

    def feed(self, chunk: object) -> str:
        if chunk is None:
            return ""
        if not isinstance(chunk, str):
            chunk = str(chunk)
        if not chunk:
            return ""

        if self.drop_sensitive_value:
            rest = _rest_after_dropped_value(chunk, self.drop_quote)
            if rest is None:
                return ""
            self.drop_sensitive_value = False
            self.drop_quote = ""
            if rest == "":
                return ""
            return self.feed(rest)

        self.pending += chunk
        overlong_output = self._try_drop_overlong_sensitive_value()
        if overlong_output is not None:
            return overlong_output
        return self._emit_safe()

    def flush(self) -> str:
        if self.drop_sensitive_value:
            self.drop_sensitive_value = False
            self.drop_quote = ""
            self.pending = ""
            return ""
        if not self.pending:
            return ""
        scrubbed = self._scrubbed(self.pending)
        self.pending = ""
        return scrubbed


def _server_output(output: Iterable[str], log_stream: object, extra_secrets: Iterable[str] = ()) -> None:
    scrubber = _StreamingScrubber(extra_secrets)

    def emit(scrubbed: str) -> None:
        if not scrubbed:
            return
        try:
            log_stream.write(scrubbed)  # type: ignore[attr-defined]
            log_stream.flush()  # type: ignore[attr-defined]
        except Exception:
            pass

    try:
        read = getattr(output, "read", None)
        if callable(read):
            while True:
                chunk = read(4096)
                if not chunk:
                    break
                emit(scrubber.feed(chunk))
        elif output:
            for chunk in output or ():
                emit(scrubber.feed(chunk))
    except Exception:
        pass
    finally:
        emit(scrubber.flush())
        _close_quietly(output)
        _close_quietly(log_stream)


def spawn_server(
    python_exe: Path,
    web_dir: Path,
    log_file: Path,
    extra_secrets: Iterable[str] = (),
) -> subprocess.Popen[str]:
    python_exe = Path(python_exe)
    web_dir = Path(web_dir)
    log_file = Path(log_file)

    caller_secrets = [secret for secret in (extra_secrets or []) if isinstance(secret, str) and secret]
    known_secrets = [
        *caller_secrets,
        *_sensitive_env_values(os.environ),
        *_sensitive_env_values(_read_env(web_dir / ".env")),
    ]

    try:
        log_file.parent.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    try:
        log_stream = open(log_file, "w", encoding="utf-8", errors="replace")
    except Exception as exc:
        raise RuntimeError(_scrub(exc, known_secrets)) from None

    popen_kwargs: dict[str, object] = {
        "cwd": web_dir,
        "shell": False,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "bufsize": 1,
        "start_new_session": True,
    }
    if os.name == "nt":
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        proc = subprocess.Popen(server_command(python_exe), **popen_kwargs)
    except Exception as exc:
        _close_quietly(log_stream)
        raise RuntimeError(_scrub(exc, known_secrets)) from None

    if proc.stdout is None:
        _close_quietly(log_stream)
    else:
        output_thread = threading.Thread(
            target=_server_output,
            args=(proc.stdout, log_stream, known_secrets),
            name="vact-server-output",
            daemon=True,
        )
        output_thread.start()
        try:
            proc._server_output_thread = output_thread  # type: ignore[attr-defined]
        except Exception:
            pass
    return proc


def test_server_responding(url: str = "http://127.0.0.1:8000/", timeout: float = 1.2) -> bool:
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    try:
        request = urllib.request.Request(url, headers={"User-Agent": RCLONE_USER_AGENT})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        response = None
        try:
            response = opener.open(request, timeout=_finite_timeout(timeout, 1.2))
            return True
        finally:
            _close_quietly(response)
    except urllib.error.HTTPError as exc:
        _close_quietly(exc)
        _close_quietly(getattr(exc, "response", None))
        _close_quietly(getattr(exc, "fp", None))
        return True
    except (urllib.error.URLError, OSError, TimeoutError, ValueError, Exception):
        return False


def wait_server_ready(
    timeout_seconds: float = 60,
    cancel_event: threading.Event | None = None,
    status: Callable[[str], None] | None = None,
    server_proc: subprocess.Popen[str] | None = None,
) -> str:
    started = time.monotonic()
    timeout_seconds = _finite_timeout(timeout_seconds, 60.0)
    deadline = started + timeout_seconds
    next_status_at = 0.0

    while True:
        if _is_cancelled(cancel_event):
            return "cancelled"
        if server_proc is None:
            return "stopped"
        try:
            if server_proc.poll() is not None:
                return "exited"
        except Exception:
            return "exited"

        elapsed = max(0.0, time.monotonic() - started)
        if elapsed >= next_status_at:
            _report(status, "Đang đợi máy chủ Web sẵn sàng...")
            next_status_at = elapsed + 1.0

        if elapsed < timeout_seconds:
            try:
                responding = test_server_responding()
            except Exception:
                responding = False
            if _is_cancelled(cancel_event):
                return "cancelled"
            if responding:
                return "ready"
        elif _is_cancelled(cancel_event):
            return "cancelled"

        if _is_cancelled(cancel_event):
            return "cancelled"
        if time.monotonic() >= deadline:
            return "timeout"
        time.sleep(0.25)


def _fallback_terminate(proc: subprocess.Popen) -> None:
    try:
        proc.terminate()
    except Exception:
        _fallback_kill(proc)


def _fallback_kill(proc: subprocess.Popen) -> None:
    try:
        proc.kill()
    except Exception:
        pass


def _kill_process_group(proc: subprocess.Popen, sig: int, pid_start: int | None = None) -> bool:
    try:
        pid = getattr(proc, "pid", None)
        if pid is None:
            return False
        pid = int(pid)
        if _pid_reused(pid, pid_start):
            return False
        os.killpg(pid, sig)
        return True
    except Exception:
        return False


def _process_start_ticks(pid: int) -> int | None:
    if os.name != "posix":
        return None
    try:
        pid = int(pid)
        stat_text = (Path("/proc") / str(pid) / "stat").read_text(encoding="utf-8", errors="replace")
        close_paren = stat_text.rfind(")")
        fields = stat_text[close_paren + 1 :].split()
        if len(fields) <= 19:
            return None
        return int(fields[19])
    except (OSError, ValueError, UnicodeError, OverflowError):
        return None
    except Exception:
        return None


def _pid_reused(pid: int, pid_start: int | None) -> bool:
    if pid_start is None:
        return False
    current_start = _process_start_ticks(pid)
    return current_start is not None and current_start != pid_start


def _process_group_exists(pgid: int, pid_start: int | None = None) -> bool:
    try:
        pgid = int(pgid)
    except (TypeError, ValueError, OverflowError):
        return False
    if pgid <= 0 or os.name != "posix":
        return False
    if _pid_reused(pgid, pid_start):
        return False

    proc_root = Path("/proc")
    try:
        has_proc = proc_root.is_dir()
    except OSError:
        has_proc = False
    if has_proc:
        try:
            entries = list(proc_root.iterdir())
        except OSError:
            entries = []
        proc_stat_read = False
        for proc_dir in entries:
            if not proc_dir.name.isdigit():
                continue
            try:
                stat_text = (proc_dir / "stat").read_text(encoding="utf-8", errors="replace")
                close_paren = stat_text.rfind(")")
                fields = stat_text[close_paren + 1 :].split()
                if len(fields) <= 2:
                    continue
                pgrp = int(fields[2])
                proc_stat_read = True
                if fields[0] == "Z":
                    continue
                if pgrp == pgid:
                    return True
            except (OSError, ValueError, UnicodeError):
                continue
        if proc_stat_read:
            return False

    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    except Exception:
        return False


def _leader_running(proc: subprocess.Popen) -> bool:
    try:
        return proc.poll() is None
    except Exception:
        return False


def _remaining_process_group(proc: subprocess.Popen, pgid: int, pid_start: int | None = None) -> bool:
    if _pid_reused(pgid, pid_start):
        return False
    if _leader_running(proc):
        return True
    return _process_group_exists(pgid, pid_start)


def _wait_for_process_group_exit(pgid: int, timeout: float = 1.0, pid_start: int | None = None) -> bool:
    timeout = _finite_timeout(timeout, 1.0)
    if _pid_reused(pgid, pid_start):
        return True
    if not _process_group_exists(pgid, pid_start):
        return True
    deadline = time.monotonic() + timeout
    while True:
        if _pid_reused(pgid, pid_start):
            return True
        if not _process_group_exists(pgid, pid_start):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))


def _close_after_kill(proc: subprocess.Popen) -> None:
    _close_quietly(getattr(proc, "stdout", None))
    try:
        output_thread = getattr(proc, "_server_output_thread", None)
        if output_thread is not None and output_thread.is_alive():
            output_thread.join(timeout=1)
    except Exception:
        pass


def terminate_process_tree(proc: subprocess.Popen, timeout: float = 3) -> None:
    if proc is None:
        return
    pid = getattr(proc, "pid", None)
    if pid is None:
        return
    try:
        pid = int(pid)
    except (TypeError, ValueError, OverflowError):
        return
    if pid <= 0:
        return
    try:
        if proc.poll() is not None:
            return
    except Exception:
        pass

    graceful_timeout = _finite_timeout(timeout, 3.0)
    kill_wait = 1.0
    sigkill = getattr(signal, "SIGKILL", signal.SIGTERM)

    if os.name == "posix":
        pid_start = _process_start_ticks(pid)
        deadline = time.monotonic() + graceful_timeout
        if not _kill_process_group(proc, signal.SIGTERM, pid_start):
            if _remaining_process_group(proc, pid, pid_start) and not _pid_reused(pid, pid_start):
                _fallback_terminate(proc)
        try:
            proc.wait(timeout=graceful_timeout)
        except Exception:
            # Leader exits and kill errors are checked against remaining process-group state.
            pass

        if _process_group_exists(pid, pid_start):
            remaining = max(0.0, deadline - time.monotonic())
            _wait_for_process_group_exit(pid, remaining, pid_start)

        # Check both leader and children; parent exit does not prove group exit.
        if _remaining_process_group(proc, pid, pid_start):
            killed = _kill_process_group(proc, sigkill, pid_start)
            if not killed and _remaining_process_group(proc, pid, pid_start) and not _pid_reused(pid, pid_start):
                _fallback_kill(proc)
            _wait_for_process_group_exit(pid, kill_wait, pid_start)
            try:
                proc.wait(timeout=kill_wait)
            except Exception:
                if _remaining_process_group(proc, pid, pid_start) and not _pid_reused(pid, pid_start):
                    _fallback_kill(proc)
                    try:
                        proc.wait(timeout=kill_wait)
                    except Exception:
                        pass
        else:
            try:
                proc.wait(timeout=kill_wait)
            except Exception:
                pass
    else:
        try:
            proc.wait(timeout=graceful_timeout)
        except subprocess.TimeoutExpired:
            _fallback_kill(proc)
            try:
                proc.wait(timeout=kill_wait)
            except subprocess.TimeoutExpired:
                _fallback_kill(proc)
                try:
                    proc.wait(timeout=kill_wait)
                except Exception:
                    pass
            except Exception:
                pass
        except Exception:
            _fallback_kill(proc)
            try:
                proc.wait(timeout=kill_wait)
            except Exception:
                pass

    _close_after_kill(proc)


def _kill_process_tree(proc: subprocess.Popen) -> None:
    """Cancel-path kill: hard SIGKILL, independently of graceful shutdown."""
    try:
        pid = getattr(proc, "pid", None)
        if pid is None:
            return
        pid = int(pid)
        if pid <= 0:
            return
        poll = getattr(proc, "poll", None)
        if callable(poll):
            try:
                if poll() is not None:
                    return
            except Exception:
                return
    except Exception:
        return

    killed = False
    pid_start = _process_start_ticks(pid) if os.name == "posix" else None
    if _pid_reused(pid, pid_start):
        return
    if os.name == "posix":
        try:
            if not _pid_reused(pid, pid_start):
                os.killpg(pid, _SIGKILL)
                killed = True
        except Exception:
            killed = False
    if not killed and not _pid_reused(pid, pid_start):
        _fallback_kill(proc)
    _close_after_kill(proc)


def _bounded_wait(proc: subprocess.Popen) -> None:
    kill_wait = _finite_timeout(_PROCESS_KILL_WAIT, 5.0)
    try:
        proc.wait(timeout=kill_wait)
        return
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=kill_wait)
    except Exception:
        pass


def _wait_for_process(
    proc: subprocess.Popen,
    cancel_event: threading.Event | None,
    timeout: float | None,
) -> int:
    started = time.monotonic()
    deadline = None if timeout is None else started + _finite_timeout(timeout, 0.0)

    while True:
        if _is_cancelled(cancel_event):
            _kill_process_tree(proc)
            _bounded_wait(proc)
            raise OperationCancelled() from None

        if deadline is not None and time.monotonic() >= deadline:
            _kill_process_tree(proc)
            _bounded_wait(proc)
            return -1

        try:
            returncode = proc.wait(timeout=_PROCESS_POLL_INTERVAL)
        except subprocess.TimeoutExpired:
            continue
        except OperationCancelled:
            raise
        except Exception:
            _kill_process_tree(proc)
            _bounded_wait(proc)
            return -1

        if _is_cancelled(cancel_event):
            _kill_process_tree(proc)
            _bounded_wait(proc)
            raise OperationCancelled() from None
        return -1 if returncode is None else int(returncode)


def _read_temporary_output(output: object) -> str:
    try:
        output.seek(0)  # type: ignore[attr-defined]
        return output.read()  # type: ignore[attr-defined]
    except (OSError, ValueError, UnicodeError):
        return ""


def run_rclone_capture(
    rclone_exe: Path,
    rclone_conf: Path,
    workdir: Path,
    args: Sequence[str],
    cancel_event: threading.Event | None = None,
    timeout: float | None = None,
) -> ProcessResult:
    _check_cancelled(cancel_event)
    rclone_conf = Path(rclone_conf)
    extra_secrets = _rclone_extra_secrets(rclone_conf)
    _check_cancelled(cancel_event)

    output_file = None
    error_file = None
    try:
        output_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        error_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        _check_cancelled(cancel_event)
        proc = subprocess.Popen(
            rclone_argv(Path(rclone_exe), rclone_conf, args),
            cwd=workdir,
            shell=False,
            stdout=output_file,
            stderr=error_file,
            start_new_session=True,
        )
        returncode = _wait_for_process(proc, cancel_event, timeout)
        _check_cancelled(cancel_event)
        raw_result = ProcessResult(
            returncode=returncode,
            stdout=_read_temporary_output(output_file),
            stderr=_read_temporary_output(error_file),
        )
        result = _scrubbed_process_result(
            raw_result,
            extra_secrets,
            preserve_stdout=bool(args) and str(args[0]) == "lsjson",
        )
        _check_cancelled(cancel_event)
        return result
    except OperationCancelled:
        raise
    except Exception as exc:
        _check_cancelled(cancel_event)
        result = _scrubbed_process_result(ProcessResult(returncode=-1, stdout="", stderr=str(exc)), extra_secrets)
        _check_cancelled(cancel_event)
        return result
    finally:
        if output_file is not None:
            try:
                output_file.close()
            except Exception:
                pass
        if error_file is not None:
            try:
                error_file.close()
            except Exception:
                pass


def run_rclone_sync(
    rclone_exe: Path,
    rclone_conf: Path,
    workdir: Path,
    args: Sequence[str],
    cancel_event: threading.Event | None = None,
    timeout: float | None = None,
) -> int:
    return run_rclone_capture(
        rclone_exe=rclone_exe,
        rclone_conf=rclone_conf,
        workdir=workdir,
        args=args,
        cancel_event=cancel_event,
        timeout=timeout,
    ).returncode


def get_config_remote_type(rclone_conf: Path, remote: str) -> str:
    try:
        source = Path(rclone_conf).open(encoding="utf-8-sig", errors="replace")
    except (OSError, ValueError, UnicodeError):
        return ""

    in_remote = False
    try:
        with source:
            for line in source:
                stripped = line.strip()
                if stripped.startswith("["):
                    if in_remote:
                        break
                    if stripped.endswith("]"):
                        section_name = stripped[1:-1].strip()
                        in_remote = section_name == remote
                    continue
                if not in_remote:
                    continue
                match = re.match(r"^\s*type\s*=\s*(.*?)\s*$", line)
                if match is not None:
                    return match.group(1).strip().lower()
    except (OSError, ValueError, UnicodeError):
        return ""
    return ""


def test_drive_ready(mode: str, rclone_exe: Path, rclone_conf: Path) -> bool:
    if mode not in {"dropbox", "onedrive", "gdrive"}:
        return False

    profile = next((profile for profile in storage_profiles() if profile.key == mode), None)
    if profile is None or not profile.remote_name:
        return False

    try:
        rclone_exe = Path(rclone_exe)
        rclone_conf = Path(rclone_conf)
        if not rclone_exe.is_file():
            return False
        if not os.access(rclone_exe, os.X_OK):
            return False
        if not rclone_conf.is_file():
            return False
        remote_type = get_config_remote_type(rclone_conf, profile.remote_name)
    except OSError:
        return False
    return remote_type == profile.remote_type.lower()


def get_log_tail(log_file: Path, max_chars: int = 2200) -> str:
    log_file = Path(log_file)
    try:
        raw = log_file.read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        return ""
    if not raw:
        return ""
    try:
        max_chars = int(max_chars)
    except (TypeError, ValueError):
        max_chars = 2200
    if max_chars <= 0:
        return ""

    extra_secrets = _sensitive_env_values(os.environ)
    extra_secrets.extend(_sensitive_env_values(_read_env(log_file.parent / "vact-web" / ".env")))
    scrubbed = scrub_diagnostic(raw, extra_secrets=extra_secrets, max_chars=None).strip()
    if not scrubbed:
        return ""
    if len(scrubbed) > max_chars:
        return "..." + scrubbed[-max_chars:]
    return scrubbed


def show_server_failure(
    code: int,
    log_file: Path | None = None,
    show_message: Callable[[str], None] | None = None,
) -> None:
    if log_file is None:
        log_file = _default_paths().log_file or _default_paths().app_root / "vact_server.log"
    log_file = Path(log_file)
    title = "Máy chủ Web không khởi động được"
    tail = get_log_tail(log_file, max_chars=2200)
    message = f"Máy chủ Web thoát ngay sau khi khởi động (mã {int(code)}).\r\n\r\n"
    if tail:
        message += f"Chi tiết cuối file log:\r\n{tail}\r\n\r\n"
    else:
        message += "Không đọc được nội dung log.\r\n\r\n"
    message += f"File log đầy đủ: {log_file}"
    safe_message = scrub_diagnostic(
        message,
        extra_secrets=_sensitive_env_values(os.environ),
        max_chars=None,
    )

    if show_message is not None:
        try:
            show_message(safe_message)
        except Exception:
            pass
        return
    try:
        from tkinter import messagebox

        messagebox.showerror(title, safe_message)
    except Exception:
        pass


def _safe_progress(progress: Callable[[int], None] | None, value: int) -> None:
    if progress is None:
        return
    try:
        progress(value)
    except Exception:
        pass


def _safe_update(update: Callable[[bool], None] | None, running: bool) -> None:
    if update is None:
        return
    try:
        update(running)
    except Exception:
        pass


def _path_exists(path: Path) -> bool:
    try:
        return path.exists()
    except Exception:
        return False


class _SimpleVar:
    """Headless variable used when no Tk root is available."""

    def __init__(self, value=None) -> None:
        self._value = value

    def get(self):
        return self._value

    def set(self, value) -> None:
        self._value = value


class _HeadlessWidget:
    """Minimal widget stand-in so GUI state logic works without a display."""

    def __init__(self, parent=None, text="", command=None, **kwargs) -> None:
        self.parent = parent
        self.text = text
        self.command = command
        self.state = kwargs.pop("state", "normal")
        self.value = kwargs.pop("value", None)
        self.kwargs = dict(kwargs)
        for key, value in kwargs.items():
            setattr(self, key, value)
        self.destroyed = False
        self.bindings: dict[str, object] = {}

    def configure(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)
        return self

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def pack(self, **kwargs):
        return None

    def grid(self, **kwargs):
        return None

    def place(self, **kwargs):
        return None

    def bind(self, sequence, callback):
        self.bindings[sequence] = callback

    def destroy(self):
        self.destroyed = True

    def title(self, text=None):
        if text is not None:
            self.text = text
        return self.text

    def get(self):
        return self.text

    def wait_window(self):
        return None


def _make_tk_widget(parent, kind: str, **kwargs):
    """Create a Tk/ttk widget, a fake-root widget, or a headless stand-in."""
    if parent is None:
        return _HeadlessWidget(None, **kwargs)
    if tk is not None:
        try:
            if isinstance(parent, tk.Misc):
                widget_class = getattr(ttk, kind, None) or getattr(tk, kind, None)
                if widget_class is not None:
                    return widget_class(parent, **kwargs)
        except Exception:
            pass
    factory = getattr(parent, kind, None)
    if callable(factory):
        try:
            return factory(parent, **kwargs)
        except TypeError:
            try:
                widget = factory(parent)
                try:
                    widget.configure(**kwargs)
                except Exception:
                    for key, value in kwargs.items():
                        try:
                            setattr(widget, key, value)
                        except Exception:
                            pass
                return widget
            except Exception:
                pass
    ttk_factory = getattr(getattr(parent, "ttk", None), kind, None)
    if callable(ttk_factory):
        try:
            return ttk_factory(parent, **kwargs)
        except Exception:
            pass
    return _HeadlessWidget(parent, **kwargs)


def _widget_set_text(widget, text) -> None:
    if widget is None:
        return
    try:
        widget.configure(text=text)
        return
    except Exception:
        pass
    try:
        widget["text"] = text
        return
    except Exception:
        pass
    try:
        widget.text = text  # type: ignore[attr-defined]
    except Exception:
        pass


def _widget_set_state(widget, enabled: bool) -> None:
    if widget is None:
        return
    state = "normal" if enabled else "disabled"
    try:
        widget.configure(state=state)
    except Exception:
        try:
            widget.state = state  # type: ignore[attr-defined]
        except Exception:
            pass
    try:
        widget.enabled = enabled  # type: ignore[attr-defined]
    except Exception:
        pass


def _widget_set_value(widget, value) -> None:
    if widget is None:
        return
    try:
        widget.configure(value=value)
    except Exception:
        try:
            widget.value = value  # type: ignore[attr-defined]
        except Exception:
            pass


def _entry_set_text(entry, value: str) -> None:
    if entry is None:
        return
    try:
        entry.delete(0, "end")
        entry.insert(0, value)
        return
    except Exception:
        pass
    try:
        entry.text = value  # type: ignore[attr-defined]
    except Exception:
        pass


def _entry_get_text(entry, fallback: str = "") -> str:
    if entry is None:
        return fallback
    text = getattr(entry, "text", None)
    if isinstance(text, str) and text:
        return text
    try:
        value = entry.get()
        return value if isinstance(value, str) else ("" if value is None else str(value))
    except Exception:
        return text if isinstance(text, str) else fallback


def _pack_widget(widget, **kwargs) -> None:
    if widget is None:
        return
    try:
        widget.pack(**kwargs)
    except Exception:
        try:
            widget.pack()
        except Exception:
            pass


def _dialog_add(window, kind: str, **kwargs):
    """Create a dialog widget and lay it out; Tk widgets are invisible until packed."""
    widget = _make_tk_widget(window, kind, **kwargs)
    _pack_widget(widget, fill="x", padx=14, pady=4)
    return widget


class Launcher:
    """Tkinter GUI launcher with async operations and cloud orchestration."""

    def __init__(
        self,
        root=None,
        app_root: Path | None = None,
        paths: Paths | None = None,
        script_dir: Path | None = None,
        storage_mode: str | None = None,
        rclone_exe: Path | None = None,
        rclone_conf: Path | None = None,
        workdir: Path | None = None,
        db_file: Path | None = None,
        status: Callable[[str], None] | None = None,
        progress: Callable[[int], None] | None = None,
        update: Callable[[bool], None] | None = None,
        cancel_event: threading.Event | None = None,
        cancel_requested: threading.Event | None = None,
        server_proc: subprocess.Popen[str] | None = None,
        oauth_proc: subprocess.Popen[str] | None = None,
        async_runner: Callable[[Callable[[], None]], object] | None = None,
    ) -> None:
        if paths is None:
            app_root_path = Path(app_root) if app_root is not None else _default_paths().app_root
            paths = Paths(app_root=app_root_path)
        else:
            app_root_path = Path(app_root) if app_root is not None else Path(paths.app_root)
        self.root = root
        self.app_root = app_root_path
        self.paths = paths
        self.script_dir = (
            Path(script_dir).resolve(strict=False)
            if script_dir is not None
            else Path(__file__).resolve().parent
        )
        if storage_mode is None:
            resolved_mode = load_storage_mode(paths.storage_mode_file)
        elif storage_mode in STORAGE_MODES:
            resolved_mode = storage_mode
        else:
            resolved_mode = get_storage_profile(storage_mode).key
        self.storage_mode = resolved_mode
        self.rclone_exe = Path(rclone_exe if rclone_exe is not None else paths.rclone_exe or app_root_path / "rclone" / "rclone")
        self.rclone_conf = Path(
            rclone_conf if rclone_conf is not None else paths.rclone_conf or app_root_path / "rclone" / "rclone.conf"
        )
        self.workdir = Path(workdir if workdir is not None else app_root_path)
        self.db_file = Path(db_file if db_file is not None else paths.db_file or app_root_path / "vact-web" / "vact.db")
        self.cancel_event = cancel_event or cancel_requested or threading.Event()
        self.cancel_requested = self.cancel_event
        self.server_proc = server_proc
        self.oauth_proc = oauth_proc
        self.oauth_mode: str | None = None
        self.active_proc = None
        self._server_starting = False
        self.is_busy = False
        self.shutdown_requested = False
        self.operation_token = 0
        self.active_token = 0
        self._token_lock = threading.Lock()
        self.async_runner = async_runner
        self._temp_paths: list[Path] = []
        self._log_stream = None

        self.status_var = self._make_var("StringVar", "Sẵn sàng.")
        self.progress_var = self._make_var("IntVar", 0)
        self.env_status_var = self._make_var("StringVar", "Đang kiểm tra...")
        self.drive_status_var = self._make_var("StringVar", "Đang kiểm tra...")
        self.pass_status_var = self._make_var("StringVar", "Đang kiểm tra...")
        self.local_url_var = self._make_var("StringVar", LOCAL_URL)
        self.lan_url_var = self._make_var("StringVar", "Chưa có kết nối LAN")
        self.run_title_var = self._make_var("StringVar", "Điều khiển Web & đồng bộ dữ liệu")
        self.store_note_var = self._make_var("StringVar", "")

        self._external_status = status
        self._external_progress = progress
        self._external_update = update
        self._gui_status_setter: Callable[[str], None] = lambda message: self.post(status=message)
        self._gui_progress_setter: Callable[[int], None] = lambda value: self.post(progress=value)
        self._gui_update_setter: Callable[[bool], None] = lambda running: self.post(update=running)
        self.status = status if status is not None else self._gui_status_setter
        self.progress = progress if progress is not None else self._gui_progress_setter
        self.update = update if update is not None else self._gui_update_setter

        self.widgets: dict[str, object] = {}
        self.storage_buttons: dict[str, object] = {}
        self.btnInstall = None
        self.btnDrive = None
        self.btnPass = None
        self.btnStart = None
        self.btnStop = None
        self.btnOpenBrowser = None
        self.btnUpload = None
        self.btnAbort = None
        self.env_label = None
        self.drive_label = None
        self.pass_label = None
        self.run_title_label = None
        self.store_note_label = None
        self.local_url_label = None
        self.lan_url_label = None
        self.status_label = None
        self.progress_widget = None

        self.password_dialog_hook = None
        self.drive_client_dialog_hook = None
        self.show_drive_data_dialog_hook = None
        self.show_message_hook = None
        self.ask_yes_no_hook = None
        self.ask_open_file_hook = None

    def _make_var(self, kind: str, value):
        if self.root is not None:
            factory = getattr(self.root, kind, None)
            if callable(factory):
                try:
                    return factory(value=value)
                except TypeError:
                    try:
                        var = factory()
                        var.set(value)
                        return var
                    except Exception:
                        pass
                except Exception:
                    pass
        return _SimpleVar(value)

    def _report(self, message: str) -> None:
        _report(
            self.status,
            message,
            extra_secrets=self._extra_secrets(),
        )

    def _extra_secrets(self) -> list[str]:
        found = _sensitive_env_values(os.environ)
        try:
            found.extend(_sensitive_env_values(_read_env(self.paths.env_file)))
        except Exception:
            pass
        try:
            found.extend(_rclone_extra_secrets(self.rclone_conf))
        except Exception:
            pass
        return [secret for secret in found if secret]

    def _scrub_message(self, message: object, max_chars: int | None = DIAGNOSTIC_LIMIT) -> str:
        return scrub_diagnostic(message, extra_secrets=self._extra_secrets(), max_chars=max_chars)

    def _on_main_thread(self) -> bool:
        return threading.current_thread() is threading.main_thread()

    def _worker_status(self, message: str) -> None:
        self.post(status=message)

    def call_ui(self, fn, *args, **kwargs):
        """Run ``fn`` on the Tk main thread; execute directly when already there."""
        if self.root is None or self._on_main_thread():
            return fn(*args, **kwargs)
        try:
            self.root.after(0, lambda: fn(*args, **kwargs))
        except Exception:
            return fn(*args, **kwargs)
        return None

    def ui_call(self, fn, *args, **kwargs):
        return self.call_ui(fn, *args, **kwargs)

    def _call_blocking(self, fn, *args, **kwargs):
        """Run ``fn`` on the main thread and wait for its result from a worker."""
        if self.root is None or self._on_main_thread():
            return fn(*args, **kwargs)
        result_queue: queue.Queue = queue.Queue()

        def runner() -> None:
            try:
                result_queue.put((True, fn(*args, **kwargs)))
            except BaseException as exc:  # propagate dialog errors to the worker
                result_queue.put((False, exc))

        try:
            self.root.after(0, runner)
        except Exception:
            return fn(*args, **kwargs)
        ok, value = result_queue.get()
        if ok:
            return value
        raise value

    def post(self, status=None, progress=None, update=None, message=None, text=None, value=None, running=None, **_ignored):
        """Marshal a status/progress/running update to the UI thread."""
        if message is not None and status is None:
            status = message
        if text is not None and status is None:
            status = text
        if value is not None and progress is None:
            progress = value
        if running is not None and update is None:
            update = running
        if status is not None:
            status = self._scrub_message(status)

        def apply() -> None:
            self._apply_post(status=status, progress=progress, update=update)

        if self.root is None or self._on_main_thread():
            apply()
        else:
            try:
                self.root.after(0, apply)
            except Exception:
                apply()
        return None

    def _apply_post(self, status=None, progress=None, update=None) -> None:
        if status is not None:
            try:
                self.status_var.set(status)
            except Exception:
                pass
            if self.status_label is not None:
                _widget_set_text(self.status_label, status)
            callback = self.status
            if callback is not None and callback is not self._gui_status_setter:
                try:
                    callback(status)
                except Exception:
                    pass
        if progress is not None:
            numeric = _clamp_int(progress)
            try:
                self.progress_var.set(numeric)
            except Exception:
                pass
            _widget_set_value(self.progress_widget, numeric)
            callback = self.progress
            if callback is not None and callback is not self._gui_progress_setter:
                try:
                    callback(numeric)
                except Exception:
                    pass
        if update is not None:
            running = bool(update)
            self._refresh_addresses(running)
            callback = self.update
            if callback is not None and callback is not self._gui_update_setter:
                try:
                    callback(running)
                except Exception:
                    pass

    def _server_running(self) -> bool:
        proc = self.server_proc
        if proc is None:
            return False
        try:
            return proc.poll() is None
        except Exception:
            return True

    def _refresh_addresses(self, running: bool) -> None:
        try:
            local_url, lan_url = update_address_display(bool(running))
        except Exception:
            local_url, lan_url = LOCAL_URL, "Chưa có kết nối LAN"
        try:
            self.local_url_var.set(local_url)
        except Exception:
            pass
        try:
            self.lan_url_var.set(lan_url)
        except Exception:
            pass
        if self.local_url_label is not None:
            _widget_set_text(self.local_url_label, local_url)
        if self.lan_url_label is not None:
            _widget_set_text(self.lan_url_label, lan_url)

    # -- UI construction -----------------------------------------------------

    # Muted, accessible palette used by the Tk/ttk theme below.
    COLORS = {
        "bg": "#eef3ef",
        "card": "#ffffff",
        "ink": "#1c2a22",
        "muted": "#5c6b62",
        "accent": "#1f7a4d",
        "accent_dark": "#14532f",
        "danger": "#9f2f27",
        "line": "#d5e0d9",
    }

    def _configure_styles(self) -> None:
        """Apply a calm, readable ttk theme; no-op for fake/headless roots."""
        if tk is None or self.root is None:
            return
        try:
            if not isinstance(self.root, tk.Misc):
                return
            style = ttk.Style(self.root)
        except Exception:
            return
        try:
            try:
                style.theme_use("clam")
            except Exception:
                pass
            colors = self.COLORS
            base = ("TkDefaultFont", 10)
            style.configure("TFrame", background=colors["bg"])
            style.configure("Card.TFrame", background=colors["card"])
            style.configure("TLabel", background=colors["bg"], foreground=colors["ink"], font=base)
            style.configure("Card.TLabel", background=colors["card"], foreground=colors["ink"], font=base)
            style.configure("Title.TLabel", background=colors["card"], foreground=colors["ink"], font=("TkDefaultFont", 20, "bold"))
            style.configure("Subtitle.TLabel", background=colors["card"], foreground=colors["muted"], font=("TkDefaultFont", 10))
            style.configure("Section.TLabel", background=colors["card"], foreground=colors["accent_dark"], font=("TkDefaultFont", 11, "bold"))
            style.configure("Muted.TLabel", background=colors["card"], foreground=colors["muted"], font=("TkDefaultFont", 9))
            style.configure("Url.TLabel", background=colors["card"], foreground=colors["ink"], font=("TkFixedFont", 10))
            style.configure("Badge.TLabel", background=colors["accent"], foreground="#ffffff", padding=(6, 2), font=("TkDefaultFont", 9, "bold"))
            style.configure("TButton", padding=(10, 6))
            style.configure("Accent.TButton", background=colors["accent"], foreground="#ffffff")
            style.map("Accent.TButton", background=[("active", colors["accent_dark"]), ("disabled", "#9db8a8")])
            style.configure("Danger.TButton", foreground=colors["danger"])
            style.configure("Selected.TButton", background=colors["accent"], foreground="#ffffff")
            style.configure("Chip.TButton", padding=(8, 4))
            style.configure("TProgressbar", troughcolor=colors["line"], background=colors["accent"])
        except Exception:
            pass

    def _build_scroll_area(self, make):
        """Create a vertically scrollable body: Canvas + Scrollbar + inner Frame.

        Works with real Tk, fake roots, and headless stand-ins; scrolling only
        activates when the widgets expose the Tk canvas API.
        """
        outer = make("Frame")
        canvas = make("Canvas", _parent=outer, highlightthickness=0, borderwidth=0)
        scrollbar = make("Scrollbar", _parent=outer, orient="vertical", command=getattr(canvas, "yview", None))
        body = make("Frame", _parent=canvas)
        try:
            canvas.configure(yscrollcommand=scrollbar.set)
        except Exception:
            pass
        try:
            scrollbar.pack(side="right", fill="y")
            canvas.pack(side="left", fill="both", expand=True)
        except Exception:
            pass

        window_id = None
        try:
            window_id = canvas.create_window((0, 0), window=body, anchor="nw")
        except Exception:
            window_id = None

        def on_body_configure(_event=None):
            try:
                canvas.configure(scrollregion=canvas.bbox("all"))
            except Exception:
                pass

        def on_canvas_configure(event):
            if window_id is None:
                return
            try:
                canvas.itemconfigure(window_id, width=event.width)
            except Exception:
                pass

        def on_wheel(event):
            try:
                num = getattr(event, "num", None)
                if num == 4:
                    canvas.yview_scroll(-3, "units")
                elif num == 5:
                    canvas.yview_scroll(3, "units")
                elif getattr(event, "delta", 0):
                    canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
            except Exception:
                pass

        try:
            body.bind("<Configure>", on_body_configure)
            canvas.bind("<Configure>", on_canvas_configure)
        except Exception:
            pass
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                canvas.bind_all(sequence, on_wheel)
            except Exception:
                pass
        self.scroll_canvas = canvas
        self.scroll_body = body
        return outer, body

    def build_ui(self):
        """Build the launcher window: header, status, setup, controls, footer."""
        parent = self.root
        if parent is not None:
            try:
                parent.title("V-ACT Portable Launcher")
            except Exception:
                pass
        self._configure_styles()

        content = parent

        def make(kind, _parent=None, **kwargs):
            target = _parent if _parent is not None else content
            return _make_tk_widget(target, kind, **kwargs)

        outer, body = self._build_scroll_area(make)
        content = body
        _pack_widget(outer, fill="both", expand=True)

        # -- Header card ------------------------------------------------------
        header = make("Frame", style="Card.TFrame", padding=(16, 14))
        self.widgets["header"] = header
        title_row = make("Frame", _parent=header, style="Card.TFrame")
        _pack_widget(make("Label", _parent=title_row, text="V-ACT Web", style="Title.TLabel"), side="left")
        _pack_widget(make("Label", _parent=title_row, text="PORTABLE", style="Badge.TLabel"), side="left", padx=(10, 0))
        _pack_widget(title_row, anchor="w")
        _pack_widget(make("Label", _parent=header, text="Máy chủ web & đồng bộ dữ liệu Cloud", style="Subtitle.TLabel"), anchor="w", pady=(2, 6))
        _pack_widget(
            make("Label", _parent=header, text=f"Thư mục cài đặt: {self.app_root}", style="Muted.TLabel", wraplength=520, justify="left"),
            anchor="w",
        )
        _pack_widget(header, fill="x", padx=16, pady=(16, 8))

        # -- Status card ------------------------------------------------------
        status_frame = make("Frame", style="Card.TFrame", padding=(16, 14))
        self.widgets["statusFrame"] = status_frame
        _pack_widget(make("Label", _parent=status_frame, text="Trạng thái hệ thống", style="Section.TLabel"), anchor="w", pady=(0, 8))
        self.env_label = make("Label", _parent=status_frame, text="Đang kiểm tra...", style="Card.TLabel")
        self.drive_label = make("Label", _parent=status_frame, text="Đang kiểm tra...", style="Card.TLabel")
        self.pass_label = make("Label", _parent=status_frame, text="Đang kiểm tra...", style="Card.TLabel")
        for row_index, (row_name, value_label) in enumerate(
            (("Môi trường", self.env_label), ("Nơi lưu dữ liệu", self.drive_label), ("Mật khẩu Web", self.pass_label))
        ):
            row = make("Frame", _parent=status_frame, style="Card.TFrame")
            _pack_widget(make("Label", _parent=row, text=row_name, style="Muted.TLabel"), side="left")
            _pack_widget(value_label, side="right")
            _pack_widget(row, fill="x", pady=2)
        self.widgets["lblEnvStat"] = self.env_label
        self.widgets["lblDriveStat"] = self.drive_label
        self.widgets["lblPassStat"] = self.pass_label
        _pack_widget(status_frame, fill="x", padx=16, pady=8)

        # -- Setup card -------------------------------------------------------
        setup_frame = make("Frame", style="Card.TFrame", padding=(16, 14))
        self.widgets["setupFrame"] = setup_frame
        _pack_widget(make("Label", _parent=setup_frame, text="Thiết lập lần đầu", style="Section.TLabel"), anchor="w")
        _pack_widget(make("Label", _parent=setup_frame, text="Nơi lưu dữ liệu", style="Card.TLabel"), anchor="w", pady=(8, 0))
        _pack_widget(
            make("Label", _parent=setup_frame, text="Bấm chọn nơi lưu dữ liệu trước khi đăng nhập Cloud", style="Muted.TLabel"),
            anchor="w",
        )
        chip_row = make("Frame", _parent=setup_frame, style="Card.TFrame")
        chip_labels = {"local": "Local", "dropbox": "Dropbox", "onedrive": "OneDrive", "gdrive": "Google Drive"}
        for profile in storage_profiles():
            mode = profile.key
            chip = make(
                "Button",
                _parent=chip_row,
                text=chip_labels.get(mode, get_storage_label(mode)),
                style="Chip.TButton",
                command=lambda selected=mode: self.set_storage_mode(selected),
            )
            try:
                chip.mode = mode  # type: ignore[attr-defined]
            except Exception:
                pass
            self.storage_buttons[mode] = chip
            self.widgets[f"storage_{mode}"] = chip
            _pack_widget(chip, side="left", padx=(0, 6), pady=6)
        _pack_widget(chip_row, anchor="w")
        self.store_note_label = make("Label", _parent=setup_frame, text="", style="Muted.TLabel", wraplength=520, justify="left")
        self.widgets["storeNote"] = self.store_note_label
        _pack_widget(self.store_note_label, anchor="w", pady=(0, 8))

        self.btnInstall = make("Button", _parent=setup_frame, text="1. Tải Python, Web & Rclone", style="Accent.TButton", command=self._on_install_button)
        self.btnDrive = make("Button", _parent=setup_frame, text="2. Đăng nhập Cloud", command=self._on_drive_button)
        self.btnPass = make("Button", _parent=setup_frame, text="3. Đặt mật khẩu Web (.env)", command=self._on_pass_button)
        for button in (self.btnInstall, self.btnDrive, self.btnPass):
            _pack_widget(button, fill="x", pady=3)
        _pack_widget(setup_frame, fill="x", padx=16, pady=8)

        # -- Controls card ----------------------------------------------------
        run_frame = make("Frame", style="Card.TFrame", padding=(16, 14))
        self.widgets["runFrame"] = run_frame
        self.run_title_label = make("Label", _parent=run_frame, text="Điều khiển Web & đồng bộ dữ liệu", style="Section.TLabel")
        _pack_widget(self.run_title_label, anchor="w", pady=(0, 8))
        button_row = make("Frame", _parent=run_frame, style="Card.TFrame")
        self.btnStart = make("Button", _parent=button_row, text="Bật Web", style="Accent.TButton", command=self._on_start_button)
        self.btnStop = make("Button", _parent=button_row, text="Tắt Web", style="Danger.TButton", command=self._on_stop_button)
        self.btnOpenBrowser = make("Button", _parent=button_row, text="Mở Web", command=self._on_open_browser_button)
        for button in (self.btnStart, self.btnStop, self.btnOpenBrowser):
            _pack_widget(button, side="left", padx=(0, 6))
        _pack_widget(button_row, anchor="w")

        address_row = make("Frame", _parent=run_frame, style="Card.TFrame")
        _pack_widget(make("Label", _parent=address_row, text="LOCAL", style="Muted.TLabel"), anchor="w")
        self.local_url_label = make("Label", _parent=address_row, text=LOCAL_URL, style="Url.TLabel")
        _pack_widget(self.local_url_label, anchor="w")
        _pack_widget(make("Label", _parent=address_row, text="Chỉ mở trên máy này", style="Muted.TLabel"), anchor="w")
        _pack_widget(make("Label", _parent=address_row, text="LAN", style="Muted.TLabel"), anchor="w", pady=(6, 0))
        self.lan_url_label = make("Label", _parent=address_row, text="Chưa có kết nối LAN", style="Url.TLabel")
        _pack_widget(self.lan_url_label, anchor="w")
        _pack_widget(make("Label", _parent=address_row, text="Điện thoại / máy khác cùng mạng", style="Muted.TLabel"), anchor="w")
        _pack_widget(address_row, anchor="w", pady=10)

        self.btnUpload = make("Button", _parent=run_frame, text="Đẩy vact.db lên Cloud", command=self._on_upload_button)
        _pack_widget(self.btnUpload, fill="x")
        _pack_widget(make("Label", _parent=run_frame, text="Dùng khi cần thay dữ liệu vact.db cho Web.", style="Muted.TLabel"), anchor="w", pady=(4, 0))
        _pack_widget(run_frame, fill="x", padx=16, pady=8)

        # -- Footer -----------------------------------------------------------
        footer = make("Frame", padding=(16, 10))
        self.progress_widget = make("Progressbar", _parent=footer, mode="determinate", maximum=100, value=0)
        self.widgets["progress"] = self.progress_widget
        _pack_widget(self.progress_widget, fill="x")
        abort_row = make("Frame", _parent=footer)
        self.btnAbort = make("Button", _parent=abort_row, text="Ngắt (Esc)", style="Danger.TButton", command=self._on_abort_button)
        try:
            self.btnAbort.accessible_name = "Ngắt quá trình"  # type: ignore[attr-defined]
        except Exception:
            pass
        _pack_widget(self.btnAbort, side="left", pady=6)
        self.status_label = make("Label", _parent=abort_row, text="Sẵn sàng.", wraplength=440, justify="left", anchor="w")
        _pack_widget(self.status_label, side="left", padx=(10, 0))
        _pack_widget(abort_row, fill="x")
        _pack_widget(footer, fill="x")

        self.widgets.update(
            {
                "btnInstall": self.btnInstall,
                "btnDrive": self.btnDrive,
                "btnPass": self.btnPass,
                "btnStart": self.btnStart,
                "btnStop": self.btnStop,
                "btnOpenBrowser": self.btnOpenBrowser,
                "btnUpload": self.btnUpload,
                "btnAbort": self.btnAbort,
            }
        )
        if parent is not None:
            try:
                parent.bind("<Escape>", self._on_escape)
            except Exception:
                pass
        self.refresh_ui()
        return self.widgets

    def refresh_ui(self) -> None:
        mode = self.storage_mode if self.storage_mode in STORAGE_MODES else get_storage_profile(self.storage_mode).key
        label = get_storage_label(mode)
        try:
            python_ok = get_python_exe(self.paths) is not None
        except Exception:
            python_ok = False
        try:
            app_ok = (self.paths.web_dir / "app.py").is_file()
        except Exception:
            app_ok = False
        try:
            rclone_ok = Path(self.rclone_exe).is_file()
        except Exception:
            rclone_ok = False
        env_ok = bool(python_ok and app_ok and (mode == "local" or rclone_ok))
        try:
            pass_ok = Path(self.paths.env_file).is_file()
        except Exception:
            pass_ok = False
        try:
            drive_ok = bool(test_drive_ready(mode, self.rclone_exe, self.rclone_conf))
        except Exception:
            drive_ok = False
        running = self._server_running()
        busy = bool(self.is_busy)
        all_green = bool(env_ok and pass_ok and (mode == "local" or drive_ok))

        if env_ok:
            env_text = "Đã sẵn sàng (Python & Web)" if mode == "local" else "Đã sẵn sàng (Python, Web, Rclone)"
            install_text = "1. Cập nhật / Tải lại từ Repo"
        else:
            env_text = "Chưa cài đặt (Python & Web)" if mode == "local" else "Chưa cài đặt (Python, Web, Rclone)"
            install_text = "1. Tải Python, Web & Rclone"
        if mode == "local":
            drive_text = "Local (không đồng bộ Cloud)"
            drive_button_text = "2. Đăng nhập Cloud (không cần)"
        elif not rclone_ok:
            drive_text = "Chưa có Rclone - bấm bước 1 để cài"
            drive_button_text = f"2. Đăng nhập {label}"
        elif drive_ok:
            drive_text = f"Đã kết nối {label}"
            drive_button_text = "2. Đổi tài khoản / Đăng nhập lại"
        else:
            drive_text = f"Chưa đăng nhập {label}"
            drive_button_text = f"2. Đăng nhập {label}"
        pass_text = "Đã thiết lập (.env)" if pass_ok else "Chưa thiết lập (.env)"
        pass_button_text = "3. Đổi mật khẩu Web (.env)" if pass_ok else "3. Đặt mật khẩu Web (.env)"
        start_text = "Bật Web (Local)" if mode == "local" else "Bật Web & Kéo dữ liệu"
        stop_text = "Tắt Web" if mode == "local" else "Tắt Web & Lưu lên Cloud"
        upload_text = "Nạp vact.db vào local" if mode == "local" else "Đẩy vact.db lên Cloud"
        run_title = "Điều khiển Web (Local)" if mode == "local" else f"Điều khiển Web & đồng bộ Cloud ({label})"
        store_notes = {
            "local": "Local: lưu vact.db trên máy này, không đồng bộ Cloud.",
            "dropbox": "Dropbox: đồng bộ qua tài khoản Dropbox (khuyến nghị). Cần đăng nhập ở bước 2.",
            "onedrive": "OneDrive: đồng bộ qua tài khoản Microsoft. Cần đăng nhập ở bước 2.",
            "gdrive": "Google Drive: cấu hình phức tạp hơn. Cần đăng nhập ở bước 2.",
        }

        for var, text in (
            (self.env_status_var, env_text),
            (self.drive_status_var, drive_text),
            (self.pass_status_var, pass_text),
            (self.run_title_var, run_title),
            (self.store_note_var, store_notes.get(mode, "")),
        ):
            try:
                var.set(text)
            except Exception:
                pass
        _widget_set_text(self.env_label, env_text)
        _widget_set_text(self.drive_label, drive_text)
        _widget_set_text(self.pass_label, pass_text)
        _widget_set_text(self.run_title_label, run_title)
        _widget_set_text(self.store_note_label, store_notes.get(mode, ""))

        try:
            web_ok = Path(self.paths.web_dir).is_dir()
        except Exception:
            web_ok = False
        _widget_set_text(self.btnInstall, install_text)
        _widget_set_text(self.btnDrive, drive_button_text)
        _widget_set_text(self.btnPass, pass_button_text)
        _widget_set_text(self.btnStart, start_text)
        _widget_set_text(self.btnStop, stop_text)
        _widget_set_text(self.btnUpload, upload_text)
        _widget_set_text(self.btnAbort, "Ngắt (Esc)")

        _widget_set_state(self.btnInstall, not busy and not running)
        _widget_set_state(self.btnDrive, not busy and not running and rclone_ok and mode != "local")
        _widget_set_state(self.btnPass, not busy and not running and web_ok)
        _widget_set_state(self.btnStart, not busy and not running and all_green)
        _widget_set_state(self.btnStop, not busy and running)
        _widget_set_state(self.btnOpenBrowser, running)
        _widget_set_state(self.btnUpload, not busy and not running and all_green)
        _widget_set_state(self.btnAbort, busy)
        for chip_mode, chip in self.storage_buttons.items():
            _widget_set_state(chip, not busy and not running)
            try:
                chip.selected = chip_mode == mode  # type: ignore[attr-defined]
                chip.configure(style="Selected.TButton" if chip_mode == mode else "Chip.TButton")
            except Exception:
                pass
        try:
            self.status_label and _widget_set_text(self.status_label, self.status_var.get())
        except Exception:
            pass
        try:
            _widget_set_value(self.progress_widget, _clamp_int(self.progress_var.get()))
        except Exception:
            pass

    # -- Async orchestration --------------------------------------------------

    def run_async(self, name, fn, on_done=None):
        """Run ``fn`` as the single current operation in a worker thread."""
        if self.shutdown_requested:
            return False
        with self._token_lock:
            if self.is_busy:
                return False
            self.operation_token += 1
            self.active_token = self.operation_token
            token = self.operation_token
            self.is_busy = True
        self.cancel_requested.clear()
        self.call_ui(self.refresh_ui)

        def finish(result, error, cancelled) -> None:
            if token != self.operation_token:
                return
            self.is_busy = False
            self.post(progress=0)
            if cancelled:
                if not self.shutdown_requested:
                    self._report("Đã ngắt quá trình.")
            elif error is not None:
                self._report(f"Lỗi {name}: {self._scrub_message(error)}")
            if on_done is not None:
                try:
                    on_done(result, error)
                except TypeError:
                    try:
                        on_done()  # type: ignore[operator]
                    except Exception:
                        pass
                except Exception:
                    pass
            self.call_ui(self.refresh_ui)

        def worker() -> None:
            result = None
            error = None
            cancelled = False
            try:
                _check_cancelled(self.cancel_requested)
                result = fn()
                _check_cancelled(self.cancel_requested)
            except OperationCancelled:
                cancelled = True
            except Exception as exc:
                error = exc

            def deliver() -> None:
                finish(result, error, cancelled)

            if self.root is None or self._on_main_thread():
                deliver()
            else:
                try:
                    self.root.after(0, deliver)
                except Exception:
                    deliver()

        runner = self.async_runner
        if callable(runner):
            try:
                runner(worker)
            except Exception as exc:
                finish(None, exc, False)
        else:
            threading.Thread(target=worker, name=f"vact-{name}", daemon=True).start()
        return token

    def _kill_quietly(self, proc) -> None:
        if proc is None:
            return
        try:
            _kill_process_tree(proc)
            return
        except Exception:
            pass
        try:
            proc.kill()
        except Exception:
            pass

    def stop_current_operation(self) -> bool:
        if not self.is_busy:
            return False
        self.cancel_requested.set()
        with self._token_lock:
            self.operation_token += 1
            self.active_token = self.operation_token
        oauth_proc = self.oauth_proc
        active_proc = self.active_proc
        starting_server = self.server_proc if self._server_starting else None
        self.oauth_proc = None
        self.oauth_mode = None
        self.active_proc = None
        if starting_server is not None:
            self.server_proc = None
        seen: set[int] = set()
        for proc in (oauth_proc, active_proc, starting_server):
            if proc is not None and id(proc) not in seen:
                seen.add(id(proc))
                self._kill_quietly(proc)
        self.is_busy = False
        self.post(progress=0)
        if not self.shutdown_requested:
            self._report("Đã ngắt quá trình.")
        self.call_ui(self.refresh_ui)
        return True

    def _on_escape(self, _event=None):
        if not self.is_busy:
            return None
        self.stop_current_operation()
        return "break"

    def set_storage_mode(self, mode) -> bool:
        if mode not in STORAGE_MODES:
            return False
        if self.is_busy or self._server_running():
            return False
        self.storage_mode = mode
        try:
            save_storage_mode(self.paths.storage_mode_file, mode)
        except Exception:
            pass
        self.refresh_ui()
        return True

    # -- Dialogs ---------------------------------------------------------------

    def _blocking_show_message(self, message, title="V-ACT Portable Launcher"):
        return self._call_blocking(self.show_message, message, title)

    def _blocking_ask_yes_no(self, message, title="V-ACT Portable Launcher"):
        return bool(self._call_blocking(self.ask_yes_no, message, title))

    def _blocking_ask_open_file(self, title="", initial_dir=None, filetypes=None):
        return self._call_blocking(self.ask_open_file, title, initial_dir, filetypes)

    def _blocking_show_drive_data(self, is_error=False, detail="", remote_path="", label=None):
        return bool(
            self._call_blocking(
                self.show_drive_data_dialog, is_error, detail, remote_path, label
            )
        )

    def _blocking_show_drive_client(self):
        return self._call_blocking(self.show_drive_client_dialog)

    def show_message(self, message, title="V-ACT Portable Launcher") -> None:
        scrubbed = scrub_diagnostic(message, extra_secrets=self._extra_secrets(), max_chars=None)
        hook = getattr(self, "show_message_hook", None)
        if callable(hook):
            hook(scrubbed, title)
            return
        if messagebox is not None and self.root is not None and tk is not None:
            try:
                if isinstance(self.root, tk.Misc):
                    messagebox.showinfo(title, scrubbed, parent=self.root)
                    return
            except Exception:
                return
        fake_box = getattr(self.root, "messagebox", None) if self.root is not None else None
        showinfo = getattr(fake_box, "showinfo", None)
        if callable(showinfo):
            try:
                showinfo(title, scrubbed)
            except Exception:
                pass

    def ask_yes_no(self, message, title="V-ACT Portable Launcher") -> bool:
        scrubbed = scrub_diagnostic(message, extra_secrets=self._extra_secrets(), max_chars=None)
        hook = getattr(self, "ask_yes_no_hook", None)
        if callable(hook):
            return bool(hook(scrubbed, title))
        if messagebox is not None and self.root is not None and tk is not None:
            try:
                if isinstance(self.root, tk.Misc):
                    return bool(messagebox.askyesno(title, scrubbed, parent=self.root))
            except Exception:
                return False
        fake_box = getattr(self.root, "messagebox", None) if self.root is not None else None
        ask = getattr(fake_box, "askyesno", None)
        if callable(ask):
            try:
                return bool(ask(title, scrubbed))
            except Exception:
                return False
        return False

    def ask_open_file(self, title="", initial_dir=None, filetypes=None):
        hook = getattr(self, "ask_open_file_hook", None)
        if callable(hook):
            result = hook(title=title, initial_dir=initial_dir, filetypes=filetypes)
            return str(result) if result else None
        chosen_types = filetypes or [("Cơ sở dữ liệu SQLite", "*.db"), ("Tất cả file", "*.*")]
        if filedialog is not None and self.root is not None and tk is not None:
            try:
                if isinstance(self.root, tk.Misc):
                    result = filedialog.askopenfilename(
                        parent=self.root,
                        title=title or "Chọn file vact.db",
                        initialdir=str(initial_dir) if initial_dir is not None else None,
                        filetypes=chosen_types,
                    )
                    return str(result) if result else None
            except Exception:
                return None
        fake_dialog = getattr(self.root, "filedialog", None) if self.root is not None else None
        ask = getattr(fake_dialog, "askopenfilename", None)
        if callable(ask):
            try:
                result = ask(
                    parent=self.root,
                    title=title or "Chọn file vact.db",
                    initialdir=str(initial_dir) if initial_dir is not None else None,
                    filetypes=chosen_types,
                )
                return str(result) if result else None
            except Exception:
                return None
        return None

    def show_password_dialog(self):
        hook = getattr(self, "password_dialog_hook", None)
        if callable(hook):
            return hook()
        dialog = PasswordDialog(self.root)
        return dialog.show()

    def show_drive_client_dialog(self):
        hook = getattr(self, "drive_client_dialog_hook", None)
        if callable(hook):
            return hook()
        saved = get_saved_oauth_client(self.paths.oauth_client_file) or get_rclone_drive_client(self.rclone_conf)
        dialog = DriveClientDialog(
            self.root,
            saved_client=saved or {"client_id": "", "client_secret": ""},
            open_url=lambda url: open_browser(url),
        )
        return dialog.show()

    def show_drive_data_dialog(self, is_error=False, detail="", remote_path="", label=None, **_kwargs) -> bool:
        scrubbed_detail = scrub_diagnostic(detail or "", extra_secrets=self._extra_secrets(), max_chars=DIAGNOSTIC_LIMIT)
        resolved_label = label or get_storage_label(self.storage_mode)
        resolved_path = remote_path or cloud_remote_path("vact.db", self.storage_mode)
        hook = getattr(self, "show_drive_data_dialog_hook", None)
        if callable(hook):
            return bool(hook(is_error=bool(is_error), detail=scrubbed_detail, remote_path=resolved_path, label=resolved_label))
        dialog = RemoteDataDialog(
            self.root,
            is_error=bool(is_error),
            detail=scrubbed_detail,
            remote_path=resolved_path,
            label=resolved_label,
        )
        return bool(dialog.show())

    def start_password_setup(self) -> bool:
        result = self.show_password_dialog()
        if result is None:
            return False
        try:
            site_password, admin_password = result
        except Exception:
            return False
        error = PasswordDialog.validate_passwords(site_password, admin_password)
        if error:
            self._report(error)
            return False
        try:
            set_env_file(
                self.paths.env_file,
                self.paths.web_dir / ".env.example",
                site_password,
                admin_password,
            )
        except OperationCancelled:
            raise
        except Exception as exc:
            self._report(self._scrub_message(exc))
            return False
        self._report("Đã lưu cấu hình bảo mật vào .env.")
        self.call_ui(self.refresh_ui)
        return True

    # -- Button handlers --------------------------------------------------------

    def _on_install_button(self):
        def done(result, error):
            if self.cancel_requested.is_set():
                return
            if error is not None or result is False:
                message = "Cài đặt chưa hoàn tất."
                try:
                    message = self.status_var.get() or message
                except Exception:
                    pass
                self._show_error("Cài đặt chưa hoàn tất", message)

        self.run_async("install", lambda: self.start_install(), on_done=done)

    def _show_error(self, title: str, message: str) -> None:
        """Show a scrubbed, bounded error dialog on real Tk roots only."""
        if messagebox is None or self.root is None or tk is None:
            return
        try:
            if not isinstance(self.root, tk.Misc):
                return
            messagebox.showerror(title, self._scrub_message(message), parent=self.root)
        except Exception:
            pass

    def _on_drive_button(self):
        mode = self.storage_mode
        self.run_async("cloud_login", lambda selected=mode: self.start_cloud_login(selected))

    def _on_pass_button(self):
        self.start_password_setup()

    def _on_start_button(self):
        mode = self.storage_mode
        self.run_async("start_web", lambda selected=mode: self.start_web(selected))

    def _on_stop_button(self):
        self.request_stop_server_and_push()

    def _on_open_browser_button(self):
        open_browser(LOCAL_URL)

    def _on_upload_button(self):
        mode = self.storage_mode
        self.run_async("push_db", lambda selected=mode: self.push_db_to_drive(selected))

    def _on_abort_button(self):
        self.stop_current_operation()

    # -- Worker bodies ------------------------------------------------------------

    def start_install(self) -> bool:
        try:
            _check_cancelled(self.cancel_requested)
            self._report("Đang tải mã nguồn & Python portable từ GitHub...")
            with tempfile.TemporaryDirectory(prefix="vact-launcher-") as tmp_name:
                tmp = Path(tmp_name)
                repo_zip = tmp / "vact_repo.zip"
                rclone_zip = tmp / "vact_rclone.zip"
                download_file(
                    REPO_ZIP_URL,
                    repo_zip,
                    cancel_event=self.cancel_requested,
                    progress_cb=lambda value: self.post(progress=int(value * 0.7)),
                    progress_base=0,
                    progress_span=70,
                )
                _check_cancelled(self.cancel_requested)
                self._report("Đang tải Rclone từ GitHub...")
                download_file(
                    rclone_download_url(),
                    rclone_zip,
                    cancel_event=self.cancel_requested,
                    progress_cb=lambda value: self.post(progress=70 + int(value * 0.2)),
                    progress_base=70,
                    progress_span=20,
                )
                _check_cancelled(self.cancel_requested)
                install_from_downloaded(
                    repo_zip,
                    rclone_zip,
                    self.app_root,
                    self.script_dir,
                    cancel_event=self.cancel_requested,
                    progress=lambda value: self.post(progress=value),
                    status=self._worker_status,
                )
            _check_cancelled(self.cancel_requested)
            return True
        except OperationCancelled:
            self._report("Đã ngắt quá trình.")
            return False
        except Exception as exc:
            self._report(f"Cài đặt chưa hoàn tất: {self._scrub_message(exc)}")
            return False

    def start_cloud_login(self, mode=None) -> bool:
        resolved_mode = str(mode or self.storage_mode)
        if resolved_mode == "local":
            self._report(LOCAL_CLOUD_MESSAGE)
            return False
        if resolved_mode not in CLOUD_LOGIN_MODES:
            self._report("Bạn đang chọn chế độ không hợp lệ. Hãy chọn Dropbox / OneDrive / Google Drive.")
            return False
        self.oauth_mode = resolved_mode

        def process_callback(proc) -> None:
            self.oauth_proc = proc
            self.active_proc = proc

        try:
            _check_cancelled(self.cancel_requested)
            start_cloud_login(
                resolved_mode,
                self.rclone_exe,
                self.rclone_conf,
                self.workdir,
                self.paths.oauth_client_file,
                cancel_event=self.cancel_requested,
                status=self._worker_status,
                process_callback=process_callback,
                show_drive_client_dialog=lambda: self._blocking_show_drive_client(),
                confirm=lambda message: self._blocking_ask_yes_no(message),
                open_url=lambda url: open_browser(url),
                open_terminal=None,
            )
            _check_cancelled(self.cancel_requested)
            return True
        except OperationCancelled:
            self._report("Đã ngắt quá trình.")
            return False
        except Exception as exc:
            self._report(self._scrub_message(exc))
            return False
        finally:
            self.oauth_proc = None
            self.active_proc = None
            self.oauth_mode = None

    def start_web(self, mode=None) -> bool:
        resolved_mode = mode or self.storage_mode
        if resolved_mode not in STORAGE_MODES:
            resolved_mode = get_storage_profile(resolved_mode).key
        label = get_storage_label(resolved_mode)
        proc = None
        try:
            _check_cancelled(self.cancel_requested)
            python_exe = get_python_exe(self.paths)
            if python_exe is None:
                self._report("Chưa cài đặt môi trường Python & Web. Hãy bấm bước 1 trước.")
                return False
            if not Path(self.paths.env_file).is_file():
                self._report("Chưa thiết lập mật khẩu Web (.env). Hãy bấm bước 3 trước.")
                return False
            _check_cancelled(self.cancel_requested)

            drive_ready = False
            if resolved_mode != "local":
                drive_ready = bool(test_drive_ready(resolved_mode, self.rclone_exe, self.rclone_conf))
                _check_cancelled(self.cancel_requested)
                if not drive_ready:
                    go_local = self._blocking_ask_yes_no(
                        f"Chưa đăng nhập {label}.\n\nTiếp tục chỉ lưu dữ liệu trên máy này (không đồng bộ Cloud)?",
                        title="Chưa đăng nhập Cloud",
                    )
                    _check_cancelled(self.cancel_requested)
                    if not go_local:
                        self._report(f"Đã hủy khởi động. Hãy đăng nhập {label} trước.")
                        return False

            if resolved_mode != "local" and drive_ready:
                remote_db = cloud_remote_path("vact.db", resolved_mode)
                self._report(f"Đang kiểm tra dữ liệu trên {label}...")
                remote = test_drive_data_present(
                    resolved_mode,
                    self.rclone_exe,
                    self.rclone_conf,
                    self.workdir,
                    cancel_event=self.cancel_requested,
                )
                _check_cancelled(self.cancel_requested)
                if not remote.exists:
                    self._report("Kiểm tra dữ liệu Cloud xong.")
                    _check_cancelled(self.cancel_requested)
                    should_continue = self._blocking_show_drive_data(
                        is_error=bool(remote.is_error),
                        detail=remote.detail,
                        remote_path=remote.path or remote_db,
                        label=label,
                    )
                    _check_cancelled(self.cancel_requested)
                    if not should_continue:
                        self._report(f"Đã dừng khởi động để kiểm tra {label}.")
                        return False
                    self._report("Bỏ qua dữ liệu Cloud. Web sẽ tự tạo database mới nếu chưa có...")
                else:
                    remote_source = remote.path or remote_db
                    if remote_source != remote_db:
                        self._report(f"Đang kéo vact.db từ vị trí cũ ({remote_source})...")
                    else:
                        self._report(f"Đang kéo vact.db mới nhất từ {label}...")

                    def run_rclone(args):
                        _check_cancelled(self.cancel_requested)
                        return run_rclone_sync(
                            self.rclone_exe,
                            self.rclone_conf,
                            self.workdir,
                            list(args),
                            cancel_event=self.cancel_requested,
                        )

                    pull_ok = pull_cloud_db(
                        self.db_file,
                        remote_source,
                        remote_db,
                        run_rclone,
                        cancel_event=self.cancel_requested,
                        status=self._worker_status,
                    )
                    _check_cancelled(self.cancel_requested)
                    if not pull_ok:
                        self._report(f"Kéo dữ liệu {label} gặp lỗi, vẫn tiếp tục khởi động với dữ liệu trên máy...")
                _check_cancelled(self.cancel_requested)

            self._report("Đang khởi động máy chủ Web...")
            _check_cancelled(self.cancel_requested)
            self._server_starting = True
            try:
                proc = spawn_server(python_exe, self.paths.web_dir, self.paths.log_file, extra_secrets=[])
                self.server_proc = proc
                self.active_proc = proc
                _check_cancelled(self.cancel_requested)
                self._report("Đang đợi máy chủ Web sẵn sàng...")
                ready = wait_server_ready(
                    timeout_seconds=60,
                    cancel_event=self.cancel_requested,
                    status=self._worker_status,
                    server_proc=proc,
                )
            finally:
                self._server_starting = False
                self.active_proc = None
            _check_cancelled(self.cancel_requested)

            if ready == "cancelled":
                if proc is not None and self.server_proc is proc:
                    self._kill_quietly(proc)
                    self.server_proc = None
                self._report("Đã ngắt quá trình.")
                return False
            if ready == "stopped":
                self.server_proc = None
                return False

            self.post(progress=100)

            if ready == "exited":
                try:
                    raw_code = proc.poll() if proc is not None else None
                except Exception:
                    raw_code = None
                try:
                    code = int(raw_code) if raw_code is not None else 1
                except (TypeError, ValueError):
                    code = 1
                self._report(f"Máy chủ Web thoát bất thường (mã {code}). Xem log: {self.paths.log_file}")
                self.server_proc = None
                self.call_ui(self.refresh_ui)
                show_server_failure(code, self.paths.log_file, show_message=self._blocking_show_message)
                return False

            if ready != "ready":
                self._report(f"Máy chủ chưa phản hồi sau 60 giây. Xem log: {self.paths.log_file}")
                self.call_ui(self.refresh_ui)
                self._blocking_show_message(
                    f"Máy chủ Web chưa phản hồi sau 60 giây.\n\nBạn có thể bấm 'Mở Web' để thử lại, hoặc xem log:\n{self.paths.log_file}",
                    title="Máy chủ chưa sẵn sàng",
                )
                return False

            self._refresh_addresses(True)
            if resolved_mode == "local":
                self._report("Máy chủ Web đang chạy (Local)! Bấm 'Tắt Web' khi dùng xong.")
            else:
                self._report("Máy chủ Web đang chạy! Bấm 'Tắt Web & Lưu lên Cloud' khi dùng xong.")
            self.call_ui(open_browser, LOCAL_URL)
            self.call_ui(self.refresh_ui)
            return True
        except OperationCancelled:
            # A raised cancel before "ready" means startup was still in flight;
            # stop that process without a later browser open or cloud push.
            if proc is not None and self.server_proc is proc:
                self._kill_quietly(proc)
                self.server_proc = None
            self._report("Đã ngắt quá trình.")
            return False
        except Exception as exc:
            if proc is not None and self.server_proc is proc and not self._server_running():
                self.server_proc = None
            self._report(self._scrub_message(exc))
            return False

    def push_db_to_drive(self, mode=None) -> bool:
        resolved_mode = mode or self.storage_mode
        if resolved_mode not in STORAGE_MODES:
            resolved_mode = get_storage_profile(resolved_mode).key
        label = get_storage_label(resolved_mode)
        filetypes = [("Cơ sở dữ liệu SQLite", "*.db"), ("Tất cả file", "*.*")]
        try:
            if resolved_mode == "local":
                dest = Path(self.db_file)
                chosen = self._blocking_ask_open_file(
                    title="Chọn file vact.db để nạp vào thư mục local",
                    initial_dir=Path.home() / "Documents",
                    filetypes=filetypes,
                )
                if not chosen:
                    return False
                _check_cancelled(self.cancel_requested)
                source = Path(chosen)
                if not source.is_file():
                    self._blocking_show_message("Không tìm thấy file đã chọn.", title="Lỗi")
                    self._report("Không tìm thấy file đã chọn.")
                    return False
                try:
                    same = source.resolve(strict=False) == dest.resolve(strict=False)
                except Exception:
                    same = source.absolute() == dest.absolute()
                if same:
                    self._blocking_show_message(
                        f"File đã nằm đúng thư mục local:\n{dest}",
                        title="Đã sẵn sàng",
                    )
                    return False
                if dest.exists():
                    confirmed = self._blocking_ask_yes_no(
                        f"Thư mục local đã có vact.db.\n\nGhi đè bằng file:\n{source}\n\nĐích: {dest}",
                        title="Xác nhận nạp dữ liệu local",
                    )
                    if not confirmed:
                        return False
                _check_cancelled(self.cancel_requested)
                dest.parent.mkdir(parents=True, exist_ok=True)
                _check_cancelled(self.cancel_requested)
                self._report("Đang nạp vact.db vào thư mục local...")
                shutil.copy2(source, dest)
                _check_cancelled(self.cancel_requested)
                self._report("Đã nạp vact.db vào thư mục local.")
                self._blocking_show_message(
                    f"Đã nạp dữ liệu vào:\n{dest}\n\nBây giờ bấm 'Bật Web (Local)' để dùng dữ liệu này.",
                    title="Nạp dữ liệu thành công",
                )
                return True

            if not Path(self.rclone_exe).is_file():
                self._blocking_show_message(
                    "Chưa có rclone. Hãy bấm '1. Tải Python, Web & Rclone' trước.",
                    title="Thiếu Rclone",
                )
                self._report("Chưa có rclone.")
                return False
            if not test_drive_ready(resolved_mode, self.rclone_exe, self.rclone_conf):
                self._blocking_show_message(
                    f"{label} chưa được đăng nhập. Hãy bấm '2. Đăng nhập {label}' trước.",
                    title="Chưa đăng nhập Cloud",
                )
                self._report(f"{label} chưa được đăng nhập.")
                return False
            _check_cancelled(self.cancel_requested)
            remote_db = cloud_remote_path("vact.db", resolved_mode)
            initial_dir = self.paths.web_dir if Path(self.paths.web_dir).is_dir() else Path.home() / "Documents"
            chosen = self._blocking_ask_open_file(
                title=f"Chọn file vact.db để tải lên {label}",
                initial_dir=initial_dir,
                filetypes=filetypes,
            )
            if not chosen:
                return False
            _check_cancelled(self.cancel_requested)
            source = Path(chosen)
            if not source.is_file():
                self._blocking_show_message("Không tìm thấy file đã chọn.", title="Lỗi")
                self._report("Không tìm thấy file đã chọn.")
                return False
            confirmed = self._blocking_ask_yes_no(
                f"Tải file này lên {label}?\n\nNguồn: {source}\nĐích:  {remote_db}\n\n"
                f"Thư mục {CLOUD_FOLDER_NAME} sẽ được tạo nếu chưa có. File vact.db hiện có trong thư mục (nếu có) sẽ bị ghi đè.",
                title="Xác nhận tải lên Cloud",
            )
            if not confirmed:
                return False
            _check_cancelled(self.cancel_requested)
            self._report(f"Đang tải vact.db lên {label}...")
            result = run_rclone_capture(
                self.rclone_exe,
                self.rclone_conf,
                self.workdir,
                ["copyto", str(source), remote_db],
                cancel_event=self.cancel_requested,
            )
            _check_cancelled(self.cancel_requested)
            if result.returncode != 0:
                detail = scrub_diagnostic(
                    _combined_detail(result.stdout, result.stderr),
                    extra_secrets=self._extra_secrets(),
                    max_chars=None,
                )[:600]
                self._report(self._scrub_message(f"Tải vact.db lên {label} gặp lỗi (mã {result.returncode}). {detail}"))
                self._blocking_show_message(
                    f"Không tải được vact.db lên {label} (mã {result.returncode}).\n\nChi tiết: {detail}",
                    title="Lỗi tải lên Cloud",
                )
                return False
            verify = test_remote_file_present(
                self.rclone_exe,
                self.rclone_conf,
                self.workdir,
                remote_db,
                cancel_event=self.cancel_requested,
            )
            _check_cancelled(self.cancel_requested)
            if verify.exists:
                self._report(f"Đã tải vact.db lên {label} thành công.")
                self._blocking_show_message(
                    f"Đã tải vact.db lên {label}.\nBây giờ bấm 'Bật Web & Kéo dữ liệu' để web dùng dữ liệu này.",
                    title="Tải lên thành công",
                )
                return True
            detail = scrub_diagnostic(
                verify.detail or "",
                extra_secrets=self._extra_secrets(),
                max_chars=None,
            )[:600]
            self._report("Đã tải lên nhưng chưa xác minh được file trên Cloud.")
            self._blocking_show_message(
                f"rclone báo tải lên thành công nhưng chưa xác minh được file trên Cloud.\n\nChi tiết: {detail}",
                title="Cần kiểm tra",
            )
            return False
        except OperationCancelled:
            self._report("Đã ngắt quá trình.")
            return False
        except Exception as exc:
            detail = self._scrub_message(exc)
            self._report(detail)
            self._blocking_show_message(detail, title="Lỗi")
            return False

    def request_stop_server_and_push(self):
        if self.shutdown_requested or self.is_busy or not self._server_running():
            return False
        return self.run_async("stop_server", lambda: self.stop_server_and_push(trigger_close=False))

    def on_close(self) -> None:
        if self.shutdown_requested:
            return
        self.shutdown_requested = True
        server_was_running = self._server_running()
        was_starting = bool(self._server_starting)
        try:
            if self.is_busy:
                self.stop_current_operation()
            for proc in (self.oauth_proc, self.active_proc):
                if proc is not None:
                    self._kill_quietly(proc)
            self.oauth_proc = None
            self.active_proc = None
            self.oauth_mode = None
            if server_was_running and not was_starting:
                self.stop_server_and_push(trigger_close=True)
            for temp_path in list(self._temp_paths):
                try:
                    _remove_tree_quietly(Path(temp_path))
                except Exception:
                    pass
            self._temp_paths.clear()
            if self._log_stream is not None:
                _close_quietly(self._log_stream)
                self._log_stream = None
        finally:
            if self.root is not None:
                destroy = getattr(self.root, "destroy", None)
                if callable(destroy):
                    try:
                        destroy()
                    except Exception:
                        pass

    def stop_server_and_push(self, trigger_close: bool = False) -> None:
        # Deliberately independent of cancel_event and all other operation state.
        _ = trigger_close
        proc = self.server_proc
        if proc is None:
            return

        try:
            server_was_running = proc.poll() is None
        except Exception:
            server_was_running = True
        if not server_was_running:
            self.server_proc = None
            return

        self._report("Đang dừng máy chủ Web...")
        try:
            terminate_process_tree(proc)
        except Exception:
            pass
        self.server_proc = None

        db_file = self.db_file
        try:
            label = get_storage_label(self.storage_mode)
        except Exception:
            label = "Cloud"
        has_cloud = False
        try:
            has_cloud = bool(test_drive_ready(self.storage_mode, self.rclone_exe, self.rclone_conf))
        except Exception:
            has_cloud = False

        cloud_attempted = has_cloud and _path_exists(db_file)
        if cloud_attempted:
            self._report(f"Đang gộp dữ liệu (SQLite WAL) trước khi tải lên {label}...")
            checkpoint_ok = False
            try:
                checkpoint_ok = bool(sqlite_checkpoint(db_file))
            except Exception:
                checkpoint_ok = False
            try:
                wal_left_snapshot = bool(wal_left(db_file))
            except Exception:
                wal_left_snapshot = False

            self._report(f"Đang đẩy vact.db lên {label}...")
            rc = 1
            try:
                remote_db = cloud_remote_path("vact.db", self.storage_mode)
                rc = run_rclone_sync(
                    self.rclone_exe,
                    self.rclone_conf,
                    self.workdir,
                    ["copyto", str(db_file), remote_db],
                    cancel_event=None,
                )
            except Exception:
                rc = 1

            if rc != 0:
                message = (
                    f"Đã tắt máy chủ nhưng đồng bộ {label} gặp lỗi (mã {rc}). "
                    "Dữ liệu vẫn còn trên máy."
                )
            elif wal_left_snapshot:
                message = (
                    f"Đã đẩy vact.db lên {label}, nhưng WAL còn dữ liệu chưa gộp - "
                    "nên kiểm tra lại."
                )
            elif not checkpoint_ok:
                message = (
                    f"Đã đẩy vact.db lên {label}, nhưng không gộp được WAL - "
                    "hãy kiểm tra lại dữ liệu."
                )
            else:
                message = f"Đã tắt máy chủ và đồng bộ vact.db lên {label}!"
            self._report(message)
        else:
            self._report("Đã tắt máy chủ Web.")

        _safe_progress(self.progress, 0)
        _safe_update(self.update, False)
        try:
            update_address_display(False)
        except Exception:
            pass


class PasswordDialog:
    """Masked site/admin password dialog (min 5 chars, cancel is a no-op)."""

    def __init__(self, parent=None, master=None) -> None:
        self.parent = master or parent
        self.result: tuple[str, str] | None = None
        self.error: str | None = None
        self.site_password = ""
        self.admin_password = ""
        self.window = None
        self.site_entry = None
        self.admin_entry = None
        if self.parent is not None:
            try:
                self.window = _make_tk_widget(self.parent, "Toplevel")
                try:
                    self.window.title("Thiết lập mật khẩu (.env)")
                except Exception:
                    pass
                _dialog_add(self.window, "Label", text="Đặt mật khẩu truy cập Web")
                _dialog_add(self.window, "Label", text="Thông tin được lưu vào file .env, dùng để đăng nhập web trên máy này.")
                _dialog_add(self.window, "Label", text="Mật khẩu cổng Web (tối thiểu 5 ký tự)")
                self.site_entry = _dialog_add(self.window, "Entry", show="*")
                _dialog_add(self.window, "Label", text="Mật khẩu Admin (tối thiểu 5 ký tự)")
                self.admin_entry = _dialog_add(self.window, "Entry", show="*")
                _dialog_add(self.window, "Button", text="Lưu cấu hình", command=self.accept)
                _dialog_add(self.window, "Button", text="Hủy", command=self.cancel)
            except Exception:
                self.window = None
                self.site_entry = None
                self.admin_entry = None

    @classmethod
    def validate_passwords(cls, site_password, admin_password) -> str | None:
        if not _password_is_valid(site_password) or not _password_is_valid(admin_password):
            return "Cả 2 mật khẩu phải có ít nhất 5 ký tự!"
        return None

    def _read_fields(self) -> tuple[str, str]:
        if self.site_entry is not None or self.admin_entry is not None:
            return _entry_get_text(self.site_entry), _entry_get_text(self.admin_entry)
        return self.site_password, self.admin_password

    def accept(self) -> bool:
        site_password, admin_password = self._read_fields()
        error = self.validate_passwords(site_password, admin_password)
        if error:
            self.error = error
            if messagebox is not None and self.parent is not None and tk is not None:
                try:
                    if isinstance(self.parent, tk.Misc):
                        messagebox.showwarning("Thiếu thông tin", error, parent=self.parent)
                except Exception:
                    pass
            return False
        self.site_password = site_password
        self.admin_password = admin_password
        self.error = None
        self.result = (site_password, admin_password)
        self._close()
        return True

    def cancel(self) -> bool:
        self.result = None
        self._close()
        return False

    def _close(self) -> None:
        if self.window is not None:
            try:
                self.window.destroy()
            except Exception:
                pass
            self.window = None

    def show(self):
        if self.window is not None:
            try:
                self.window.wait_window()
            except Exception:
                pass
        return self.result


class DriveClientDialog:
    """Google Drive Client ID/Secret dialog with guide link."""

    def __init__(self, parent=None, saved_client=None, open_url=None, master=None) -> None:
        self.parent = master or parent
        self.result: dict[str, str] | None = None
        self.error: str | None = None
        self._open_url = open_url
        saved = saved_client or {}
        initial_id = saved.get("client_id", saved.get("ClientId", "")) if isinstance(saved, dict) else ""
        initial_secret = saved.get("client_secret", saved.get("ClientSecret", "")) if isinstance(saved, dict) else ""
        self.client_id = initial_id.strip() if isinstance(initial_id, str) else ""
        self.client_secret = initial_secret.strip() if isinstance(initial_secret, str) else ""
        self.window = None
        self.client_id_entry = None
        self.client_secret_entry = None
        if self.parent is not None:
            try:
                self.window = _make_tk_widget(self.parent, "Toplevel")
                try:
                    self.window.title("Đăng nhập Google Drive - Client ID riêng")
                except Exception:
                    pass
                _dialog_add(self.window, "Label", text="Đăng nhập Google Drive bằng Client ID riêng")
                _dialog_add(
                    self.window,
                    "Label",
                    text="Client ID dùng chung của rclone sắp bị gỡ. Hãy tạo Client ID riêng rồi dán vào đây.\nĐể trống cả 2 ô nếu vẫn muốn dùng Client ID mặc định của rclone (có thể sắp hết hạn).",
                )
                _dialog_add(self.window, "Label", text="Client ID:")
                self.client_id_entry = _dialog_add(self.window, "Entry")
                _entry_set_text(self.client_id_entry, self.client_id)
                _dialog_add(self.window, "Label", text="Client Secret:")
                self.client_secret_entry = _dialog_add(self.window, "Entry")
                _entry_set_text(self.client_secret_entry, self.client_secret)
                _dialog_add(self.window, "Label", text="Tạo tại Google Cloud Console > APIs & Services > Credentials > OAuth client ID (loại Desktop app).")
                _dialog_add(self.window, "Button", text="Mở hướng dẫn tạo Client ID", command=self.open_guide)
                _dialog_add(self.window, "Button", text="Lưu & Đăng nhập", command=self.accept)
                _dialog_add(self.window, "Button", text="Hủy", command=self.cancel)
            except Exception:
                self.window = None
                self.client_id_entry = None
                self.client_secret_entry = None

    @classmethod
    def validate_client(cls, client_id, client_secret) -> str | None:
        try:
            _validated_oauth_client(str(client_id or ""), str(client_secret or ""))
        except ValueError as exc:
            return str(exc)
        return None

    @classmethod
    def normalize_client(cls, client_id, client_secret) -> tuple[str, str]:
        return _validated_oauth_client(str(client_id or ""), str(client_secret or ""))

    def _read_fields(self) -> tuple[str, str]:
        if self.client_id_entry is not None or self.client_secret_entry is not None:
            return _entry_get_text(self.client_id_entry), _entry_get_text(self.client_secret_entry)
        return self.client_id, self.client_secret

    def open_guide(self):
        if callable(self._open_url):
            return self._open_url(GOOGLE_CLIENT_GUIDE_URL)
        return open_google_client_guide()

    def accept(self) -> bool:
        try:
            client_id, client_secret = self.normalize_client(*self._read_fields())
        except ValueError as exc:
            self.error = str(exc)
            if messagebox is not None and self.parent is not None and tk is not None:
                try:
                    if isinstance(self.parent, tk.Misc):
                        messagebox.showwarning("Thiếu thông tin", self.error, parent=self.parent)
                except Exception:
                    pass
            return False
        self.client_id = client_id
        self.client_secret = client_secret
        self.error = None
        self.result = {"client_id": client_id, "client_secret": client_secret}
        self._close()
        return True

    def cancel(self) -> bool:
        self.result = None
        self._close()
        return False

    def _close(self) -> None:
        if self.window is not None:
            try:
                self.window.destroy()
            except Exception:
                pass
            self.window = None

    def show(self):
        if self.window is not None:
            try:
                self.window.wait_window()
            except Exception:
                pass
        return self.result


class RemoteDataDialog:
    """Dialog shown when the cloud DB is absent or cannot be checked."""

    def __init__(self, parent=None, is_error=False, detail="", remote_path="", label="", master=None) -> None:
        self.parent = master or parent
        self.is_error = bool(is_error)
        self.detail = scrub_diagnostic(detail or "", max_chars=DIAGNOSTIC_LIMIT)
        self.remote_path = remote_path or ""
        self.label = label or ""
        self.result = False
        self.window = None
        if self.parent is not None:
            try:
                self.window = _make_tk_widget(self.parent, "Toplevel")
                title = f"Không kiểm tra được dữ liệu {self.label}" if self.is_error else f"Chưa có dữ liệu trên {self.label}"
                try:
                    self.window.title(title)
                except Exception:
                    pass
                heading = "Không kiểm tra được dữ liệu Cloud" if self.is_error else "Chưa có dữ liệu trên Cloud"
                _dialog_add(self.window, "Label", text=heading)
                if self.is_error:
                    body = (
                        f"Không thể kiểm tra file vact.db trên {self.label}.\n\n"
                        "Bạn có thể chạy tiếp (web sẽ dùng hoặc tạo database local) hoặc dừng lại để kiểm tra kết nối / tài khoản."
                    )
                else:
                    body = (
                        f"Chưa tìm thấy {self.remote_path}.\n\n"
                        "Chạy tiếp: web khởi động và tự tạo database mới nếu chưa có.\n"
                        "Dừng lại: để kiểm tra Cloud."
                    )
                _dialog_add(self.window, "Label", text=body)
                if self.detail:
                    _dialog_add(self.window, "Label", text=f"Chi tiết: {self.detail}")
                _dialog_add(self.window, "Button", text="Chạy tiếp (dùng/tạo DB trên máy)", command=self.choose_continue)
                _dialog_add(self.window, "Button", text="Dừng lại để kiểm tra", command=self.choose_stop)
            except Exception:
                self.window = None

    def choose_continue(self) -> bool:
        self.result = True
        self._close()
        return True

    def choose_stop(self) -> bool:
        self.result = False
        self._close()
        return False

    # Friendly aliases for callers using other naming conventions.
    continue_run = choose_continue
    stop_run = choose_stop

    def _close(self) -> None:
        if self.window is not None:
            try:
                self.window.destroy()
            except Exception:
                pass
            self.window = None

    def show(self) -> bool:
        if self.window is not None:
            try:
                self.window.wait_window()
            except Exception:
                pass
        return bool(self.result)


_DEFAULT_LAUNCHER: Launcher | None = None


def stop_server_and_push(trigger_close: bool = False) -> None:
    global _DEFAULT_LAUNCHER
    if _DEFAULT_LAUNCHER is None:
        paths = _default_paths()
        _DEFAULT_LAUNCHER = Launcher(app_root=paths.app_root, paths=paths)
    _DEFAULT_LAUNCHER.stop_server_and_push(trigger_close=trigger_close)


def _valid_lan_ip(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    ip = value.strip()
    if not ip or ip.startswith("127.") or ip.startswith("169.254.") or ip in {"0.0.0.0", "8.8.8.8"}:
        return None
    try:
        address = ipaddress.IPv4Address(ip)
    except (ValueError, ipaddress.AddressValueError):
        return None
    if address.is_loopback or address.is_link_local or address.is_unspecified or ip == "8.8.8.8":
        return None
    return ip


def _fallback_lan_ips() -> list[str]:
    try:
        hostname = socket.gethostname()
        infos = socket.getaddrinfo(hostname, None, socket.AF_INET)
    except Exception:
        return []
    found: list[str] = []
    for info in infos or []:
        try:
            ip = info[4][0]
        except Exception:
            continue
        valid = _valid_lan_ip(ip)
        if valid is not None and valid not in found:
            found.append(valid)
    return found


LOCAL_URL = "http://127.0.0.1:8000"


def lan_urls() -> list[str]:
    urls = [LOCAL_URL]
    ip = None
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 65530))
        sockname = sock.getsockname()
        ip = _valid_lan_ip(sockname[0] if sockname else None)
    except Exception:
        ip = None
    finally:
        _close_quietly(sock)

    candidates = [ip] if ip else _fallback_lan_ips()
    for candidate_ip in candidates:
        if not candidate_ip:
            continue
        candidate = f"http://{candidate_ip}:8000"
        if candidate not in urls:
            urls.append(candidate)
    return urls


def _first_lan_url() -> str | None:
    return next((url for url in lan_urls() if url != LOCAL_URL), None)


def update_address_display(running: bool) -> tuple[str, str]:
    _ = running
    return (LOCAL_URL, _first_lan_url() or "Chưa có kết nối LAN")


def open_browser(url: str = LOCAL_URL) -> None:
    webbrowser.open(url)
    return


def _combined_detail(stdout: str, stderr: str) -> str:
    parts = []
    if stderr.strip():
        parts.append(stderr.strip())
    if stdout.strip():
        parts.append(stdout.strip())
    return "\n".join(parts)


def _scrub_remote_detail(rclone_conf: Path, detail: str) -> str:
    return _scrub(detail, _rclone_extra_secrets(Path(rclone_conf)))


def test_remote_file_present(
    rclone_exe: Path,
    rclone_conf: Path,
    workdir: Path,
    remote_path: str,
    cancel_event: threading.Event | None = None,
) -> RemoteFileStatus:
    _check_cancelled(cancel_event)
    result = run_rclone_capture(
        rclone_exe=rclone_exe,
        rclone_conf=rclone_conf,
        workdir=workdir,
        args=["lsjson", "--stat", remote_path],
        cancel_event=cancel_event,
    )
    _check_cancelled(cancel_event)

    returncode = result.returncode
    raw_detail = _combined_detail(result.stdout, result.stderr)
    detail = _scrub_remote_detail(Path(rclone_conf), raw_detail)
    lowered_detail = detail.lower()

    exists = False
    if returncode == 0:
        try:
            info = json.loads(result.stdout)
            exists = isinstance(info, dict) and info.get("IsDir") is not True
        except (TypeError, ValueError, json.JSONDecodeError):
            exists = False

    absent_markers = ("not found", "does not exist", "doesn't exist")
    is_absent = returncode in {3, 4} or any(marker in lowered_detail for marker in absent_markers)
    is_error = not exists and not is_absent
    if exists:
        is_error = False

    _check_cancelled(cancel_event)
    return RemoteFileStatus(
        exists=exists,
        is_error=is_error,
        exit_code=returncode,
        detail=detail,
        path=remote_path,
    )


def test_drive_data_present(
    mode: str,
    rclone_exe: Path,
    rclone_conf: Path,
    workdir: Path,
    cancel_event: threading.Event | None = None,
) -> RemoteFileStatus:
    _check_cancelled(cancel_event)
    if mode == "local":
        _check_cancelled(cancel_event)
        return RemoteFileStatus(exists=False, is_error=False, exit_code=0, detail="", path="")

    rclone_exe = Path(rclone_exe)
    rclone_conf = Path(rclone_conf)
    workdir = Path(workdir)
    primary = cloud_remote_path("vact.db", mode)
    result = test_remote_file_present(
        rclone_exe=rclone_exe,
        rclone_conf=rclone_conf,
        workdir=workdir,
        remote_path=primary,
        cancel_event=cancel_event,
    )
    _check_cancelled(cancel_event)

    if result.exists:
        _check_cancelled(cancel_event)
        return result
    if not result.is_error:
        remote = get_rclone_remote_name(mode)
        legacy = remote + ":vact.db"
        if legacy != primary:
            _check_cancelled(cancel_event)
            legacy_result = test_remote_file_present(
                rclone_exe=rclone_exe,
                rclone_conf=rclone_conf,
                workdir=workdir,
                remote_path=legacy,
                cancel_event=cancel_event,
            )
            _check_cancelled(cancel_event)
            if legacy_result.exists:
                legacy_result.detail = _scrub(
                    "Tìm thấy vact.db ở vị trí cũ: " + legacy,
                    _rclone_extra_secrets(rclone_conf),
                )
                _check_cancelled(cancel_event)
                return legacy_result

    _check_cancelled(cancel_event)
    return result


def test_cloud_connection(
    mode: str,
    rclone_exe: Path,
    rclone_conf: Path,
    workdir: Path,
    cancel_event: threading.Event | None = None,
) -> RemoteFileStatus:
    _check_cancelled(cancel_event)
    if mode == "local":
        _check_cancelled(cancel_event)
        return RemoteFileStatus(
            exists=False,
            is_error=True,
            exit_code=-1,
            detail="Chế độ Local không kiểm tra kết nối Cloud.",
            path="",
        )

    remote = get_rclone_remote_name(mode)
    remote_path = remote + ":"
    result = run_rclone_capture(
        rclone_exe=Path(rclone_exe),
        rclone_conf=Path(rclone_conf),
        workdir=Path(workdir),
        args=["lsd", remote_path, "--max-depth", "1"],
        cancel_event=cancel_event,
    )
    _check_cancelled(cancel_event)
    detail = _scrub_remote_detail(Path(rclone_conf), _combined_detail(result.stdout, result.stderr))
    exists = result.returncode == 0
    _check_cancelled(cancel_event)
    return RemoteFileStatus(
        exists=exists,
        is_error=not exists,
        exit_code=result.returncode,
        detail=detail,
        path=remote_path,
    )


# ---------------------------------------------------------------------------
# Task 5: cloud OAuth for Dropbox, OneDrive, and Google Drive.
# ---------------------------------------------------------------------------


CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
GOOGLE_CLIENT_GUIDE_URL = "https://rclone.org/drive/#making-your-own-client-id"
CLOUD_LOGIN_MODES = frozenset({"dropbox", "onedrive", "gdrive"})
LOCAL_CLOUD_MESSAGE = (
    "Bạn đang chọn 'Lưu local'. Hãy chọn Dropbox / OneDrive / Google Drive "
    "ở ô 'Nơi lưu dữ liệu' trước."
)
CLIENT_BOTH_MESSAGE = "Cần nhập đủ cả Client ID và Client Secret (hoặc để trống cả hai)."
CLIENT_FORMAT_MESSAGE = "Client ID / Secret chỉ được chứa chữ, số, dấu chấm, gạch ngang và gạch dưới."


def _chmod_private(path: Path, required: bool = False) -> None:
    """Set private permissions; optionally tolerate only an absent optional file."""
    path = Path(path)
    try:
        os.chmod(path, 0o600)
        if os.name == "posix":
            actual_mode = stat.S_IMODE(path.stat().st_mode)
            if actual_mode != 0o600:
                raise OSError("Private file permissions could not be verified") from None
    except FileNotFoundError:
        if required or os.path.lexists(path):
            raise
        return


def _trimmed(value: object) -> str:
    if value is None:
        return ""
    return (value if isinstance(value, str) else str(value)).strip()


def _validated_oauth_client(client_id: str, client_secret: str) -> tuple[str, str]:
    client_id = _trimmed(client_id)
    client_secret = _trimmed(client_secret)
    if client_id or client_secret:
        if not client_id or not client_secret:
            raise ValueError(CLIENT_BOTH_MESSAGE) from None
        if CLIENT_ID_RE.fullmatch(client_id) is None or CLIENT_ID_RE.fullmatch(client_secret) is None:
            raise ValueError(CLIENT_FORMAT_MESSAGE) from None
    return client_id, client_secret


def oauth_command(
    mode: str,
    remote: str,
    rclone_exe: Path,
    rclone_conf: Path,
    client_id: str = "",
    client_secret: str = "",
) -> list[str]:
    """Build safe argv for a local-browser Rclone OAuth configuration."""
    if mode not in CLOUD_LOGIN_MODES:
        if mode == "local":
            raise ValueError(LOCAL_CLOUD_MESSAGE) from None
        raise ValueError("Chế độ cloud không hợp lệ.") from None

    client_id = _trimmed(client_id)
    client_secret = _trimmed(client_secret)
    if mode != "gdrive" and (client_id or client_secret):
        raise ValueError("Client ID / Secret chỉ dùng cho Google Drive.") from None
    if mode == "gdrive":
        client_id, client_secret = _validated_oauth_client(client_id, client_secret)

    argv = [
        str(Path(rclone_exe)),
        "--config",
        str(Path(rclone_conf)),
        "config",
        "create",
        str(remote),
    ]
    if mode == "gdrive":
        argv.extend(("drive", "scope=drive.file"))
    elif mode == "onedrive":
        argv.append("onedrive")
    else:
        argv.append("dropbox")
    argv.append("config_is_local=true")
    if mode == "gdrive" and client_id:
        argv.extend((f"client_id={client_id}", f"client_secret={client_secret}"))
    return argv


def get_saved_oauth_client(oauth_client_file: Path) -> dict[str, str] | None:
    """Read a saved Google client; malformed or inaccessible files are absent."""
    try:
        value = json.loads(Path(oauth_client_file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, UnicodeError, TypeError):
        return None
    if not isinstance(value, dict):
        return None

    def field(name: str, legacy_name: str = "") -> str:
        raw = value.get(name, value.get(legacy_name, "") if legacy_name else "")
        return raw.strip() if isinstance(raw, str) else ""

    return {
        "client_id": field("client_id", "ClientId"),
        "client_secret": field("client_secret", "ClientSecret"),
    }


def save_oauth_client(oauth_client_file: Path, client_id: str, client_secret: str) -> None:
    """Atomically persist trimmed Google client credentials with private permissions."""
    oauth_client_file = Path(oauth_client_file)
    payload = {"client_id": _trimmed(client_id), "client_secret": _trimmed(client_secret)}
    oauth_client_file.parent.mkdir(parents=True, exist_ok=True)

    temporary_name = None
    fd = None
    try:
        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{oauth_client_file.name}.",
            suffix=".tmp",
            dir=str(oauth_client_file.parent),
        )
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as temporary_file:
            fd = None
            json.dump(payload, temporary_file, ensure_ascii=False, separators=(",", ":"))
        _chmod_private(Path(temporary_name), required=True)
        os.replace(temporary_name, oauth_client_file)
        temporary_name = None
        _chmod_private(oauth_client_file, required=True)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if temporary_name is not None:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass


def clear_saved_oauth_client(oauth_client_file: Path) -> None:
    try:
        Path(oauth_client_file).unlink()
    except FileNotFoundError:
        pass


def get_rclone_drive_client(rclone_conf: Path) -> dict[str, str] | None:
    """Read reusable Google OAuth client settings from the existing `gdrive` remote."""
    try:
        source = Path(rclone_conf).open(encoding="utf-8-sig", errors="replace")
    except (OSError, ValueError, UnicodeError):
        return None

    target = get_rclone_remote_name("gdrive")
    in_drive = False
    client_id = ""
    client_secret = ""
    try:
        with source:
            for line in source:
                stripped = line.strip()
                section = re.match(r"^\[(.+?)\]\s*$", stripped)
                if section is not None:
                    in_drive = section.group(1).strip() == target
                    continue
                if not in_drive or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip().lower()
                if key == "client_id":
                    client_id = value.strip()
                elif key == "client_secret":
                    client_secret = value.strip()
    except (OSError, ValueError, UnicodeError):
        return None

    if not client_id:
        return None
    return {"client_id": client_id, "client_secret": client_secret}


def show_drive_client_dialog() -> dict[str, str] | None:
    """Cancellation fallback; the GUI supplies the real dialog in Task 7."""
    return None


def open_google_client_guide(open_url: Callable[[str], object] | None = None) -> None:
    if open_url is None:
        import webbrowser

        open_url = webbrowser.open
    open_url(GOOGLE_CLIENT_GUIDE_URL)


def _oauth_extra_secrets(
    oauth_client_file: Path,
    rclone_conf: Path,
    client_id: str = "",
    client_secret: str = "",
) -> list[str]:
    found = list(_rclone_extra_secrets(Path(rclone_conf)))
    saved = get_saved_oauth_client(oauth_client_file) or {}
    found.extend(value for value in (saved.get("client_id", ""), saved.get("client_secret", "")) if value)
    found.extend(value for value in (client_id.strip(), client_secret.strip()) if value)
    return [value for value in found if value]


def _oauth_detail(stdout: str, stderr: str, extra_secrets: Iterable[str]) -> str:
    raw_detail = _combined_detail(stdout, stderr).strip()
    scrubbed = scrub_diagnostic(raw_detail, extra_secrets=extra_secrets, max_chars=None)
    return scrubbed[-DIAGNOSTIC_LIMIT:]


def _report_oauth(
    status: Callable[[str], None] | None,
    message: str,
    extra_secrets: Iterable[str] = (),
) -> None:
    if status is None:
        return
    try:
        scrubbed = scrub_diagnostic(message, extra_secrets=extra_secrets, max_chars=None)
        if len(scrubbed) <= DIAGNOSTIC_LIMIT:
            status(scrubbed)
            return
        marker = "\n\nChi tiết từ rclone:\n"
        if marker in scrubbed:
            head, tail = scrubbed.rsplit(marker, 1)
            _report(status, head.strip(), extra_secrets)
            _report(status, "Chi tiết từ rclone:", extra_secrets)
            _report(status, tail[-DIAGNOSTIC_LIMIT:], extra_secrets)
        else:
            _report(status, scrubbed[-DIAGNOSTIC_LIMIT:], extra_secrets)
    except Exception:
        pass


def _process_callback(callback: Callable[[subprocess.Popen | None], None] | None, proc: subprocess.Popen | None) -> None:
    if callback is None:
        return
    try:
        callback(proc)
    except Exception:
        pass


def _open_terminal(open_terminal: Callable[[list[str]], object] | None, command: list[str], cwd: Path) -> None:
    if open_terminal is not None:
        open_terminal(command)
        return
    # GUI integration may provide this; keep the fallback non-shell and non-blocking.
    subprocess.Popen(command, cwd=cwd, shell=False, start_new_session=True)


def _cloud_failure(
    status: Callable[[str], None] | None,
    message: str,
    extra_secrets: Iterable[str] = (),
) -> None:
    _report(status, message, extra_secrets=extra_secrets)


def start_cloud_login(
    mode: str,
    rclone_exe: Path,
    rclone_conf: Path,
    workdir: Path,
    oauth_client_file: Path,
    cancel_event: threading.Event | None = None,
    status: Callable[[str], None] | None = None,
    process_callback: Callable[[subprocess.Popen | None], None] | None = None,
    show_drive_client_dialog: Callable[[], dict[str, str] | None] | None = None,
    confirm: Callable[[str], bool] | None = None,
    open_url: Callable[[str], object] | None = None,
    open_terminal: Callable[[list[str]], object] | None = None,
) -> None:
    """Run local-browser OAuth and verify the resulting cloud remote.

    `mode` is captured once. Google client dialogs, confirmations, browser/tab
    opening and process display are injected by GUI callers; no secrets are logged.
    `open_url` is reserved for the Google setup guide in the GUI dialog.
    """
    _check_cancelled(cancel_event)
    mode = str(mode)
    label = get_storage_label(mode)
    rclone_exe = Path(rclone_exe)
    rclone_conf = Path(rclone_conf)
    workdir = Path(workdir)
    oauth_client_file = Path(oauth_client_file)
    extra_secrets = _oauth_extra_secrets(oauth_client_file, rclone_conf)

    if mode == "local":
        _report(status, LOCAL_CLOUD_MESSAGE)
        return
    if mode not in CLOUD_LOGIN_MODES:
        _cloud_failure(status, "Bạn đang chọn chế độ không hợp lệ. Hãy chọn Dropbox / OneDrive / Google Drive.")
        return

    client_id = ""
    client_secret = ""
    if mode == "gdrive":
        dialog = show_drive_client_dialog
        if dialog is None:
            dialog = globals()["show_drive_client_dialog"]
        try:
            dialog_result = dialog()
        except OperationCancelled:
            raise
        except Exception as exc:
            _cloud_failure(
                status,
                f"Đăng nhập {label} chưa thành công. Chi tiết: {scrub_diagnostic(exc, extra_secrets=extra_secrets)}",
                extra_secrets=extra_secrets,
            )
            return
        if dialog_result is None:
            return
        _check_cancelled(cancel_event)
        if not isinstance(dialog_result, dict):
            _cloud_failure(status, CLIENT_FORMAT_MESSAGE)
            return

        raw_client_id = dialog_result.get("client_id", dialog_result.get("ClientId", ""))
        raw_client_secret = dialog_result.get("client_secret", dialog_result.get("ClientSecret", ""))
        client_id = _trimmed(raw_client_id)
        client_secret = _trimmed(raw_client_secret)
        if client_id or client_secret:
            if not client_id or not client_secret:
                _cloud_failure(status, CLIENT_BOTH_MESSAGE)
                return
            if CLIENT_ID_RE.fullmatch(client_id) is None or CLIENT_ID_RE.fullmatch(client_secret) is None:
                _cloud_failure(status, CLIENT_FORMAT_MESSAGE)
                return

        _check_cancelled(cancel_event)
        persistence_secrets = _oauth_extra_secrets(oauth_client_file, rclone_conf, client_id, client_secret) + extra_secrets
        try:
            if client_id:
                save_oauth_client(oauth_client_file, client_id, client_secret)
            else:
                clear_saved_oauth_client(oauth_client_file)
        except OperationCancelled:
            raise
        except Exception as exc:
            _check_cancelled(cancel_event)
            _cloud_failure(
                status,
                "Đăng nhập Google Drive chưa hoàn tất. Không thể lưu/xóa Client ID riêng: "
                + scrub_diagnostic(exc, extra_secrets=persistence_secrets),
                persistence_secrets,
            )
            return
        extra_secrets = _oauth_extra_secrets(oauth_client_file, rclone_conf, client_id, client_secret)

    _check_cancelled(cancel_event)

    try:
        workdir.mkdir(parents=True, exist_ok=True)
        rclone_exe.parent.mkdir(parents=True, exist_ok=True)
        rclone_conf.parent.mkdir(parents=True, exist_ok=True)
        oauth_client_file.parent.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        _cloud_failure(status, f"Không thể chuẩn bị thư mục cloud: {scrub_diagnostic(exc, extra_secrets=extra_secrets)}", extra_secrets)
        return
    _check_cancelled(cancel_event)
    try:
        _chmod_private(rclone_conf)
        _chmod_private(oauth_client_file)
    except OperationCancelled:
        raise
    except Exception as exc:
        _check_cancelled(cancel_event)
        _cloud_failure(
            status,
            f"Đăng nhập {label} chưa hoàn tất. Không thể bảo vệ quyền truy cập file bí mật: {scrub_diagnostic(exc, extra_secrets=extra_secrets)}",
            extra_secrets,
        )
        return
    _check_cancelled(cancel_event)

    remote = get_rclone_remote_name(mode)
    profile = get_storage_profile(mode)
    try:
        existing_type = get_config_remote_type(rclone_conf, remote).strip().lower()
    except Exception as exc:
        # `get_config_remote_type` is defensive, but injected/future readers may not be.
        _cloud_failure(status, f"Không thể kiểm tra remote cloud: {scrub_diagnostic(exc, extra_secrets=extra_secrets)}", extra_secrets)
        return
    _check_cancelled(cancel_event)

    if existing_type and existing_type != profile.remote_type.strip().lower():
        try:
            delete_rc = run_rclone_sync(
                rclone_exe,
                rclone_conf,
                workdir,
                ["config", "delete", remote],
                cancel_event=cancel_event,
            )
        except OperationCancelled:
            raise
        except Exception as exc:
            _check_cancelled(cancel_event)
            _cloud_failure(
                status,
                f"Đăng nhập {label} chưa hoàn tất. Không thể xóa remote sai loại: {scrub_diagnostic(exc, extra_secrets=extra_secrets)}",
                extra_secrets,
            )
            return
        _check_cancelled(cancel_event)
        if delete_rc != 0:
            _cloud_failure(
                status,
                f"Đăng nhập {label} chưa hoàn tất. Không thể xóa remote sai loại (mã {delete_rc}).",
                extra_secrets,
            )
            return

    command = oauth_command(
        mode,
        remote,
        rclone_exe,
        rclone_conf,
        client_id=client_id,
        client_secret=client_secret,
    )

    if mode == "gdrive":
        _report(status, "Đang mở trình duyệt... Vui lòng chọn tài khoản Google và bấm Cho phép.", extra_secrets)
    elif mode == "onedrive":
        _report(status, "Đang mở trình duyệt... Vui lòng chọn tài khoản Microsoft và bấm Cho phép.", extra_secrets)
    else:
        _report(status, "Đang mở trình duyệt... Vui lòng đăng nhập Dropbox và bấm Cho phép.", extra_secrets)

    proc: subprocess.Popen | None = None
    output_file = None
    error_file = None
    process_started = False
    operation_cancelled = False
    try:
        output_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        error_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        _check_cancelled(cancel_event)
        proc = subprocess.Popen(
            command,
            cwd=workdir,
            shell=False,
            stdout=output_file,
            stderr=error_file,
            start_new_session=True,
        )
        process_started = True
        _process_callback(process_callback, proc)
        _check_cancelled(cancel_event)
        returncode = _wait_for_process(proc, cancel_event, timeout=None)
        _check_cancelled(cancel_event)
        raw_stdout = _read_temporary_output(output_file)
        raw_stderr = _read_temporary_output(error_file)
        diagnostic_secrets = _oauth_extra_secrets(oauth_client_file, rclone_conf, client_id, client_secret) + extra_secrets
        detail = _oauth_detail(raw_stdout, raw_stderr, diagnostic_secrets)

        drive_ready = returncode == 0 and test_drive_ready(mode, rclone_exe, rclone_conf)
        _check_cancelled(cancel_event)
        if drive_ready:
            if mode == "onedrive":
                _check_cancelled(cancel_event)
                test = test_cloud_connection(mode, rclone_exe, rclone_conf, workdir, cancel_event=cancel_event)
                _check_cancelled(cancel_event)
                if test.exists:
                    _report(status, "Đăng nhập OneDrive thành công!", diagnostic_secrets)
                elif "drive_id and drive_type" in test.detail:
                    _report(status, "OneDrive đã đăng nhập nhưng chưa chọn drive.", diagnostic_secrets)
                    message = (
                        "OneDrive đã đăng nhập nhưng rclone chưa lấy được drive_id/drive_type "
                        "(một số bản rclone cần chọn drive thủ công).\n\n"
                        "Mở cửa sổ 'rclone config' để hoàn tất?\n"
                        "Chọn remote tên: vactcloud, type: onedrive."
                    )
                    _check_cancelled(cancel_event)
                    confirmed = (
                        confirm(scrub_diagnostic(message, max_chars=DIAGNOSTIC_LIMIT))
                        if confirm is not None
                        else False
                    )
                    _check_cancelled(cancel_event)
                    if confirmed:
                        terminal_command = [str(rclone_exe), "--config", str(rclone_conf), "config"]
                        _open_terminal(open_terminal, terminal_command, workdir)
                        _check_cancelled(cancel_event)
                else:
                    _report(status, "OneDrive đã đăng nhập nhưng kiểm tra kết nối lỗi.", diagnostic_secrets)
            else:
                _report(status, f"Đăng nhập {label} thành công!", diagnostic_secrets)
        else:
            failure_status = f"Đăng nhập {label} chưa hoàn tất hoặc bị hủy (mã {returncode})."
            _report(status, failure_status, diagnostic_secrets)
            message = (
                f"Đăng nhập {label} chưa thành công (mã {returncode}).\n\n"
                f"Bạn có thể bấm lại '2. Đăng nhập {label}' để thử lại."
            )
            if detail:
                message += "\n\nChi tiết từ rclone:\n" + detail
            _report_oauth(status, message, diagnostic_secrets)
    except OperationCancelled:
        operation_cancelled = True
        if proc is not None:
            try:
                if proc.poll() is None:
                    _kill_process_tree(proc)
                    _bounded_wait(proc)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        raise
    except Exception as exc:
        if proc is not None and process_started:
            try:
                if proc.poll() is None:
                    _kill_process_tree(proc)
                    _bounded_wait(proc)
            except Exception:
                pass
        _check_cancelled(cancel_event)
        _cloud_failure(
            status,
            f"Đăng nhập {label} chưa thành công. Chi tiết: {scrub_diagnostic(exc, extra_secrets=extra_secrets)}",
            extra_secrets,
        )
    finally:
        try:
            if os.path.lexists(rclone_conf):
                _chmod_private(rclone_conf, required=True)
            if os.path.lexists(oauth_client_file):
                _chmod_private(oauth_client_file, required=True)
        except Exception as chmod_exc:
            if not operation_cancelled and not _is_cancelled(cancel_event):
                _check_cancelled(cancel_event)
                _cloud_failure(
                    status,
                    f"Đăng nhập {label} chưa hoàn tất. Không thể bảo vệ quyền truy cập file bí mật: "
                    + scrub_diagnostic(chmod_exc, extra_secrets=extra_secrets),
                    extra_secrets,
                )
        if output_file is not None:
            try:
                output_file.close()
            except Exception:
                pass
        if error_file is not None:
            try:
                error_file.close()
            except Exception:
                pass
        _process_callback(process_callback, None)


# ---------------------------------------------------------------------------
# Task 4: portable provisioning, safe archives, repo update, Rclone, shortcut.
# ---------------------------------------------------------------------------


def _status(status: Callable[[str], None] | None, message: str) -> None:
    _report(status, message)


def _remove_tree_quietly(path: Path) -> None:
    path = Path(path)
    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
    except Exception:
        pass


def _within(root: Path, candidate: Path) -> bool:
    try:
        candidate.relative_to(root)
        return True
    except (ValueError, OSError):
        return False


def _check_destination(target: Path, root: Path) -> None:
    root_resolved = root.resolve(strict=False)
    target_resolved = target.resolve(strict=False)
    if not _within(root_resolved, target_resolved):
        raise ValueError("Destination escapes extraction root")
    if target.is_symlink():
        raise ValueError("Destination symlinks are not allowed")
    parent_resolved = target.parent.resolve(strict=False)
    if not _within(root_resolved, parent_resolved):
        raise ValueError("Destination parent escapes extraction root")

    current = target.parent
    root_lexical = root.absolute()
    while current != root_lexical and root_lexical in current.parents:
        if current.is_symlink():
            raise ValueError("Destination parent symlinks are not allowed")
        current = current.parent


def _archive_relative_path(name: str) -> list[str]:
    if not isinstance(name, str) or not name or "\x00" in name:
        raise ValueError("Unsafe empty or invalid archive path")
    if name.startswith(("/", "\\")):
        raise ValueError("Absolute archive paths are not allowed")

    windows_path = PureWindowsPath(name)
    posix_path = PurePosixPath(name)
    if windows_path.is_absolute() or windows_path.drive or windows_path.root or posix_path.is_absolute():
        raise ValueError("Absolute, drive, or UNC archive paths are not allowed")
    if re.match(r"^[A-Za-z]:", name):
        raise ValueError("Windows drive archive paths are not allowed")

    slash_name = name.replace("\\", "/")
    raw_parts = slash_name.split("/")
    if any(part == ".." for part in raw_parts):
        raise ValueError("Archive parent traversal is not allowed")
    if any(part == ".." for part in PureWindowsPath(name).parts):
        raise ValueError("Archive parent traversal is not allowed")

    # Keep backslashes in ordinary POSIX names, but reject every traversal interpretation.
    output_parts = [part for part in name.split("/") if part not in ("", ".")]
    if any(part == ".." for part in output_parts):
        raise ValueError("Archive parent traversal is not allowed")
    return output_parts


def _reject_non_regular_zip_member(info: zipfile.ZipInfo) -> None:
    if info.external_attr & 0x400:  # Windows reparse point / link attribute.
        raise ValueError("Archive links and non-regular members are not allowed")
    mode = info.external_attr >> 16
    file_type = stat.S_IFMT(mode)
    if file_type not in (0, stat.S_IFREG, stat.S_IFDIR):
        raise ValueError("Archive links and non-regular members are not allowed")
    if stat.S_ISLNK(mode):  # Defensive; covered by file_type on Unix-created zips.
        raise ValueError("Archive symlinks are not allowed")


def safe_extract_zip(zip_path: Path, dest: Path) -> None:
    """Extract regular files/dirs only after validating every member; never use extractall."""
    zip_path = Path(zip_path)
    dest = Path(dest)
    try:
        if dest.is_symlink():
            raise ValueError("Extraction destination symlinks are not allowed")
        if dest.exists() and not dest.is_dir():
            raise ValueError("Extraction destination is not a directory")
        dest.mkdir(parents=True, exist_ok=True)
        dest_resolved = dest.resolve(strict=False)

        with zipfile.ZipFile(zip_path) as archive:
            infos = archive.infolist()
            validated: list[tuple[zipfile.ZipInfo, Path, bool]] = []
            for info in infos:
                _reject_non_regular_zip_member(info)
                parts = _archive_relative_path(info.filename)
                target = dest.joinpath(*parts) if parts else dest
                if not _within(dest_resolved, target.resolve(strict=False)):
                    raise ValueError("Archive member escapes extraction root")
                is_dir = info.is_dir() or file_type(info) == stat.S_IFDIR
                validated.append((info, target, is_dir))

            for info, target, is_dir in validated:
                if not _within(dest_resolved, target.resolve(strict=False)):
                    raise ValueError("Archive member escapes extraction root")
                if is_dir:
                    if target.is_symlink():
                        raise ValueError("Destination symlinks are not allowed")
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if target.is_symlink() or target.parent.is_symlink():
                    raise ValueError("Destination symlinks are not allowed")
                target.parent.mkdir(parents=True, exist_ok=True)
                parent_resolved = target.parent.resolve(strict=False)
                if not _within(dest_resolved, parent_resolved):
                    raise ValueError("Archive member escapes extraction root")
                if target.is_dir():
                    raise ValueError("Archive file conflicts with a directory")
                with archive.open(info, "r") as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output, DOWNLOAD_CHUNK_SIZE)
    except ValueError as exc:
        raise ValueError(_scrub(exc)) from None
    except Exception as exc:
        raise ValueError(_scrub(exc)) from None


def file_type(info: zipfile.ZipInfo) -> int:
    return stat.S_IFMT(info.external_attr >> 16)


def safe_extract_tar_gz(zip_path: Path, dest: Path) -> None:
    """Safely extract a gzip tar archive without links or parent traversal."""
    archive_path = Path(zip_path)
    dest = Path(dest)
    try:
        if dest.is_symlink():
            raise ValueError("Extraction destination symlinks are not allowed")
        if dest.exists() and not dest.is_dir():
            raise ValueError("Extraction destination is not a directory")
        dest.mkdir(parents=True, exist_ok=True)
        dest_resolved = dest.resolve(strict=False)

        with tarfile.open(archive_path, mode="r:gz") as archive:
            members = archive.getmembers()
            validated: list[tuple[tarfile.TarInfo, Path, bool]] = []
            for member in members:
                if member.issym() or member.islnk() or member.ischr() or member.isblk() or member.isfifo():
                    raise ValueError("Archive links and non-regular members are not allowed")
                if not (member.isfile() or member.isdir()):
                    raise ValueError("Archive links and non-regular members are not allowed")
                parts = _archive_relative_path(member.name)
                target = dest.joinpath(*parts) if parts else dest
                if not _within(dest_resolved, target.resolve(strict=False)):
                    raise ValueError("Archive member escapes extraction root")
                validated.append((member, target, member.isdir()))

            for member, target, is_dir in validated:
                if not _within(dest_resolved, target.resolve(strict=False)):
                    raise ValueError("Archive member escapes extraction root")
                if target.is_symlink():
                    raise ValueError("Destination symlinks are not allowed")
                if is_dir:
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if target.parent.is_symlink():
                    raise ValueError("Destination parent symlinks are not allowed")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not _within(dest_resolved, target.parent.resolve(strict=False)):
                    raise ValueError("Archive member escapes extraction root")
                source = archive.extractfile(member)
                if source is None:
                    raise ValueError("Archive regular file could not be read")
                with source, target.open("wb") as output:
                    shutil.copyfileobj(source, output, DOWNLOAD_CHUNK_SIZE)
    except ValueError as exc:
        raise ValueError(_scrub(exc)) from None
    except Exception as exc:
        raise ValueError(_scrub(exc)) from None


def _app_py_is_safe(candidate: Path, source_root: Path) -> bool:
    if not candidate.is_dir() or candidate.is_symlink():
        return False
    try:
        app_path = candidate / "app.py"
        if app_path.is_symlink() or not app_path.is_file():
            return False
        app_path.resolve(strict=True).relative_to(source_root)
        return True
    except (OSError, ValueError):
        return False


def find_repo_web(root: Path) -> Path:
    root = Path(root)
    try:
        root_resolved = root.resolve(strict=False)
    except OSError as exc:
        raise FileNotFoundError(_scrub(exc)) from None

    candidates = [
        root_resolved / "vact-web",
        root_resolved / "giao diện mới" / "vact-web",
        root_resolved / "giao diện mới\\vact-web",
        root_resolved / ".",
        root_resolved,
    ]
    seen = set()
    for candidate in candidates:
        try:
            key = candidate.resolve(strict=False)
        except OSError:
            key = candidate
        if key in seen:
            continue
        seen.add(key)
        if candidate.is_symlink() or not candidate.is_dir():
            continue
        try:
            candidate_root = candidate.resolve(strict=True)
            app_path = (candidate / "app.py").resolve(strict=True)
            app_path.relative_to(root_resolved)
        except (OSError, ValueError):
            continue
        if (candidate / "app.py").is_file() and not (candidate / "app.py").is_symlink():
            return candidate_root

    # GitHub releases and repo archives commonly have one top-level directory.
    try:
        children = [p for p in root_resolved.iterdir() if p.is_dir() and not p.is_symlink()]
    except OSError:
        children = []
    if not root_resolved.joinpath("app.py").exists():
        for child in sorted(children, key=lambda p: p.name):
            if _app_py_is_safe(child, root_resolved):
                return child.resolve(strict=True)
            nested = child / "vact-web"
            if nested.is_dir() and not nested.is_symlink() and _app_py_is_safe(nested, root_resolved):
                return nested.resolve(strict=True)
            nested_original = child / "giao diện mới" / "vact-web"
            if nested_original.is_dir() and not nested_original.is_symlink() and _app_py_is_safe(nested_original, root_resolved):
                return nested_original.resolve(strict=True)

    raise FileNotFoundError("Không tìm thấy thư mục vact-web (app.py) trong repo.")


def _copy_file_safe(source: Path, target: Path, root: Path) -> None:
    _check_destination(target, root)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise ValueError("Destination symlinks are not allowed")
    shutil.copy2(source, target, follow_symlinks=True)


def copy_folder_clean(src: Path, dst: Path, exclude_names: set[str] | frozenset[str]) -> None:
    src = Path(src)
    dst = Path(dst)
    excluded = frozenset(exclude_names)

    if src.is_symlink() or not src.is_dir():
        raise ValueError("Source directory is missing or is a symlink")
    source_root = src.resolve(strict=True)
    if dst.is_symlink():
        raise ValueError("Destination symlinks are not allowed")
    if dst.exists() and not dst.is_dir():
        raise ValueError("Destination is not a directory")
    dst.mkdir(parents=True, exist_ok=True)
    destination_root = dst.resolve(strict=False)

    def recurse(source_dir: Path, destination_dir: Path, seen: frozenset[Path]) -> None:
        try:
            children = list(source_dir.iterdir())
        except OSError as exc:
            raise OSError(_scrub(exc)) from None
        for child in children:
            if child.name in excluded:
                continue
            if child.is_file() and child.suffix.lower() == ".log":
                continue
            target = destination_dir / child.name
            _check_destination(target, destination_root)

            if child.is_symlink():
                try:
                    resolved = child.resolve(strict=True)
                except OSError as exc:
                    raise ValueError(_scrub("Unsafe source symlink: " + str(exc))) from None
                if not _within(source_root, resolved):
                    raise ValueError("Source symlink escapes source root")
                if resolved.is_dir():
                    if resolved in seen:
                        continue
                    recurse(resolved, target, seen | {resolved})
                elif resolved.is_file():
                    _copy_file_safe(resolved, target, destination_root)
                continue

            if child.is_dir():
                recurse(child, target, seen)
            elif child.is_file():
                _copy_file_safe(child, target, destination_root)
            # Sockets, FIFOs, devices and other non-data entries are not copied.

    recurse(source_root, dst, frozenset({source_root}))


def _machine() -> str:
    return (platform.machine() or "").strip().lower()


_RCLONE_ARCH = {
    "amd64": "linux-amd64",
    "x86_64": "linux-amd64",
    "arm64": "linux-arm64",
    "aarch64": "linux-arm64",
}
_UV_ARCH = {
    "amd64": "x86_64",
    "x86_64": "x86_64",
    "arm64": "aarch64",
    "aarch64": "aarch64",
}


def rclone_asset_name(arch: str | None = None) -> str:
    selected = _machine() if arch is None else (arch or "").strip().lower()
    try:
        return _RCLONE_ARCH[selected]
    except KeyError:
        raise ValueError(f"Unsupported architecture {selected or 'unknown'!r}; supported: amd64, x86_64, arm64, aarch64") from None


def _rclone_fallback_url(asset: str | None = None) -> str:
    selected_asset = asset if asset is not None else rclone_asset_name()
    return (
        "https://github.com/rclone/rclone/releases/download/"
        + RCLONE_FALLBACK_VERSION
        + "/rclone-"
        + RCLONE_FALLBACK_VERSION
        + "-"
        + selected_asset
        + ".zip"
    )


def rclone_download_url() -> str:
    asset_name = rclone_asset_name()
    pattern = "*" + asset_name + ".zip"
    fallback = _rclone_fallback_url(asset_name)
    api_request = urllib.request.Request(
        RCLONE_LATEST_URL,
        headers={"User-Agent": RCLONE_USER_AGENT, "Content-Type": "application/vnd.github+json", "Accept": "application/vnd.github+json"},
    )
    response = None
    try:
        response = urllib.request.urlopen(api_request, timeout=RCLONE_DOWNLOAD_TIMEOUT)
        payload = json.loads(response.read().decode("utf-8"))
        assets = payload.get("assets", []) if isinstance(payload, dict) else []
        if not isinstance(assets, list):
            raise ValueError("Invalid release assets")
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            name = str(asset.get("name", ""))
            lowered = name.lower()
            if not fnmatch.fnmatchcase(lowered, pattern):
                continue
            if any(marker in lowered for marker in ("windows", "darwin", "mac", "armv7", "386", "freebsd")):
                continue
            browser_download_url = asset.get("browser_download_url")
            if isinstance(browser_download_url, str) and browser_download_url:
                return browser_download_url
        return fallback
    except Exception:
        return fallback
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                pass


# Computed once for callers; rclone_download_url recomputes it for the currently selected architecture.
RCLONE_FALLBACK_URL = _rclone_fallback_url()


def uv_asset_name(arch: str | None = None) -> str:
    selected = _machine() if arch is None else (arch or "").strip().lower()
    try:
        return "uv-" + _UV_ARCH[selected] + "-unknown-linux-gnu.tar.gz"
    except KeyError:
        raise ValueError(f"Unsupported architecture {selected or 'unknown'!r}; supported: x86_64, amd64, aarch64, arm64") from None


def uv_download_url() -> str:
    return UV_LATEST_DOWNLOAD_URL + uv_asset_name()


def _download_percent(base: float, span: float, received: int, total: int | None) -> int:
    if not total or total <= 0:
        return _clamp_int(base)
    return _clamp_int(base + span * min(received, total) / total)


def _clamp_int(value: object) -> int:
    try:
        number = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return 0
    return max(0, min(100, number))


def _progress(callback: Callable[[int], None] | None, value: int) -> None:
    if callback is None:
        return
    numeric = _clamp_int(value)
    try:
        callback(numeric)
    except Exception:
        pass


# Keep _progress's integer contract while allowing fractional intermediate calculations internally.
def _emit_download_progress(callback: Callable[[int], None] | None, value: float) -> None:
    _progress(callback, _clamp_int(value))


def _scoped_progress(callback: Callable[[int], None], base: int, span: int) -> Callable[[int], None]:
    def emit(value: int) -> None:
        inner = _clamp_int(value)
        _progress(callback, base + span * inner / 100)

    return emit


def _response_header(response: object, name: str) -> str | None:
    headers = getattr(response, "headers", None) or {}
    for candidate in (name, name.lower(), name.upper()):
        try:
            value = headers.get(candidate)
        except Exception:
            value = None
        if value:
            return str(value)
    return None


def download_file(
    url: str,
    dest: Path,
    cancel_event: threading.Event | None = None,
    progress_cb: Callable[[int], None] | None = None,
    progress_base: int = 0,
    progress_span: int = 100,
) -> None:
    dest = Path(dest)
    tmp = dest.with_name(dest.name + ".partial")
    response = None

    try:
        _remove_quietly(tmp)
        _check_cancelled(cancel_event)
        dest.parent.mkdir(parents=True, exist_ok=True)
        _check_cancelled(cancel_event)
        request = urllib.request.Request(url, headers={"User-Agent": RCLONE_USER_AGENT})
        _check_cancelled(cancel_event)
        response = urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT)
        _check_cancelled(cancel_event)

        content_length_raw = _response_header(response, "Content-Length")
        try:
            content_length = int(content_length_raw) if content_length_raw else None
            if content_length is not None and content_length < 0:
                content_length = None
        except (TypeError, ValueError, OverflowError):
            content_length = None

        received = 0
        _emit_download_progress(progress_cb, _clamp_int(progress_base))
        _check_cancelled(cancel_event)
        with tmp.open("wb") as output:
            while True:
                _check_cancelled(cancel_event)
                chunk = response.read(DOWNLOAD_CHUNK_SIZE)
                _check_cancelled(cancel_event)
                if not chunk:
                    break
                if not isinstance(chunk, bytes):
                    chunk = bytes(chunk)
                _check_cancelled(cancel_event)
                output.write(chunk)
                _check_cancelled(cancel_event)
                received += len(chunk)
                _emit_download_progress(progress_cb, _download_percent(progress_base, progress_span, received, content_length))
                _check_cancelled(cancel_event)

        _check_cancelled(cancel_event)
        os.replace(tmp, dest)
        _check_cancelled(cancel_event)
        _emit_download_progress(progress_cb, progress_base + progress_span)
        _check_cancelled(cancel_event)
    except OperationCancelled:
        _remove_quietly(tmp)
        raise
    except Exception as exc:
        _remove_quietly(tmp)
        if _is_cancelled(cancel_event):
            raise OperationCancelled() from None
        raise OSError(_scrub(exc)) from None
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                pass


def _sensitive_env_values(env: Mapping[str, str] | None) -> list[str]:
    secrets_found: list[str] = []
    for key, value in (env or {}).items():
        if value and _is_sensitive_key(str(key)):
            secrets_found.append(str(value))
    return secrets_found


def _run_process(
    argv: Sequence[str | os.PathLike[str]],
    cwd: Path,
    env: Mapping[str, str] | None,
    cancel_event: threading.Event | None = None,
) -> ProcessResult:
    _check_cancelled(cancel_event)
    command = [os.fspath(argument) for argument in argv]
    if not command:
        raise ValueError("Cannot launch an empty command")
    command[0] = os.fspath(command[0])
    environment = dict(os.environ if env is None else env)
    cwd_path = Path(cwd)

    output_file = None
    error_file = None
    proc: subprocess.Popen | None = None
    try:
        output_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        error_file = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        _check_cancelled(cancel_event)
        proc = subprocess.Popen(
            command,
            cwd=cwd_path,
            env=environment,
            shell=False,
            stdout=output_file,
            stderr=error_file,
            start_new_session=True,
        )
        returncode = _wait_for_process(proc, cancel_event, timeout=None)
        _check_cancelled(cancel_event)
        raw_result = ProcessResult(
            returncode=int(returncode),
            stdout=_read_temporary_output(output_file),
            stderr=_read_temporary_output(error_file),
        )
        result = _scrubbed_process_result(raw_result, _sensitive_env_values(environment))
        _check_cancelled(cancel_event)
        return result
    except OperationCancelled:
        raise
    except Exception as exc:
        _check_cancelled(cancel_event)
        if proc is not None and proc.poll() is None:
            _kill_process_tree(proc)
            _bounded_wait(proc)
        _check_cancelled(cancel_event)
        raise RuntimeError(_scrub(exc)) from None
    finally:
        if output_file is not None:
            try:
                output_file.close()
            except Exception:
                pass
        if error_file is not None:
            try:
                error_file.close()
            except Exception:
                pass


def _python_is_312(executable: str | os.PathLike[str], cancel_event: threading.Event | None = None) -> bool:
    _check_cancelled(cancel_event)
    if not executable or not os.fspath(executable):
        return False
    try:
        result = _run_process(
            [os.fspath(executable), "-c", PYTHON_VERSION_CHECK],
            cwd=Path.cwd(),
            env=os.environ.copy(),
            cancel_event=cancel_event,
        )
        _check_cancelled(cancel_event)
        return result.returncode == 0
    except OperationCancelled:
        raise
    except (OSError, RuntimeError, ValueError):
        _check_cancelled(cancel_event)
        return False


def _process_env(app_root: Path, extra: Mapping[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env.update(extra or {})
    return env


def _uv_env(app_root: Path) -> dict[str, str]:
    env = _process_env(app_root)
    env["UV_PYTHON_INSTALL_DIR"] = str(app_root / "python" / "standalone")
    env["UV_CACHE_DIR"] = str(app_root / "python" / "uv-cache")
    env["UV_PYTHON_PREFERENCE"] = "managed"
    env.pop("UV_NO_MANAGED_PYTHON", None)
    return env


def ensure_portable_python(
    app_root: Path,
    cancel_event: threading.Event | None = None,
    progress: Callable[[int], None] | None = None,
    status: Callable[[str], None] | None = None,
) -> Path:
    app_root = Path(app_root)
    _check_cancelled(cancel_event)
    app_root.mkdir(parents=True, exist_ok=True)
    app_root = app_root.resolve(strict=False)
    python_root = app_root / "python"
    if python_root.is_symlink():
        raise ValueError("Portable python directory symlinks are not allowed")
    python_root.mkdir(parents=True, exist_ok=True)
    portable_uv = app_root / "python" / "uv"
    _check_cancelled(cancel_event)

    sys_executable = os.sys.executable or ""
    if sys_executable and _python_is_312(Path(sys_executable).resolve(strict=False), cancel_event):
        return Path(sys_executable).resolve(strict=False)
    _check_cancelled(cancel_event)

    for name in ("python3.12", "python3"):
        found = shutil.which(name)
        if not found:
            continue
        if _python_is_312(found, cancel_event):
            return Path(found).resolve(strict=False)
        _check_cancelled(cancel_event)

    _check_cancelled(cancel_event)
    uv_on_path = shutil.which("uv")
    uv_executable: str | Path | None = uv_on_path
    if portable_uv.is_symlink():
        raise ValueError("Portable uv symlinks are not allowed")
    if not uv_executable and portable_uv.is_file():
        uv_executable = portable_uv
        try:
            os.chmod(portable_uv, os.stat(portable_uv).st_mode | 0o111)
        except OSError:
            pass
    _check_cancelled(cancel_event)

    bootstrap_tmp: Path | None = None
    if uv_executable is None:
        _status(status, "Đang tải Python 3.12 portable…")
        bootstrap_tmp = Path(tempfile.mkdtemp(prefix=".uv-bootstrap-", dir=python_root))
        uv_archive = bootstrap_tmp / uv_asset_name()
        extract_dir = bootstrap_tmp / "extract"
        extract_dir.mkdir()
        try:
            _check_cancelled(cancel_event)
            download_file(
                uv_download_url(),
                uv_archive,
                cancel_event=cancel_event,
                progress_cb=progress,
                progress_base=0,
                progress_span=100,
            )
            _check_cancelled(cancel_event)
            safe_extract_tar_gz(uv_archive, extract_dir)
            _check_cancelled(cancel_event)

            uv_candidate = next(
                (candidate for candidate in extract_dir.rglob("uv") if candidate.is_file() and not candidate.is_symlink()),
                None,
            )
            if uv_candidate is None:
                raise RuntimeError("Không tìm thấy uv trong gói tải về.")
            if portable_uv.is_symlink():
                raise ValueError("Portable uv destination symlinks are not allowed")
            _check_cancelled(cancel_event)
            shutil.copy2(uv_candidate, portable_uv)
            os.chmod(portable_uv, os.stat(portable_uv).st_mode | 0o111)
            _check_cancelled(cancel_event)
            uv_executable = portable_uv
        finally:
            _remove_tree_quietly(bootstrap_tmp)

    _check_cancelled(cancel_event)
    uv_command = os.fspath(uv_executable)
    uv_env = _uv_env(app_root)
    _check_cancelled(cancel_event)
    _status(status, "Đang cung cấp Python 3.12 portable…")
    install_result = _run_process([uv_command, "python", "install", "3.12"], app_root, uv_env, cancel_event)
    if install_result.returncode != 0:
        detail = _scrub("\n".join((install_result.stdout, install_result.stderr)).strip())
        raise RuntimeError(_scrub("uv python install 3.12 failed" + (": " + detail if detail else "")))
    _check_cancelled(cancel_event)

    find_result = _run_process([uv_command, "python", "find", "3.12"], app_root, uv_env, cancel_event)
    _check_cancelled(cancel_event)
    if find_result.returncode != 0:
        detail = _scrub("\n".join((find_result.stdout, find_result.stderr)).strip())
        raise RuntimeError(_scrub("uv python find 3.12 failed" + (": " + detail if detail else "")))
    output_lines = [line.strip() for line in find_result.stdout.splitlines() if line.strip()]
    if not output_lines:
        raise RuntimeError("uv python find 3.12 did not return a runtime path")
    found_python = Path(output_lines[-1]).resolve(strict=False)
    _check_cancelled(cancel_event)
    if not _python_is_312(found_python, cancel_event):
        raise RuntimeError("uv returned a runtime that is not verified Python 3.12")
    _check_cancelled(cancel_event)
    return found_python


def _is_same_file(source: Path, destination: Path) -> bool:
    try:
        if source.exists() and destination.exists() and os.path.samefile(source, destination):
            return True
    except (OSError, ValueError):
        pass
    try:
        return source.resolve(strict=False) == destination.resolve(strict=False)
    except OSError:
        return source.absolute() == destination.absolute()


def _ensure_app_venv(app_root: Path, portable_python: Path, cancel_event: threading.Event | None = None) -> Path:
    venv_dir = app_root / "venv"
    venv_python = venv_dir / "bin" / "python"
    _check_cancelled(cancel_event)

    venv_exists = venv_dir.exists() or venv_dir.is_symlink()
    venv_is_valid = False
    if venv_exists and not venv_dir.is_symlink() and venv_python.is_file():
        venv_is_valid = _python_is_312(venv_python, cancel_event)
    _check_cancelled(cancel_event)

    if venv_exists and not venv_is_valid:
        if venv_dir.is_symlink() or venv_dir.is_file():
            venv_dir.unlink()
        else:
            shutil.rmtree(venv_dir)
    _check_cancelled(cancel_event)

    if not venv_is_valid:
        result = _run_process([os.fspath(portable_python), "-m", "venv", str(venv_dir)], app_root, os.environ.copy(), cancel_event)
        if result.returncode != 0:
            detail = _scrub("\n".join((result.stdout, result.stderr)).strip())
            raise RuntimeError(_scrub("venv creation failed" + (": " + detail if detail else "")))
        _check_cancelled(cancel_event)
        if not venv_python.is_file():
            raise RuntimeError("venv creation did not produce venv/bin/python")
        if not _python_is_312(venv_python, cancel_event):
            raise RuntimeError("venv Python is not verified Python 3.12")
    _check_cancelled(cancel_event)
    return venv_python


def _desktop_field(value: object) -> str:
    rendered = str(value)
    return (
        rendered.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
        .replace("\f", "\\s")
        .replace("\v", "\\s")
    )


def _exec_double_quoted(value: str) -> str:
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("`", "\\`")
        .replace("%", "%%")
    )
    return '"' + escaped + '"'


def create_desktop_shortcut(app_root: Path) -> Path:
    app_root = Path(app_root).resolve(strict=False)
    app_root.mkdir(parents=True, exist_ok=True)
    launcher_script = app_root / "VACT_Launcher_Linux.sh"
    if launcher_script.is_file():
        os.chmod(launcher_script, os.stat(launcher_script).st_mode | 0o111)

    home = Path.home()
    desktop = home / "Desktop"
    if desktop.is_dir():
        destination = desktop / "V-ACT Web.desktop"
    else:
        destination = home / ".local" / "share" / "applications" / "vact-web.desktop"
    destination.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "[Desktop Entry]",
        "Type=Application",
        "Name=V-ACT Web",
        "Comment=V-ACT Web — Máy chủ & Đồng bộ Cloud",
        "Exec=/bin/sh " + _exec_double_quoted(str(launcher_script)),
        "Path=" + _desktop_field(app_root),
        "Terminal=false",
        "Categories=Education;",
        "StartupNotify=true",
    ]
    icon = app_root / "vact-web" / "static" / "vact-logo-1024.png"
    if icon.is_file():
        fields.append("Icon=" + _desktop_field(icon))
    rendered = "\n".join(fields) + "\n"

    tmp = destination.with_name(destination.name + ".tmp")
    tmp.write_text(rendered, encoding="utf-8", newline="\n")
    os.replace(tmp, destination)
    os.chmod(destination, os.stat(destination).st_mode | 0o111)
    return destination


def _resolve_launcher_source(source_root: Path, name: str) -> Path:
    """Prefer the canonical launcher name; accept one renamed Linux sibling.

    Users sometimes rename the downloaded files (for example to names with
    spaces). The installed copy still uses the canonical name because the
    desktop shortcut and shell entrypoint depend on it.
    """
    source = source_root / name
    if source.is_file():
        return source
    suffix = Path(name).suffix
    try:
        candidates = sorted(
            candidate
            for candidate in source_root.iterdir()
            if candidate.is_file()
            and candidate.suffix == suffix
            and "launcher" in candidate.name.lower()
            and "linux" in candidate.name.lower()
        )
    except OSError:
        return source
    return candidates[0] if len(candidates) == 1 else source


def _copy_launcher_files(launcher_dir: Path, app_root: Path, cancel_event: threading.Event | None) -> None:
    source_root = Path(launcher_dir)
    destination_root = Path(app_root)
    destination_root_resolved = destination_root.resolve(strict=False)
    if destination_root.is_symlink():
        raise ValueError("Destination launcher directory symlinks are not allowed")

    for name in ("VACT_Launcher_Linux.sh", "VACT_Launcher_Linux.py"):
        _check_cancelled(cancel_event)
        source = _resolve_launcher_source(source_root, name)
        destination = destination_root / name

        # Reject symlinks before _is_same_file/os.chmod can touch a target outside app_root.
        if source.is_symlink():
            raise ValueError("Source launcher symlinks are not allowed")
        if not source.is_file():
            raise FileNotFoundError(f"Required launcher source is missing or not a regular file: {name}")
        if destination.is_symlink():
            raise ValueError("Destination launcher symlinks are not allowed")
        _check_destination(destination, destination_root_resolved)

        if _is_same_file(source, destination):
            if name.endswith(".sh"):
                os.chmod(destination, os.stat(destination).st_mode | 0o111)
            _check_cancelled(cancel_event)
            continue

        try:
            shutil.copy2(source, destination)
        except shutil.SameFileError:
            if not _is_same_file(source, destination):
                raise
        if name.endswith(".sh"):
            os.chmod(destination, os.stat(destination).st_mode | 0o111)
        _check_cancelled(cancel_event)

    for name in ("VACT_Launcher_Linux.sh", "VACT_Launcher_Linux.py"):
        output = destination_root / name
        if output.is_symlink() or not output.is_file():
            raise RuntimeError(f"Launcher output was not installed: {name}")
        _check_destination(output, destination_root_resolved)
    shell_output = destination_root / "VACT_Launcher_Linux.sh"
    os.chmod(shell_output, os.stat(shell_output).st_mode | 0o111)
    if not os.access(shell_output, os.X_OK):
        raise RuntimeError("VACT_Launcher_Linux.sh is not executable")
    _check_cancelled(cancel_event)


def _install_python_requirements(
    venv_python: Path,
    web_dir: Path,
    app_root: Path,
    cancel_event: threading.Event | None = None,
) -> ProcessResult:
    """Install requirements, bootstrapping pip first if the venv lacks it.

    ``python-build-standalone`` runtimes can create venvs without pip, so try
    ``ensurepip`` and finally seed pip with ``uv`` before giving up.
    """
    env = os.environ.copy()
    probe = _run_process([os.fspath(venv_python), "-m", "pip", "--version"], web_dir, env, cancel_event)
    if probe.returncode != 0:
        _check_cancelled(cancel_event)
        ensurepip = _run_process([os.fspath(venv_python), "-m", "ensurepip", "--upgrade"], web_dir, env, cancel_event)
        if ensurepip.returncode != 0:
            _check_cancelled(cancel_event)
            portable_uv = Path(app_root) / "python" / "uv"
            uv_executable = portable_uv if portable_uv.is_file() and not portable_uv.is_symlink() else shutil.which("uv")
            if uv_executable is None:
                raise RuntimeError(
                    "venv Python has no pip and it could not be bootstrapped (ensurepip/uv unavailable)"
                )
            seeded = _run_process(
                [os.fspath(uv_executable), "pip", "install", "--python", os.fspath(venv_python), "pip"],
                web_dir,
                env,
                cancel_event,
            )
            if seeded.returncode != 0:
                raise RuntimeError("venv Python has no pip and uv could not install it")
    _check_cancelled(cancel_event)
    return _run_process(
        [os.fspath(venv_python), "-m", "pip", "install", "-r", "requirements.txt"],
        web_dir,
        env,
        cancel_event,
    )


def install_from_downloaded(
    repo_zip: Path,
    rclone_zip: Path,
    app_root: Path,
    launcher_dir: Path,
    cancel_event: threading.Event | None = None,
    progress: Callable[[int], None] | None = None,
    status: Callable[[str], None] | None = None,
) -> None:
    repo_zip = Path(repo_zip)
    rclone_zip = Path(rclone_zip)
    app_root = Path(app_root)
    launcher_dir = Path(launcher_dir)
    temporary_roots: list[Path] = []

    try:
        _check_cancelled(cancel_event)
        app_root.mkdir(parents=True, exist_ok=True)
        app_root = app_root.resolve(strict=False)
        launcher_dir = launcher_dir.resolve(strict=False)
        _check_cancelled(cancel_event)
        _progress(progress, 95)
        _status(status, "Đang giải nén và cài đặt…")

        repo_extract = Path(tempfile.mkdtemp(prefix=".vact-setup-repo-", dir=app_root))
        temporary_roots.append(repo_extract)
        _check_cancelled(cancel_event)
        safe_extract_zip(repo_zip, repo_extract)
        _check_cancelled(cancel_event)

        src_web = find_repo_web(repo_extract)
        _check_cancelled(cancel_event)
        web_dir = app_root / "vact-web"
        copy_folder_clean(src_web, web_dir, COPY_EXCLUDES)
        _check_cancelled(cancel_event)

        requirements = web_dir / "requirements.txt"
        if not requirements.is_file():
            raise RuntimeError("repo thiếu requirements.txt; không chạy pip.")
        _check_cancelled(cancel_event)

        python_progress = None if progress is None else _scoped_progress(progress, 95, 4)
        portable_python = ensure_portable_python(app_root, cancel_event=cancel_event, progress=python_progress, status=status)
        _check_cancelled(cancel_event)

        venv_python = _ensure_app_venv(app_root, portable_python, cancel_event)
        _check_cancelled(cancel_event)

        pip_result = _install_python_requirements(venv_python, web_dir, app_root, cancel_event)
        _check_cancelled(cancel_event)
        if pip_result.returncode != 0:
            output = _scrub("\n".join((pip_result.stdout, pip_result.stderr)).strip())
            message = _scrub(
                "pip install -r requirements.txt failed"
                + (f" (exit {pip_result.returncode})" if pip_result.returncode else "")
                + (":\n" + output if output else "")
            )
            _status(status, "pip install failed; installation incomplete. " + output)
            raise RuntimeError(message)
        _check_cancelled(cancel_event)

        rclone_dir = app_root / "rclone"
        if rclone_dir.is_symlink():
            raise ValueError("Destination rclone directory symlinks are not allowed")
        rclone_dir.mkdir(parents=True, exist_ok=True)
        _check_cancelled(cancel_event)
        rclone_extract = Path(tempfile.mkdtemp(prefix=".vact-setup-rclone-", dir=app_root))
        temporary_roots.append(rclone_extract)
        safe_extract_zip(rclone_zip, rclone_extract)
        _check_cancelled(cancel_event)

        rclone_source = next(
            (candidate for candidate in rclone_extract.rglob("rclone") if candidate.is_file() and not candidate.is_symlink()),
            None,
        )
        if rclone_source is None:
            raise RuntimeError("Không tìm thấy rclone trong gói tải về.")
        _check_cancelled(cancel_event)
        rclone_exe = rclone_dir / "rclone"
        if rclone_exe.is_symlink():
            raise ValueError("Destination rclone symlinks are not allowed")
        shutil.copy2(rclone_source, rclone_exe)
        _check_cancelled(cancel_event)
        os.chmod(rclone_exe, os.stat(rclone_exe).st_mode | 0o111)
        _check_cancelled(cancel_event)

        _copy_launcher_files(launcher_dir, app_root, cancel_event)
        _check_cancelled(cancel_event)
        shortcut_path = create_desktop_shortcut(app_root)
        _check_cancelled(cancel_event)
        if shortcut_path.is_symlink() or not shortcut_path.is_file():
            raise RuntimeError("Desktop shortcut was not created")
        for launcher_name in ("VACT_Launcher_Linux.sh", "VACT_Launcher_Linux.py"):
            launcher_output = app_root / launcher_name
            if launcher_output.is_symlink() or not launcher_output.is_file():
                raise RuntimeError(f"Launcher output was not installed: {launcher_name}")
        if not os.access(app_root / "VACT_Launcher_Linux.sh", os.X_OK):
            raise RuntimeError("VACT_Launcher_Linux.sh is not executable")
        _check_cancelled(cancel_event)
        _progress(progress, 100)
        _check_cancelled(cancel_event)
        _check_cancelled(cancel_event)
        _status(status, "Cài đặt hoàn tất! Đã tạo shortcut 'V-ACT Web'.")
        _check_cancelled(cancel_event)
    except OperationCancelled:
        _status(status, "Đã ngắt quá trình. Cài đặt chưa hoàn tất.")
        raise
    except Exception as exc:
        _status(status, "Cài đặt chưa hoàn tất: " + _scrub(exc))
        raise RuntimeError(_scrub(exc)) from None
    finally:
        for temporary_root in temporary_roots:
            _remove_tree_quietly(temporary_root)


def main() -> None:
    """Build the Tk GUI and enter the main loop; importing has no side effects."""
    if tk is None:
        raise RuntimeError("Tkinter is not available; install python3-tk (or distro tk/tcl) first.")
    paths = _default_paths()
    root = tk.Tk()
    try:
        root.geometry("640x800")
        root.minsize(520, 560)
        root.configure(background=Launcher.COLORS["bg"])
    except Exception:
        pass
    launcher = Launcher(
        root=root,
        app_root=paths.app_root,
        paths=paths,
        script_dir=Path(__file__).resolve().parent,
        storage_mode=load_storage_mode(paths.storage_mode_file),
    )
    launcher.build_ui()
    try:
        root.title("V-ACT Portable Launcher")
    except Exception:
        pass
    try:
        root.protocol("WM_DELETE_WINDOW", launcher.on_close)
    except Exception:
        pass
    try:
        launcher._refresh_addresses(False)
    except Exception:
        pass
    launcher.refresh_ui()
    root.mainloop()
    return None


if __name__ == "__main__":
    main()
