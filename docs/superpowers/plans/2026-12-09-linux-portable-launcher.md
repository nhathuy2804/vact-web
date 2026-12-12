# Linux Portable Launcher Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `subagent-driven-development` (recommended) or `executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a full-feature, self-contained Linux portable launcher for V-ACT on Linux `amd64` + `arm64`, preserving `VACT_Launcher.bat` unchanged.

**Architecture:** Add `VACT_Launcher_Linux.sh` + `VACT_Launcher_Linux.py`. A shell bootstrap finds Python 3.12 or provisions portable `uv` + `python-build-standalone`; a Python/Tkinter launcher manages repo/Rclone/Python installation, `.env`, cloud OAuth, SQLite + Rclone synchronization, Uvicorn lifecycle, cancellation, and cloud push on stop/close. Existing app/database/cloud layouts remain unchanged.

**Tech Stack:** Linux POSIX shell; Python 3.12 standard library; Tkinter/ttk; FastAPI + Uvicorn app; SQLite; Rclone; `uv` + `python-build-standalone`; `unittest`; Linux process groups; `.desktop`.

**Spec:** `docs/superpowers/specs/2026-12-09-linux-portable-launcher-design.md`

## Global Constraints

- Keep `VACT_Launcher.bat` unchanged; add only Linux launcher files, tests, generated-artifact ignores, docs; no changes to `app.py`, web routes, templates, database schema, cloud `VACT-Data` layout, or Windows data.
- Linux `amd64` maps to Rclone `linux-amd64`; `arm64` maps to Rclone `linux-arm64`; other architectures fail clearly. No 32-bit or ARMv7.
- **Require a Python 3.12.x runtime, not necessarily system Python.** Runtime order: `python3.12`; `python3` only Python 3.12; `uv` + downloaded `python-build-standalone` CPython 3.12; portable `app_root/python/uv`; auto-download `uv`. No Python 3.14, Python 3.11, Python 3.13, or unrelated minor versions. `.python-version` pins patch 3.12.8; any 3.12 patch accepted.
- `app_root=VACT-Portable` unless launcher is already inside app root. `web_dir=app_root/vact-web`; `python_root=app_root/python`; `embedded_python_dir=app_root/python/standalone`; `portable_uv=app_root/python/uv`; `venv_dir=app_root/venv`; `python_exe=venv_dir/bin/python`; `rclone_dir=app_root/rclone`; `rclone_exe=rclone_dir/rclone`; `rclone_conf=rclone_dir/rclone.conf`; `oauth_client_file=rclone_dir/oauth_client.json`; `env_file=web_dir/.env`; `db_file=web_dir/vact.db`; `log_file=app_root/vact_server.log`; `storage_mode_file=app_root/storage_mode.txt`.
- **Existing `1. Tải Python, Web & Rclone` button must provide embedded/portable Python inside app root.** No separate repo button. Source `python-3.14.10-embed-amd64` Windows package must not be copied or run. No system-package installation, `sudo`, `apt`, replacement of system `python3`, `shell=True`, `eval`, hard-coded `/tmp`, Windows `.exe`, WinForms, PowerShell, `.lnk`, `taskkill.exe`.
- First installation needs network; `curl`/`wget` may bootstrap `uv`; shared Tk/Tcl + `xdg-open` + display + `python3-tk`/distro `tk`+`tcl` remain optional OS prerequisites. No automatic provisioning of X11/Wayland/Tk/Tcl system libraries or browser packages. Fully OS-portable no-shared-library packaging is out of scope.
- Download `https://github.com/nhathuy2804/vact-web/archive/refs/heads/main.zip`. Find `vact-web`, `giao diện mới/vact-web`, repo root; locate `app.py`. Source Python/Rclone Windows packages excluded. Copy recursively excluding `venv`, `.venv`, `.env`, `vact.db`, `__pycache__`, `.git`, `python`, `rclone`, `VACT_Launcher.bat`, `Chay_VACT.bat`, `VACT_Launcher_Linux.sh`, `VACT_Launcher_Linux.py`, `VACT-Portable`, `graphify-out`, plus original `vact.db.pull`, `vact.db.prev`, `vact.db-wal`, `vact.db-shm`, and unrelated data preservation; never overwrite `.env`, `vact.db`, `vact.db.prev`, `vact.db.pull`, `vact.db-wal`, `vact.db-shm`, `rclone.conf`, `oauth_client.json`, `storage_mode.txt`, logs. Preserve executable bits; server should be stopped before repo update.
- Four modes `local`, `dropbox`, `onedrive`, `gdrive`; labels from original; default `dropbox`; invalid saved value falls back `dropbox`; persist `storage_mode.txt`. Cloud folder `VACT-Data`; cloud DB `vact.db`. Local `1. Tải Python, Web & Rclone`, `1. Cập nhật / Tải lại từ Repo`, `1. Tải repo`, `1. Cập nhật repo`, `1. Tải lại repo` map to existing install action; repo-only button names do not imply skipping Python.
- Dropbox remote `vactcloud`, type `dropbox`, `config create vactcloud dropbox config_is_local=true`. OneDrive remote `vactcloud`, type `onedrive`, `config create vactcloud onedrive config_is_local=true`. Google Drive remote `gdrive`, type `drive`, `config create gdrive drive scope=drive.file config_is_local=true`, optional `client_id=...`, `client_secret=...`; blank both uses Rclone defaults; require both if either; trim; allowed `[A-Za-z0-9._-]+`; saved `oauth_client.json` `client_id`,`client_secret`, mode `0o600`; read saved; fallback read `gdrive` `client_id`,`client_secret`; clear saved when blank; remove existing remote only when existing type differs. Google Drive only `drive.file`; no expanded permissions.
- `test_drive_ready` requires mode != local + rclone + conf + matching `[remote] type`. `test_cloud_connection` runs `rclone lsd remote: --max-depth 1`. Remote path `remote:VACT-Data/vact.db`; legacy `remote:vact.db`. `lsjson --stat`. `copyto`. `os.replace`, not copy-over.
- `.env`: read existing `.env`, else `.env.example`; preserve unrelated keys + values + comments + `ADMIN_USERNAME=admin`; replace `SECRET_KEY`, `SITE_PASSWORD`, `ADMIN_PASSWORD`, `DATABASE_URL` once; `SECRET_KEY` freshly random; `SITE_PASSWORD` + `ADMIN_PASSWORD` min 5; `DATABASE_URL=sqlite:///./vact.db`; `SITE_PASSWORD`/`ADMIN_PASSWORD` not trimmed; UTF-8 no BOM; no secret output. `.env` only editable/setup while server stopped. Password change regenerates `SECRET_KEY`.
- `PRAGMA wal_checkpoint(TRUNCATE)`, timeout 10; `sqlite_checkpoint` returns false on absent/error; check SQLite `(busy, log_frames, checkpointed_frames)`, `busy != 0`, and checkpointed < log when nonnegative. `.pull`, `.prev`, `-wal`, `-shm`, `.db-wal` in spec references are names inside original paths; actual suffixes append to full `vact.db`: `vact.db.pull`, `vact.db.prev`, `vact.db-wal`, `vact.db-shm`. No `.wal`.
- **Pull ordered contract:** cancel check; checkpoint current local DB if exists, abort replacement if checkpoint false; cancel; `tmp_db = Path(str(db_file) + '.pull')`; `backup_db = Path(str(db_file) + '.prev')`; remove stale `.pull`; `rclone copyto remote_source tmp_db`; verify Rclone success + `tmp_db` exists + non-empty; cancel; if local exists `shutil.copy2(db_file, backup_db)`, replace old `backup_db`, abort if backup fails; cancel; remove `Path(str(db_file) + '-wal')`,`Path(str(db_file) + '-shm')`, abort if required cleanup fails; cancel; `os.replace(tmp_db, db_file)`. No checkpoint after pull. Current local DB + WAL/SHM retained on checkpoint/pull failure; current DB not intentionally removed; `.prev` retained if existed; `.prev` not proof if copy failed; `.pull` incomplete removed where safe; no automatic `.prev` restore. Cancellation after `os.replace` honestly reports completed replacement. On any pull failure cloud start proceeds local as original unless cancellation/stop.
- **Remote check:** `test_remote_file_present` returns `Exists`, `IsError`, `ExitCode`, `Detail`, `Path`. `ExitCode 0 + non-dir` exists; `3`,`4`,`not found`,`does not exist`,`doesn't exist` absent not error unless detail proves other error; invalid JSON/output + nonzero + other output error. `test_drive_data_present` checks primary then legacy only when primary not `IsError`. No remote + `IsError=false`: choose create/use local or stop. `IsError=true`: choose local or stop. Existing `.Exists` + pull failed: start local. `.Exists` pull source `.Path`; status remote source. No remote + continue status create/use local.
- **Button-level cloud start:** env + `.env` + `drive_ready`; cloud mode + !`drive_ready` inside `start_web`: yes local-only / no cancel; `!drive_ready` doesn't call `test_drive_data_present`; `drive_ready` + absent/remote-check-error asks original local-only/stop; `storage_mode` unchanged. `start_web` permits local-only but button disabled when cloud not ready. Cloud start pull only `if test_drive_ready`. Local-only rechecks `drive_ready` at stop as original.
- **Cloud stop/close:** caller `server_was_running = server_proc is not None and server_proc.poll() is None`. Stop button only when server + !is_busy. Stop called when server shutdown requested. If `server_was_running`, stop safely. Cloud upload requires `drive_ready` + `db_file` exists. Does not require cloud pull + local `.prev`, + cloud mode at start, + storage mode `!= local` because `drive_ready` already checks; `storage_mode=local` no cloud. `checkpoint_ok`, `wal_left`, `rc`. `checkpoint_ok=false` + `wal_left=false` + `rc=0` priority: `rc` error first, `wal_left` second, `checkpoint_ok=false` third, success last. `checkpoint` called before upload; WAL checkpoint failure doesn't undo server stop; upload still follows original; result not called success. When called with `server_was_running`, stop resets progress + status + address + UI; no-server no-op; reset on cloud failures. Kill/checkpoint/upload exceptions don't prevent UI reset; kill exception doesn't block checkpoint + upload. Local stop no upload. DB absent no checkpoint + upload.
- **Cancellation:** `cancel_requested` `threading.Event`. `stop_current_operation`: cancel current op; close active HTTP; terminate active `Popen` process group + kill; kill `oauth_proc`; stop server startup if server startup current; `oauth_proc=None`; stop timer; reset progress `0`, `is_busy=false`, status `Đã ngắt quá trình.` unless closing. Checks before/after every await + hard-to-undo step. Current cancelled op never reaches later upload/extract/install/start/replace/push/open-browser. Cancel repo + Rclone + OAuth + active child + server startup. No later stage after cancel. Do not reset `cancel_requested` for unrelated server stop/close. **Stop/close cloud push is separate server shutdown**, called when server running; it doesn't inherit cancellation from unrelated cancelled op; `shutdown_requested` flag only makes close/stop idempotent. Completed `.env`/copy/checkpoint/cloud upload/OAuth actions cannot roll back. **Cancel active operation + server running + cloud + DB on close:** cancel current op then checkpoint + push because server shutdown sync still applies. Operation token prevents stale workers changing newer state.
- **Process lifecycle:** `Popen` list argv + `start_new_session=True`, no shell; workdir; hidden; `SIGTERM` process group then `SIGKILL`, bounded wait; fallback `proc.kill`; no kill after PID reused; log `vact_server.log`, open `w`, flushed scrubbed output; bounded scrubbed log tail; full scrubbed error + path. Server command `[python_exe, "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]`, `cwd=web_dir`. `wait_server_ready(timeout=60)`, `test_server_responding` timeout `1.2`, `ReadWriteTimeout` equivalent, no proxy, no redirects, accept `HTTPError` + any HTTP response. States `cancelled`,`stopped`,`exited`,`ready`,`timeout`. Cancel event checked. `server_proc=None` on stopped/exited/cancelled. Progress `100` only ready; cancel `0`. Open browser `http://127.0.0.1:8000` only after ready + not cancelled. LAN uses `127.0.0.1`, UDP `8.8.8.8`, filter `127.*`,`169.254.*`, filter virtual + duplicate; `http://<LAN-IP>:8000`. `xdg-open`.
- **GUI:** title `V-ACT Portable Launcher`; existing Vietnamese labels + original buttons + card `Thiết lập lần đầu`; storage chips; statuses `Môi trường`, `Nơi lưu dữ liệu`, `Mật khẩu Web`; `LOCAL`,`LAN`; `Bật Web`,`Bật Web (Local)`,`Bật Web & Kéo dữ liệu`,`Tắt Web`,`Tắt Web & Lưu lên Cloud`,`Mở Web`,`Ngắt (Esc)`; Local `Nạp vact.db vào local`, cloud `Đẩy vact.db lên Cloud`; `1. Tải Python, Web & Rclone`,`1. Cập nhật / Tải lại từ Repo`,`1. Tải Python, Web & Rclone`,`2. Đăng nhập Cloud`,`2. Đăng nhập Cloud (không cần)`,`2. Đổi tài khoản / Đăng nhập lại`,`2. Đăng nhập <Storage>`,`3. Đặt mật khẩu Web (.env)`,`3. Đổi mật khẩu Web (.env)`. Password + Google + remote-data dialogs as spec. Password fields masked; min5; cancel no-op. Google cancel no-op. One operation; `is_busy`. `Escape` only cancels when busy. `refresh_ui` original disabled/enabled matrix. No secret fields echoed. All Tk calls on main thread; workers use `root.after` + queue. Buttons disabled matching original.
- **Manual local import:** `.db` + all; reject missing; source=dest shortcut incl lexical alias; `.resolve()` comparison; create web dir; destination `.db`; original source in `~/Documents`, all `.db` + `*`; confirm overwrite; `shutil.copy2`; no unrelated removal; no automatic `.prev`; cancellation; `is_busy`. If server running disabled; must not replace DB under server. No SQLite checkpoint claim for source; destination existing confirmation. Failure scrubbed. 
- **Manual cloud upload:** `.db` + all; source in web dir if exists else `~/Documents`; reject missing; confirm remote `VACT-Data/vact.db` overwrite + `VACT-Data` creation; `rclone copyto`; verify remote non-directory; no checkpoint source claim; no automatic `.prev`; cancellation; scrubbed + bounded `Detail`; `is_busy`.
- **Desktop:** `.desktop`, `Type=Application`, `Name=V-ACT Web`, `Comment=V-ACT Web — Máy chủ & Đồng bộ Cloud`, `Exec=/bin/sh "<app_root>/VACT_Launcher_Linux.sh"`, `Path=<app_root>`, `Terminal=false`, `Categories=Education;`, `StartupNotify=true`, optional `Icon=<app_root>/vact-web/static/vact-logo-1024.png`; escape spaces/Unicode per `.desktop` syntax; `chmod +x`; destination `~/Desktop/V-ACT Web.desktop` if `~/Desktop` exists else `~/.local/share/applications/vact-web.desktop`; no `.lnk`. Copy `.sh`,`.py` into app root; source inside destination no `SameFileError`; executable shell. Secrets not in shortcut. No `xdg-desktop-icon`.
- **Diagnostics scrub:** before truncation redact known `.env` secrets; `SITE_PASSWORD`, `ADMIN_PASSWORD`, `SECRET_KEY`, `client_secret`, `access_token`, `refresh_token`, `id_token`, `token`, `client_id`, `client_secret`, `authorization`, `password`, `secret`, `key`, `private_key`, `credential`, `cookie`, `session`, `api_key`, `service_account_credentials`, `shared_key`, `sas_url`, etc; plain + JSON escaped + `key=value` + `key:value` + `"key":"value"` + Bearer/Basic + URL userinfo + sensitive query. Preserve safe names + paths; `[REDACTED]`. Apply Rclone output/errors, `rclone config`, OAuth output/errors, server log output/tail, pip output, exception/status/log output, test output. No raw fallback. No `.env` prints. Secret key `CLIENT_SECRET` vs `client_secret`, `CLIENT_ID`, `SECRET_KEY`, `SITE_PASSWORD`, `ADMIN_PASSWORD`. Google Client Secret not printed in diagnostics; `.env` not read into status. Shell preflight prints no secrets.
- **Repo excludes:** name-based excludes match original; repo copy does not follow symlinks outside source; safe zip rejects absolute paths, `..`, links escaping root; temp under `tempfile`; app root + paths spaces + non-ASCII. No current-directory assumptions. No `.git` writes.
- **Testing:** TDD required. New tests + complete suite. Existing repo test convention `unittest`. No test touches real home/cloud/VACT-Portable/`.env`/`vact.db`; temp + fakes + injected cancellation. Tests match numbered contracts in spec §7; shell `sh -n`, Python compile, shellcheck if present, Tk only when display; Linux manual test no claims from Windows. Secrets not in output. No secrets in committed docs.
- **Review Focus:** 1. `vact.db`, `vact.db.prev`, `vact.db.pull`, `vact.db-wal`, `vact.db-shm`, `.env`, `rclone.conf`, `oauth_client.json`, `storage_mode.txt`, portable Python + repo files preserved across update/error; hard-to-undo DB replacement requires checkpoint + `.prev`, cloud/local overwrite confirmation. 2. Cancel at checkpoint/download/extract/pip/OAuth/pull/backup/WAL cleanup/replace/upload; no later stage; cancelled operation token; closing + server + cloud + already-cancelled; no hang; no double stop/push. 3. Diagnostic secrets + output truncation ordering; `.env` secrets, passwords, OAuth/Rclone keys, URLs, escaped JSON, multiline; no raw error; server output. 4. Cloud checkpoint/WAL/remote checks + `.prev` restoration not automatic + `.pull` invalid/empty + WAL checkpoint return + legacy remote + checkpoint-before-pull + stop checkpoint + WAL left + upload + push verify; local DB safe on checkpoint/backup/pull/replace failure. 5. Original features inventory vs Linux checklist; any feature cannot be implemented faithfully stop and ask; no silent non-goal additions; no claim Linux runtime tested on Windows; Windows launcher unchanged.

