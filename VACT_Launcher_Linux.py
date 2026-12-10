import base64
import json
import os
import re
import secrets
import shutil
import signal
import sqlite3
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence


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
        "VACT_Launcher.bat",
        "Chay_VACT.bat",
        "VACT_Launcher_Linux.sh",
        "VACT_Launcher_Linux.py",
        "VACT-Portable",
        "graphify-out",
        "rclone.conf",
        "oauth_client.json",
        "storage_mode.txt",
        "vact_server.log",
    }
)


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


def _report(status: Callable[[str], None] | None, message: str) -> None:
    if status is None:
        return
    try:
        status(scrub_diagnostic(message, max_chars=DIAGNOSTIC_LIMIT))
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


def _kill_process_tree(proc: subprocess.Popen) -> None:
    terminate_process_tree = globals().get("terminate_process_tree")
    if callable(terminate_process_tree):
        try:
            terminate_process_tree(proc)
            return
        except Exception:
            pass

    try:
        killpg = getattr(os, "killpg", None)
        if killpg is None:
            raise OSError
        pid = getattr(proc, "pid", None)
        if pid is None:
            raise OSError
        killpg(pid, _SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _bounded_wait(proc: subprocess.Popen) -> None:
    try:
        proc.wait(timeout=_PROCESS_KILL_WAIT)
        return
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=_PROCESS_KILL_WAIT)
    except Exception:
        pass


def _wait_for_process(
    proc: subprocess.Popen,
    cancel_event: threading.Event | None,
    timeout: float | None,
) -> int:
    started = time.monotonic()
    deadline = None if timeout is None else started + max(0.0, float(timeout))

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


def main() -> None:
    # GUI construction is intentionally deferred; importing this module has no side effects.
    return None


if __name__ == "__main__":
    main()