---

### Task 1: Portable layout, storage, `.env`, diagnostic safety, shell entrypoint

**Files:**
- Create: `VACT_Launcher_Linux.sh`
- Create: `VACT_Launcher_Linux.py`
- Create: `test_vact_launcher_linux.py`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: `Path`, `os`, `re`, `secrets`, `shutil`, `json`, `base64`, `threading`, `sys`.
- Produces: `Paths`, `StorageProfile`, `resolve_app_root(script_dir: Path) -> Path`, `storage_profiles() -> tuple[StorageProfile, ...]`, `get_storage_profile(mode: str) -> StorageProfile`, `get_storage_label(mode: str) -> str`, `get_rclone_remote_name(mode: str) -> str`, `load_storage_mode(mode_file: Path) -> str`, `save_storage_mode(mode_file: Path, mode: str) -> None`, `get_python_exe(paths: Paths | None = None) -> Path | None`, `set_env_file(env_file: Path, example_file: Path, site_password: str, admin_password: str) -> None`, `scrub_diagnostic(text: object, extra_secrets: Iterable[str] = (), max_chars: int | None = None) -> str`, `cloud_remote_path(filename: str, mode: str) -> str`, `CLOUD_FOLDER_NAME`, `MANAGED_ENV_KEYS`, `COPY_EXCLUDES`, `OperationCancelled`, `main()`.
- Shell invokes verified Python 3.12 / portable `uv`, passing script dir + args.

- [ ] **Step 1: Write failing tests** for exactly four profiles + labels/remotes/types, invalid/missing mode, cloud paths; app root in repo/app/VACT-Portable + spaces/Unicode; no nested VACT-Portable; `.env` managed replacement + unrelated preservation + generated secret + correct `DATABASE_URL` + no partial write on invalid password; min5 + no trim; `.env` vs example precedence; `ADMIN_USERNAME=admin`; secret scrub known + regex + escaped + truncation + safe paths + no raw fallback; `.gitignore` generated `VACT-Portable/`.
- [ ] **Step 2: Run test to verify it fails** — `python -m unittest test_vact_launcher_linux -v`; expected `ModuleNotFoundError: No module named 'VACT_Launcher_Linux'`.
- [ ] **Step 3: Implement minimal** `Paths`, pure functions, `.env` update, `scrub_diagnostic`, module `main` skeleton; `VACT_Launcher_Linux.sh`; `.gitignore`. Keep GUI construction in explicit `main`, not import.
- [ ] **Step 4: Run test to verify it passes** — same command.
- [ ] **Step 5: Commit** `feat: add linux launcher foundation`.

### Task 2: Rclone argv, remote discovery, remote checks, cloud readiness

**Files:**
- Modify: `VACT_Launcher_Linux.py`
- Modify: `test_vact_launcher_linux.py`

**Interfaces:**
- Consumes: Task 1 `Paths`, `get_rclone_remote_name`, `cloud_remote_path`, `scrub_diagnostic`, `OperationCancelled`.
- Produces: `ProcessResult(returncode: int, stdout: str, stderr: str)`, `RemoteFileStatus(exists: bool, is_error: bool, exit_code: int, detail: str, path: str)`, `rclone_argv(rclone_exe: Path, rclone_conf: Path, args: Sequence[str]) -> list[str]`, `run_rclone_capture(rclone_exe: Path, rclone_conf: Path, workdir: Path, args: Sequence[str], cancel_event: threading.Event | None = None, timeout: float | None = None) -> ProcessResult`, `run_rclone_sync(rclone_exe: Path, rclone_conf: Path, workdir: Path, args: Sequence[str], cancel_event=None, timeout=None) -> int`, `get_config_remote_type(rclone_conf: Path, remote: str) -> str`, `test_drive_ready(mode: str, rclone_exe: Path, rclone_conf: Path) -> bool`, `test_remote_file_present(rclone_exe: Path, rclone_conf: Path, workdir: Path, remote_path: str, cancel_event=None) -> RemoteFileStatus`, `test_drive_data_present(mode, rclone_exe, rclone_conf, workdir, cancel_event=None) -> RemoteFileStatus`, `test_cloud_connection(mode, rclone_exe, rclone_conf, workdir, cancel_event=None) -> RemoteFileStatus`.
- `test_drive_data_present` return type uses `RemoteFileStatus`; absent uses `exists=false,is_error=false`; error `exists=false,is_error=true`; legacy `.Path` points `remote:vact.db`; `.Detail` says legacy source when legacy exists.

- [ ] **Step 1: Write failing tests** for safe list argv incl spaces/Unicode/metacharacters/quotes; global `--config` order; no embedded shell quotes; copyto/lsjson/lsd; `rclone_conf`; `workdir`; remote type INI; `remote:VACT-Data/vact.db`; legacy `remote:vact.db`; remote name `vactcloud`,`gdrive`; type `dropbox`,`onedrive`,`drive`; mode local; conf/rclone absent; type match/mismatch; `lsjson` `IsDir`; invalid JSON; exit 0/3/4; `not found`,`does not exist`,`doesn't exist`; other `Detail`; cancel; diagnostic scrub + truncation; `Popen` shell not used; process output reading no pipe deadlock; `RcloneResult` original maps `ExitCode`,`StdOut`,`StdErr` conceptually.
- [ ] **Step 2: Run test to verify it fails** `python -m unittest test_vact_launcher_linux.RcloneTests -v`.
- [ ] **Step 3: Implement** `rclone_argv`; `subprocess.Popen` + temporary output; cancel event termination uses Task 6 `terminate_process_tree` if available else process-group kill; no `shell=True`. Use `communicate`, bounded output, scrubbed. `run_rclone_sync` returns code. `test_remote_file_present` uses `lsjson --stat`.
- [ ] **Step 4: Run test to verify it passes** same test.
- [ ] **Step 5: Commit** `feat: inspect cloud remote with rclone`.

### Task 3: SQLite checkpoint + pull/replace + backup + WAL + cancellation

**Files:**
- Modify: `VACT_Launcher_Linux.py`
- Modify: `test_vact_launcher_linux.py`

**Interfaces:**
- Consumes: `run_rclone_sync`, `scrub_diagnostic`, `OperationCancelled`.
- Produces: `sqlite_checkpoint(db_path: Path) -> bool`, `remove_sqlite_wal_files(db_path: Path, fail_on_error: bool = False) -> None`, `wal_left(db_path: Path) -> bool`, `pull_cloud_db(db_file: Path, remote_source: str, remote_db: str, run_rclone: Callable[[Sequence[str]], int], cancel_event: threading.Event | None = None, status: Callable[[str], None] | None = None) -> bool`.
- `pull_cloud_db` raises `OperationCancelled`, returns `false` on protected checkpoint/pull/backup/cleanup/replacement failure; returns `true` only replacement success. `remote_db` not used for download; `remote_source` selected `.Path`. `run_rclone` receives `["copyto", remote_source, str(tmp_db)]`. `remote_db` recorded in caller; no hidden `rclone` calls inside helper.

- [ ] **Step 1: Write failing tests** implementing authoritative ordered contract in spec §Sync + tests 8–10:
  - valid + invalid + absent DB checkpoint; real SQLite + WAL; no DB corruption; `busy`,`log`,`checkpointed`; checkpoint error false.
  - fake Rclone writes non-empty remote; existing `.prev`; existing current; stale `.pull`; `.wal` not confuse; `vact.db-wal`,`vact.db-shm`; local replaced; `.prev` checkpointed current; `.pull` removed; no post-pull checkpoint.
  - checkpoint failure; pull failure; cancellation; Rclone nonzero; empty/missing `.pull`; `.prev` failure; `.prev` partial doesn't destroy current; WAL cleanup failure; `os.replace` failure verifies current; `.pull` cleanup; `.prev` retained; local-only + remote check handled caller; legacy source; `.db` suffix.
  - exact cancel checks before checkpoint, pull, after pull, backup, cleanup, replace; cancelled checkpoint/pull doesn't call later; `.pull` cleanup safe; local + WAL/SHM + `.prev` retained on failed checkpoint/pull; local `.prev` retained if it existed.
- [ ] **Step 2: Run test to verify it fails** `python -m unittest test_vact_launcher_linux.SqliteCloudPullTests -v`.
- [ ] **Step 3: Implement** SQLite checkpoint result checks; `os.replace`; `.prev`,`.pull`; `-wal`,`-shm`; backup `shutil.copy2`; `cancel_event`; `_check_cancelled`; scrubbed `status`.
- [ ] **Step 4: Run test to verify it passes** same test.
- [ ] **Step 5: Commit** `feat: protect sqlite during cloud pull`.

### Task 4: Portable Python + repo + Linux Rclone + shortcut installation

**Files:**
- Modify: `VACT_Launcher_Linux.sh`
- Modify: `VACT_Launcher_Linux.py`
- Modify: `test_vact_launcher_linux.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces: `REPO_ZIP_URL`, `RCLONE_FALLBACK_URL`, `RCLONE_FALLBACK_VERSION`, `find_repo_web(root: Path) -> Path`, `copy_folder_clean(src: Path, dst: Path, exclude_names: set[str] | frozenset[str]) -> None`, `safe_extract_zip(zip_path: Path, dest: Path) -> None`, `rclone_asset_name(arch: str | None = None) -> str`, `rclone_download_url() -> str`, `uv_asset_name(arch: str | None = None) -> str`, `uv_download_url() -> str`, `download_file(url: str, dest: Path, cancel_event=None, progress_cb=None, progress_base=0, progress_span=100) -> None`, `ensure_portable_python(app_root: Path, cancel_event=None, progress=None, status=None) -> Path`, `install_from_downloaded(repo_zip: Path, rclone_zip: Path, app_root: Path, launcher_dir: Path, cancel_event=None, progress=None, status=None) -> None`, `create_desktop_shortcut(app_root: Path) -> Path`.
- `progress(value:int)`, `status(message:str)`. `progress` bounds 0..100. `progress` original repo 0–70, Rclone 70–90, install 95, complete 100; portable Python allocation implemented inside repo 0–70 only after web copy + before app venv + pip; no invented new stage outside existing button. No extra public options.

- [ ] **Step 1: Write failing tests**:
  - repo discovery root + `vact-web` + `giao diện mới/vact-web` + `.` + `app.py`; no root error.
  - recursive copy; exclusions; preservation byte-identical `.env`,`vact.db`,`.prev`,`.pull`,WAL/SHM,`.git`,`python`,`rclone`,`venv`,`.venv`,`__pycache__`,`graphify-out`,`VACT-Portable`, original + Linux launcher names, `storage_mode`,`oauth`, logs,`rclone.conf`; existing files in update scope overwritten; no data loss.
  - `amd64`,`x86_64`,`arm64`,`aarch64`; `linux-amd64`,`linux-arm64`; asset exact `rclone-*-linux-*.zip`, no Windows; `RCLONE_FALLBACK_VERSION=v1.76.0`; fallback `rclone-v1.76.0-linux-amd64.zip` / `linux-arm64`; latest API matching `*linux-amd64.zip` / `*linux-arm64.zip`; `browser_download_url`; User-Agent `VACT-Launcher-Linux/1.0`; unsupported arch.
  - `uv-x86_64-unknown-linux-gnu.tar.gz` / `uv-aarch64-unknown-linux-gnu.tar.gz`; `uv` release URL; no `curl | sh`.
  - safe zip absolute/`..`/escaping links; symlink safe; chmod.
  - cancellation + chunk progress + `dest` partial removed; no extract/process launch after cancel.
  - `ensure_portable_python`: reuse verified Python3.12 + `venv` readiness as appropriate; find `python3.12`,`python3`,`uv`,`portable_uv`,`app_root/python`, no system requirement; auto-download `uv`; `uv python install 3.12`; `UV_PYTHON_INSTALL_DIR`,`UV_CACHE_DIR`,`UV_PYTHON_PREFERENCE`,`UV_PYTHON_INSTALL_DIR`; verify `sys.version_info[:2]==(3,12)`; embedded standalone; no Windows `python`; no `apt`; cancel.
  - `install_from_downloaded`: copy web + find repo + excludes; preserve data; `venv` + `venv/bin/python -m pip install -r requirements.txt`; app root + launcher copy + no `SameFileError`; `.env`,db,Rclone conf,oauth,portable Python,`storage_mode`; `pip` scrubbed + bounded; `pip` failure incomplete; `rclone` extract + `chmod` + preserve conf; shortcut; no claim complete before verify.
  - shortcut exact `.desktop`; escaping; `Exec`,`Path`,`Comment`,`Name`,`Type`,`Terminal`,`Categories`,`StartupNotify`,`Icon`; `~/Desktop` vs `~/.local/share/applications`; no secrets.
- [ ] **Step 2: Run test to verify it fails** `python -m unittest test_vact_launcher_linux.InstallTests -v`.
- [ ] **Step 3: Implement** `download_file`, `safe_extract_zip`, `copy_folder_clean`, `find_repo_web`, `ensure_portable_python`, `install_from_downloaded`, `create_desktop_shortcut`; run cancellable `Popen`; scrub + bound output. Shell sends `launcher_dir`, app root resolution independently but consistent. Shell auto `uv` bootstrap matching asset + safe `tar` extraction inside app root; checksum if available; `UV_*`; no `eval`,`sudo`,hardcoded `/tmp`. Shell prefers `python3.12`/Python3.12 + Tk; `uv run --python 3.12 --no-project`. No original Windows embedded Python.
- [ ] **Step 4: Run test to verify it passes** same test; `sh -n VACT_Launcher_Linux.sh` when `sh` exists.
- [ ] **Step 5: Commit** `feat: provision portable linux runtime`.

### Task 5: Cloud OAuth for Dropbox, OneDrive, Google Drive

**Files:**
- Modify: `VACT_Launcher_Linux.py`
- Modify: `test_vact_launcher_linux.py`

**Interfaces:**
- Consumes: Tasks 1,2,4 cancellation/process helpers; `call_ui` from Task 7 only if implemented; direct injected `confirm`, `show_client`, `open_url`, `show_message`.
- Produces: `CLIENT_ID_RE`, `get_saved_oauth_client() -> dict[str, str] | None`, `get_rclone_drive_client() -> dict[str, str] | None`, `save_oauth_client(client_id: str, client_secret: str) -> None`, `clear_saved_oauth_client() -> None`, `show_drive_client_dialog() -> dict[str, str] | None`, `start_cloud_login(mode: str) -> None`, `oauth_command(mode: str, remote: str, rclone_exe: Path, rclone_conf: Path, client_id: str = "", client_secret: str = "") -> list[str]`. `oauth_command` returns full argv; runtime paths passed from `Paths`, not mutable globals.
- Class `Launcher.start_cloud_login` sets `oauth_proc`, `oauth_mode`, `is_busy`, `cancel_requested`, progress. `stop_current_operation` kills. `oauth_client_file` + `rclone_conf` chmod `0o600`.
- Google prompt hooks passed in tests. `mode` captured at operation start; not read after awaits.

- [ ] **Step 1: Write failing tests** matching test 14 + cloud login tests 15:
  - Local rejected + says choose cloud; Dropbox + OneDrive + Google accepted.
  - Dropbox `rclone --config conf config create vactcloud dropbox config_is_local=true`.
  - OneDrive `rclone --config conf config create vactcloud onedrive config_is_local=true`.
  - Google `rclone --config conf config create gdrive drive scope=drive.file config_is_local=true`, optional `client_id=...`,`client_secret=...`, no embedded quotes; `scope` not `drive`; `drive.file`.
  - `config_is_local=true`; `workdir=rclone_dir`; `start_new_session=True`; no `shell=True`; output + error reading safe; `oauth` output + error + diagnostic bound + scrub; `oauth` `stdout`/`stderr`; `oauth_timer` equivalent.
  - Google saved + blank + both + partial + invalid `[A-Za-z0-9._-]+`; trim; cancel no-op; saved `oauth_client.json`; fallback `gdrive`; clear; `0o600`.
  - Google guide URL; open guide; cancel.
  - existing type match preserves token; existing type mismatch `config delete remote`; existing type read; no delete when blank + match.
  - Dropbox + OneDrive + Google + cancel injected `cancel_requested`; kill; `oauth_proc`; `is_busy`; progress; status; no stale `mode`.
  - `oauth` exit `0` + `drive_ready`; `test_cloud_connection`; OneDrive `drive_id and drive_type`; open `rclone config`; `config create` remote `vactcloud` type `onedrive`; remote name `vactcloud`,`gdrive`. Failure `Detail`, `ExitCode`, output `[-500:]`, scrub; retry; cancelled.
  - Google `client_secret` never in diagnostic; no raw `.env`.
- [ ] **Step 2: Run test to verify it fails** `python -m unittest test_vact_launcher_linux.CloudLoginTests -v`.
- [ ] **Step 3: Implement** OAuth process + profile; Linux `Popen`; temporary output; no pipe deadlock; kill group; remote type correction; Google client saved + secrets; status + progress. Tk dialog itself can be Task 7 if unavailable; pure `oauth_command`, saved client, process runner tested independently. No new dependency.
- [ ] **Step 4: Run test to verify it passes** same test.
- [ ] **Step 5: Commit** `feat: connect linux cloud storage`.

### Task 6: Uvicorn lifecycle + process tree + cloud push on stop

**Files:**
- Modify: `VACT_Launcher_Linux.py`
- Modify: `test_vact_launcher_linux.py`

**Interfaces:**
- Consumes: Tasks 1–5.
- Produces: `server_command(python_exe: Path) -> list[str]`, `spawn_server(python_exe: Path, web_dir: Path, log_file: Path, extra_secrets: Iterable[str] = ()) -> subprocess.Popen[str]`, `wait_server_ready(timeout_seconds=60, cancel_event=None, status=None, server_proc=None) -> str`, `test_server_responding(url="http://127.0.0.1:8000/", timeout=1.2) -> bool`, `terminate_process_tree(proc, timeout=3) -> None`, `get_log_tail(log_file: Path, max_chars=2200) -> str`, `show_server_failure(code: int)`, `stop_server_and_push(trigger_close=False) -> None`, `stop_server_and_push_result` not added; `lan_urls() -> list[str]`, `update_address_display(running: bool)`, `open_browser()`.
- `stop_server_and_push` synchronously stops + syncs; `request_stop_server_and_push` async wrapper from Task 7 uses `run_async`.

- [ ] **Step 1: Write failing tests** matching test 16–19 + stop/close test 29:
  - server argv + `cwd`,`.env`,`venv`, app `sys.path`, no `vact-web.app`; no `PYTHONPATH` global; hidden; session; no shell; log `w`; flush; scrubbed output + known `.env` secrets; server output `print`; log tail.
  - responding `HTTPError` + other HTTP + connection refused + timeout + no proxy + no redirect; `wait` ready + early exit + cancel + stopped + timeout + `server_proc=None`; `SIGTERM`→`SIGKILL`, `os.killpg`, process tree, no kill after reused PID; kill error.
  - Stop local + cloud; process killed before checkpoint + upload; `checkpoint_ok`,`wal_left`,`rc`, status priority; cloud ready + DB; cloud ready + local-only + cancelled unrelated; local mode no upload; DB absent; `drive_ready`; cloud path; checkpoint + upload; `wal_left`; progress + address + UI reset; process kill exception; checkpoint exception; upload exception; server already exited; server not running; cancelled separation; `stop` + `close`; no push when no server; `server_was_running`; no requirement cloud pull; `stop_current_operation` interaction; `shutdown_requested`.
  - LAN + `xdg-open`; local + LAN; address `http://127.0.0.1:8000`; `http://<ip>`; no network; duplicates; excluded `127.*`,`169.254.*`,`8.8.8.8` destination vs returned IP; filtering virtual. 
- [ ] **Step 2: Run test to verify it fails** `python -m unittest test_vact_launcher_linux.ServerLifecycleTests -v`.
- [ ] **Step 3: Implement** `os.killpg`, `SIGTERM`, `SIGKILL`, `start_new_session`, `server` scrubbed output, `wait`, process kill, checkpoint + copyto, original status outcomes. `checkpoint_ok` attempted before `wal_left` snapshot. `rc` `run_rclone_sync`. `remote_db=cloud_remote_path("vact.db",storage_mode)`. `cancel_requested` unrelated not checked. `server_was_running` caller + recheck.
- [ ] **Step 4: Run test to verify it passes** same test.
- [ ] **Step 5: Commit** `feat: safe linux server shutdown and cloud push`.

### Task 7: Tkinter GUI + async + cloud-start orchestration + cancel + close

**Files:**
- Modify: `VACT_Launcher_Linux.py`
- Modify: `test_vact_launcher_linux.py`

**Interfaces:**
- Consumes: Tasks 1–6.
- Produces: `Launcher(root, app_root=None, script_dir=None)`, `refresh_ui`, `run_async(name, fn, on_done=None)`, `stop_current_operation`, `call_ui(fn, *args, **kwargs)`, `ui_call`, `post`, `show_password_dialog`, `show_drive_client_dialog`, `show_drive_data_dialog`, `show_message`, `ask_yes_no`, `ask_open_file`, `set_storage_mode`, `start_web`, `start_install`, `start_cloud_login`, `push_db_to_drive`, `request_stop_server_and_push`, `on_close`, `PasswordDialog`, `DriveClientDialog`, `RemoteDataDialog`.
- `start_web(mode=None)` uses stored `storage_mode`, `label`, `remote_db`, `remote_source`, `checkpoint`, `drive_ready`, `cancel_event`.
- `push_db_to_drive(mode=None)`.
- `set_storage_mode(mode)` persists + refresh; reject invalid; disabled while `is_busy` or server running.
- `on_close` returns nothing; `root.destroy` only after shutdown; `shutdown_requested` prevents duplicate; `server_was_running`; `is_busy`; server sync; OAuth kill; active kill; temporary cleanup; close log/resource.

- [ ] **Step 1: Write failing tests** matching tests 9–14 + `start_web` + `test_ui...` + `test_form_closing` + `test_cloud_start...` + cancellation test 28; use fake Tk root + injected async runner + fake dialogs + fake Rclone + temp `.env`; no display.
  - **Original checklist mapping** test: installation/update + portable Python + Rclone + repo; `.env`; all 4 modes; OAuth + cancel + Google + OneDrive; cloud check + pull + `.prev` + WAL + backup + checkpoint + remote absent + check error + legacy + `.pull` + failed pull + `.prev` + no final checkpoint; start local + cloud + open + LAN; stop + cloud + close + manual local + cloud + cancel + logs + status + shortcut; no original feature omitted.
  - `refresh_ui` original matrix `envOk`,`passOk`,`driveOk`,`running`,`is_busy`,`mode`, `driveReady`, allGreen; buttons `btnInstall`,`btnDrive`,`btnPass`,`btnStart`,`btnStop`,`btnOpenBrowser`,`btnUpload`,`btnAbort`, store buttons; `btnDrive` local/rclone/mode/not busy; start requires cloud; `btnStop`; progress; title + labels + dialogs + storage; secrets no echo.
  - `run_async` serializes, clears `is_busy`, checks cancel, scrubbed errors, `operation_token`, status + progress reset; no new operation after close; worker only updates current token; callbacks main thread.
  - `start_web` cloud conditions from test 28 exactly; local; `drive_ready`; `.env`; `test_drive_data_present`; remote `.Exists`; `.IsError`; `.Detail`; `.Path`; `.remote_db`; `.remote_source`; checkpoint called only if local + remote `.Exists`; `Invoke-SqliteCheckpoint`; `tmp_db`, `.prev`, `.pull`; `checkpoint` before pull; `vact.db-wal`,`vact.db-shm`,`.wal` names correctly; `DbFile`; `.pull` `.prev`; `DbFile.prev`; `$DbFile-pull` not used; `$DbFile-wal`,`$DbFile-shm`; `Remove-SqliteWalFiles`; `.remove_sqlite_wal_files`. 
  - `pull_cloud_db` receives remote source + remote_db + db_file + cancel + status. `cancel_requested` checks at original lines `1815`,`1818`, `1765` etc. `start_web` returns after cancel; no `Show-Server` after cancel; no `Start-Process`. 
  - server `spawn_server`, `wait_server_ready`, `Show-ServerFailure`, `Show-DriveDataDialog`, `Show-DriveData`, `MessageBox`, `OpenFileDialog`; `DoEvents` replaced. 
  - `Push-DbToDrive` local + cloud exact; `.db`,`*`; `.Documents`; confirmation; `copyto`; `lsjson`; source validation; `source==dest`; `.resolve`; `.prev` not created; `.pull` not used; `is_busy`.
  - `PasswordDialog`; `DriveClientDialog`; `RemoteDataDialog`; `Set-EnvFile`; `Set-StorageMode`; `Save-StorageMode`; `Get-Storage...`.
  - `on_close` original conditions + cancelled + `server_was_running` + no push + kill OAuth + kill active + shutdown + close.
- [ ] **Step 2: Run test to verify it fails** `python -m unittest test_vact_launcher_linux.LauncherGuiTests -v`.
- [ ] **Step 3: Implement** Tkinter UI + async `run_async` + `call_ui` + dialogs + `start_web` + `push_db_to_drive` + `stop` + close. **Start cloud** preserve original order incl stop contract; pull `.prev`,`.pull`,WAL cleanup only in Task 3. `.env`,`DATABASE_URL`, passwords. `start_web` does not change original cloud `.db` fallback. `cancel_requested` event passed. On cancellation `OperationCancelled` status + return; any pull `false` starts local **unless cancelled**; remote data checked only `if test_drive_ready`; `test_drive_ready` after user says yes !drive_ready case no longer rechecks? Original checks `if test_drive_ready`, user answered yes at earlier !drive_ready check; at that time not ready; after answering yes it checks `if test_drive_ready`, which remains false; starts local. 
- [ ] **Step 4: Run test to verify it passes** same test; `python -m compileall`.
- [ ] **Step 5: Commit** `feat: build linux tkinter launcher`.

### Task 8: Documentation + full verification + original-feature audit

**Files:**
- Modify: `README.md`
- Modify: `docs/superpowers/specs/2026-12-09-linux-portable-launcher-design.md`
- Modify: `.gitignore`
- Create: `docs/VACT_LAUNCHER_LINUX.md` **only if** README section would exceed project style; prefer README Linux section + no extra doc.

**Interfaces:**
- Consumes: Tasks 1–7.
- Produces: Linux user instructions + complete feature list + verification report; no API changes.

- [ ] **Step 1: Write failing documentation check** test or grep: README contains `VACT_Launcher_Linux.sh`, Linux `amd64`+`arm64`, Python embedded provided by `1. Tải Python, Web & Rclone`, no need system Python, `python3-tk`, `xdg-open`, first-install `curl`/`wget`, Rclone auto, `VACT-Portable`, Local/Dropbox/OneDrive/Google Drive, `VACT-Data/vact.db`, stop sync, `.prev`,`.pull`,WAL, cancel, `.desktop`, `DATABASE_URL`, no `sudo`, original Windows `python-3.14.10-embed-amd64` not reused. Spec checklist updated only facts discovered; no silent removal. **No production test-first requirement for doc-only** but run doc check.
- [ ] **Step 2: Run check to verify it fails** `python -m unittest test_vact_launcher_linux.DocumentationTests -v`.
- [ ] **Step 3: Write docs** user run `chmod +x VACT_Launcher_Linux.sh; ./VACT_Launcher_Linux.sh`; Linux `amd64` + `arm64`; `python3-tk`,`xdg-open`,`curl`/`wget`, display; embedded Python 3.12 + `uv` + venv + pip + Rclone + repo; portable inside `VACT-Portable`; `sudo apt install python3-tk xdg-open` shown **as optional OS shared-library guidance**, not requirement to install Python; `sudo apt install python3...` not claim no OS packages. Buttons + cloud + `.env` + stop/close + cancel; backup + local `.prev`; cloud backup confirmation; no simultaneous SQLite multi-user. `DATABASE_URL` remains `sqlite:///./vact.db`. Don't print secrets. State original Windows launcher unaffected.
- [ ] **Step 4: Run doc check** + `python -m unittest discover -s . -p "test*.py"`.
- [ ] **Step 5: Commit** `docs: add linux launcher guide`.

### Task 9: Final verification + code review

**Files:** no new production files; inspect full diff.

**Interfaces:** none added.

- [ ] **Step 1: Run formatting/static checks** `python -m compileall VACT_Launcher_Linux.py test_vact_launcher_linux.py`; `sh -n VACT_Launcher_Linux.sh` if available; shellcheck if available.
- [ ] **Step 2: Run targeted tests** `python -m unittest test_vact_launcher_linux -v`.
- [ ] **Step 3: Run complete suite** `python -m unittest discover -s . -p "test*.py"`; report every failure by name including pre-existing; no failure silently omitted.
- [ ] **Step 4: Run safe Linux checks when Linux + display + internet available** fresh `VACT-Portable`; Local full install/start/stop; `.env`; restart; cloud test accounts; see spec Manual Linux verification; no real cloud tests without approval.
- [ ] **Step 5: Fresh review** dispatch reviewer with spec + plan + full diff; check Windows launcher byte-identical `git diff VACT_Launcher.bat`; no secrets in `git diff`; no generated `VACT-Portable`,`.env`,`vact.db`, Rclone, test logs; `git status`.
- [ ] **Step 6: Verification before completion** load `verification-before-completion`; only claim tests run + outputs seen; Linux runtime not tested on Windows stated; commit only if user requested.

## Review Focus + Spec Coverage Check

- **Spec coverage:** Task 1 layout/storage/`.env`/scrub; Task 2 cloud remote; Task 3 SQLite + pull + `.prev` + `.pull` + WAL + checkpoint + legacy + cancellation; Task 4 portable Python + repo + Rclone + shortcut + preservation; Task 5 OAuth + Google + OneDrive + Dropbox + cancel + secrets; Task 6 server + safe stop + WAL + cloud push + checkpoint + `wal_left` + LAN + logs + error + process; Task 7 full GUI + `refresh_ui` + cloud-start + local-only + remote checks + manual DB + cancel + close + async + original labels + original feature inventory; Task 8 docs; Task 9 verification. No original feature in §2 left unmapped. No feature silently removed. No extra feature added beyond required Linux equivalents + safety contract from spec.
- **Type consistency:** `StorageProfile`, `Paths`, `ProcessResult`, `RemoteFileStatus`, `OperationCancelled`, `cancel_event`, `status`, `progress`, `run_rclone`, `run_rclone_sync`, `drive_ready`, `cloud_remote_path`, `get_rclone_remote_name`, `test_drive_data_present`, `test_cloud_connection`, `test_drive_ready` name variants are aliases only if explicitly assigned in implementation; plan prefers `drive_ready`. `sqlite_checkpoint`, `pull_cloud_db`, `sqlite_checkpoint`, `wal_left`, `server_command` vs actual `server_command`, `spawn_server`, `wait_server_ready`, `test_server_responding`, `stop_server_and_push`, `terminate_process_tree`, `scrub_diagnostic`. `server_command` required interface from spec §5 is satisfied if `server_command()` returns `server_command(python_exe)`; no conflicting signature left. `Push-DbToDrive` maps `push_db_to_drive`; `Stop-ServerAndPush` maps `stop_server_and_push`. `Show-*` maps dialogs. Original `$DbFile`, `$RcloneExe`, `$RcloneConf`, `$WebDir`, `$AppRoot`, `$StorageMode`, `$script:StorageMode`, `$script:CancelRequested`, `$script:IsBusy`, `$script:ServerProc`, `$script:OAuthProc`, `$script:OAuthMode`, `$oauthTimer`, `$btn*`, `$lbl*`, `$row*`, `$progress`, `$form`, `$tip*`, `$storeDefs`, `$CloudFolderName`, `$RcloneFallbackUrl`, `$RepoZipUrl`, `$RcloneDownload`, `$RepoDownload`, `$SelfPath`, `$SelfDir`, `$EnvFile`, `$DbFile`, `$LogFile`, `$OAuthClientFile`, `$RcloneDir`, `$PyRoot`, `$WebDir`, `$AppRoot`, `$StorageModeFile`, `$storage_mode`, `$mode`, `$label`, `$remote`, `$remote_db`, `$remoteDb`, `$pullSource`, `$tmpDb`, `$checkpointOk`, `$walLeft`, `$rc`, `$pullOk`, `$pullCode`, `$driveData`, `$remoteDb`, `$remoteSource` Windows names mapped conceptually; no cross-task reference uses undefined helper without prior `Produces`.
- **Step scan:** every step has command + checkable result; test steps name tests + assertions; implementation steps name exact file + signature; no `TBD`, no vague edge cases, no transcript bodies. Review Focus test in Task 8 maps all five; explicit `Review Focus` requirement satisfied. 
- **Proportion:** plan is organized around contracts not source transcript; full feature parity justifies size; rejected shorter terminal + CLI + cross-platform + fully OS portable in spec.
- **Non-goals:** no live bidirectional SQLite, no cloud DB auto restore `.prev`, no post-pull checkpoint invented, no `.wal`, no `.db-wal`, no `-wal` suffix errors, no `.prev` backup for manual import claim, no `.pull` claim, no local checkpoint claim for cloud upload source, no Windows copy, no `.env` secret output, no extra options.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-12-09-linux-portable-launcher.md`. Please review the plan. Which execution approach would you prefer?

- **Subagent-driven (Recommended)** - A fresh subagent implements each task and a fresh reviewer checks it before the next one starts, then a whole-branch review at the end. Most thorough; costs a fresh context per task and per review.
- **Native** - I implement every task myself in this session, then one fresh reviewer checks the whole branch. Cheapest and fastest; no independent review until the end.

**Recommendation:** Subagent-driven, because this is a large additive launcher with data-preservation, cancellation, cloud, and shutdown interactions where per-task review reduces risk. Does the plan capture what you want, and which approach should we use?

**If Subagent-driven chosen:** REQUIRED SUB-SKILL `subagent-driven-development`. **If Native chosen:** REQUIRED SUB-SKILL `executing-plans`.
