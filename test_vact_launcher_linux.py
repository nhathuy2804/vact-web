import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import unittest
import unittest.mock
from dataclasses import FrozenInstanceError
from pathlib import Path

from dotenv import dotenv_values

import VACT_Launcher_Linux as launcher
from VACT_Launcher_Linux import (
    CLOUD_FOLDER_NAME,
    COPY_EXCLUDES,
    MANAGED_ENV_KEYS,
    OperationCancelled,
    Paths,
    StorageProfile,
    cloud_remote_path,
    get_python_exe,
    get_rclone_remote_name,
    get_storage_label,
    get_storage_profile,
    load_storage_mode,
    main,
    resolve_app_root,
    save_storage_mode,
    scrub_diagnostic,
    set_env_file,
    storage_profiles,
)


ROOT = Path(__file__).resolve().parent
REDACTED = "[REDACTED]"

SITE_PASSWORD = "SITE_PASSWORD"
ADMIN_PASSWORD = "ADMIN_PASSWORD"
SECRET_KEY = "SECRET_KEY"
DATABASE_URL = "DATABASE_URL"


class StorageProfileTests(unittest.TestCase):
    def test_storage_profiles_and_defaults(self):
        profiles = storage_profiles()
        self.assertIsInstance(profiles, tuple)
        self.assertEqual(
            [p.key for p in profiles],
            ["local", "dropbox", "onedrive", "gdrive"],
        )
        self.assertTrue(all(isinstance(p, StorageProfile) for p in profiles))

        expected = [
            (
                "local",
                "Lưu local (không đồng bộ Cloud)",
                "",
                "",
                False,
                False,
                False,
            ),
            (
                "dropbox",
                "Cloud: Dropbox (mặc định, dễ dàng, có thể đăng nhập bằng Google)",
                "dropbox",
                "vactcloud",
                False,
                False,
                True,
            ),
            (
                "onedrive",
                "Cloud: OneDrive (Microsoft)",
                "onedrive",
                "vactcloud",
                False,
                False,
                False,
            ),
            (
                "gdrive",
                "Cloud: Google Drive (phức tạp, KHÔNG khuyến khích - cần tự tạo Client ID)",
                "drive",
                "gdrive",
                True,
                True,
                False,
            ),
        ]
        actual = [
            (
                p.key,
                p.label,
                p.remote_type,
                p.remote_name,
                p.needs_client_id,
                p.complex,
                p.default,
            )
            for p in profiles
        ]
        self.assertEqual(actual, expected)
        self.assertEqual(sum(1 for p in profiles if p.default), 1)

        self.assertEqual(get_storage_profile("dropbox"), profiles[1])
        self.assertEqual(get_storage_profile("local"), profiles[0])
        self.assertEqual(get_storage_profile("gdrive"), profiles[3])
        self.assertEqual(get_storage_profile("missing"), profiles[1])
        self.assertEqual(get_storage_profile(""), profiles[1])
        self.assertEqual(get_storage_profile("invalid"), get_storage_profile("dropbox"))

        self.assertEqual(get_storage_label("local"), "Local (không Cloud)")
        self.assertEqual(get_storage_label("dropbox"), "Dropbox")
        self.assertEqual(get_storage_label("onedrive"), "OneDrive")
        self.assertEqual(get_storage_label("gdrive"), "Google Drive")
        self.assertEqual(get_storage_label("invalid"), "Dropbox")

        self.assertEqual(get_rclone_remote_name("local"), "vactcloud")
        self.assertEqual(get_rclone_remote_name("dropbox"), "vactcloud")
        self.assertEqual(get_rclone_remote_name("onedrive"), "vactcloud")
        self.assertEqual(get_rclone_remote_name("gdrive"), "gdrive")
        self.assertEqual(get_rclone_remote_name("invalid"), "vactcloud")

        with self.assertRaises(FrozenInstanceError):
            profiles[0].key = "changed"  # type: ignore[misc]

    def test_cloud_paths_and_storage_mode_persistence(self):
        self.assertEqual(CLOUD_FOLDER_NAME, "VACT-Data")
        self.assertEqual(cloud_remote_path("vact.db", "dropbox"), "vactcloud:VACT-Data/vact.db")
        self.assertEqual(cloud_remote_path("vact.db", "onedrive"), "vactcloud:VACT-Data/vact.db")
        self.assertEqual(cloud_remote_path("vact.db", "gdrive"), "gdrive:VACT-Data/vact.db")
        self.assertEqual(cloud_remote_path("vact.db", "invalid"), "vactcloud:VACT-Data/vact.db")
        self.assertEqual(cloud_remote_path("vact.db.pull", "dropbox"), "vactcloud:VACT-Data/vact.db.pull")

        with tempfile.TemporaryDirectory() as tmp:
            mode_file = Path(tmp) / "nested folder" / "storage_mode.txt"
            self.assertEqual(load_storage_mode(mode_file), "dropbox")
            for mode in ("local", "dropbox", "onedrive", "gdrive"):
                save_storage_mode(mode_file, mode)
                self.assertEqual(load_storage_mode(mode_file), mode)
                self.assertEqual(mode_file.read_text(encoding="utf-8"), mode)

            mode_file.write_text("not-a-mode", encoding="utf-8")
            self.assertEqual(load_storage_mode(mode_file), "dropbox")
            mode_file.write_text("  gdrive  \n", encoding="utf-8")
            self.assertEqual(load_storage_mode(mode_file), "gdrive")
            mode_file.write_bytes(b"\xff")
            self.assertEqual(load_storage_mode(mode_file), "dropbox")

            save_storage_mode(mode_file, "invalid")
            self.assertEqual(load_storage_mode(mode_file), "dropbox")


class AppRootAndPathsTests(unittest.TestCase):
    def test_app_root_and_portable_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "V-ACT Đại học" / "thư mục có dấu cách"
            base.mkdir(parents=True)

            repo = base / "repo"
            (repo / "vact-web").mkdir(parents=True)
            (repo / "vact-web" / "app.py").write_text("", encoding="utf-8")
            self.assertEqual(resolve_app_root(repo), repo)

            app_with_web_dir = base / "app"
            (app_with_web_dir / "vact-web").mkdir(parents=True)
            self.assertEqual(resolve_app_root(app_with_web_dir), app_with_web_dir)

            script_dir = base / "launcher"
            script_dir.mkdir()
            self.assertEqual(resolve_app_root(script_dir), script_dir / "VACT-Portable")

            portable_root = base / "VACT-Portable"
            (portable_root / "vact-web").mkdir(parents=True)
            (portable_root / "vact-web" / "app.py").write_text("", encoding="utf-8")
            self.assertEqual(resolve_app_root(portable_root), portable_root)
            self.assertNotEqual(resolve_app_root(portable_root), portable_root / "VACT-Portable")

            app_root = base / "Portable Root"
            paths = Paths(app_root=app_root)
            self.assertEqual(paths.app_root, app_root)
            self.assertEqual(paths.web_dir, app_root / "vact-web")
            self.assertEqual(paths.python_root, app_root / "python")
            self.assertEqual(paths.embedded_python_dir, app_root / "python" / "standalone")
            self.assertEqual(paths.portable_uv, app_root / "python" / "uv")
            self.assertEqual(paths.venv_dir, app_root / "venv")
            self.assertEqual(paths.python_exe, app_root / "venv" / "bin" / "python")
            self.assertEqual(paths.rclone_dir, app_root / "rclone")
            self.assertEqual(paths.rclone_exe, app_root / "rclone" / "rclone")
            self.assertEqual(paths.rclone_conf, app_root / "rclone" / "rclone.conf")
            self.assertEqual(paths.oauth_client_file, app_root / "rclone" / "oauth_client.json")
            self.assertEqual(paths.env_file, app_root / "vact-web" / ".env")
            self.assertEqual(paths.db_file, app_root / "vact-web" / "vact.db")
            self.assertEqual(paths.log_file, app_root / "vact_server.log")
            self.assertEqual(paths.storage_mode_file, app_root / "storage_mode.txt")

            self.assertIsNone(get_python_exe(paths))
            paths.python_exe.parent.mkdir(parents=True)
            paths.python_exe.write_bytes(b"")
            if os.name == "posix":
                self.assertIsNone(get_python_exe(paths))
                os.chmod(paths.python_exe, 0o755)
            self.assertEqual(get_python_exe(paths), paths.python_exe)
            self.assertNotIn("python-3.14", str(get_python_exe(paths)))
            self.assertNotIn("python.exe", str(get_python_exe(paths)))

    def test_get_python_exe_uses_default_app_root(self):
        self.assertTrue(get_python_exe() is None or isinstance(get_python_exe(), Path))


class EnvFileTests(unittest.TestCase):
    def test_env_rewrites_managed_keys_and_preserves_others(self):
        self.assertEqual(
            set(MANAGED_ENV_KEYS),
            {"SECRET_KEY", "SITE_PASSWORD", "ADMIN_PASSWORD", "DATABASE_URL"},
        )

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "Môi trường V-ACT"
            base.mkdir(parents=True)
            env_file = base / ".env"
            example_file = base / ".env.example"

            example_file.write_text(
                "\n".join(
                    [
                        "# example comment",
                        "SECRET_KEY=example-secret",
                        "SITE_PASSWORD=example-site",
                        "ADMIN_PASSWORD=example-admin",
                        "DATABASE_URL=postgres://example",
                        "ADMIN_USERNAME=from-example",
                        "UNRELATED=from-example",
                    ]
                ),
                encoding="utf-8",
            )
            original_env = "\n".join(
                [
                    "# keep this comment",
                    "SECRET_KEY=old-secret",
                    "SITE_PASSWORD=old-site",
                    "SITE_PASSWORD=duplicate-site",
                    "ADMIN_PASSWORD=old-admin",
                    "DATABASE_URL=postgres://old",
                    "DATABASE_URL=sqlite:///wrong.db",
                    "UNRELATED=keep me",
                    "EMPTY=",
                    "OTHER = spaced value # keep",
                    "# SECRET_KEY=commented-value",
                    "PREFIXSECRET_KEY=untouched",
                    " SECRET_KEY_SUFFIX=untouched",
                    "ADMIN_USERNAME=custom-admin",
                ]
            )
            env_file.write_text(original_env, encoding="utf-8")

            set_env_file(env_file, example_file, "site-pass", "admin-pass")

            raw = env_file.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            output = raw.decode("utf-8")
            self.assertIn("# keep this comment", output)
            self.assertIn("# SECRET_KEY=commented-value", output)
            self.assertIn("PREFIXSECRET_KEY=untouched", output)
            self.assertIn(" SECRET_KEY_SUFFIX=untouched", output)
            self.assertIn("UNRELATED=keep me", output)
            self.assertIn("EMPTY=", output)
            self.assertIn("OTHER = spaced value # keep", output)
            self.assertIn("ADMIN_USERNAME=custom-admin", output)
            self.assertNotIn("from-example", output)
            self.assertNotIn("UNRELATED=from-example", output)
            self.assertIn("SITE_PASSWORD=site-pass", output)
            self.assertIn("ADMIN_PASSWORD=admin-pass", output)
            self.assertIn("DATABASE_URL=sqlite:///./vact.db", output)
            self.assertNotIn("old-secret", output)
            self.assertNotIn("old-site", output)
            self.assertNotIn("duplicate-site", output)
            self.assertNotIn("old-admin", output)

            def managed_lines(key):
                return re.findall(rf"(?m)^\s*{re.escape(key)}\s*=.*$", output)

            for key in MANAGED_ENV_KEYS:
                self.assertEqual(len(managed_lines(key)), 1, key)
            self.assertEqual(len(managed_lines("SITE_PASSWORD")), 1)
            self.assertEqual(len(re.findall(r"(?m)^\s*ADMIN_USERNAME\s*=", output)), 1)

    def test_env_example_precedence_admin_username_and_no_trim(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            example_file = base / ".env.example"
            env_file = base / ".env"

            example_file.write_text(
                "\n".join(
                    [
                        "# template",
                        "UNRELATED=from-example",
                        "SECRET_KEY=example-secret",
                        "SITE_PASSWORD=example-site",
                        "ADMIN_PASSWORD=example-admin",
                        "DATABASE_URL=postgres://example",
                    ]
                ),
                encoding="utf-8",
            )

            set_env_file(env_file, example_file, "  abc  ", " abcd ")
            output = env_file.read_text(encoding="utf-8")
            values = dotenv_values(env_file)
            self.assertIn("UNRELATED=from-example", output)
            self.assertIn("ADMIN_USERNAME=admin", output)
            self.assertTrue(values.get("SITE_PASSWORD") == "  abc  ", "SITE_PASSWORD was trimmed")
            self.assertTrue(values.get("ADMIN_PASSWORD") == " abcd ", "ADMIN_PASSWORD was trimmed")

            env_file.unlink()
            example_file.write_text("ADMIN_USERNAME=someone\nUNRELATED=x", encoding="utf-8")
            set_env_file(env_file, example_file, "abcde", "12345")
            output = env_file.read_text(encoding="utf-8")
            self.assertIn("ADMIN_USERNAME=someone", output)
            self.assertNotIn("ADMIN_USERNAME=admin", output)

    def test_env_existing_wins_over_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env_file = base / ".env"
            example_file = base / ".env.example"
            example_file.write_text("UNRELATED=example\nEXAMPLE_ONLY=1", encoding="utf-8")
            env_file.write_text("UNRELATED=actual\nACTUAL_ONLY=1", encoding="utf-8")

            set_env_file(env_file, example_file, "abcde", "12345")
            output = env_file.read_text(encoding="utf-8")
            self.assertIn("UNRELATED=actual", output)
            self.assertIn("ACTUAL_ONLY=1", output)
            self.assertNotIn("UNRELATED=example", output)
            self.assertNotIn("EXAMPLE_ONLY=1", output)

    def test_env_generated_secret_key_is_fresh_and_safe(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env1 = base / "one" / ".env"
            env2 = base / "two" / ".env"
            example = base / ".env.example"
            example.write_text("", encoding="utf-8")

            set_env_file(env1, example, "abcde", "12345")
            first_output = env1.read_text(encoding="utf-8")
            first_key = _value_for(first_output, "SECRET_KEY")
            set_env_file(env2, example, "abcde", "12345")
            second_output = env2.read_text(encoding="utf-8")
            second_key = _value_for(second_output, "SECRET_KEY")

            self.assertEqual(len(first_key), 48)
            self.assertEqual(len(second_key), 48)
            self.assertNotEqual(first_key, second_key)
            self.assertNotRegex(first_key, r"[+/=]")
            self.assertNotRegex(second_key, r"[+/=]")
            self.assertRegex(first_key, r"^[A-Za-z0-9x]+$")

    def test_password_validation(self):
        invalid_passwords = ["", "a", "ab", "abc", "abcd", "éééé"]
        for field in ("site", "admin"):
            for invalid in invalid_passwords:
                with self.subTest(field=field, length=len(invalid)):
                    with tempfile.TemporaryDirectory() as tmp:
                        env_file = Path(tmp) / ".env"
                        example_file = Path(tmp) / ".env.example"
                        example_file.write_text("", encoding="utf-8")
                        site = "abcde"
                        admin = "12345"
                        if field == "site":
                            site = invalid
                        else:
                            admin = invalid
                        with self.assertRaises(ValueError) as ctx:
                            set_env_file(env_file, example_file, site, admin)
                        message = str(ctx.exception)
                        if invalid:
                            self.assertFalse(invalid in message, "validation error echoed a password")
                        self.assertFalse(env_file.exists(), "invalid input created output")

        # Length is measured in characters; no silent trimming or normalization.
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            example_file = Path(tmp) / ".env.example"
            example_file.write_text("", encoding="utf-8")
            set_env_file(env_file, example_file, "ééééé", " abc ")
            values = dotenv_values(env_file)
            self.assertTrue(values.get("SITE_PASSWORD") == "ééééé", "SITE_PASSWORD was trimmed or normalized")
            self.assertTrue(values.get("ADMIN_PASSWORD") == " abc ", "ADMIN_PASSWORD was trimmed")

    def test_env_invalid_password_does_not_partial_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env_file = base / ".env"
            example_file = base / ".env.example"
            original = b"# original\nUNRELATED=keep\nSECRET_KEY=old\nSITE_PASSWORD=old\n"
            env_file.write_bytes(original)
            example_file.write_text("EXAMPLE=1", encoding="utf-8")

            for site, admin in (("", "12345"), ("abcde", "1234"), ("abcd", "x"), ("abcd", "12345")):
                with self.subTest(site_len=len(site), admin_len=len(admin)):
                    with self.assertRaises(ValueError):
                        set_env_file(env_file, example_file, site, admin)
                    self.assertEqual(env_file.read_bytes(), original)

            absent = base / "new" / ".env"
            with self.assertRaises(ValueError):
                set_env_file(absent, example_file, "abcd", "12345")
            self.assertFalse(absent.exists())

    def test_password_line_breaks_do_not_inject_env_keys_and_values_round_trip(self):
        payloads = [
            "abcd\nSECRET_KEY=attacker",
            "abcd\rSECRET_KEY=attacker",
            "abcd\nADMIN_PASSWORD=attacker",
            "abcd\rSITE_PASSWORD=attacker",
            " abcd ",
            "abcd\nnext",
            "abcd\rnext",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            example_file = base / ".env.example"
            example_file.write_text("", encoding="utf-8")

            for index, payload in enumerate(payloads):
                with self.subTest(payload_index=index, payload_length=len(payload)):
                    env_file = base / f".env-{index}"
                    set_env_file(env_file, example_file, payload, "12345")
                    output = env_file.read_text(encoding="utf-8")

                    for key in MANAGED_ENV_KEYS:
                        matches = re.findall(rf"(?m)^\s*{re.escape(key)}\s*=.*$", output)
                        self.assertEqual(len(matches), 1, key)
                    matching_admin = re.findall(r"(?m)^\s*ADMIN_USERNAME\s*=.*$", output)
                    self.assertEqual(len(matching_admin), 1)

                    values = dotenv_values(env_file)
                    self.assertTrue(values.get("SITE_PASSWORD") == payload, "SITE_PASSWORD did not round-trip")
                    self.assertTrue(values.get("ADMIN_PASSWORD") == "12345", "ADMIN_PASSWORD did not round-trip")
                    self.assertTrue(values.get("SECRET_KEY") != "attacker", "injected SECRET_KEY value was used")
                    self.assertTrue(
                        values.get("DATABASE_URL") == "sqlite:///./vact.db",
                        "DATABASE_URL was not preserved",
                    )

    def test_unicode_line_separators_in_unrelated_values_are_preserved(self):
        separators = [
            "\u2028",
            "\u2029",
            "\x0b",
            "\x0c",
            "\x85",
            "\x1c",
            "\x1d",
            "\x1e",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            example_file = base / ".env.example"
            env_file = base / ".env"

            for separator in separators:
                with self.subTest(separator_codepoint=ord(separator)):
                    source_value = "left" + separator + "right"
                    example_file.write_text(
                        "UNRELATED=" + source_value + "\nAFTER=still-safe\n",
                        encoding="utf-8",
                    )
                    if env_file.exists():
                        env_file.unlink()
                    set_env_file(env_file, example_file, "abcde", "12345")

                    output = env_file.read_text(encoding="utf-8")
                    output_lines = output.split("\n")
                    self.assertTrue("UNRELATED=" + source_value in output_lines, "Unicode separator was changed")
                    self.assertTrue("AFTER=still-safe" in output_lines, "following line was changed")
                    self.assertFalse("UNRELATED=left\nright" in output, "extra LF was introduced")
                    self.assertFalse("UNRELATED=left\nAFTER=still-safe" in output, "extra key line was introduced")

    def test_env_writes_utf8_without_bom_and_does_not_touch_on_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            env_file = base / ".env"
            example_file = base / ".env.example"
            example_file.write_bytes(
                b"\xef\xbb\xbf" + "UNRELATED=Cảnh\n# Giữ chú thích\n".encode("utf-8")
            )
            set_env_file(env_file, example_file, "abcde", "12345")
            raw = env_file.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            output = raw.decode("utf-8")
            self.assertIn("UNRELATED=Cảnh", output)
            self.assertIn("# Giữ chú thích", output)


class DiagnosticScrubbingTests(unittest.TestCase):
    def test_diagnostic_scrubbing(self):
        known_secret = "known-secret-value-123"
        multiline_secret = "first line\nsecond line"
        safe_path = r"C:\Users\Huy Nhat\V-ACT Đại học\vact.db"
        safe_posix_path = "/home/người dùng/V-ACT Đại học/vact.db"

        escaped_json = r'\"client_secret\":\"escaped-json-secret\"'
        json_text = json.dumps(
            {
                "token": "json-token-secret",
                "client_secret": "json-client-secret",
                "password": "json-password-secret",
                "path": safe_path,
                "safe": "ok",
            }
        )
        nested_escaped_json = json.dumps(json_text)

        raw = "\n".join(
            [
                known_secret,
                multiline_secret,
                "SECRET_KEY=secret-key-value",
                SITE_PASSWORD + "=site-password-value",
                ADMIN_PASSWORD + "=admin-password-value",
                "client_id=client-id-value",
                "client_secret=client-secret-value",
                "access_token=access-token-value",
                "refresh_token=refresh-token-value",
                "id_token=id-token-value",
                "token=token-value",
                "password=password-value",
                "password:colon-secret",
                "api_key=api-key-value",
                "secret=secret-value",
                "key=key-value",
                "private_key=private-key-value",
                "credential=credential-value",
                "cookie=cookie-value",
                "session=session-value",
                "authorization=authorization-value",
                "service_account_credentials=service-credentials-value",
                "shared_key=shared-key-value",
                "sas_url=sas-url-value",
                "pass=pass-value",
                "session_id=session-id-value",
                "token_type=token-type-value",
                json_text,
                escaped_json,
                nested_escaped_json,
                "Authorization: Bearer bearer-token-123",
                "Authorization: Basic basic-credentials-123",
                "Bearer loose-bearer-token-123",
                "Basic loose-basic-token-123",
                "https://user-name:url-password-123@example.com/path?token=query-secret-123&safe=ok&client_secret=url-client-secret&api_key=url-api-key#frag",
                "https://example.com/path?access_token=access-query-secret&safe=ok",
                "Folder=VACT-Data",
                "Remote=vactcloud",
                "Path=" + safe_path,
                "PosixPath=" + safe_posix_path,
                "Filename=vact.db",
                "SafeName=visible",
            ]
        )

        output = scrub_diagnostic(raw, extra_secrets=[known_secret, multiline_secret])

        leaked = [
            known_secret,
            multiline_secret,
            "secret-key-value",
            "site-password-value",
            "admin-password-value",
            "client-id-value",
            "client-secret-value",
            "access-token-value",
            "refresh-token-value",
            "id-token-value",
            "token-value",
            "password-value",
            "colon-secret",
            "api-key-value",
            "secret-value",
            "key-value",
            "private-key-value",
            "credential-value",
            "cookie-value",
            "session-value",
            "authorization-value",
            "service-credentials-value",
            "shared-key-value",
            "sas-url-value",
            "pass-value",
            "session-id-value",
            "token-type-value",
            "json-token-secret",
            "json-client-secret",
            "json-password-secret",
            "escaped-json-secret",
            "bearer-token-123",
            "basic-credentials-123",
            "loose-bearer-token-123",
            "loose-basic-token-123",
            "user-name",
            "url-password-123",
            "query-secret-123",
            "url-client-secret",
            "url-api-key",
            "access-query-secret",
        ]
        for secret in leaked:
            self.assertFalse(secret in output, "diagnostic still contains test secret")
        self.assertIn(REDACTED, output)
        self.assertIn("SECRET_KEY", output)
        self.assertIn(SITE_PASSWORD, output)
        self.assertIn(ADMIN_PASSWORD, output)
        self.assertIn("client_secret", output)
        self.assertIn("token", output)
        self.assertIn("password", output)
        self.assertIn("Path=" + safe_path, output)
        self.assertIn("PosixPath=" + safe_posix_path, output)
        self.assertIn("Folder=VACT-Data", output)
        self.assertIn("Remote=vactcloud", output)
        self.assertIn("Filename=vact.db", output)
        self.assertIn("SafeName=visible", output)
        self.assertIn("safe=ok", output)
        self.assertIn("safe=ok", output)

    def test_scrub_diagnostic_preserves_safe_key_names_and_paths(self):
        safe_path = r"C:\Users\Huy Nhat\key.txt"
        raw = "\n".join(
            [
                "KEY_NAME=safe-name",
                "KEY_PATH=" + safe_path,
                "SECRET_KEY_SUFFIX=safe-suffix",
                "TOKEN_NAME=safe-token-name",
                "PASSWORD_HINT=safe-hint",
                "PATH=C:\\Users\\Huy Nhat\\vact.db",
            ]
        )
        output = scrub_diagnostic(raw)
        self.assertIn("KEY_NAME=safe-name", output)
        self.assertIn("KEY_PATH=" + safe_path, output)
        self.assertIn("SECRET_KEY_SUFFIX=safe-suffix", output)
        self.assertIn("TOKEN_NAME=safe-token-name", output)
        self.assertIn("PASSWORD_HINT=safe-hint", output)
        self.assertIn("PATH=C:\\Users\\Huy Nhat\\vact.db", output)

    def test_scrub_diagnostic_nested_json_escaped_quote_and_spaces(self):
        original_secret = 'secret-start"secret-middle secret-end'
        inner_json = json.dumps(
            {"password": original_secret, "safe": "ok"},
            ensure_ascii=False,
        )
        nested_json = json.dumps(inner_json, ensure_ascii=False)

        output = scrub_diagnostic(nested_json)

        for fragment in (
            original_secret,
            "secret-start",
            "secret-middle",
            "secret-end",
        ):
            self.assertFalse(fragment in output, "nested JSON secret fragment leaked")
        self.assertIn(REDACTED, output)
        self.assertIn("password", output)
        self.assertIn("safe", output)
        self.assertIn("ok", output)

    def test_scrub_diagnostic_extra_secrets_iteration_failure_before_yield(self):
        secret = "iterator-secret-before-yield"

        def extra_secrets():
            raise RuntimeError("iterator failed")
            yield secret

        output = scrub_diagnostic("prefix " + secret + " suffix", extra_secrets=extra_secrets())
        self.assertTrue(output == REDACTED, "iterator failure before yield did not return redacted output")
        self.assertFalse(secret in output, "secret leaked after iterator failure before yield")

    def test_scrub_diagnostic_extra_secrets_iteration_failure_after_yield(self):
        secret = "iterator-secret-after-yield"

        def extra_secrets():
            yield secret
            raise RuntimeError("iterator failed")

        output = scrub_diagnostic("prefix " + secret + " suffix", extra_secrets=extra_secrets())
        self.assertTrue(output == REDACTED, "iterator failure after yield did not return redacted output")
        self.assertFalse(secret in output, "secret leaked after iterator failure after yield")

    def test_scrub_diagnostic_renders_json_escaped_known_secrets(self):
        secret = 'secret with "quotes" and \\slashes\nand newline'
        escaped = json.dumps(secret, ensure_ascii=False)[1:-1]
        output = scrub_diagnostic("before " + escaped + " after", extra_secrets=[secret])
        self.assertFalse(secret in output, "plain known secret leaked")
        self.assertFalse(escaped in output, "JSON escaped known secret leaked")
        self.assertIn(REDACTED, output)
        self.assertIn("before", output)
        self.assertIn("after", output)

    def test_scrub_diagnostic_scans_before_truncation(self):
        secret = "truncation-secret-that-must-not-straddle-the-boundary"
        prefix = "A" * 10
        raw = prefix + secret + "B" * 100
        max_chars = len(prefix + REDACTED)
        output = scrub_diagnostic(raw, extra_secrets=[secret], max_chars=max_chars)
        self.assertEqual(output, prefix + REDACTED)
        self.assertFalse(secret in output, "secret leaked through truncation")
        self.assertFalse(secret[:8] in output, "secret prefix leaked through truncation")
        self.assertEqual(scrub_diagnostic("abcdef", max_chars=3), "abc")
        self.assertEqual(scrub_diagnostic("abcdef", max_chars=0), "")
        self.assertEqual(scrub_diagnostic("abcdef", max_chars=None), "abcdef")

        regex_secret = "regex-secret-value"
        output = scrub_diagnostic(
            "safe prefix token=" + regex_secret + " safe suffix",
            max_chars=len("safe prefix token=" + REDACTED),
        )
        self.assertFalse(regex_secret in output, "regex secret leaked through truncation")

    def test_scrub_diagnostic_no_raw_fallback(self):
        class BadRender:
            def __str__(self):
                raise RuntimeError("raw-fallback-secret")

            def __repr__(self):
                raise RuntimeError("raw-fallback-secret")

        output = scrub_diagnostic(BadRender(), extra_secrets=["raw-fallback-secret"], max_chars=100)
        self.assertEqual(output, REDACTED)
        self.assertFalse("raw-fallback-secret" in output, "raw fallback leaked secret")

        class SecretRender:
            def __str__(self):
                return "rendered secret=value-rendered-secret"

        output = scrub_diagnostic(SecretRender(), max_chars=1000)
        self.assertFalse("value-rendered-secret" in output, "rendered secret leaked")

        output = scrub_diagnostic(None)
        self.assertEqual(output, "")


class SqliteCloudPullTests(unittest.TestCase):
    def _make_db(self, db_path, value="current"):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE entries (value TEXT NOT NULL)")
        conn.execute("INSERT INTO entries VALUES (?)", (value,))
        conn.commit()
        conn.close()

    def _sqlite_checkpoint(self, db_path):
        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        conn.close()

    def _paths(self, db_file):
        return (
            Path(str(db_file) + ".pull"),
            Path(str(db_file) + ".prev"),
            Path(str(db_file) + "-wal"),
            Path(str(db_file) + "-shm"),
        )

    def test_sqlite_checkpoint_absent_invalid_valid_and_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            missing = base / "missing.db"
            self.assertFalse(launcher.sqlite_checkpoint(missing))
            self.assertFalse(missing.exists())

            invalid = base / "invalid.db"
            invalid.write_bytes(b"not a sqlite database")
            original = invalid.read_bytes()
            self.assertFalse(launcher.sqlite_checkpoint(invalid))
            self.assertEqual(invalid.read_bytes(), original)

            valid = base / "valid.db"
            self._make_db(valid, "retained")
            self.assertTrue(launcher.sqlite_checkpoint(valid))
            conn = sqlite3.connect(valid)
            self.assertEqual(conn.execute("SELECT value FROM entries").fetchall(), [("retained",)])
            conn.close()
            directory = base / "directory"
            directory.mkdir()
            self.assertFalse(launcher.sqlite_checkpoint(directory))

    def test_sqlite_checkpoint_result_rows_busy_log_checkpointed_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "vact.db"
            db_path.touch()

            samples = [
                ((0, 0, 0), True),
                ((0, 1, 1), True),
                ((0, 2, 3), True),
                ((0, -1, -1), True),
                ((0, -1, 0), True),
                ((1, 0, 0), False),
                ((1, 1, 1), False),
                ((0, 1, 0), False),
                ((0, 2, 1), False),
                (None, False),
                ("bad", False),
            ]
            for row, expected in samples:
                with self.subTest(row=row):
                    conn = unittest.mock.MagicMock()
                    conn.execute.return_value.fetchone.return_value = row
                    with unittest.mock.patch.object(launcher.sqlite3, "connect", return_value=conn):
                        self.assertIs(launcher.sqlite_checkpoint(db_path), expected)
                    conn.close.assert_called_once_with()

            with unittest.mock.patch.object(launcher.sqlite3, "connect", side_effect=sqlite3.DatabaseError("bad")):
                self.assertFalse(launcher.sqlite_checkpoint(db_path))
            with unittest.mock.patch.object(launcher.sqlite3, "connect", side_effect=OSError("bad")):
                self.assertFalse(launcher.sqlite_checkpoint(db_path))

            conn = unittest.mock.MagicMock()
            conn.execute.return_value.fetchone.return_value = (0, 0, 0)
            conn.execute.side_effect = sqlite3.DatabaseError("checkpoint failed")
            with unittest.mock.patch.object(launcher.sqlite3, "connect", return_value=conn):
                self.assertFalse(launcher.sqlite_checkpoint(db_path))

            conn = unittest.mock.MagicMock()
            conn.execute.return_value.fetchone.return_value = (0, 0, 0)
            conn.close.side_effect = sqlite3.DatabaseError("close failed")
            with unittest.mock.patch.object(launcher.sqlite3, "connect", return_value=conn):
                self.assertFalse(launcher.sqlite_checkpoint(db_path))

    def test_sqlite_checkpoint_real_wal_and_sidecars(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "vact.db"
            wal_path = Path(str(db_path) + "-wal")
            shm_path = Path(str(db_path) + "-shm")
            conn = sqlite3.connect(db_path)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE entries (value TEXT NOT NULL)")
            conn.execute("INSERT INTO entries VALUES ('in-wal')")
            conn.commit()
            self.assertTrue(launcher.sqlite_checkpoint(db_path))
            self.assertFalse(launcher.wal_left(db_path))
            conn.close()
            self.assertFalse(launcher.wal_left(db_path))

            check = sqlite3.connect(db_path)
            self.assertEqual(check.execute("SELECT value FROM entries").fetchone(), ("in-wal",))
            check.close()
            launcher.remove_sqlite_wal_files(db_path)
            self.assertFalse(os.path.lexists(wal_path))
            self.assertFalse(os.path.lexists(shm_path))

    def test_remove_sqlite_wal_files_success_failure_and_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "vact.db"
            db_path.write_bytes(b"database")
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_path)
            tmp_db.write_bytes(b"pull")
            backup_db.write_bytes(b"backup")
            wal_path.write_bytes(b"wal")
            shm_path.write_bytes(b"shm")
            unrelated = Path(str(db_path) + ".wal")
            unrelated.write_bytes(b"unrelated")

            launcher.remove_sqlite_wal_files(db_path)
            self.assertFalse(os.path.lexists(wal_path))
            self.assertFalse(os.path.lexists(shm_path))
            self.assertEqual(db_path.read_bytes(), b"database")
            self.assertEqual(tmp_db.read_bytes(), b"pull")
            self.assertEqual(backup_db.read_bytes(), b"backup")
            self.assertEqual(unrelated.read_bytes(), b"unrelated")
            launcher.remove_sqlite_wal_files(db_path)

            wal_path.write_bytes(b"wal")
            shm_path.write_bytes(b"shm")
            with unittest.mock.patch.object(Path, "unlink", side_effect=OSError("denied")):
                launcher.remove_sqlite_wal_files(db_path)
                with self.assertRaises(OSError):
                    launcher.remove_sqlite_wal_files(db_path, fail_on_error=True)

    def test_remove_sqlite_wal_files_fail_on_error_controls_arbitrary_remove_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "vact.db"
            with unittest.mock.patch.object(Path, "unlink", side_effect=RuntimeError("denied")):
                launcher.remove_sqlite_wal_files(db_path)
                with self.assertRaises(RuntimeError):
                    launcher.remove_sqlite_wal_files(db_path, fail_on_error=True)

    def test_wal_left_only_when_wal_exists_and_has_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "vact.db"
            wal_path = Path(str(db_path) + "-wal")
            self.assertFalse(launcher.wal_left(db_path))
            wal_path.write_bytes(b"")
            self.assertFalse(launcher.wal_left(db_path))
            wal_path.write_bytes(b"x")
            self.assertTrue(launcher.wal_left(db_path))
            wal_path.unlink()
            shm_path = Path(str(db_path) + "-shm")
            shm_path.write_bytes(b"x")
            self.assertFalse(launcher.wal_left(db_path))

    def test_pull_cloud_db_success_exact_paths_args_order_backup_and_no_post_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db_file = base / "vact.db"
            self._make_db(db_file, "checkpointed-current")
            self._sqlite_checkpoint(db_file)
            original_current = db_file.read_bytes()
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
            tmp_db.write_bytes(b"stale pull")
            backup_db.write_bytes(b"old backup")
            wal_path.write_bytes(b"stale wal")
            shm_path.write_bytes(b"stale shm")
            unrelated_paths = [
                Path(str(db_file) + ".wal"),
                Path(str(db_file) + ".db-wal"),
                Path(str(db_file) + ".db-shm"),
                Path(str(db_file) + ".db-pull"),
                db_file.with_suffix(".wal"),
                db_file.with_suffix(".db-pull"),
            ]
            for path in unrelated_paths:
                path.write_bytes(b"unrelated")

            remote_db_file = base / "remote.db"
            self._make_db(remote_db_file, "remote")
            remote_content = remote_db_file.read_bytes()
            captured_args = []
            events = []
            remote_source = "vactcloud:vact.db"  # legacy source, not remote_db
            remote_db = "vactcloud:VACT-Data/vact.db"
            statuses = []

            def fake_rclone(args):
                captured_args.append(list(args))
                events.append("pull")
                Path(args[2]).write_bytes(remote_content)
                return 0

            real_copy = shutil.copy2
            real_remove = launcher.remove_sqlite_wal_files
            real_replace = os.replace

            def backup(src, dst):
                events.append("backup")
                return real_copy(src, dst)

            def cleanup(path, fail_on_error=False):
                events.append("cleanup")
                return real_remove(path, fail_on_error=fail_on_error)

            def replace(src, dst):
                events.append("replace")
                return real_replace(src, dst)

            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", side_effect=lambda p: events.append("checkpoint") or True) as checkpoint:
                with unittest.mock.patch.object(launcher.shutil, "copy2", side_effect=backup) as backup_copy:
                    with unittest.mock.patch.object(launcher, "remove_sqlite_wal_files", side_effect=cleanup) as remove_wal:
                        with unittest.mock.patch.object(launcher.os, "replace", side_effect=replace) as replace_mock:
                            self.assertTrue(launcher.pull_cloud_db(db_file, remote_source, remote_db, fake_rclone, status=statuses.append))
                        self.assertIs(remove_wal.call_args.kwargs["fail_on_error"], True)
                        self.assertEqual(remove_wal.call_args.args[0], db_file)
                        self.assertEqual(replace_mock.call_args.args, (tmp_db, db_file))
                    self.assertEqual(backup_copy.call_args.args, (db_file, backup_db))
                checkpoint.assert_called_once_with(db_file)

            self.assertEqual(captured_args, [["copyto", remote_source, str(tmp_db)]])
            self.assertNotIn(remote_db, captured_args[0][1])
            self.assertEqual(captured_args[0][1], remote_source)
            self.assertEqual(captured_args[0][2], str(tmp_db))
            self.assertEqual(events, ["checkpoint", "pull", "backup", "cleanup", "replace"])
            rendered_status = "\n".join(statuses)
            self.assertIn("`.pull` removed", rendered_status)
            self.assertNotIn("`.pull` may remain", rendered_status)
            self.assertEqual(db_file.read_bytes(), remote_content)
            self.assertEqual(backup_db.read_bytes(), original_current)
            self.assertFalse(os.path.lexists(tmp_db))
            self.assertFalse(os.path.lexists(wal_path))
            self.assertFalse(os.path.lexists(shm_path))
            for path in unrelated_paths:
                self.assertTrue(path.exists(), path)

    def test_pull_cloud_db_checkpoint_failure_retains_current_wal_shm_prev_cleans_only_pull(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
            tmp_db.write_bytes(b"stale pull")
            backup_db.write_bytes(b"old prev")
            wal_path.write_bytes(b"wal")
            shm_path.write_bytes(b"shm")

            def forbidden(*args, **kwargs):
                raise AssertionError("later stage called after checkpoint failure")

            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=False):
                with unittest.mock.patch.object(launcher, "remove_sqlite_wal_files", side_effect=forbidden):
                    with unittest.mock.patch.object(launcher.os, "replace", side_effect=forbidden):
                        result = launcher.pull_cloud_db(db_file, "source", "remote_db", forbidden)
            self.assertFalse(result)
            self.assertEqual(db_file.read_bytes(), b"current")
            self.assertEqual(wal_path.read_bytes(), b"wal")
            self.assertEqual(shm_path.read_bytes(), b"shm")
            self.assertEqual(backup_db.read_bytes(), b"old prev")
            self.assertFalse(os.path.lexists(tmp_db))

    def test_pull_cloud_db_absent_db_skips_checkpoint_and_replaces_without_prev(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
            remote_content = b"new remote database"

            def fake_rclone(args):
                Path(args[2]).write_bytes(remote_content)
                return 0

            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", side_effect=AssertionError("checkpoint called")) as checkpoint:
                self.assertTrue(launcher.pull_cloud_db(db_file, "source", "remote_db", fake_rclone))
            checkpoint.assert_not_called()
            self.assertEqual(db_file.read_bytes(), remote_content)
            self.assertFalse(backup_db.exists())
            self.assertFalse(tmp_db.exists())
            self.assertFalse(wal_path.exists())
            self.assertFalse(shm_path.exists())

    def test_pull_cloud_db_pull_failures_preserve_local_wal_shm_prev_clean_pull(self):
        scenarios = ("nonzero", "exception", "missing", "empty", "directory", "non_file")
        for scenario in scenarios:
            with self.subTest(scenario=scenario):
                with tempfile.TemporaryDirectory() as tmp:
                    db_file = Path(tmp) / "vact.db"
                    db_file.write_bytes(b"current")
                    tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
                    tmp_db.write_bytes(b"stale pull")
                    backup_db.write_bytes(b"old prev")
                    wal_path.write_bytes(b"wal")
                    shm_path.write_bytes(b"shm")
                    statuses = []

                    def fake_rclone(args):
                        destination = Path(args[2])
                        if scenario == "nonzero":
                            destination.write_bytes(b"partial")
                            return 1
                        if scenario == "exception":
                            raise OSError("password=download-secret")
                        if scenario == "empty":
                            destination.write_bytes(b"")
                        elif scenario == "directory":
                            destination.unlink()
                            destination.mkdir()
                        elif scenario == "non_file":
                            destination.unlink()
                            destination.mkdir()
                        return 0

                    with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                        result = launcher.pull_cloud_db(db_file, "source", "remote_db", fake_rclone, status=statuses.append)
                    self.assertFalse(result)
                    self.assertEqual(db_file.read_bytes(), b"current")
                    self.assertEqual(wal_path.read_bytes(), b"wal")
                    self.assertEqual(shm_path.read_bytes(), b"shm")
                    self.assertEqual(backup_db.read_bytes(), b"old prev")
                    self.assertFalse(os.path.lexists(tmp_db))
                    rendered = "\n".join(statuses)
                    self.assertNotIn("download-secret", rendered)

    def test_pull_cloud_db_download_failure_reports_actual_pull_cleanup(self):
        for pull_present in (False, True):
            with self.subTest(pull_present=pull_present):
                with tempfile.TemporaryDirectory() as tmp:
                    db_file = Path(tmp) / "vact.db"
                    db_file.write_bytes(b"current")
                    tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
                    statuses = []

                    def failed_rclone(args):
                        if pull_present:
                            Path(args[2]).write_bytes(b"partial")
                        return 1

                    patches = [unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True)]
                    if pull_present:
                        patches.append(unittest.mock.patch.object(Path, "unlink", side_effect=PermissionError("locked")))
                    with patches[0]:
                        if pull_present:
                            with patches[1]:
                                result = launcher.pull_cloud_db(db_file, "source", "remote_db", failed_rclone, status=statuses.append)
                        else:
                            result = launcher.pull_cloud_db(db_file, "source", "remote_db", failed_rclone, status=statuses.append)

                    self.assertFalse(result)
                    rendered = "\n".join(statuses)
                    self.assertEqual(os.path.lexists(tmp_db), pull_present)
                    if pull_present:
                        self.assertIn("`.pull` may remain", rendered)
                        self.assertNotIn("`.pull` removed", rendered)
                    else:
                        self.assertIn("`.pull` removed", rendered)
                        self.assertNotIn("`.pull` may remain", rendered)
                    if pull_present:
                        tmp_db.unlink()

    def test_pull_cloud_db_verification_failure_reports_actual_pull_cleanup(self):
        for pull_kind in ("missing", "empty", "non_file"):
            with self.subTest(pull_kind=pull_kind):
                with tempfile.TemporaryDirectory() as tmp:
                    db_file = Path(tmp) / "vact.db"
                    db_file.write_bytes(b"current")
                    tmp_db = Path(str(db_file) + ".pull")
                    statuses = []

                    def verification_failed(args):
                        if pull_kind == "empty":
                            Path(args[2]).write_bytes(b"")
                        elif pull_kind == "non_file":
                            Path(args[2]).mkdir()
                        return 0

                    with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                        result = launcher.pull_cloud_db(db_file, "source", "remote_db", verification_failed, status=statuses.append)

                    self.assertFalse(result)
                    rendered = "\n".join(statuses)
                    self.assertIn("`.pull` removed", rendered)
                    self.assertNotIn("`.pull` may remain", rendered)

    def test_pull_cloud_db_stale_pull_remove_failure_stops_before_rclone(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
            tmp_db.write_bytes(b"stale pull")
            backup_db.write_bytes(b"old prev")
            wal_path.write_bytes(b"wal")
            shm_path.write_bytes(b"shm")
            called = []

            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                with unittest.mock.patch.object(Path, "unlink", side_effect=OSError("denied")):
                    result = launcher.pull_cloud_db(db_file, "source", "remote_db", lambda args: called.append(args) or 0)
            self.assertFalse(result)
            self.assertEqual(called, [])
            self.assertEqual(db_file.read_bytes(), b"current")
            self.assertEqual(wal_path.read_bytes(), b"wal")
            self.assertEqual(shm_path.read_bytes(), b"shm")
            self.assertEqual(backup_db.read_bytes(), b"old prev")
            # The real filesystem can clean up after the simulated permission error.
            tmp_db.unlink(missing_ok=True)

    def test_pull_cloud_db_backup_failure_preserves_current_sidecars_existing_or_partial_prev(self):
        for partial in (False, True):
            with self.subTest(partial=partial):
                with tempfile.TemporaryDirectory() as tmp:
                    db_file = Path(tmp) / "vact.db"
                    db_file.write_bytes(b"current")
                    tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
                    backup_db.write_bytes(b"old prev")
                    wal_path.write_bytes(b"wal")
                    shm_path.write_bytes(b"shm")
                    statuses = []

                    def fake_rclone(args):
                        Path(args[2]).write_bytes(b"remote")
                        return 0

                    def failed_copy(src, dst):
                        if partial:
                            Path(dst).write_bytes(b"partial prev")
                        raise OSError("password=backup-secret")

                    with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                        with unittest.mock.patch.object(launcher.shutil, "copy2", side_effect=failed_copy):
                            with unittest.mock.patch.object(launcher.os, "replace", side_effect=AssertionError("replace called")):
                                result = launcher.pull_cloud_db(db_file, "source", "remote_db", fake_rclone, status=statuses.append)
                    self.assertFalse(result)
                    self.assertEqual(db_file.read_bytes(), b"current")
                    self.assertEqual(wal_path.read_bytes(), b"wal")
                    self.assertEqual(shm_path.read_bytes(), b"shm")
                    self.assertTrue(backup_db.exists())
                    if not partial:
                        self.assertEqual(backup_db.read_bytes(), b"old prev")
                    self.assertFalse(os.path.lexists(tmp_db))
                    self.assertNotIn("backup-secret", "\n".join(statuses))

    def test_pull_cloud_db_wal_cleanup_failure_stops_before_replace(self):
        for scenario in ("raises", "leaves_sidecars", "leaves_wal", "leaves_shm"):
            with self.subTest(scenario=scenario):
                with tempfile.TemporaryDirectory() as tmp:
                    db_file = Path(tmp) / "vact.db"
                    db_file.write_bytes(b"current")
                    tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
                    wal_path.write_bytes(b"wal")
                    shm_path.write_bytes(b"shm")
                    backup_db.write_bytes(b"old prev")

                    def fake_rclone(args):
                        Path(args[2]).write_bytes(b"remote")
                        return 0

                    def broken_cleanup(path, fail_on_error=False):
                        if scenario == "raises":
                            raise OSError("password=cleanup-secret")
                        if scenario == "leaves_sidecars":
                            return
                        if scenario == "leaves_wal":
                            shm_path.unlink(missing_ok=True)
                            return
                        if scenario == "leaves_shm":
                            wal_path.unlink(missing_ok=True)
                            return

                    with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                        with unittest.mock.patch.object(launcher, "remove_sqlite_wal_files", side_effect=broken_cleanup):
                            with unittest.mock.patch.object(launcher.os, "replace", side_effect=AssertionError("replace called")) as replace:
                                result = launcher.pull_cloud_db(db_file, "source", "remote_db", fake_rclone)
                    self.assertFalse(result)
                    replace.assert_not_called()
                    self.assertEqual(db_file.read_bytes(), b"current")
                    self.assertEqual(backup_db.read_bytes(), b"current")
                    self.assertTrue(backup_db.exists())
                    self.assertFalse(os.path.lexists(tmp_db))

    def test_pull_cloud_db_os_replace_failure_keeps_current_and_prev_cleans_pull_reports_scrubbed(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
            backup_db.write_bytes(b"old prev")
            wal_path.write_bytes(b"wal")
            shm_path.write_bytes(b"shm")
            statuses = []

            def fake_rclone(args):
                Path(args[2]).write_bytes(b"remote")
                return 0

            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                with unittest.mock.patch.object(launcher.os, "replace", side_effect=OSError("password=replace-secret")):
                    result = launcher.pull_cloud_db(
                        db_file,
                        "vactcloud:vact.db token=source-secret",
                        "vactcloud:VACT-Data/vact.db password=remote-db-secret",
                        fake_rclone,
                        status=statuses.append,
                    )
            self.assertFalse(result)
            self.assertEqual(db_file.read_bytes(), b"current")
            self.assertTrue(backup_db.exists())
            self.assertEqual(backup_db.read_bytes(), b"current")
            self.assertFalse(os.path.lexists(tmp_db))
            self.assertFalse(os.path.lexists(wal_path))
            self.assertFalse(os.path.lexists(shm_path))
            rendered = "\n".join(statuses)
            self.assertNotIn("replace-secret", rendered)
            self.assertNotIn("source-secret", rendered)
            self.assertNotIn("remote-db-secret", rendered)
            self.assertIn(REDACTED, rendered)
            self.assertLessEqual(len(statuses[-1]), launcher.DIAGNOSTIC_LIMIT)

    def test_pull_cloud_db_cancellation_at_each_check_no_later_stage_and_cleans_pull(self):
        for cancel_at in range(1, 6):
            with self.subTest(cancel_at=cancel_at):
                with tempfile.TemporaryDirectory() as tmp:
                    db_file = Path(tmp) / "vact.db"
                    db_file.write_bytes(b"current")
                    tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
                    tmp_db.write_bytes(b"stale pull")
                    backup_db.write_bytes(b"old prev")
                    wal_path.write_bytes(b"wal")
                    shm_path.write_bytes(b"shm")
                    checks = []
                    checkpoint_calls = []
                    pull_calls = []
                    backup_calls = []
                    cleanup_calls = []
                    replace_calls = []

                    def check(cancel_event):
                        checks.append(len(checks) + 1)
                        if len(checks) == cancel_at:
                            raise OperationCancelled()

                    def checkpoint(path):
                        checkpoint_calls.append(path)
                        return True

                    def fake_rclone(args):
                        pull_calls.append(list(args))
                        Path(args[2]).write_bytes(b"remote")
                        return 0

                    real_copy = shutil.copy2

                    def backup(src, dst):
                        backup_calls.append((src, dst))
                        return real_copy(src, dst)

                    def cleanup(path, fail_on_error=False):
                        cleanup_calls.append((path, fail_on_error))
                        wal_path.unlink(missing_ok=True)
                        shm_path.unlink(missing_ok=True)

                    def replace(src, dst):
                        replace_calls.append((src, dst))
                        return os.replace(src, dst)

                    with unittest.mock.patch.object(launcher, "_check_cancelled", side_effect=check):
                        with unittest.mock.patch.object(launcher, "sqlite_checkpoint", side_effect=checkpoint):
                            with unittest.mock.patch.object(launcher.shutil, "copy2", side_effect=backup):
                                with unittest.mock.patch.object(launcher, "remove_sqlite_wal_files", side_effect=cleanup):
                                    with unittest.mock.patch.object(launcher.os, "replace", side_effect=replace):
                                        with self.assertRaises(OperationCancelled):
                                            launcher.pull_cloud_db(
                                                db_file,
                                                "source",
                                                "remote_db",
                                                fake_rclone,
                                                cancel_event=threading.Event(),
                                            )
                    self.assertEqual(len(checks), cancel_at)
                    self.assertEqual(len(checkpoint_calls), 1 if cancel_at >= 2 else 0)
                    self.assertEqual(len(pull_calls), 1 if cancel_at >= 3 else 0)
                    self.assertEqual(len(backup_calls), 1 if cancel_at >= 4 else 0)
                    self.assertEqual(len(cleanup_calls), 1 if cancel_at >= 5 else 0)
                    self.assertEqual(len(replace_calls), 0)
                    self.assertFalse(os.path.lexists(tmp_db))
                    self.assertEqual(db_file.read_bytes(), b"current")

    def test_pull_cloud_db_actual_cancellation_stage_callbacks_and_after_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
            cancel_event = threading.Event()
            cancel_event.set()
            called = []
            with self.assertRaises(OperationCancelled):
                launcher.pull_cloud_db(db_file, "source", "remote_db", lambda args: called.append(args) or 0, cancel_event)
            self.assertEqual(called, [])
            self.assertEqual(db_file.read_bytes(), b"current")
            self.assertFalse(os.path.lexists(tmp_db))

        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")
            tmp_db, backup_db, wal_path, shm_path = self._paths(db_file)
            wal_path.write_bytes(b"wal")
            shm_path.write_bytes(b"shm")
            backup_db.write_bytes(b"old prev")
            cancel_event = threading.Event()
            statuses = []

            def fake_rclone(args):
                Path(args[2]).write_bytes(b"remote")
                return 0

            real_replace = os.replace

            def replace_and_cancel(src, dst):
                real_replace(src, dst)
                cancel_event.set()

            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                with unittest.mock.patch.object(launcher.os, "replace", side_effect=replace_and_cancel):
                    with self.assertRaises(OperationCancelled):
                        launcher.pull_cloud_db(db_file, "source", "remote_db", fake_rclone, cancel_event, statuses.append)
            self.assertEqual(db_file.read_bytes(), b"remote")
            self.assertTrue(backup_db.exists())
            self.assertFalse(os.path.lexists(tmp_db))
            self.assertTrue(any("replacement" in message.lower() and ("already" in message.lower() or "completed" in message.lower()) for message in statuses))
            self.assertFalse(any("not replace" in message.lower() or "prevented" in message.lower() for message in statuses))

    def test_pull_cloud_db_cancellation_reports_actual_pull_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")
            tmp_db = Path(str(db_file) + ".pull")
            cancel_event = threading.Event()
            statuses = []
            real_replace = os.replace

            def fake_rclone(args):
                Path(args[2]).write_bytes(b"remote")
                return 0

            def replace_and_cancel(src, dst):
                real_replace(src, dst)
                tmp_db.write_bytes(b"leftover")
                cancel_event.set()

            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                with unittest.mock.patch.object(launcher.os, "replace", side_effect=replace_and_cancel):
                    with unittest.mock.patch.object(launcher, "_remove_quietly", return_value=None):
                        with self.assertRaises(OperationCancelled):
                            launcher.pull_cloud_db(db_file, "source", "remote_db", fake_rclone, cancel_event, statuses.append)

            rendered = "\n".join(statuses)
            self.assertTrue(os.path.lexists(tmp_db))
            self.assertIn("`.pull` may remain", rendered)
            self.assertNotIn("`.pull` removed", rendered)
            tmp_db.unlink()

    def test_pull_cloud_db_status_is_scrubbed_and_status_errors_do_not_change_result(self):
        secret = "status-secret-value"
        statuses = []

        def failed_rclone(args):
            raise OSError(f"password={secret} token={secret}")

        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")
            self.assertFalse(
                launcher.pull_cloud_db(
                    db_file,
                    f"vactcloud:vact.db token={secret}",
                    f"vactcloud:VACT-Data/vact.db password={secret}",
                    failed_rclone,
                    status=statuses.append,
                )
            )
        rendered = "\n".join(statuses)
        self.assertNotIn(secret, rendered)
        self.assertIn(REDACTED, rendered)
        self.assertTrue(all(len(message) <= launcher.DIAGNOSTIC_LIMIT for message in statuses))

        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "vact.db"
            db_file.write_bytes(b"current")

            def bad_status(message):
                raise RuntimeError(secret)

            self.assertFalse(launcher.pull_cloud_db(db_file, "source", "remote_db", lambda args: 1, status=bad_status))


class _FakeRcloneProcess:
    def __init__(self, returncode=0, on_wait=None, pid=12345):
        self.returncode = returncode
        self.on_wait = on_wait
        self.pid = pid
        self.killed = False
        self.wait_calls = []

    def wait(self, timeout=None):
        self.wait_calls.append(timeout)
        if self.on_wait is not None:
            callback = self.on_wait
            self.on_wait = None
            callback()
        return self.returncode

    def kill(self):
        self.killed = True


class RcloneTests(unittest.TestCase):
    def test_rclone_args_are_safe_list_argv_with_spaces_unicode_metacharacters_and_quotes(self):
        rclone_exe = Path("app root Đại học") / "rclone $&;`'\" bin"
        rclone_conf = Path("config folder đá") / "rclone conf;$`'\".conf"
        remote_path = "vactcloud:VACT-Data/tên file $&;`'\".db"
        destination = Path("downloads có khoảng trắng") / "out;$&`'\".db"
        args = [
            "copyto",
            remote_path,
            str(destination),
            "value with spaces;$&|`'\"\\nothing",
        ]

        argv = launcher.rclone_argv(rclone_exe, rclone_conf, args)

        self.assertIsInstance(argv, list)
        self.assertTrue(all(isinstance(item, str) for item in argv))
        self.assertEqual(
            argv,
            [str(rclone_exe), "--config", str(rclone_conf), *args],
        )
        self.assertFalse(any(item.startswith('"') and item.endswith('"') for item in argv))

    def test_rclone_args_global_config_order_and_supported_subcommands(self):
        exe = Path("rclone folder") / "rclone"
        conf = Path("config folder") / "rclone.conf"
        src = Path("local folder") / "vact;$&`.db"
        dst = "vactcloud:VACT-Data/vact.db"

        self.assertEqual(
            launcher.rclone_argv(exe, conf, ["copyto", str(src), dst]),
            [str(exe), "--config", str(conf), "copyto", str(src), dst],
        )
        self.assertEqual(
            launcher.rclone_argv(exe, conf, ["lsjson", "--stat", dst]),
            [str(exe), "--config", str(conf), "lsjson", "--stat", dst],
        )
        self.assertEqual(
            launcher.rclone_argv(exe, conf, ["lsd", "vactcloud:", "--max-depth", "1"]),
            [str(exe), "--config", str(conf), "lsd", "vactcloud:", "--max-depth", "1"],
        )
        self.assertEqual(launcher.cloud_remote_path("vact.db", "dropbox"), "vactcloud:VACT-Data/vact.db")
        self.assertEqual(launcher.cloud_remote_path("vact.db", "onedrive"), "vactcloud:VACT-Data/vact.db")
        self.assertEqual(launcher.cloud_remote_path("vact.db", "gdrive"), "gdrive:VACT-Data/vact.db")
        self.assertEqual(launcher.get_rclone_remote_name("dropbox"), "vactcloud")
        self.assertEqual(launcher.get_rclone_remote_name("gdrive"), "gdrive")

    def test_rclone_capture_uses_list_argv_shell_false_start_new_session_cwd_workdir_and_temp_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "space đại học $&;`'"
            base.mkdir()
            exe = base / "rclone binary;$&`.bin"
            conf = base / "rclone conf;$&`.conf"
            workdir = base / "work dir đại học"
            workdir.mkdir()
            captured = {}

            def fake_popen(argv, **kwargs):
                captured["argv"] = argv
                captured["kwargs"] = kwargs
                process = _FakeRcloneProcess(returncode=0)
                return process

            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                result = launcher.run_rclone_capture(
                    exe,
                    conf,
                    workdir,
                    ["lsjson", "--stat", "vactcloud:VACT-Data/vact.db"],
                )

            self.assertIsInstance(result, launcher.ProcessResult)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(
                captured["argv"],
                [str(exe), "--config", str(conf), "lsjson", "--stat", "vactcloud:VACT-Data/vact.db"],
            )
            kwargs = captured["kwargs"]
            self.assertIs(kwargs["shell"], False)
            self.assertIs(kwargs["start_new_session"], True)
            self.assertEqual(Path(kwargs["cwd"]), workdir)
            self.assertIsNot(kwargs["stdout"], subprocess.PIPE)
            self.assertIsNot(kwargs["stderr"], subprocess.PIPE)
            self.assertNotEqual(kwargs["stdout"], subprocess.PIPE)
            self.assertNotEqual(kwargs["stderr"], subprocess.PIPE)
            self.assertTrue(hasattr(kwargs["stdout"], "fileno"))
            self.assertTrue(hasattr(kwargs["stderr"], "fileno"))

    def test_scrubbed_process_result_extra_secrets_iteration_failure_before_and_after_yield(self):
        for failure_point in ("before_yield", "after_yield"):
            with self.subTest(failure_point=failure_point):
                secret = "iterator-secret-" + failure_point

                def extra_secrets():
                    if failure_point == "before_yield":
                        raise RuntimeError("iterator failed before yield")
                    yield secret
                    raise RuntimeError("iterator failed after yield")

                result = launcher.ProcessResult(returncode=0, stdout=secret, stderr=secret)
                output = launcher._scrubbed_process_result(result, extra_secrets())
                rendered = output.stdout + "\n" + output.stderr
                self.assertNotIn(secret, rendered, "secret leaked after iterator failure")
                self.assertEqual(output.stdout, REDACTED)
                self.assertEqual(output.stderr, REDACTED)
                self.assertEqual(output.returncode, result.returncode)

    def test_rclone_capture_extra_secrets_iteration_failure_before_and_after_yield_is_fail_closed(self):
        for failure_point in ("before_yield", "after_yield"):
            with self.subTest(failure_point=failure_point):
                secret = "public-iterator-secret-" + failure_point

                def extra_secrets():
                    if failure_point == "before_yield":
                        raise RuntimeError("iterator failed before yield")
                    yield secret
                    raise RuntimeError("iterator failed after yield")

                def fake_popen(argv, **kwargs):
                    kwargs["stdout"].write(secret + " safe-output")
                    kwargs["stdout"].flush()
                    kwargs["stderr"].write(secret + " safe-error")
                    kwargs["stderr"].flush()
                    return _FakeRcloneProcess(returncode=0)

                with tempfile.TemporaryDirectory() as tmp:
                    base = Path(tmp)
                    with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                        with unittest.mock.patch.object(launcher, "_rclone_extra_secrets", return_value=extra_secrets()):
                            result = launcher.run_rclone_capture(
                                base / "rclone",
                                base / "rclone.conf",
                                base,
                                ["lsd", "vactcloud:", "--max-depth", "1"],
                            )

                rendered = result.stdout + "\n" + result.stderr
                self.assertNotIn(secret, rendered, "secret leaked after iterator failure")
                self.assertEqual(result.stdout, REDACTED)
                self.assertEqual(result.stderr, REDACTED)
                self.assertEqual(result.returncode, 0)

    def test_rclone_capture_scrubs_and_truncates_stdout_stderr_and_diagnostic_without_raw_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            conf = base / "rclone.conf"
            conf.write_text(
                "\n".join(
                    [
                        "[vactcloud]",
                        "type=dropbox",
                        "client_id=client-id-value",
                        "client_secret=client-secret-value",
                        "token=token-value",
                        "password=password-value",
                        "key=key-value",
                    ]
                ),
                encoding="utf-8",
            )
            secrets = [
                "client-id-value",
                "client-secret-value",
                "token-value",
                "password-value",
                "key-value",
            ]
            raw_stdout = "client-secret-value " + ("S" * 1000)
            raw_stderr = "password=password-value token=token-value " + ("E" * 1000)

            def fake_popen(argv, **kwargs):
                kwargs["stdout"].write(raw_stdout)
                kwargs["stdout"].flush()
                kwargs["stderr"].write(raw_stderr)
                kwargs["stderr"].flush()
                return _FakeRcloneProcess(returncode=1)

            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                result = launcher.run_rclone_capture(
                    base / "rclone",
                    conf,
                    base,
                    ["lsd", "vactcloud:", "--max-depth", "1"],
                )

            rendered = result.stdout + "\n" + result.stderr
            for secret in secrets:
                self.assertNotIn(secret, rendered)
            self.assertLessEqual(len(result.stdout), 500)
            self.assertLessEqual(len(result.stderr), 500)
            self.assertIn(REDACTED, rendered)

    def test_remote_file_present_uses_lsjson_stat_and_detail_combines_stderr_stdout_scrubbed_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            conf = base / "rclone.conf"
            conf.write_text("[vactcloud]\ntype=dropbox\nclient_secret=client-secret-value\n", encoding="utf-8")
            remote_path = "vactcloud:VACT-Data/vact.db"
            captured = {}

            def fake_capture(rclone_exe, rclone_conf, workdir, args, cancel_event=None, timeout=None):
                captured["args"] = args
                captured["cancel_event"] = cancel_event
                return launcher.ProcessResult(
                    returncode=1,
                    stdout="stdout says client-secret-value",
                    stderr="stderr says password=password-value",
                )

            with unittest.mock.patch.object(launcher, "run_rclone_capture", side_effect=fake_capture):
                status = launcher.test_remote_file_present(base / "rclone", conf, base, remote_path)

            self.assertIsInstance(status, launcher.RemoteFileStatus)
            self.assertEqual(captured["args"], ["lsjson", "--stat", remote_path])
            self.assertFalse(status.exists)
            self.assertTrue(status.is_error)
            self.assertEqual(status.exit_code, 1)
            self.assertEqual(status.path, remote_path)
            self.assertLessEqual(len(status.detail), 500)
            self.assertNotIn("client-secret-value", status.detail)
            self.assertNotIn("password-value", status.detail)
            self.assertIn("stdout says", status.detail)
            self.assertIn("stderr says", status.detail)
            self.assertIn(REDACTED, status.detail)

    def test_remote_file_present_real_rclone_capture_valid_long_lsjson_and_bounded_detail(self):
        for is_dir, expected_exists in ((False, True), (True, False)):
            with self.subTest(is_dir=is_dir):
                rendered = json.dumps(
                    {
                        "Path": "vact.db",
                        "Name": "x" * 600,
                        "Size": 266240,
                        "MimeType": "application/x-sqlite3",
                        "ModTime": "2026-12-10T00:00:00Z",
                        "IsDir": is_dir,
                    },
                    ensure_ascii=False,
                )
                self.assertGreater(len(rendered), launcher.DIAGNOSTIC_LIMIT)
                self.assertTrue(json.loads(rendered))
                self.assertEqual(json.loads(rendered).get("IsDir"), is_dir)

                def fake_popen(argv, **kwargs):
                    kwargs["stdout"].write(rendered)
                    kwargs["stdout"].flush()
                    return _FakeRcloneProcess(returncode=0)

                with tempfile.TemporaryDirectory() as tmp:
                    base = Path(tmp)
                    with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                        status = launcher.test_remote_file_present(
                            base / "rclone",
                            base / "rclone.conf",
                            base,
                            "vactcloud:VACT-Data/vact.db",
                        )

                self.assertEqual(status.exists, expected_exists)
                if status.exists:
                    self.assertFalse(status.is_error)
                self.assertLessEqual(len(status.detail), launcher.DIAGNOSTIC_LIMIT)

    def test_remote_file_present_lsjson_is_dir_invalid_json_and_exit_codes(self):
        samples = [
            (0, '{"IsDir": false}', "", True, False),
            (0, '{"IsDir": false, "Name": "vact.db"}', "", True, False),
            (0, '{"IsDir": null}', "", True, False),
            (0, '{}', "", True, False),
            (0, '{"IsDir": true}', "", False, True),
            (0, "[]", "", False, True),
            (0, "null", "", False, True),
            (0, "not json", "", False, True),
            (0, "", "", False, True),
            (1, '{"IsDir": false}', "", False, True),
            (3, "", "not found", False, False),
            (4, "", "anything", False, False),
            (3, "", "", False, False),
            (4, "", "", False, False),
            (5, "", "not found", False, False),
            (1, "", "NOT FOUND", False, False),
            (1, "", "File does not exist", False, False),
            (1, "", "File doesn't exist", False, False),
            (1, "", "DOES NOT EXIST", False, False),
            (1, "", "DOESN'T EXIST", False, False),
            (1, "stdout says not found", "", False, False),
            (1, "", "permission denied", False, True),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for returncode, stdout, stderr, expected_exists, expected_error in samples:
                with self.subTest(returncode=returncode, stdout=stdout, stderr=stderr):
                    def fake_capture(*args, **kwargs):
                        return launcher.ProcessResult(returncode=returncode, stdout=stdout, stderr=stderr)

                    remote_path = "vactcloud:VACT-Data/vact.db"
                    with unittest.mock.patch.object(launcher, "run_rclone_capture", side_effect=fake_capture):
                        status = launcher.test_remote_file_present(base / "rclone", base / "rclone.conf", base, remote_path)

                    self.assertEqual(status.exists, expected_exists)
                    self.assertEqual(status.is_error, expected_error)
                    if status.exists:
                        self.assertFalse(status.is_error)
                    self.assertEqual(status.exit_code, returncode)
                    self.assertEqual(status.path, remote_path)

    def test_remote_file_present_launch_error_is_error_and_scrubbed_not_raw(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            remote_path = "vactcloud:VACT-Data/vact.db"
            with unittest.mock.patch.object(
                launcher.subprocess,
                "Popen",
                side_effect=OSError("launch failed password=password-value token=token-value"),
            ):
                status = launcher.test_remote_file_present(base / "missing rclone", base / "rclone.conf", base, remote_path)

            self.assertFalse(status.exists)
            self.assertTrue(status.is_error)
            self.assertEqual(status.exit_code, -1)
            self.assertEqual(status.path, remote_path)
            self.assertLessEqual(len(status.detail), 500)
            self.assertNotIn("password-value", status.detail)
            self.assertNotIn("token-value", status.detail)

    def test_rclone_launch_error_returns_minus_one_scrubbed_result_no_raw_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            conf = base / "rclone.conf"
            conf.write_text("[vactcloud]\nclient_secret=client-secret-value\n", encoding="utf-8")
            with unittest.mock.patch.object(
                launcher.subprocess,
                "Popen",
                side_effect=OSError("cannot launch client-secret-value password=password-value"),
            ):
                result = launcher.run_rclone_capture(base / "rclone", conf, base, ["lsd", "vactcloud:", "--max-depth", "1"])
                rc = launcher.run_rclone_sync(base / "rclone", conf, base, ["lsd", "vactcloud:"])

            self.assertEqual(result.returncode, -1)
            self.assertLessEqual(len(result.stdout), 500)
            self.assertLessEqual(len(result.stderr), 500)
            rendered = result.stdout + result.stderr
            self.assertNotIn("client-secret-value", rendered)
            self.assertNotIn("password-value", rendered)
            self.assertEqual(rc, -1)

    def test_rclone_sync_returns_rclone_status_and_output_is_not_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with unittest.mock.patch.object(
                launcher.subprocess,
                "Popen",
                side_effect=lambda argv, **kwargs: _FakeRcloneProcess(returncode=7),
            ):
                rc = launcher.run_rclone_sync(base / "rclone", base / "rclone.conf", base, ["copyto", "a", "b"])
            self.assertEqual(rc, 7)

    def test_rclone_timeout_is_bounded_kills_process_group_and_returns_minus_one_without_raw_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            conf = base / "rclone.conf"
            conf.write_text("[vactcloud]\ntoken=token-value\n", encoding="utf-8")
            process = _FakeRcloneProcess(returncode=0)
            killed = []

            def timeout_wait(timeout=None):
                raise subprocess.TimeoutExpired(cmd="rclone", timeout=timeout or 0)

            process.wait = timeout_wait
            process.kill = lambda: killed.append("kill")

            def fake_popen(argv, **kwargs):
                kwargs["stdout"].write("token=token-value " + "x" * 1000)
                kwargs["stdout"].flush()
                kwargs["stderr"].write("token=token-value secret")
                kwargs["stderr"].flush()
                return process

            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                result = launcher.run_rclone_capture(base / "rclone", conf, base, ["lsd", "vactcloud:"], timeout=0.01)

            self.assertEqual(result.returncode, -1)
            self.assertNotIn("token-value", result.stdout + result.stderr)
            self.assertLessEqual(len(result.stdout), 500)
            self.assertLessEqual(len(result.stderr), 500)

    def test_rclone_cancel_before_process_checks_and_after_and_kills_process_group_with_bounded_wait(self):
        import signal
        import threading

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            exe = base / "rclone"
            conf = base / "rclone.conf"
            workdir = base
            args = ["lsd", "vactcloud:", "--max-depth", "1"]

            cancelled = threading.Event()
            cancelled.set()
            popen_called = []

            def forbidden_popen(*args, **kwargs):
                popen_called.append(args)
                raise AssertionError("Popen launched after cancel")

            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=forbidden_popen):
                with self.assertRaises(OperationCancelled):
                    launcher.run_rclone_capture(exe, conf, workdir, args, cancel_event=cancelled)
                with self.assertRaises(OperationCancelled):
                    launcher.run_rclone_sync(exe, conf, workdir, args, cancel_event=cancelled)
                with self.assertRaises(OperationCancelled):
                    launcher.test_remote_file_present(exe, conf, workdir, "vactcloud:x", cancel_event=cancelled)
                with self.assertRaises(OperationCancelled):
                    launcher.test_drive_data_present("dropbox", exe, conf, workdir, cancel_event=cancelled)
                with self.assertRaises(OperationCancelled):
                    launcher.test_cloud_connection("dropbox", exe, conf, workdir, cancel_event=cancelled)
            self.assertEqual(popen_called, [])

            cancel_after = threading.Event()
            process = _FakeRcloneProcess(returncode=0, on_wait=cancel_after.set)
            killpg_calls = []

            def fake_killpg(pid, sig):
                killpg_calls.append((pid, sig))

            with unittest.mock.patch.object(launcher.subprocess, "Popen", return_value=process):
                with unittest.mock.patch.object(launcher.os, "killpg", side_effect=fake_killpg, create=True):
                    with self.assertRaises(OperationCancelled):
                        launcher.run_rclone_capture(exe, conf, workdir, args, cancel_event=cancel_after)

            sigkill = getattr(signal, "SIGKILL", signal.SIGTERM)
            if killpg_calls:
                self.assertEqual(killpg_calls[0], (process.pid, sigkill))
                self.assertTrue(all(len(call[0:1]) == 1 for call in killpg_calls))
            else:
                self.assertTrue(process.killed)
            self.assertTrue(process.wait_calls)
            self.assertTrue(all(timeout is None or timeout >= 0 for timeout in process.wait_calls if timeout is not None))

    def test_rclone_no_checks_or_process_launch_after_cancel_for_local_and_legacy_paths(self):
        import threading

        cancel_event = threading.Event()
        cancel_event.set()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with self.assertRaises(OperationCancelled):
                launcher.test_drive_data_present("local", base / "rclone", base / "rclone.conf", base, cancel_event=cancel_event)
            with self.assertRaises(OperationCancelled):
                launcher.test_cloud_connection("local", base / "rclone", base / "rclone.conf", base, cancel_event=cancel_event)

    def test_drive_data_present_local_returns_no_remote_no_error_no_rclone(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with unittest.mock.patch.object(launcher, "test_remote_file_present", side_effect=AssertionError("cloud check called")):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("Popen called")):
                    status = launcher.test_drive_data_present("local", base / "rclone", base / "rclone.conf", base)

            self.assertFalse(status.exists)
            self.assertFalse(status.is_error)
            self.assertNotIn("vactcloud:", status.path)
            self.assertNotIn("gdrive:", status.path)

    def test_drive_data_present_cloud_primary_legacy_absent_error_and_remote_names(self):
        for mode, remote in (("dropbox", "vactcloud"), ("onedrive", "vactcloud"), ("gdrive", "gdrive"), ("invalid", "vactcloud"), ("", "vactcloud")):
            with self.subTest(mode=mode):
                primary = launcher.cloud_remote_path("vact.db", mode)
                legacy = remote + ":vact.db"
                self.assertEqual(primary, remote + ":VACT-Data/vact.db")

                calls = []

                def absent_check(rclone_exe, rclone_conf, workdir, remote_path, cancel_event=None):
                    calls.append(remote_path)
                    return launcher.RemoteFileStatus(False, False, 3, "not found", remote_path)

                with tempfile.TemporaryDirectory() as tmp:
                    base = Path(tmp)
                    with unittest.mock.patch.object(launcher, "test_remote_file_present", side_effect=absent_check):
                        status = launcher.test_drive_data_present(mode, base / "rclone", base / "rclone.conf", base)

                self.assertEqual(calls, [primary, legacy])
                self.assertFalse(status.exists)
                self.assertFalse(status.is_error)
                self.assertEqual(status.path, primary)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            primary = launcher.cloud_remote_path("vact.db", "dropbox")
            legacy = "vactcloud:vact.db"
            calls = []

            def legacy_exists(rclone_exe, rclone_conf, workdir, remote_path, cancel_event=None):
                calls.append(remote_path)
                if remote_path == legacy:
                    return launcher.RemoteFileStatus(True, False, 0, "found", remote_path)
                return launcher.RemoteFileStatus(False, False, 3, "not found", remote_path)

            with unittest.mock.patch.object(launcher, "test_remote_file_present", side_effect=legacy_exists):
                status = launcher.test_drive_data_present("dropbox", base / "rclone", base / "rclone.conf", base)

            self.assertEqual(calls, [primary, legacy])
            self.assertTrue(status.exists)
            self.assertFalse(status.is_error)
            self.assertEqual(status.path, legacy)
            self.assertEqual(status.detail, "Tìm thấy vact.db ở vị trí cũ: vactcloud:vact.db")

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            primary = launcher.cloud_remote_path("vact.db", "gdrive")
            calls = []

            def primary_exists(rclone_exe, rclone_conf, workdir, remote_path, cancel_event=None):
                calls.append(remote_path)
                return launcher.RemoteFileStatus(True, False, 0, "found", remote_path)

            with unittest.mock.patch.object(launcher, "test_remote_file_present", side_effect=primary_exists):
                status = launcher.test_drive_data_present("gdrive", base / "rclone", base / "rclone.conf", base)
            self.assertEqual(calls, [primary])
            self.assertEqual(status.path, primary)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            primary = launcher.cloud_remote_path("vact.db", "dropbox")
            calls = []

            def primary_error(rclone_exe, rclone_conf, workdir, remote_path, cancel_event=None):
                calls.append(remote_path)
                return launcher.RemoteFileStatus(False, True, 5, "permission denied", remote_path)

            with unittest.mock.patch.object(launcher, "test_remote_file_present", side_effect=primary_error):
                status = launcher.test_drive_data_present("dropbox", base / "rclone", base / "rclone.conf", base)
            self.assertEqual(calls, [primary])
            self.assertTrue(status.is_error)
            self.assertFalse(status.exists)

    def test_cloud_connection_local_rejected_and_cloud_lsd_detail_remote_path_and_cancel(self):
        import threading

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            exe = base / "rclone"
            conf = base / "rclone.conf"
            conf.write_text("[vactcloud]\ntype=dropbox\n", encoding="utf-8")

            with unittest.mock.patch.object(launcher, "run_rclone_capture", side_effect=AssertionError("Rclone called")):
                local = launcher.test_cloud_connection("local", exe, conf, base)
            self.assertFalse(local.exists)
            self.assertTrue(local.is_error)
            self.assertTrue(local.detail)
            self.assertLessEqual(len(local.detail), 500)

            for mode, remote in (("dropbox", "vactcloud"), ("onedrive", "vactcloud"), ("gdrive", "gdrive"), ("invalid", "vactcloud")):
                with self.subTest(mode=mode):
                    captured = {}

                    def fake_capture(rclone_exe, rclone_conf, workdir, args, cancel_event=None, timeout=None):
                        captured["args"] = args
                        captured["cancel_event"] = cancel_event
                        captured["workdir"] = workdir
                        return launcher.ProcessResult(returncode=0, stdout=" safe output ", stderr=" safe error ")

                    cancel_event = threading.Event()
                    with unittest.mock.patch.object(launcher, "run_rclone_capture", side_effect=fake_capture):
                        status = launcher.test_cloud_connection(mode, exe, conf, base, cancel_event=cancel_event)

                    self.assertEqual(captured["args"], ["lsd", remote + ":", "--max-depth", "1"])
                    self.assertIs(captured["cancel_event"], cancel_event)
                    self.assertEqual(Path(captured["workdir"]), base)
                    self.assertTrue(status.exists)
                    self.assertFalse(status.is_error)
                    self.assertEqual(status.exit_code, 0)
                    self.assertEqual(status.path, remote + ":")
                    self.assertIn("safe output", status.detail)
                    self.assertIn("safe error", status.detail)

            def fake_error_capture(rclone_exe, rclone_conf, workdir, args, cancel_event=None, timeout=None):
                return launcher.ProcessResult(returncode=1, stdout="token=token-value", stderr="password=password-value " + "x" * 800)

            with unittest.mock.patch.object(launcher, "run_rclone_capture", side_effect=fake_error_capture):
                failed = launcher.test_cloud_connection("dropbox", exe, conf, base)
            self.assertFalse(failed.exists)
            self.assertTrue(failed.is_error)
            self.assertEqual(failed.exit_code, 1)
            self.assertLessEqual(len(failed.detail), 500)
            self.assertNotIn("token-value", failed.detail)
            self.assertNotIn("password-value", failed.detail)

    def test_get_config_remote_type_ini_match_section_type_trim_lower_crlf_spaces_unicode_regex_escape_and_missing(self):
        remote = "vact cloud.Đại học+[test](1)$^*?{}\\|"
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "rclone config đại học.conf"
            conf.write_bytes(
                (
                    "; comment\r\n"
                    "[other]\r\n"
                    "type=drive\r\n"
                    "  [  " + remote + "  ]  \r\n"
                    "  type   =   Dropbox   \r\n"
                    "client_secret=not-read\r\n"
                    "[after]\r\n"
                    "type=onedrive\r\n"
                ).encode("utf-8")
            )

            self.assertEqual(launcher.get_config_remote_type(conf, remote), "dropbox")
            self.assertEqual(launcher.get_config_remote_type(conf, remote + "x"), "")
            self.assertEqual(launcher.get_config_remote_type(conf, "other"), "drive")
            self.assertEqual(launcher.get_config_remote_type(conf, "after"), "onedrive")
            self.assertEqual(launcher.get_config_remote_type(Path(tmp) / "missing.conf", remote), "")

            conf.write_text(
                "[vactcloud]\n"
                " type = onedrive \n"
                "token=not-returned\n"
                "[vactcloud2]\n"
                "type=drive\n",
                encoding="utf-8",
            )
            self.assertEqual(launcher.get_config_remote_type(conf, "vactcloud"), "onedrive")
            self.assertEqual(launcher.get_config_remote_type(conf, "vactcloud2"), "drive")

            conf.write_text("[vactcloud]\ntype=dropbox\n[broken\n type=drive\n", encoding="utf-8")
            self.assertEqual(launcher.get_config_remote_type(conf, "vactcloud"), "dropbox")

    def test_drive_ready_requires_executable_rclone_conf_and_matching_remote_type_for_cloud_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "space đại học"
            base.mkdir()
            exe = base / "rclone"
            exe.write_bytes(b"#!/bin/sh\n")
            if os.name == "posix":
                exe.chmod(0o755)
            conf = base / "rclone.conf"

            for mode in ("local", "invalid", "", "LOCAL", "dropboxx"):
                self.assertFalse(launcher.test_drive_ready(mode, exe, conf))

            self.assertFalse(launcher.test_drive_ready("dropbox", exe, conf))
            self.assertFalse(launcher.test_drive_ready("dropbox", base / "missing rclone", conf))

            conf.write_text("[vactcloud]\ntype=dropbox\n", encoding="utf-8")
            self.assertTrue(launcher.test_drive_ready("dropbox", exe, conf))
            self.assertFalse(launcher.test_drive_ready("onedrive", exe, conf))
            self.assertFalse(launcher.test_drive_ready("gdrive", exe, conf))
            self.assertFalse(launcher.test_drive_ready("dropbox", exe, base / "missing.conf"))

            conf.write_text("[vactcloud]\ntype=Dropbox\ntoken=not-read\n", encoding="utf-8")
            self.assertTrue(launcher.test_drive_ready("dropbox", exe, conf))
            conf.write_text("[vactcloud]\ntype=onedrive\n", encoding="utf-8")
            self.assertFalse(launcher.test_drive_ready("dropbox", exe, conf))
            self.assertTrue(launcher.test_drive_ready("onedrive", exe, conf))

            conf.write_text("[vactcloud]\ntype=onedrive\n", encoding="utf-8")
            conf2 = base / "other.conf"
            conf2.write_text("[gdrive]\ntype=drive\n", encoding="utf-8")
            self.assertFalse(launcher.test_drive_ready("gdrive", exe, conf))

            conf.write_text("[gdrive]\ntype=drive\n", encoding="utf-8")
            self.assertTrue(launcher.test_drive_ready("gdrive", exe, conf))

    def test_drive_ready_non_executable_rclone_is_rejected_on_posix(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            exe = base / "rclone"
            exe.write_bytes(b"")
            conf = base / "rclone.conf"
            conf.write_text("[vactcloud]\ntype=dropbox\n", encoding="utf-8")
            if os.name == "posix":
                exe.chmod(0o644)
                self.assertFalse(launcher.test_drive_ready("dropbox", exe, conf))
            else:
                self.skipTest("executable-bit check is POSIX-specific")


class RepoSafetyTests(unittest.TestCase):
    def test_copy_excludes_constants(self):
        required = {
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
        self.assertTrue(required.issubset(set(COPY_EXCLUDES)))
        self.assertIsInstance(COPY_EXCLUDES, frozenset)

    def test_gitignore_ignores_generated_portable_root(self):
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        entries = {line.strip() for line in gitignore.splitlines() if line.strip() and not line.startswith("#")}
        self.assertIn("VACT-Portable/", entries)

    def test_original_windows_launcher_unchanged(self):
        result = subprocess.run(
            ["git", "diff", "HEAD", "--name-only", "--", "VACT_Launcher.bat"],
            cwd=ROOT,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertFalse(result.stdout, "original Windows launcher was modified")


class ShellEntrypointTests(unittest.TestCase):
    def test_main_skeleton_and_operation_cancelled(self):
        # Task 7: main() builds the GUI; drive it with a fake Tk root (no display).
        fake_root = _FakeRoot()
        with unittest.mock.patch.object(launcher.tk, "Tk", return_value=fake_root):
            with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "Chưa có kết nối LAN")):
                self.assertIsNone(main())
        self.assertEqual(fake_root.title_text, "V-ACT Portable Launcher")
        self.assertTrue(issubclass(OperationCancelled, Exception))
        with self.assertRaises(OperationCancelled):
            raise OperationCancelled()

    def test_shell_entrypoint_shebang_script_dir_args_and_forbidden_constructs(self):
        shell_path = ROOT / "VACT_Launcher_Linux.sh"
        source = shell_path.read_text(encoding="utf-8")
        first_line = source.splitlines()[0] if source.splitlines() else ""
        self.assertEqual(first_line, "#!/bin/sh")
        self.assertIn('SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)', source)
        self.assertIn('"$SCRIPT_DIR"', source)
        self.assertIn('"$@"', source)
        self.assertNotRegex(source, r"(?m)(^|[;\s])eval([;\s]|$)")
        self.assertNotRegex(source, r"(?m)(^|[;\s])sudo([;\s]|$)")
        self.assertNotRegex(source, r"(?m)(^|[;\s])apt(-get)?([;\s]|$)")
        self.assertNotIn("shell=True", source)
        self.assertNotRegex(source, r"\.exe\b")
        self.assertNotRegex(source, r"(?m)(^|[;\s])(PowerShell|powershell|pwsh)([;\s]|$)")
        self.assertNotIn("/.tmp", source)
        hardcoded_tmp = "/" + "tmp"
        self.assertNotIn(hardcoded_tmp, source)
        self.assertNotIn("VACT_Launcher.bat", source.replace("VACT_Launcher_Linux.sh", ""))

        sh = shutil.which("sh")
        if sh:
            subprocess.run([sh, "-n", str(shell_path)], check=True)
        else:
            self.skipTest("sh unavailable")


class InstallTests(unittest.TestCase):
    def _repo_zip(self, path: Path, *, nested: bool = False, requirements: bool = True) -> None:
        import zipfile

        root = "vact-web-main/"
        web = root + ("vact-web/" if nested else "")
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(web + "app.py", "print('new')\n")
            if requirements:
                archive.writestr(web + "requirements.txt", "fastapi\n")
            archive.writestr(web + "nested/keep.txt", "source")
            archive.writestr(web + ".env", "SECRET_KEY=source-secret")
            archive.writestr(web + "vact.db", "source db")
            archive.writestr(web + "vact.db-wal", "source wal")
            archive.writestr(web + ".git/config", "source git")

    def test_repo_web_discovery_and_safe_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "V-ACT Đại học" / "space folder"
            base.mkdir(parents=True)

            for variant in ("root", "vact-web", "giao diện mới/vact-web"):
                with self.subTest(variant=variant):
                    root = base / variant.replace("/", "-")
                    root.mkdir()
                    source = root if variant == "root" else root / variant
                    source.mkdir(parents=True, exist_ok=True)
                    (source / "app.py").write_text("app", encoding="utf-8")
                    self.assertEqual(launcher.find_repo_web(root), source.resolve())
                    self.assertEqual(launcher.find_repo_web(source / "."), source.resolve())
                    shutil.rmtree(root)

            src = base / "source"
            src.mkdir()
            (src / "app.py").write_text("new app", encoding="utf-8")
            (src / ".env.example").write_text("EXAMPLE=1", encoding="utf-8")
            (src / "nested").mkdir()
            (src / "nested" / "new.txt").write_text("new", encoding="utf-8")
            (src / "nested" / "file.txt").write_text("source file", encoding="utf-8")

            protected_files = [
                ".env", "vact.db", "vact.db.prev", "vact.db.pull", "vact.db-wal", "vact.db-shm",
                "rclone.conf", "oauth_client.json", "storage_mode.txt", "vact_server.log",
                "VACT_Launcher.bat", "Chay_VACT.bat", "VACT_Launcher_Linux.sh", "VACT_Launcher_Linux.py",
            ]
            protected_dirs = [".git", "python", "rclone", "venv", ".venv", "__pycache__", "graphify-out", "VACT-Portable"]
            for name in protected_files:
                (src / name).write_text("source protected", encoding="utf-8")
            for name in protected_dirs:
                directory = src / name
                directory.mkdir()
                (directory / "inside.txt").write_text("source protected", encoding="utf-8")
            (src / "nested" / ".env").write_text("nested source secret", encoding="utf-8")

            dst = base / "destination"
            dst.mkdir()
            for name in protected_files + ["app.py", "nested/file.txt"]:
                target = dst / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"original bytes")
            (dst / ".env").write_bytes(b"keep\xffenv")
            (dst / "vact.db").write_bytes(b"keep\xffdb")
            for name in ("vact.db.prev", "vact.db.pull", "vact.db-wal", "vact.db-shm"):
                (dst / name).write_bytes(("keep " + name).encode("utf-8"))
            (dst / "rclone.conf").write_bytes(b"keep rclone conf")
            (dst / "oauth_client.json").write_bytes(b"keep oauth")
            (dst / "storage_mode.txt").write_bytes(b"keep storage")
            (dst / "vact_server.log").write_bytes(b"keep log")
            (dst / "nested" / "keep.txt").write_bytes(b"keep unrelated")
            (dst / "nested" / ".env").write_bytes(b"keep nested env")
            for name in protected_dirs:
                target = dst / name
                target.mkdir(exist_ok=True)
                (target / "inside.txt").write_bytes(b"keep destination")

            launcher.copy_folder_clean(src, dst, COPY_EXCLUDES)

            self.assertEqual((dst / "app.py").read_text(encoding="utf-8"), "new app")
            self.assertEqual((dst / "nested" / "file.txt").read_text(encoding="utf-8"), "source file")
            self.assertEqual((dst / ".env.example").read_text(encoding="utf-8"), "EXAMPLE=1")
            self.assertEqual((dst / "nested" / "new.txt").read_text(encoding="utf-8"), "new")
            self.assertEqual((dst / "nested" / "keep.txt").read_bytes(), b"keep unrelated")
            self.assertEqual((dst / ".env").read_bytes(), b"keep\xffenv")
            self.assertEqual((dst / "vact.db").read_bytes(), b"keep\xffdb")
            self.assertEqual((dst / "nested" / ".env").read_bytes(), b"keep nested env")
            for name in ("vact.db.prev", "vact.db.pull", "vact.db-wal", "vact.db-shm"):
                self.assertEqual((dst / name).read_bytes(), ("keep " + name).encode("utf-8"))
            self.assertEqual((dst / "rclone.conf").read_bytes(), b"keep rclone conf")
            self.assertEqual((dst / "oauth_client.json").read_bytes(), b"keep oauth")
            self.assertEqual((dst / "storage_mode.txt").read_bytes(), b"keep storage")
            self.assertEqual((dst / "vact_server.log").read_bytes(), b"keep log")
            for name in protected_dirs:
                self.assertEqual((dst / name / "inside.txt").read_bytes(), b"keep destination")

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(Exception):
                launcher.find_repo_web(Path(tmp))

    def test_safe_extract_zip_rejects_escape_and_links_and_extracts_safe_inside_paths(self):
        import stat
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            archive_path = base / "safe đại học.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("folder with space/V-ACT Đại học.txt", "contents")
                archive.writestr("folder with space/nested/file.txt", "nested")
                archive.writestr("./safe.txt", "dot safe")
            dest = base / "extract dest"
            launcher.safe_extract_zip(archive_path, dest)
            self.assertEqual((dest / "folder with space" / "V-ACT Đại học.txt").read_text(encoding="utf-8"), "contents")
            self.assertEqual((dest / "folder with space" / "nested" / "file.txt").read_text(encoding="utf-8"), "nested")
            self.assertEqual((dest / "safe.txt").read_text(encoding="utf-8"), "dot safe")

            bad_names = [
                "/absolute/path", "//server/share/path", "\\\\server\\share\\path", "C:/windows/path", "C:\\windows\\path",
                "C:relative", "D:folder/file", "../escape", "a/../../escape", "a/../escape", "a\\..\\escape",
                "a\\..\\..\\escape", "..", "folder/../../escape", "/tmp/escape",
            ]
            for name in bad_names:
                with self.subTest(name=name):
                    bad_zip = base / "bad.zip"
                    with zipfile.ZipFile(bad_zip, "w") as archive:
                        archive.writestr(name, "bad")
                    with self.assertRaises(ValueError):
                        launcher.safe_extract_zip(bad_zip, base / "bad-dest")

            link_zip = base / "links.zip"
            info = zipfile.ZipInfo("folder/link")
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(link_zip, "w") as archive:
                archive.writestr(info, "../outside")
            with self.assertRaises(ValueError):
                launcher.safe_extract_zip(link_zip, base / "links-dest")

    def test_safe_extract_tar_gz_extracts_regular_files_and_rejects_links_and_escape(self):
        import io
        import tarfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            archive_path = base / "uv.tar.gz"
            with tarfile.open(archive_path, "w:gz") as archive:
                data = b"#!/bin/sh\n"
                member = tarfile.TarInfo("uv-x86_64-unknown-linux-gnu/uv")
                member.size = len(data)
                member.mode = 0o755
                archive.addfile(member, io.BytesIO(data))
                directory = tarfile.TarInfo("folder with space")
                directory.type = tarfile.DIRTYPE
                archive.addfile(directory)
                unicode_member = tarfile.TarInfo("folder with space/Đại học.txt")
                contents = "nội dung".encode("utf-8")
                unicode_member.size = len(contents)
                archive.addfile(unicode_member, io.BytesIO(contents))
            dest = base / "extract"
            launcher.safe_extract_tar_gz(archive_path, dest)
            self.assertEqual((dest / "uv-x86_64-unknown-linux-gnu" / "uv").read_bytes(), b"#!/bin/sh\n")
            self.assertEqual((dest / "folder with space" / "Đại học.txt").read_text(encoding="utf-8"), "nội dung")

            for index, member_name in enumerate(("../escape", "/absolute", "a/../../escape", "C:\\x", "a\\..\\x")):
                bad = base / f"bad-{index}.tar.gz"
                with tarfile.open(bad, "w:gz") as archive:
                    member = tarfile.TarInfo(member_name)
                    member.size = 1
                    archive.addfile(member, io.BytesIO(b"x"))
                with self.assertRaises(ValueError):
                    launcher.safe_extract_tar_gz(bad, base / "bad-extract")

            link_archive = base / "link.tar.gz"
            with tarfile.open(link_archive, "w:gz") as archive:
                member = tarfile.TarInfo("uv")
                member.type = tarfile.SYMTYPE
                member.linkname = "../outside"
                archive.addfile(member)
            with self.assertRaises(ValueError):
                launcher.safe_extract_tar_gz(link_archive, base / "link-extract")

    def test_rclone_release_selection(self):
        for arch, expected in {"amd64": "linux-amd64", "x86_64": "linux-amd64", "arm64": "linux-arm64", "aarch64": "linux-arm64"}.items():
            with self.subTest(arch=arch):
                self.assertEqual(launcher.rclone_asset_name(arch), expected)
        for arch in ("386", "i386", "arm", "armv7", "x86", "ppc", "ppc64", "freebsd", "mac", "x86_64-pc-windows", ""):
            with self.subTest(arch=arch):
                with self.assertRaises(ValueError):
                    launcher.rclone_asset_name(arch)

        self.assertEqual(launcher.REPO_ZIP_URL, "https://github.com/nhathuy2804/vact-web/archive/refs/heads/main.zip")
        self.assertEqual(launcher.RCLONE_FALLBACK_VERSION, "v1.76.0")
        self.assertEqual(launcher.RCLONE_LATEST_URL, "https://api.github.com/repos/rclone/rclone/releases/latest")

        asset = "rclone-v1.76.0-linux-amd64.zip"
        malicious = [
            "rclone-v1.76.0-windows-amd64.zip", "rclone-v1.76.0-darwin-amd64.zip", "rclone-v1.76.0-mac-amd64.zip",
            "rclone-v1.76.0-linux-armv7.zip", "rclone-v1.76.0-linux-386.zip", "rclone-v1.76.0-freebsd-amd64.zip",
            asset + ".sig",
        ]
        release = {
            "assets": [
                *({"name": name, "browser_download_url": "https://example.invalid/" + name} for name in malicious),
                {"name": asset, "browser_download_url": "https://github.com/rclone/rclone/releases/download/v1.76.0/" + asset},
            ]
        }

        class FakeResponse:
            def __init__(self, payload): self.payload = payload; self.closed = False
            def read(self, *args): return json.dumps(self.payload).encode("utf-8")
            def close(self): self.closed = True
            def __enter__(self): return self
            def __exit__(self, *args): self.close()

        requests = []
        def fake_urlopen(request, timeout=None):
            requests.append((request, timeout))
            return FakeResponse(release)

        with unittest.mock.patch.object(launcher.platform, "machine", return_value="x86_64"):
            fallback = "https://github.com/rclone/rclone/releases/download/v1.76.0/rclone-v1.76.0-linux-amd64.zip"
            self.assertEqual(launcher.RCLONE_FALLBACK_URL, fallback)
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", side_effect=fake_urlopen):
                self.assertEqual(launcher.rclone_download_url(), "https://github.com/rclone/rclone/releases/download/v1.76.0/" + asset)
            request, timeout = requests[0]
            self.assertEqual(request.full_url, launcher.RCLONE_LATEST_URL)
            self.assertEqual(request.get_header("User-agent"), "VACT-Launcher-Linux/1.0")
            self.assertEqual(request.get_header("Content-type"), "application/vnd.github+json")
            self.assertIsNotNone(timeout); self.assertGreater(timeout, 0)
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", side_effect=OSError("token=super-secret")):
                self.assertEqual(launcher.rclone_download_url(), fallback)

    def test_uv_asset_and_download_url_reject_unsupported_architectures(self):
        self.assertEqual(launcher.uv_asset_name("x86_64"), "uv-x86_64-unknown-linux-gnu.tar.gz")
        self.assertEqual(launcher.uv_asset_name("amd64"), "uv-x86_64-unknown-linux-gnu.tar.gz")
        self.assertEqual(launcher.uv_asset_name("aarch64"), "uv-aarch64-unknown-linux-gnu.tar.gz")
        self.assertEqual(launcher.uv_asset_name("arm64"), "uv-aarch64-unknown-linux-gnu.tar.gz")
        for arch in ("386", "i386", "arm", "armv7", "x86", "ppc", "x86_64-pc-windows", ""):
            with self.subTest(arch=arch):
                with self.assertRaises(ValueError): launcher.uv_asset_name(arch)
        with unittest.mock.patch.object(launcher.platform, "machine", return_value="x86_64"):
            self.assertEqual(launcher.uv_download_url(), "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz")
        with unittest.mock.patch.object(launcher.platform, "machine", return_value="aarch64"):
            self.assertEqual(launcher.uv_download_url(), "https://github.com/astral-sh/uv/releases/latest/download/uv-aarch64-unknown-linux-gnu.tar.gz")
        with unittest.mock.patch.object(launcher.platform, "machine", return_value="armv7"):
            with self.assertRaises(ValueError): launcher.uv_download_url()

    def test_download_cancelled_at_entry_removes_stale_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); dest = base / "file.bin"; dest.write_bytes(b"original")
            partial = dest.with_name(dest.name + ".partial"); partial.write_bytes(b"stale partial")
            cancel_event = threading.Event(); cancel_event.set(); forbidden = unittest.mock.Mock()
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", forbidden):
                with self.assertRaises(OperationCancelled):
                    launcher.download_file("https://example.invalid", dest, cancel_event=cancel_event)
            self.assertFalse(partial.exists()); self.assertEqual(dest.read_bytes(), b"original"); forbidden.assert_not_called()

    def test_download_cancelled_after_final_progress_raises_instead_of_success(self):
        class FakeResponse:
            def __init__(self): self.chunks = [b"new"]; self.headers = {"Content-Length": "4"}; self.closed = False
            def read(self, size):
                if not self.chunks: return b""
                return self.chunks.pop(0)
            def close(self): self.closed = True

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); dest = base / "file.bin"; dest.write_bytes(b"pre-existing destination")
            partial = dest.with_name(dest.name + ".partial"); cancel_event = threading.Event(); progress = []
            def cancel_on_final(value):
                progress.append(value)
                if value == 100: cancel_event.set()
            response = FakeResponse()
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", return_value=response):
                with self.assertRaises(OperationCancelled):
                    launcher.download_file("https://example.invalid", dest, cancel_event=cancel_event, progress_cb=cancel_on_final)
            self.assertEqual(dest.read_bytes(), b"new")  # completed replacement is not rolled back
            self.assertFalse(partial.exists()); self.assertTrue(response.closed); self.assertIn(100, progress)
            self.assertNotEqual(dest.read_bytes(), b"pre-existing destination")

        # Already-cancelled calls emit no progress, including no final 100.
        with tempfile.TemporaryDirectory() as tmp:
            cancelled = threading.Event(); cancelled.set(); output = []
            partial = Path(tmp) / "x.partial"; partial.write_bytes(b"stale")
            with self.assertRaises(OperationCancelled):
                launcher.download_file("https://example.invalid", Path(tmp) / "x", cancel_event=cancelled, progress_cb=output.append)
            self.assertEqual(output, []); self.assertFalse(partial.exists())

    def test_download_cancellation_and_progress(self):
        class FakeResponse:
            def __init__(self, chunks, content_length=None, cancel_event=None, cancel_after_chunks=None):
                self.chunks = list(chunks); self.content_length = content_length; self.cancel_event = cancel_event
                self.cancel_after_chunks = cancel_after_chunks; self.reads = 0; self.closed = False
                self.headers = {} if content_length is None else {"Content-Length": str(content_length)}
            def read(self, size):
                self.reads += 1
                if not self.chunks: return b""
                chunk = self.chunks.pop(0)
                if self.cancel_after_chunks == self.reads and self.cancel_event is not None: self.cancel_event.set()
                return chunk
            def close(self): self.closed = True

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); dest = base / "nested folder" / "V-ACT Đại học.bin"; partial = dest.with_name(dest.name + ".partial")
            response = FakeResponse([b"a" * 65536, b"b" * 65536, b"c" * 65536], content_length=196608)
            requests = []
            def fake_urlopen(request, timeout=None): requests.append(request); return response
            progress = []
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", side_effect=fake_urlopen):
                launcher.download_file("https://example.invalid/V-ACT Đại học", dest, progress_cb=progress.append, progress_base=-50, progress_span=200)
            self.assertEqual(dest.read_bytes(), b"a" * 65536 + b"b" * 65536 + b"c" * 65536)
            self.assertFalse(partial.exists()); self.assertTrue(response.closed)
            self.assertEqual(progress[0], 0); self.assertEqual(progress[-1], 100); self.assertEqual(progress, sorted(progress))
            self.assertTrue(all(type(value) is int and 0 <= value <= 100 for value in progress))
            self.assertEqual(requests[0].get_header("User-agent"), "VACT-Launcher-Linux/1.0")

            cancel_dest = base / "cancelled.bin"; cancel_dest.write_bytes(b"pre-existing destination")
            cancel_partial = cancel_dest.with_name(cancel_dest.name + ".partial"); cancel_partial.write_bytes(b"stale partial")
            cancel_event = threading.Event()
            cancel_response = FakeResponse([b"x" * 65536, b"y" * 65536], content_length=131072, cancel_event=cancel_event, cancel_after_chunks=1)
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", return_value=cancel_response):
                with self.assertRaises(OperationCancelled):
                    launcher.download_file("https://example.invalid/cancel", cancel_dest, cancel_event=cancel_event, progress_cb=progress.append, progress_base=10, progress_span=80)
            self.assertEqual(cancel_dest.read_bytes(), b"pre-existing destination"); self.assertFalse(cancel_partial.exists()); self.assertTrue(cancel_response.closed)

            already_cancelled = threading.Event(); already_cancelled.set(); forbidden = unittest.mock.Mock()
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", forbidden):
                with self.assertRaises(OperationCancelled): launcher.download_file("https://example.invalid", base / "no.bin", cancel_event=already_cancelled)
            forbidden.assert_not_called()

    def test_download_errors_are_scrubbed_and_partial_removed_without_removing_dest(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); dest = base / "file.bin"; dest.write_bytes(b"original")
            partial = dest.with_name(dest.name + ".partial"); secret = "download-password-secret"
            with unittest.mock.patch.object(launcher.urllib.request, "urlopen", side_effect=OSError("password=" + secret + " url=https://user:" + secret + "@example.invalid")):
                with self.assertRaises(Exception) as ctx: launcher.download_file("https://example.invalid", dest)
            self.assertNotIn(secret, str(ctx.exception)); self.assertEqual(dest.read_bytes(), b"original"); self.assertFalse(partial.exists())

    @unittest.skipUnless(os.name == "posix", "normal POSIX virtualenvs use symlinked bin/python")
    def test_posix_venv_with_symlinked_python_is_created_and_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp) / "app root Đại học"; app_root.mkdir()
            venv_python = app_root / "venv" / "bin" / "python"

            created = launcher._ensure_app_venv(app_root, Path(os.sys.executable))
            self.assertEqual(created, venv_python)
            self.assertTrue(venv_python.is_file())
            reused = launcher._ensure_app_venv(app_root, Path(os.sys.executable))
            self.assertEqual(reused, venv_python); self.assertTrue(venv_python.is_file())

    def test_venv_python_symlink_is_not_rejected_when_file_is_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp); venv_dir = app_root / "venv"; venv_python = venv_dir / "bin" / "python"; venv_python.parent.mkdir(parents=True); venv_python.touch()
            with unittest.mock.patch.object(Path, "is_file", return_value=True):
                with unittest.mock.patch.object(Path, "is_symlink", side_effect=lambda p=None, *args: p == venv_python):
                    with unittest.mock.patch.object(launcher, "_python_is_312", return_value=True):
                        result = launcher._ensure_app_venv(app_root, Path(os.sys.executable))
            self.assertEqual(result, venv_python)

    def test_ensure_portable_python_reuses_verified_python312(self):
        app_root = Path(tempfile.mkdtemp()) / "V-ACT portable Đại học"; app_root.mkdir(parents=True)
        checks = []
        def python_check(executable, event=None):
            checks.append(Path(executable)); return str(executable) == os.sys.executable
        forbidden = unittest.mock.Mock(side_effect=AssertionError("process launched"))
        with unittest.mock.patch.object(launcher, "_python_is_312", side_effect=python_check):
            with unittest.mock.patch.object(launcher.shutil, "which", return_value=None):
                with unittest.mock.patch.object(launcher, "_run_process", forbidden):
                    result = launcher.ensure_portable_python(app_root)
        self.assertEqual(result, Path(os.sys.executable).resolve()); forbidden.assert_not_called(); self.assertIn(Path(os.sys.executable).resolve(), checks)

    def test_ensure_portable_python_uses_uv_with_portable_dirs_and_managed_preference(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp) / "V-ACT portable Đại học"; app_root.mkdir()
            python_root = app_root / "python"; python_root.mkdir(); (python_root / "uv").write_bytes(b"fake uv")
            found_python = python_root / "standalone" / "cpython-3.12" / "bin" / "python3.12"
            calls = []
            def selective_check(executable, event=None): return str(executable) == str(found_python)
            def fake_run(argv, cwd, env, cancel_event):
                calls.append((list(argv), Path(cwd), dict(env)))
                self.assertEqual(env["UV_PYTHON_INSTALL_DIR"], str(app_root / "python" / "standalone"))
                self.assertEqual(env["UV_CACHE_DIR"], str(app_root / "python" / "uv-cache"))
                self.assertEqual(env["UV_PYTHON_PREFERENCE"], "managed"); self.assertNotIn("UV_NO_MANAGED_PYTHON", env)
                if argv[1:] == ["python", "find", "3.12"]:
                    return launcher.ProcessResult(0, str(found_python) + "\n", "")
                return launcher.ProcessResult(0, "", "")
            with unittest.mock.patch.dict(os.environ, {"UV_NO_MANAGED_PYTHON": "1"}, clear=False):
                with unittest.mock.patch.object(launcher, "_python_is_312", side_effect=selective_check):
                    with unittest.mock.patch.object(launcher.shutil, "which", return_value=None):
                        with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                            result = launcher.ensure_portable_python(app_root)
            self.assertEqual(result, found_python.resolve())
            argvs = [call[0] for call in calls]
            self.assertTrue(any(argv[1:] == ["python", "install", "3.12"] for argv in argvs), argvs)
            self.assertTrue(any(argv[1:] == ["python", "find", "3.12"] for argv in argvs), argvs)

    def test_ensure_portable_python_downloads_portable_uv_and_cancels_before_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp); cancel_event = threading.Event(); cancel_event.set(); forbidden = unittest.mock.Mock()
            with unittest.mock.patch.object(launcher, "_python_is_312", return_value=False):
                with unittest.mock.patch.object(launcher.shutil, "which", return_value=None):
                    with unittest.mock.patch.object(launcher, "download_file", forbidden):
                        with self.assertRaises(OperationCancelled): launcher.ensure_portable_python(app_root, cancel_event=cancel_event)
            forbidden.assert_not_called()

        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp); process_calls = []
            def fake_download(url, dest, cancel_event=None, progress_cb=None, progress_base=0, progress_span=100):
                dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(b"uv archive")
            def fake_extract(archive, dest):
                target = dest / "uv-x86_64-unknown-linux-gnu" / "uv"; target.parent.mkdir(parents=True); target.write_bytes(b"uv")
            def fake_run(argv, cwd, env, cancel_event):
                process_calls.append(list(argv)); return launcher.ProcessResult(1, "", "unused")
            with unittest.mock.patch.object(launcher.platform, "machine", return_value="x86_64"):
                with unittest.mock.patch.object(launcher, "_python_is_312", return_value=False):
                    with unittest.mock.patch.object(launcher.shutil, "which", return_value=None):
                        with unittest.mock.patch.object(launcher, "download_file", side_effect=fake_download) as download:
                            with unittest.mock.patch.object(launcher, "safe_extract_tar_gz", side_effect=fake_extract) as extract:
                                with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                                    try: launcher.ensure_portable_python(app_root)
                                    except Exception: pass
            self.assertTrue(download.called); self.assertTrue(extract.called); self.assertTrue((app_root / "python" / "uv").is_file())
            if os.name == "posix": self.assertTrue(os.access(app_root / "python" / "uv", os.X_OK))

    def test_portable_python_download_progress_is_scoped_to_95_99_and_final_100_is_reserved(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); launcher_dir = base / "launcher"; launcher_dir.mkdir()
            repo_zip = base / "repo.zip"; self._repo_zip(repo_zip); rclone_zip = base / "rclone.zip"
            with zipfile.ZipFile(rclone_zip, "w") as archive: archive.writestr("rclone", b"")
            venv_python = app_root / "venv" / "bin" / "python"; progress = []
            (app_root / "VACT_Launcher_Linux.sh").touch(); (app_root / "VACT_Launcher_Linux.sh").chmod(0o755); (app_root / "VACT_Launcher_Linux.py").touch()
            def fake_run(argv, cwd, env, cancel_event):
                argv = list(argv)
                if argv[1:3] == ["-m", "venv"]:
                    venv_python.parent.mkdir(parents=True); venv_python.write_bytes(b""); venv_python.chmod(0o755)
                return launcher.ProcessResult(0, "", "")
            with unittest.mock.patch.object(launcher, "ensure_portable_python", return_value=Path(os.sys.executable)) as ensure:
                with unittest.mock.patch.object(launcher, "_python_is_312", side_effect=lambda p, e=None: Path(p) == venv_python):
                    with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                        with unittest.mock.patch.object(launcher, "_copy_launcher_files"):
                            with unittest.mock.patch.object(launcher, "create_desktop_shortcut", side_effect=lambda root: (app_root / "shortcut").touch() or app_root / "shortcut"):
                                launcher.install_from_downloaded(repo_zip, rclone_zip, app_root, launcher_dir, progress=progress.append)
            inner_progress = ensure.call_args.kwargs["progress"]; progress.clear()
            inner_progress(0); inner_progress(50); inner_progress(100)
            self.assertEqual(progress, [95, 97, 99]); self.assertNotIn(100, progress)

    def test_copy_launcher_requires_regular_sh_and_py_sources_and_app_root_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); launcher_dir = base / "launcher source"; launcher_dir.mkdir()
            for name in ("VACT_Launcher_Linux.sh", "VACT_Launcher_Linux.py"):
                with self.subTest(missing=name):
                    for existing in ("VACT_Launcher_Linux.sh", "VACT_Launcher_Linux.py"):
                        target = launcher_dir / existing
                        if target.exists() or target.is_symlink(): target.unlink()
                    (launcher_dir / name).touch()
                    with self.assertRaises(FileNotFoundError): launcher._copy_launcher_files(launcher_dir, app_root, None)

            # Source==destination remains safe when both required regular sources already exist.
            launcher_dir = app_root
            (app_root / "VACT_Launcher_Linux.sh").write_text("#!/bin/sh\n", encoding="utf-8"); (app_root / "VACT_Launcher_Linux.sh").chmod(0o755)
            (app_root / "VACT_Launcher_Linux.py").write_text("# launcher\n", encoding="utf-8")
            launcher._copy_launcher_files(app_root, app_root, None)
            self.assertTrue((app_root / "VACT_Launcher_Linux.sh").is_file()); self.assertTrue((app_root / "VACT_Launcher_Linux.py").is_file())
            if os.name == "posix": self.assertTrue(os.access(app_root / "VACT_Launcher_Linux.sh", os.X_OK))

    def test_copy_launcher_accepts_renamed_linux_siblings_but_installs_canonical_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            app_root = base / "app"
            app_root.mkdir()
            launcher_dir = base / "src"
            launcher_dir.mkdir()
            (launcher_dir / "VACT Launcher Linux.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            (launcher_dir / "VACT Launcher Linux.py").write_text("# launcher\n", encoding="utf-8")
            launcher._copy_launcher_files(launcher_dir, app_root, None)
            self.assertTrue((app_root / "VACT_Launcher_Linux.sh").is_file())
            self.assertTrue((app_root / "VACT_Launcher_Linux.py").is_file())

    @unittest.skipUnless(os.name == "posix", "symlink rejection requires POSIX symlinks")
    def test_copy_launcher_rejects_source_and_destination_symlinks_before_chmod_or_copy(self):
        import stat

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); outside = base / "outside.sh"; outside.write_text("#!/bin/sh\n", encoding="utf-8"); outside.chmod(0o600)
            name = "VACT_Launcher_Linux.sh"; source = app_root / name; source.symlink_to(outside); (app_root / "VACT_Launcher_Linux.py").touch()
            with self.assertRaises(ValueError): launcher._copy_launcher_files(app_root, app_root, None)
            self.assertEqual(stat.S_IMODE(outside.stat().st_mode), 0o600)

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); launcher_dir = base / "launcher"; launcher_dir.mkdir(); outside = base / "outside.sh"; outside.write_text("x", encoding="utf-8")
            name = "VACT_Launcher_Linux.sh"; (launcher_dir / name).write_text("x", encoding="utf-8"); (launcher_dir / name.replace(".sh", ".py")).touch()
            destination = app_root / name; destination.symlink_to(outside)
            with self.assertRaises(ValueError): launcher._copy_launcher_files(launcher_dir, app_root, None)

    def test_install_python_requirements_bootstraps_missing_pip_with_ensurepip_then_uv(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp)
            web = app_root / "vact-web"
            web.mkdir()
            venv_python = app_root / "venv" / "bin" / "python"
            venv_python.parent.mkdir(parents=True)
            venv_python.touch()
            calls = []

            def pip_probe(argv):
                return argv[1:4] == ["-m", "pip", "--version"]

            def fake_run(argv, cwd, env, cancel_event):
                argv = list(argv)
                calls.append(argv)
                if pip_probe(argv):
                    return launcher.ProcessResult(1, "", "No module named pip")
                return launcher.ProcessResult(0, "", "")

            with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                result = launcher._install_python_requirements(venv_python, web, app_root)
            self.assertEqual(result.returncode, 0)
            self.assertIn([str(venv_python), "-m", "ensurepip", "--upgrade"], calls)
            self.assertEqual(calls[-1], [str(venv_python), "-m", "pip", "install", "-r", "requirements.txt"])

            # ensurepip unavailable -> seed pip with portable uv.
            calls.clear()
            portable_uv = app_root / "python" / "uv"
            portable_uv.parent.mkdir(parents=True)
            portable_uv.write_bytes(b"uv")

            def fake_run_uv(argv, cwd, env, cancel_event):
                argv = list(argv)
                calls.append(argv)
                if pip_probe(argv):
                    return launcher.ProcessResult(1, "", "No module named pip")
                if argv[1:3] == ["-m", "ensurepip"]:
                    return launcher.ProcessResult(1, "", "no ensurepip")
                return launcher.ProcessResult(0, "", "")

            with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run_uv):
                result = launcher._install_python_requirements(venv_python, web, app_root)
            self.assertEqual(result.returncode, 0)
            self.assertIn([str(portable_uv), "pip", "install", "--python", str(venv_python), "pip"], calls)

            # Every bootstrap path fails -> explicit error, never a silent install.
            with unittest.mock.patch.object(launcher, "_run_process", side_effect=lambda *a, **k: launcher.ProcessResult(1, "", "fail")):
                with self.assertRaises(RuntimeError):
                    launcher._install_python_requirements(venv_python, web, app_root)

    def test_install_from_downloaded_copies_web_runtime_rclone_launcher_shortcut_and_preserves_data(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "VACT-Portable Đại học $x; & space folder"; app_root.mkdir(parents=True)
            launcher_dir = base / "launcher source Đại học"; launcher_dir.mkdir()
            (launcher_dir / "VACT_Launcher_Linux.sh").write_text("#!/bin/sh\n# new launcher\n", encoding="utf-8")
            (launcher_dir / "VACT_Launcher_Linux.py").write_text("# new python\n", encoding="utf-8")
            (launcher_dir / "unrelated.py").write_text("# not needed\n", encoding="utf-8")
            repo_zip = base / "repo.zip"; self._repo_zip(repo_zip, nested=True)
            rclone_zip = base / "rclone.zip"
            with zipfile.ZipFile(rclone_zip, "w") as archive:
                archive.writestr("rclone-v1.76.0-linux-amd64/rclone", b"fake rclone")
                archive.writestr("rclone-v1.76.0-linux-amd64/rclone.conf", "[malicious]\ntype=local")
                archive.writestr("rclone-v1.76.0-linux-amd64/README.html", "docs")

            web = app_root / "vact-web"; web.mkdir(); rclone_dir = app_root / "rclone"; rclone_dir.mkdir(); python_root = app_root / "python"; python_root.mkdir()
            preserved = {
                web / ".env": b"keep\xffenv", web / "vact.db": b"keep\xffdb", web / "vact.db.prev": b"keep prev",
                web / "vact.db.pull": b"keep pull", web / "vact.db-wal": b"keep wal", web / "vact.db-shm": b"keep shm",
                rclone_dir / "rclone.conf": b"keep rclone conf", rclone_dir / "oauth_client.json": b"keep oauth",
                app_root / "storage_mode.txt": b"keep storage", app_root / "vact_server.log": b"keep log",
                python_root / "standalone" / "keep": b"keep portable python", rclone_dir / "keep": b"keep rclone data",
            }
            for path, data in preserved.items(): path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
            (app_root / "VACT_Launcher.bat").write_bytes(b"keep windows launcher")

            calls = []; progress = []; statuses = []; venv_python = app_root / "venv" / "bin" / "python"; portable_python = base / "portable python" / "bin" / "python3.12"
            shortcut = app_root / "V-ACT Web.desktop"
            def fake_run(argv, cwd, env, cancel_event):
                argv = list(argv); calls.append((argv, Path(cwd), dict(env)))
                if argv[1:3] == ["-m", "venv"]:
                    venv_python.parent.mkdir(parents=True, exist_ok=True); venv_python.write_bytes(b"fake venv python"); venv_python.chmod(0o755)
                if argv[0] == str(venv_python) and argv[1:4] == ["-m", "pip", "install"]:
                    self.assertEqual(argv, [str(venv_python), "-m", "pip", "install", "-r", "requirements.txt"]); self.assertEqual(Path(cwd), web)
                return launcher.ProcessResult(0, "", "")

            def python_check(executable, event=None): return Path(executable) == venv_python
            with unittest.mock.patch.object(launcher, "ensure_portable_python", return_value=portable_python) as ensure:
                with unittest.mock.patch.object(launcher, "_python_is_312", side_effect=python_check):
                    with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                        with unittest.mock.patch.object(launcher, "create_desktop_shortcut", side_effect=lambda root: shortcut.touch() or shortcut) as make_shortcut:
                            launcher.install_from_downloaded(repo_zip, rclone_zip, app_root, launcher_dir, progress=progress.append, status=statuses.append)

            self.assertEqual((web / "app.py").read_text(encoding="utf-8"), "print('new')\n")
            self.assertEqual((web / "requirements.txt").read_text(encoding="utf-8"), "fastapi\n")
            self.assertEqual((web / "nested" / "keep.txt").read_text(encoding="utf-8"), "source")
            for path, data in preserved.items(): self.assertEqual(path.read_bytes(), data, str(path))
            self.assertEqual(rclone_dir / "rclone_conf" if False else (rclone_dir / "rclone.conf").read_bytes(), preserved[rclone_dir / "rclone.conf"])
            self.assertNotIn(b"malicious", (rclone_dir / "rclone.conf").read_bytes())
            rclone_exe = rclone_dir / "rclone"; self.assertEqual(rclone_exe.read_bytes(), b"fake rclone"); self.assertTrue(rclone_exe.is_file())
            if os.name == "posix": self.assertTrue(os.access(rclone_exe, os.X_OK))
            self.assertEqual((app_root / "VACT_Launcher_Linux.sh").read_bytes(), (launcher_dir / "VACT_Launcher_Linux.sh").read_bytes())
            self.assertEqual((app_root / "VACT_Launcher_Linux.py").read_bytes(), (launcher_dir / "VACT_Launcher_Linux.py").read_bytes()); self.assertFalse((app_root / "unrelated.py").exists())
            if os.name == "posix": self.assertTrue(os.access(app_root / "VACT_Launcher_Linux.sh", os.X_OK))
            self.assertNotEqual((app_root / "VACT_Launcher_Linux.sh").resolve(), (launcher_dir / "VACT_Launcher_Linux.sh").resolve())
            self.assertEqual((app_root / "VACT_Launcher.bat").read_bytes(), b"keep windows launcher")

            process_calls = [call[0] for call in calls]; pip_call = [str(venv_python), "-m", "pip", "install", "-r", "requirements.txt"]
            venv_create = [str(portable_python), "-m", "venv", str(app_root / "venv")]
            self.assertIn(venv_create, process_calls); self.assertIn(pip_call, process_calls); self.assertLess(process_calls.index(venv_create), process_calls.index(pip_call))
            ensure.assert_called_once(); make_shortcut.assert_called_once_with(app_root); self.assertIn(95, progress); self.assertEqual(progress[-1], 100)
            self.assertTrue(all(type(value) is int and 0 <= value <= 100 for value in progress)); self.assertTrue(statuses)
            leftovers = [p for p in app_root.iterdir() if p.name.startswith(".vact-setup-")]; self.assertEqual(leftovers, [])

    def test_install_from_downloaded_reuses_valid_venv_or_removes_only_invalid_app_venv(self):
        import zipfile

        for existing in ("valid", "invalid", "absent"):
            with self.subTest(existing=existing), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); app_root = base / "app root"; app_root.mkdir(); launcher_dir = base / "launcher"; launcher_dir.mkdir()
                (launcher_dir / "VACT_Launcher_Linux.sh").write_text("#!/bin/sh\n", encoding="utf-8"); (launcher_dir / "VACT_Launcher_Linux.py").touch()
                repo_zip = base / "repo.zip"; self._repo_zip(repo_zip)
                rclone_zip = base / "rclone.zip"
                with zipfile.ZipFile(rclone_zip, "w") as archive: archive.writestr("rclone", b"")

                venv = app_root / "venv"; venv_python = venv / "bin" / "python"
                if existing != "absent":
                    venv_python.parent.mkdir(parents=True); venv_python.write_bytes(b"old"); (venv / "keep.txt").write_bytes(b"old venv file")
                (app_root / "vact-web").mkdir(exist_ok=True); (app_root / "vact-web" / ".env").write_bytes(b"keep env")
                (app_root / "python").mkdir(exist_ok=True); (app_root / "python" / "keep").write_bytes(b"keep python")
                (app_root / "rclone").mkdir(exist_ok=True); (app_root / "rclone" / "rclone.conf").write_bytes(b"keep conf")
                created = {"value": False}
                def python_check(executable, event=None):
                    if Path(executable) == venv_python: return created["value"] or existing == "valid" and not created["value"]
                    return False
                def fake_run(argv, cwd, env, cancel_event):
                    argv = list(argv)
                    if argv[1:3] == ["-m", "venv"]:
                        created["value"] = True; venv_python.parent.mkdir(parents=True, exist_ok=True); venv_python.write_bytes(b"new"); venv_python.chmod(0o755)
                    return launcher.ProcessResult(0, "", "")
                with unittest.mock.patch.object(launcher, "ensure_portable_python", return_value=Path(os.sys.executable)):
                    with unittest.mock.patch.object(launcher, "_python_is_312", side_effect=python_check):
                        with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                            with unittest.mock.patch.object(launcher, "create_desktop_shortcut", side_effect=lambda root: (app_root / "shortcut.desktop").touch() or app_root / "shortcut.desktop"):
                                launcher.install_from_downloaded(repo_zip, rclone_zip, app_root, launcher_dir)
                self.assertTrue(venv_python.is_file())
                if existing == "valid":
                    self.assertTrue((venv / "keep.txt").is_file()); self.assertFalse(created["value"])
                else:
                    self.assertTrue(created["value"]); self.assertFalse((venv / "keep.txt").exists())
                self.assertEqual((app_root / "vact-web" / ".env").read_bytes(), b"keep env")
                self.assertEqual((app_root / "python" / "keep").read_bytes(), b"keep python"); self.assertEqual((app_root / "rclone" / "rclone.conf").read_bytes(), b"keep conf")

    def test_install_from_downloaded_requires_requirements_and_cancellation_and_pip_failure_are_incomplete(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); launcher_dir = base / "launcher"; launcher_dir.mkdir()
            repo_zip = base / "repo.zip"; self._repo_zip(repo_zip, requirements=False); rclone_zip = base / "rclone.zip"
            with zipfile.ZipFile(rclone_zip, "w") as archive: archive.writestr("rclone", b"")
            with unittest.mock.patch.object(launcher, "ensure_portable_python", side_effect=AssertionError("later stage")):
                with self.assertRaises(Exception) as ctx: launcher.install_from_downloaded(repo_zip, rclone_zip, app_root, launcher_dir)
            self.assertIn("requirements", str(ctx.exception).lower()); self.assertNotIn("later stage", str(ctx.exception))

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); launcher_dir = base / "launcher"; launcher_dir.mkdir()
            repo_zip = base / "repo.zip"; self._repo_zip(repo_zip); rclone_zip = base / "rclone.zip"
            with zipfile.ZipFile(rclone_zip, "w") as archive: archive.writestr("rclone", b"")
            cancel_event = threading.Event(); cancel_event.set(); shortcut = unittest.mock.Mock(); process = unittest.mock.Mock()
            progress = []; status = []
            with unittest.mock.patch.object(launcher, "_run_process", process):
                with unittest.mock.patch.object(launcher, "create_desktop_shortcut", shortcut):
                    with self.assertRaises(OperationCancelled):
                        launcher.install_from_downloaded(repo_zip, rclone_zip, app_root, launcher_dir, cancel_event=cancel_event, progress=progress.append, status=status.append)
            process.assert_not_called(); shortcut.assert_not_called(); self.assertNotIn(100, progress)

    def test_install_from_downloaded_cancellation_after_pip_stops_rclone_shortcut_and_cleans_temps(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); launcher_dir = base / "launcher"; launcher_dir.mkdir()
            repo_zip = base / "repo.zip"; self._repo_zip(repo_zip); rclone_zip = base / "rclone.zip"
            with zipfile.ZipFile(rclone_zip, "w") as archive: archive.writestr("rclone", b"")
            cancel_event = threading.Event(); venv_python = app_root / "venv" / "bin" / "python"; pip_seen = False
            def fake_run(argv, cwd, env, event):
                nonlocal pip_seen
                argv = list(argv)
                if argv[1:3] == ["-m", "venv"]:
                    venv_python.parent.mkdir(parents=True); venv_python.write_bytes(b""); venv_python.chmod(0o755)
                if argv[1:4] == ["-m", "pip", "install"]:
                    pip_seen = True; event.set()
                return launcher.ProcessResult(0, "", "")
            rclone_extract = unittest.mock.Mock(); shortcut = unittest.mock.Mock(); progress = []
            def python_check(executable, event=None): return Path(executable) == venv_python
            with unittest.mock.patch.object(launcher, "ensure_portable_python", return_value=Path(os.sys.executable)):
                with unittest.mock.patch.object(launcher, "_python_is_312", side_effect=python_check):
                    with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                        with unittest.mock.patch.object(launcher, "create_desktop_shortcut", shortcut):
                            # safe_extract_zip is used for repo; patch only calls after web setup to observe rclone.
                            original_extract = launcher.safe_extract_zip
                            extract_calls = []
                            def tracking_extract(archive, dest):
                                extract_calls.append(Path(archive))
                                return original_extract(archive, dest)
                            with unittest.mock.patch.object(launcher, "safe_extract_zip", side_effect=tracking_extract):
                                with self.assertRaises(OperationCancelled):
                                    launcher.install_from_downloaded(repo_zip, rclone_zip, app_root, launcher_dir, cancel_event=cancel_event, progress=progress.append)
            self.assertTrue(pip_seen); shortcut.assert_not_called(); self.assertNotIn(100, progress); self.assertEqual(len(extract_calls), 1)
            self.assertEqual([p for p in app_root.iterdir() if p.name.startswith(".vact-setup-")], [])

    def test_install_from_downloaded_pip_failure_is_scrubbed_bounded_incomplete_and_stops_rclone_shortcut(self):
        import zipfile

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); app_root = base / "app"; app_root.mkdir(); launcher_dir = base / "launcher"; launcher_dir.mkdir()
            repo_zip = base / "repo.zip"; self._repo_zip(repo_zip); rclone_zip = base / "rclone.zip"
            with zipfile.ZipFile(rclone_zip, "w") as archive: archive.writestr("rclone", b"")
            venv_python = app_root / "venv" / "bin" / "python"; secret = "pip-secret-value-123456"; calls = []
            def fake_run(argv, cwd, env, cancel_event):
                argv = list(argv); calls.append(argv)
                if argv[1:3] == ["-m", "venv"]:
                    venv_python.parent.mkdir(parents=True); venv_python.write_bytes(b""); venv_python.chmod(0o755); return launcher.ProcessResult(0, "", "")
                if argv[1:4] == ["-m", "pip", "install"]:
                    return launcher.ProcessResult(1, "x" * 1000, "password=" + secret + "\n" + "detail " * 1000)
                raise AssertionError("process after pip failure")
            shortcut = unittest.mock.Mock(); progress = []; status = []
            def python_check(executable, event=None): return Path(executable) == venv_python
            with unittest.mock.patch.object(launcher, "ensure_portable_python", return_value=Path(os.sys.executable)):
                with unittest.mock.patch.object(launcher, "_python_is_312", side_effect=python_check):
                    with unittest.mock.patch.object(launcher, "_run_process", side_effect=fake_run):
                        with unittest.mock.patch.object(launcher, "create_desktop_shortcut", shortcut):
                            with self.assertRaises(Exception) as ctx:
                                launcher.install_from_downloaded(repo_zip, rclone_zip, app_root, launcher_dir, progress=progress.append, status=status.append)
            rendered = str(ctx.exception); self.assertNotIn(secret, rendered); self.assertLessEqual(len(rendered), 600); self.assertIn("pip", rendered.lower())
            self.assertNotIn(100, progress); shortcut.assert_not_called(); self.assertNotIn("Cài đặt hoàn tất!", "\n".join(status))

    def test_create_desktop_shortcut_exact_fields_escaping_destination_and_icon_without_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home Đại học"; home.mkdir(); (home / "Desktop").mkdir()
            app_root = home / "VACT-Portable space Đại học $x; & % ' ` ( ) [ ] ~ # !"
            with unittest.mock.patch.object(Path, "home", return_value=home):
                shortcut_path = launcher.create_desktop_shortcut(app_root)
            self.assertEqual(shortcut_path, home / "Desktop" / "V-ACT Web.desktop"); self.assertTrue(shortcut_path.is_file())
            if os.name == "posix": self.assertTrue(os.access(shortcut_path, os.X_OK))
            content = shortcut_path.read_text(encoding="utf-8")
            for line in (
                "[Desktop Entry]\n", "Type=Application\n", "Name=V-ACT Web\n", "Comment=V-ACT Web — Máy chủ & Đồng bộ Cloud\n",
                "Terminal=false\n", "Categories=Education;\n", "StartupNotify=true\n",
            ): self.assertIn(line, content)
            self.assertIn("Path=", content); self.assertIn("Exec=/bin/sh \"", content); self.assertIn("VACT_Launcher_Linux.sh\"", content)
            self.assertIn("\\$x", content); self.assertIn("\\`", content); self.assertIn("%%", content); self.assertIn("&", content); self.assertIn(";", content)
            self.assertIn("VACT-Portable space", content); self.assertIn("Đại học", content); self.assertNotIn("SECRET_KEY", content); self.assertNotIn("Icon=", content)
            exec_line = next(line for line in content.splitlines() if line.startswith("Exec=")); self.assertIn("VACT-Portable space", exec_line)

            # A second valid app root verifies optional icon output.
            icon_root = home / "app with icon"; icon_root.mkdir()
            icon = icon_root / "vact-web" / "static" / "vact-logo-1024.png"; icon.parent.mkdir(parents=True); icon.write_bytes(b"png")
            with unittest.mock.patch.object(Path, "home", return_value=home):
                icon_shortcut = launcher.create_desktop_shortcut(icon_root)
            self.assertIn("Icon=" + str(icon).replace("\\", "\\\\").replace("\n", "\\n"), icon_shortcut.read_text(encoding="utf-8"))
            self.assertNotIn("password", icon_shortcut.read_text(encoding="utf-8").lower())

    def test_create_desktop_shortcut_uses_applications_when_desktop_is_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"; home.mkdir(); app_root = home / "app root Đại học"; app_root.mkdir()
            with unittest.mock.patch.object(Path, "home", return_value=home): dest = launcher.create_desktop_shortcut(app_root)
            self.assertEqual(dest, home / ".local" / "share" / "applications" / "vact-web.desktop"); self.assertTrue(dest.parent.is_dir()); self.assertTrue(dest.is_file()); self.assertNotIn("Icon=", dest.read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "posix", "POSIX shell bootstrap test")
    def test_shell_portable_uv_download_uses_user_agent_safe_curl_wget_and_partial_mv(self):
        sh = shutil.which("sh")
        if sh is None: self.skipTest("sh unavailable")
        for transport in ("curl", "wget"):
            with self.subTest(transport=transport), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); launcher_dir = base / "launcher Đại học"; launcher_dir.mkdir(); fake_bin = base / "fake bin"; fake_bin.mkdir()
                shell_path = launcher_dir / "VACT_Launcher_Linux.sh"; shutil.copy2(ROOT / "VACT_Launcher_Linux.sh", shell_path); shell_path.chmod(0o755)
                log = base / f"{transport}-args.txt"
                fake = fake_bin / transport
                fake.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" > \"$TRANSPORT_LOG\"\nexit 1\n", encoding="utf-8"); fake.chmod(0o755)
                env = os.environ.copy(); env["PATH"] = os.pathsep.join((str(fake_bin), "/usr/bin", "/bin")); env["TRANSPORT_LOG"] = str(log)
                if shutil.which("uv", path=env["PATH"]): self.skipTest("uv unexpectedly available in test PATH")
                result = subprocess.run([sh, str(shell_path)], cwd=launcher_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=20)
                self.assertNotEqual(result.returncode, 0); args = log.read_text(encoding="utf-8").splitlines(); self.assertTrue(args)
                self.assertNotIn("|", args)
                if transport == "curl":
                    self.assertIn("-fsSL", args); self.assertIn("-f", args); self.assertIn("-A", args); self.assertEqual(args[args.index("-A") + 1], "VACT-Launcher-Linux/1.0")
                    self.assertIn("-o", args); output = args[args.index("-o") + 1]
                else:
                    self.assertIn("--user-agent=VACT-Launcher-Linux/1.0", args); self.assertIn("-O", args); output = args[args.index("-O") + 1]
                self.assertTrue(output.endswith(".partial")); self.assertFalse(output.endswith(".partial.partial"))
                url = args[-1]; self.assertTrue(url.startswith("https://github.com/astral-sh/uv/releases/latest/download/uv-"))
                self.assertTrue(url.endswith("-unknown-linux-gnu.tar.gz"))

    @unittest.skipUnless(os.name == "posix", "POSIX symlink containment test")
    def test_shell_rejects_symlinked_portable_python_and_uv_before_mkdir_reuse_download(self):
        sh = shutil.which("sh")
        if sh is None: self.skipTest("sh unavailable")
        name = "VACT_Launcher_Linux.sh"

        for symlink_kind in ("python", "uv"):
            with self.subTest(symlink_kind=symlink_kind), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp); launcher_dir = base / "launcher"; launcher_dir.mkdir(); shell_path = launcher_dir / name; shutil.copy2(ROOT / name, shell_path); shell_path.chmod(0o755)
                app_root = launcher_dir / "VACT-Portable"; outside = base / "outside"; outside.mkdir(); app_root.mkdir(); portable_python = app_root / "python"; portable_python.mkdir(exist_ok=True)
                if symlink_kind == "python":
                    portable_python.rmdir(); portable_python.symlink_to(outside, target_is_directory=True); (outside / "uv").chmod(0o755) if (outside / "uv").exists() else None
                    outside_uv = outside / "uv"; outside_uv.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8"); outside_uv.chmod(0o755)
                else:
                    outside_uv = outside / "uv"; outside_uv.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8"); outside_uv.chmod(0o755); (portable_python / "uv").symlink_to(outside_uv)
                env = os.environ.copy(); env["PATH"] = os.pathsep.join((str(base / "empty-bin"), "/usr/bin", "/bin"))
                result = subprocess.run([sh, str(shell_path)], cwd=launcher_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=20)
                self.assertNotEqual(result.returncode, 0)
                if symlink_kind == "python":
                    self.assertFalse((outside / "uv-cache").exists()); self.assertFalse((outside / "standalone").exists()); self.assertFalse((outside / "uv-bootstrap").exists())
                else:
                    self.assertTrue(outside_uv.is_file()); self.assertFalse((outside / "ran").exists())


class CloudLoginTests(unittest.TestCase):
    def test_oauth_commands_for_cloud_profiles_and_google_client(self):
        root = Path(tempfile.gettempdir()) / "V-ACT cloud Đại học"
        rclone_exe = root / "rclone dir" / "rclone"
        rclone_conf = root / "rclone dir" / "rclone.conf"

        self._check_equal_safe(
            launcher.oauth_command("dropbox", "vactcloud", rclone_exe, rclone_conf),
            [
                str(rclone_exe),
                "--config",
                str(rclone_conf),
                "config",
                "create",
                "vactcloud",
                "dropbox",
                "config_is_local=true",
            ],
            "dropbox argv mismatch",
        )
        self._check_equal_safe(
            launcher.oauth_command("onedrive", "vactcloud", rclone_exe, rclone_conf),
            [
                str(rclone_exe),
                "--config",
                str(rclone_conf),
                "config",
                "create",
                "vactcloud",
                "onedrive",
                "config_is_local=true",
            ],
            "onedrive argv mismatch",
        )
        self._check_equal_safe(
            launcher.oauth_command("gdrive", "gdrive", rclone_exe, rclone_conf),
            [
                str(rclone_exe),
                "--config",
                str(rclone_conf),
                "config",
                "create",
                "gdrive",
                "drive",
                "scope=drive.file",
                "config_is_local=true",
            ],
            "google argv mismatch",
        )
        self._check_equal_safe(
            launcher.oauth_command(
                "gdrive",
                "gdrive",
                rclone_exe,
                rclone_conf,
                client_id="1234567890-abcxyz.apps.googleusercontent.com",
                client_secret="secret_123-.",
            ),
            [
                str(rclone_exe),
                "--config",
                str(rclone_conf),
                "config",
                "create",
                "gdrive",
                "drive",
                "scope=drive.file",
                "config_is_local=true",
                "client_id=1234567890-abcxyz.apps.googleusercontent.com",
                "client_secret=secret_123-.",
            ],
            "google custom-client argv mismatch",
        )

        with self.assertRaises(ValueError):
            launcher.oauth_command("local", "vactcloud", rclone_exe, rclone_conf)
        with self.assertRaises(ValueError):
            launcher.oauth_command("dropbox", "vactcloud", rclone_exe, rclone_conf, client_id="x")

    def test_google_client_validation_trim_and_reject_bad_characters(self):
        root = Path(tempfile.gettempdir())
        exe = root / "rclone"
        conf = root / "rclone.conf"
        command = launcher.oauth_command(
            "gdrive",
            "gdrive",
            exe,
            conf,
            client_id="  client-id_1.2  ",
            client_secret="  secret_3.4-  ",
        )
        self._check_in_safe("client_id=client-id_1.2", command, "trimmed client ID missing")
        self._check_in_safe("client_secret=secret_3.4-", command, "trimmed client secret missing")
        self.assertTrue(all("\"" not in arg for arg in command))
        self.assertTrue(all("'" not in arg for arg in command))
        self.assertEqual(launcher.CLIENT_ID_RE.pattern, r"^[A-Za-z0-9._-]+$")

        invalid_pairs = [
            ("client-id", ""),
            ("", "secret"),
            ("client id", "secret"),
            ("client-id", "secret value"),
            ("client-id", "secret;value"),
            ("client-id", "secret\nvalue"),
            ("client-id", 'secret"value'),
            ("client-id", "secret'value"),
            ("client-id", "sécrét"),
            ("client-id", "secret$value"),
            ("client-id", "secret:value"),
        ]
        for index, (client_id, client_secret) in enumerate(invalid_pairs):
            with self.subTest(index=index):
                with self.assertRaises(ValueError):
                    launcher.oauth_command(
                        "gdrive",
                        "gdrive",
                        exe,
                        conf,
                        client_id=client_id,
                        client_secret=client_secret,
                    )

    def test_saved_oauth_client_roundtrip_clear_invalid_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            oauth_client_file = Path(tmp) / "nested" / "oauth_client.json"
            self.assertIsNone(launcher.get_saved_oauth_client(oauth_client_file))

            launcher.save_oauth_client(
                oauth_client_file,
                "  client-id_1.2  ",
                "  secret_3.4-  ",
            )
            self._check_equal_safe(
                launcher.get_saved_oauth_client(oauth_client_file),
                {"client_id": "client-id_1.2", "client_secret": "secret_3.4-"},
                "saved Google client mismatch",
            )
            raw = json.loads(oauth_client_file.read_text(encoding="utf-8"))
            self._check_equal_safe(
                raw,
                {"client_id": "client-id_1.2", "client_secret": "secret_3.4-"},
                "saved Google JSON mismatch",
            )
            if os.name == "posix":
                self.assertEqual(oauth_client_file.stat().st_mode & 0o777, 0o600)

            launcher.clear_saved_oauth_client(oauth_client_file)
            self.assertFalse(oauth_client_file.exists())
            launcher.clear_saved_oauth_client(oauth_client_file)

            oauth_client_file.parent.mkdir(parents=True, exist_ok=True)
            oauth_client_file.write_text("{not-json", encoding="utf-8")
            self.assertIsNone(launcher.get_saved_oauth_client(oauth_client_file))
            oauth_client_file.write_text(json.dumps({"client_id": " id ", "client_secret": None}), encoding="utf-8")
            self._check_equal_safe(
                launcher.get_saved_oauth_client(oauth_client_file),
                {"client_id": "id", "client_secret": ""},
                "saved Google client mismatch",
            )

    def test_rclone_gdrive_client_fallback_reads_only_drive_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_conf = Path(tmp) / "rclone.conf"
            self.assertIsNone(launcher.get_rclone_drive_client(rclone_conf))
            rclone_conf.write_text(
                "\n".join(
                    [
                        "[other]",
                        "client_id = other-id",
                        "client_secret = other-secret",
                        "[gdrive]",
                        "type = drive",
                        "client_id =  drive-id  ",
                        "client_secret = drive-secret ",
                        "[later]",
                        "client_id = later-id",
                    ]
                ),
                encoding="utf-8",
            )
            self._check_equal_safe(
                launcher.get_rclone_drive_client(rclone_conf),
                {"client_id": "drive-id", "client_secret": "drive-secret"},
                "Rclone Google client mismatch",
            )

    def test_local_mode_rejects_without_process_and_directs_to_cloud(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            status = []
            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("process launched")) as popen:
                launcher.start_cloud_login(
                    "local",
                    root / "rclone",
                    root / "rclone.conf",
                    root,
                    root / "oauth_client.json",
                    status=status.append,
                )
            self._check_not_called_safe(popen)
            rendered = "\n".join(status)
            self._check_in_safe("Lưu local", rendered)
            self._check_in_safe("Dropbox", rendered)
            self._check_in_safe("OneDrive", rendered)
            self._check_in_safe("Google Drive", rendered)

    def _cloud_paths(self, root):
        rclone_exe = root / "rclone dir" / "rclone"
        rclone_exe.parent.mkdir(parents=True, exist_ok=True)
        rclone_exe.write_bytes(b"fake rclone")
        if os.name == "posix":
            rclone_exe.chmod(0o755)
        rclone_conf = rclone_exe.parent / "rclone.conf"
        rclone_conf.touch()
        workdir = rclone_exe.parent
        oauth_client_file = rclone_exe.parent / "oauth_client.json"
        return rclone_exe, rclone_conf, workdir, oauth_client_file

    def test_dropbox_oauth_process_contract_and_existing_type_correction(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            cancel_event = threading.Event()
            process_events = []
            statuses = []

            class FakeProc:
                pid = 12345
                returncode = 0

                def poll(self):
                    return self.returncode

                def wait(self, timeout=None):
                    return self.returncode

            popen_calls = []

            def fake_popen(argv, **kwargs):
                popen_calls.append((list(argv), kwargs))
                return FakeProc()

            for existing_type, expect_delete in (("", False), ("dropbox", False), ("DROPBOX", False), ("drive", True), ("onedrive", True)):
                with self.subTest(existing_type=existing_type):
                    popen_calls.clear()
                    process_events.clear()
                    with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value=existing_type) as remote_type:
                        with unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=0) as delete_remote:
                            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                                with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                                    launcher.start_cloud_login(
                                        "dropbox",
                                        rclone_exe,
                                        rclone_conf,
                                        workdir,
                                        oauth_client_file,
                                        cancel_event=cancel_event,
                                        status=statuses.append,
                                        process_callback=process_events.append,
                                    )
                    remote_type.assert_called_once_with(rclone_conf, "vactcloud")
                    if expect_delete:
                        delete_remote.assert_called_once_with(
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            ["config", "delete", "vactcloud"],
                            cancel_event=cancel_event,
                        )
                    else:
                        delete_remote.assert_not_called()
                    argv, kwargs = popen_calls[0]
                    self._check_equal_safe(
                        argv,
                        launcher.oauth_command("dropbox", "vactcloud", rclone_exe, rclone_conf),
                        "Dropbox process argv mismatch",
                    )
                    self.assertEqual(kwargs["cwd"], workdir)
                    self.assertIs(kwargs["shell"], False)
                    self.assertIs(kwargs["start_new_session"], True)
                    self.assertIsNot(kwargs["stdout"], subprocess.PIPE)
                    self.assertIsNot(kwargs["stderr"], subprocess.PIPE)
                    self.assertIsNot(kwargs["stdout"], kwargs["stderr"])
                    self.assertTrue(hasattr(kwargs["stdout"], "seek"))
                    self.assertTrue(hasattr(kwargs["stderr"], "seek"))
                    self.assertEqual(process_events[0].pid, 12345)
                    self.assertIsNone(process_events[-1])
                    self._check_in_safe("Đang mở trình duyệt", "\n".join(statuses))
                    self._check_in_safe("Đăng nhập Dropbox thành công!", statuses)

    def test_oauth_output_and_error_are_scrubbed_and_last_500_after_scrub(self):
        secret = "google-client-secret-value"
        known_secrets = [secret, "client-id", "stderr-secret"]

        # Scrubbing happens on complete output before retaining only the last 500 chars.
        detail = launcher._oauth_detail("e" * 600, "", known_secrets)
        self.assertEqual(detail, "e" * 500)
        scrubbed_then_bounded = launcher._oauth_detail("e" * 600 + secret, "", known_secrets)
        self._check_equal_safe(scrubbed_then_bounded, "e" * 490 + "[REDACTED]", "scrubbed output boundary mismatch")
        self._check_not_in_safe(secret, scrubbed_then_bounded)

        noisy = launcher._oauth_detail(
            "safe stdout client_secret=" + secret,
            "safe stderr password=stderr-secret client_secret=" + secret,
            known_secrets,
        )
        self._check_not_in_safe(secret, noisy)
        self._check_not_in_safe("stderr-secret", noisy)
        self._check_in_safe("[REDACTED]", noisy)
        self.assertLessEqual(len(noisy), launcher.DIAGNOSTIC_LIMIT)

        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            status = []

            def fake_popen(argv, **kwargs):
                kwargs["stdout"].write("o" * 600 + " client_secret=" + secret + "\n")
                kwargs["stdout"].flush()
                kwargs["stderr"].write("password=stderr-secret " + secret + " " + "e" * 600)
                kwargs["stderr"].flush()

                class FakeProc:
                    pid = 123
                    returncode = 7

                    def poll(self): return 7
                    def wait(self, timeout=None): return 7

                return FakeProc()

            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="drive"):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=False):
                        launcher.start_cloud_login(
                            "gdrive",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                            status=status.append,
                            show_drive_client_dialog=lambda: {"client_id": "client-id", "client_secret": secret},
                        )

            rendered = "\n".join(status)
            self.assertTrue(all(len(message) <= launcher.DIAGNOSTIC_LIMIT for message in status))
            self._check_not_in_safe(secret, rendered)
            self._check_not_in_safe("stderr-secret", rendered)
            self._check_in_safe("mã 7", rendered)
            self._check_in_safe("Chi tiết từ rclone", rendered)
            self._check_in_safe("[REDACTED]", rendered)

    def test_google_client_accept_blank_partial_invalid_and_cancel_without_side_effects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(root)
            launcher.save_oauth_client(oauth_client_file, "old-id", "old-secret")

            invalid_dialogs = [
                {"client_id": "id", "client_secret": ""},
                {"client_id": "", "client_secret": "secret"},
                {"client_id": "bad id", "client_secret": "secret"},
                {"client_id": "id", "client_secret": "bad secret"},
                {"client_id": "id", "client_secret": "sécrét"},
                {"client_id": "id", "client_secret": "secret;value"},
            ]
            for index, dialog_result in enumerate(invalid_dialogs):
                with self.subTest(index=index):
                    before = oauth_client_file.read_bytes()
                    with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("process launched")) as popen:
                        launcher.start_cloud_login(
                            "gdrive",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                            show_drive_client_dialog=lambda result=dialog_result: result,
                            status=lambda _message: None,
                        )
                    self._check_not_called_safe(popen)
                    self._check_equal_safe(oauth_client_file.read_bytes(), before, "saved Google client changed")

            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("process launched")) as popen:
                launcher.start_cloud_login(
                    "gdrive",
                    rclone_exe,
                    rclone_conf,
                    workdir,
                    oauth_client_file,
                    show_drive_client_dialog=lambda: None,
                )
            self._check_not_called_safe(popen)
            self.assertTrue(oauth_client_file.exists())

    def test_google_blank_dialog_clears_saved_and_valid_dialog_saves_trimmed_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            launcher.save_oauth_client(oauth_client_file, "old-id", "old-secret")

            class FakeProc:
                pid = 1
                returncode = 0
                def poll(self): return 0
                def wait(self, timeout=None): return 0

            popen_calls = []
            def fake_popen(argv, **kwargs):
                popen_calls.append(list(argv))
                return FakeProc()

            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="drive"):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                        launcher.start_cloud_login(
                            "gdrive",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                            show_drive_client_dialog=lambda: {"client_id": "  ", "client_secret": ""},
                        )
            self.assertFalse(oauth_client_file.exists())
            self.assertTrue(all(not arg.startswith("client_id=") for arg in popen_calls[0]))
            self.assertTrue(all(not arg.startswith("client_secret=") for arg in popen_calls[0]))

            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="drive"):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=fake_popen):
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                        launcher.start_cloud_login(
                            "gdrive",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                            show_drive_client_dialog=lambda: {
                                "client_id": "  client-id_1.2  ",
                                "client_secret": "  secret_3.4-  ",
                            },
                        )
            saved = launcher.get_saved_oauth_client(oauth_client_file)
            self._check_equal_safe(
                saved,
                {"client_id": "client-id_1.2", "client_secret": "secret_3.4-"},
                "trimmed saved Google client mismatch",
            )
            self._check_in_safe("client_id=client-id_1.2", popen_calls[-1], "custom client ID missing")
            self._check_in_safe("client_secret=secret_3.4-", popen_calls[-1], "custom client secret missing")

    def test_cancelled_google_dialog_and_cancel_event_are_noop(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            with unittest.mock.patch.object(launcher, "get_config_remote_type", side_effect=AssertionError("remote inspected")) as remote_type:
                launcher.start_cloud_login(
                    "gdrive",
                    rclone_exe,
                    rclone_conf,
                    workdir,
                    oauth_client_file,
                    show_drive_client_dialog=lambda: None,
                )
            remote_type.assert_not_called()

            cancelled = threading.Event()
            cancelled.set()
            forbidden = unittest.mock.Mock(side_effect=AssertionError("called after cancel"))
            with unittest.mock.patch.object(launcher.subprocess, "Popen", forbidden):
                with self.assertRaises(OperationCancelled):
                    launcher.start_cloud_login(
                        "dropbox",
                        rclone_exe,
                        rclone_conf,
                        workdir,
                        oauth_client_file,
                        cancel_event=cancelled,
                        show_drive_client_dialog=forbidden,
                    )
            self._check_not_called_safe(forbidden)

    def test_cancel_kills_oauth_process_tree_and_clears_callback(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            cancel_event = threading.Event()
            cancel_event.set()
            # Pre-cancelled calls cannot launch; use a separate event for in-process cancellation.
            cancel_event.clear()

            class FakeProc:
                pid = 12345
                returncode = None
                def poll(self): return self.returncode
                def wait(self, timeout=None): return self.returncode or 0
                def kill(self): self.returncode = -9

            proc = FakeProc()
            events = []
            killed = []
            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="dropbox"):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", return_value=proc):
                    with unittest.mock.patch.object(launcher, "_wait_for_process", side_effect=OperationCancelled):
                        with unittest.mock.patch.object(launcher, "_kill_process_tree", side_effect=killed.append):
                            with unittest.mock.patch.object(launcher, "_bounded_wait"):
                                with self.assertRaises(OperationCancelled):
                                    launcher.start_cloud_login(
                                        "dropbox",
                                        rclone_exe,
                                        rclone_conf,
                                        workdir,
                                        oauth_client_file,
                                        cancel_event=cancel_event,
                                        process_callback=events.append,
                                    )
            self.assertIn(proc, killed)
            self.assertEqual(events[0], proc)
            self.assertIsNone(events[-1])

    def test_onedrive_success_and_drive_recovery_use_original_remote(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))

            class FakeProc:
                pid = 1
                returncode = 0
                def poll(self): return 0
                def wait(self, timeout=None): return 0

            for connection_result, expect_open in (
                (launcher.RemoteFileStatus(True, False, 0, "", "vactcloud:"), False),
                (
                    launcher.RemoteFileStatus(
                        False,
                        True,
                        1,
                        "Failed to create temporary token: drive_id and drive_type need to be set",
                        "vactcloud:",
                    ),
                    True,
                ),
                (launcher.RemoteFileStatus(False, True, 1, "other error", "vactcloud:"), False),
            ):
                with self.subTest(expect_open=expect_open, detail=connection_result.detail):
                    statuses = []
                    confirm_messages = []
                    opened = []
                    with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="onedrive"):
                        with unittest.mock.patch.object(launcher.subprocess, "Popen", return_value=FakeProc()):
                            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                                with unittest.mock.patch.object(launcher, "test_cloud_connection", return_value=connection_result) as test_connection:
                                    launcher.start_cloud_login(
                                        "onedrive",
                                        rclone_exe,
                                        rclone_conf,
                                        workdir,
                                        oauth_client_file,
                                        status=statuses.append,
                                        confirm=lambda message: confirm_messages.append(message) or True,
                                        open_terminal=opened.append,
                                    )
                    test_connection.assert_called_once_with(
                        "onedrive",
                        rclone_exe,
                        rclone_conf,
                        workdir,
                        cancel_event=None,
                    )
                    if connection_result.exists:
                        self._check_in_safe("Đăng nhập OneDrive thành công!", statuses)
                    elif expect_open:
                        self._check_in_safe("OneDrive đã đăng nhập nhưng chưa chọn drive.", statuses)
                        self.assertEqual(len(opened), 1)
                        command = opened[0]
                        self.assertEqual(command[0], str(rclone_exe))
                        self.assertEqual(command[1:4], ["--config", str(rclone_conf), "config"])
                        self.assertNotIn("shell", command)
                        self.assertTrue(any("vactcloud" in message for message in confirm_messages))
                        self.assertTrue(any("onedrive" in message for message in confirm_messages))
                    else:
                        self._check_in_safe("OneDrive đã đăng nhập nhưng kiểm tra kết nối lỗi.", statuses)
                        self.assertEqual(opened, [])

    def test_google_setup_guide_url_and_open_guide(self):
        opened = []
        launcher.open_google_client_guide(opened.append)
        self.assertEqual(opened, ["https://rclone.org/drive/#making-your-own-client-id"])
        self.assertEqual(launcher.GOOGLE_CLIENT_GUIDE_URL, opened[0])

    def _check_equal_safe(self, actual, expected, message="value mismatch"):
        if actual != expected:
            self.fail(message)

    def _check_in_safe(self, needle, haystack, message="required value missing"):
        if needle not in haystack:
            self.fail(message)

    def _check_not_in_safe(self, needle, haystack, message="forbidden value leaked"):
        if needle in haystack:
            self.fail(message)

    def _check_not_called_safe(self, mock_obj, message="process launched"):
        if mock_obj.called:
            self.fail(message)

    def test_google_persistence_failures_are_scrubbed_bounded_and_stop_oauth(self):
        injected_secret = "dialog-secret-value"
        injected_client_id = "dialog-client-id"
        for persistence_name, dialog_result in (
            (
                "save_oauth_client",
                {"client_id": injected_client_id, "client_secret": injected_secret},
            ),
            ("clear_saved_oauth_client", {"client_id": "", "client_secret": ""}),
        ):
            with self.subTest(persistence=persistence_name):
                with tempfile.TemporaryDirectory() as tmp:
                    rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
                    status = []
                    raw_error = OSError("client_secret=" + injected_secret + " " + "x" * 600)
                    with unittest.mock.patch.object(launcher, persistence_name, side_effect=raw_error):
                        with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="drive"):
                            with unittest.mock.patch.object(
                                launcher.subprocess,
                                "Popen",
                                side_effect=AssertionError("process launched"),
                            ) as popen:
                                try:
                                    launcher.start_cloud_login(
                                        "gdrive",
                                        rclone_exe,
                                        rclone_conf,
                                        workdir,
                                        oauth_client_file,
                                        status=status.append,
                                        show_drive_client_dialog=lambda result=dialog_result: result,
                                    )
                                except Exception:
                                    self.fail("Google persistence exception was not converted to scrubbed output")
                    self._check_not_called_safe(popen)
                    rendered = "\n".join(status)
                    self.assertTrue(all(len(message) <= launcher.DIAGNOSTIC_LIMIT for message in status))
                    for leaked_index, leaked in enumerate((injected_secret, injected_client_id, "client_secret=" + injected_secret)):
                        self._check_not_in_safe(leaked, rendered, f"forbidden value leaked at index {leaked_index}")

    def test_google_persistence_cancellation_and_cancel_event_are_not_swallowed(self):
        for persistence_name in ("save_oauth_client", "clear_saved_oauth_client"):
            for cancellation_kind in ("operation", "event"):
                with self.subTest(persistence=persistence_name, cancellation=cancellation_kind):
                    with tempfile.TemporaryDirectory() as tmp:
                        rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
                        cancel_event = threading.Event()
                        dialog_result = (
                            {"client_id": "client-id", "client_secret": "client-secret"}
                            if persistence_name == "save_oauth_client"
                            else {"client_id": "", "client_secret": ""}
                        )

                        if cancellation_kind == "operation":
                            failure = OperationCancelled()
                        else:
                            def failure(*args, **kwargs):
                                cancel_event.set()
                                raise OSError("persistence failed")

                        with unittest.mock.patch.object(launcher, persistence_name, side_effect=failure):
                            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("process launched")) as popen:
                                try:
                                    launcher.start_cloud_login(
                                        "gdrive",
                                        rclone_exe,
                                        rclone_conf,
                                        workdir,
                                        oauth_client_file,
                                        cancel_event=cancel_event,
                                        show_drive_client_dialog=lambda result=dialog_result: result,
                                    )
                                except OperationCancelled:
                                    pass
                                except Exception:
                                    self.fail("cancellation was not re-raised")
                                else:
                                    self.fail("cancellation was swallowed")
                        self._check_not_called_safe(popen)

    def test_chmod_private_required_optional_and_posix_mode_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing-secret"
            try:
                launcher._chmod_private(missing, required=False)
            except Exception:
                self.fail("missing optional file was not accepted")
            try:
                launcher._chmod_private(missing, required=True)
                self.fail("missing required file was accepted")
            except OSError:
                pass
            except Exception:
                self.fail("missing required file did not raise OSError")

            secret_file = Path(tmp) / "oauth_client.json"
            secret_file.write_text("{}", encoding="utf-8")
            try:
                launcher._chmod_private(secret_file, required=True)
                mode = secret_file.stat().st_mode & 0o777
                if os.name == "posix" and mode != 0o600:
                    self.fail("private permissions were not applied")
            except OSError:
                self.fail("private permission setup failed")

        if os.name == "posix":
            with tempfile.TemporaryDirectory() as tmp:
                secret_file = Path(tmp) / "oauth_client.json"
                secret_file.write_text("{}", encoding="utf-8")
                secret_file.chmod(0o644)
                with unittest.mock.patch.object(launcher.os, "chmod", return_value=None):
                    try:
                        launcher._chmod_private(secret_file, required=True)
                        self.fail("unverified permissions were accepted")
                    except OSError:
                        pass
                    except Exception:
                        self.fail("permission mismatch did not raise OSError")

        with tempfile.TemporaryDirectory() as tmp:
            secret_file = Path(tmp) / "oauth_client.json"
            secret_file.write_text("{}", encoding="utf-8")
            with unittest.mock.patch.object(launcher.os, "chmod", side_effect=OSError("permission-secret")):
                try:
                    launcher._chmod_private(secret_file, required=True)
                    self.fail("chmod failure was swallowed")
                except OSError:
                    pass
                except Exception:
                    self.fail("chmod failure did not raise OSError")

    def test_save_oauth_client_required_permissions_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            oauth_client_file = Path(tmp) / "oauth_client.json"
            with unittest.mock.patch.object(launcher.os, "chmod", side_effect=OSError("permission-secret")):
                try:
                    launcher.save_oauth_client(oauth_client_file, "client-id", "client-secret")
                    self.fail("save succeeded without verified private permissions")
                except OSError:
                    pass
                except Exception:
                    self.fail("save permission failure did not raise OSError")

    def test_fresh_secret_files_optional_then_chmod_after_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            rclone_conf.unlink()
            if oauth_client_file.exists():
                oauth_client_file.unlink()

            class FakeProc:
                pid = 1
                returncode = 0
                def poll(self): return 0
                def wait(self, timeout=None):
                    rclone_conf.write_text("[vactcloud]\ntype = dropbox\n", encoding="utf-8")
                    oauth_client_file.write_text("{}", encoding="utf-8")
                    if os.name == "posix":
                        rclone_conf.chmod(0o644)
                        oauth_client_file.chmod(0o644)
                    return 0

            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="dropbox"):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", return_value=FakeProc()):
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                        launcher.start_cloud_login(
                            "dropbox",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                        )

            self.assertTrue(rclone_conf.is_file())
            self.assertTrue(oauth_client_file.is_file())
            if os.name == "posix":
                self.assertEqual(rclone_conf.stat().st_mode & 0o777, 0o600)
                self.assertEqual(oauth_client_file.stat().st_mode & 0o777, 0o600)

    def test_failed_remote_type_deletion_stops_before_oauth(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            rclone_conf.write_text("[vactcloud]\ntype = drive\nclient_secret = diagnostic-secret\n", encoding="utf-8")
            secret = "delete-diagnostic-secret"
            status = []
            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="drive"):
                with unittest.mock.patch.object(
                    launcher,
                    "run_rclone_sync",
                    return_value=1,
                ) as delete_remote:
                    with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("process launched")) as popen:
                        launcher.start_cloud_login(
                            "dropbox",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                            status=status.append,
                        )
            delete_remote.assert_called_once()
            self._check_not_called_safe(popen)
            rendered = "\n".join(status)
            self.assertTrue(all(len(message) <= launcher.DIAGNOSTIC_LIMIT for message in status))
            self._check_not_in_safe("diagnostic-secret", rendered)
            self._check_not_in_safe(secret, rendered)

    def test_failed_remote_type_deletion_diagnostic_is_bounded_and_scrubbed(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            secret = "delete-diagnostic-secret"
            rclone_conf.write_text("[vactcloud]\ntype = drive\nclient_secret = " + secret + "\n", encoding="utf-8")
            status = []
            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="drive"):
                with unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=1):
                    with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("process launched")) as popen:
                        launcher.start_cloud_login(
                            "dropbox",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                            status=status.append,
                        )
            self._check_not_called_safe(popen)
            rendered = "\n".join(status)
            self.assertTrue(all(len(message) <= launcher.DIAGNOSTIC_LIMIT for message in status))
            self._check_not_in_safe(secret, rendered)

    def test_cancelled_google_dialog_returns_when_cancel_event_is_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            cancel_event = threading.Event()
            original_saved = b'{"client_id":"saved","client_secret":"saved-secret"}'
            oauth_client_file.write_bytes(original_saved)

            def cancelled_dialog():
                cancel_event.set()
                return None

            with unittest.mock.patch.object(launcher.subprocess, "Popen", side_effect=AssertionError("process launched")) as popen:
                with unittest.mock.patch.object(launcher, "get_config_remote_type", side_effect=AssertionError("remote inspected")) as remote_type:
                    with unittest.mock.patch.object(launcher, "clear_saved_oauth_client", side_effect=AssertionError("saved changed")) as clear_saved:
                        launcher.start_cloud_login(
                            "gdrive",
                            rclone_exe,
                            rclone_conf,
                            workdir,
                            oauth_client_file,
                            cancel_event=cancel_event,
                            show_drive_client_dialog=cancelled_dialog,
                        )
            self._check_not_called_safe(popen)
            remote_type.assert_not_called()
            clear_saved.assert_not_called()
            self._check_equal_safe(oauth_client_file.read_bytes(), original_saved, "saved Google client changed")

    def test_onedrive_confirm_false_then_cancel_event_set_is_cancelled(self):
        with tempfile.TemporaryDirectory() as tmp:
            rclone_exe, rclone_conf, workdir, oauth_client_file = self._cloud_paths(Path(tmp))
            cancel_event = threading.Event()
            opened = []

            class FakeProc:
                pid = 1
                returncode = 0
                def poll(self): return 0
                def wait(self, timeout=None): return 0

            def confirm(_message):
                cancel_event.set()
                return False

            recovery = launcher.RemoteFileStatus(
                False,
                True,
                1,
                "drive_id and drive_type need to be set",
                "vactcloud:",
            )
            with unittest.mock.patch.object(launcher, "get_config_remote_type", return_value="onedrive"):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", return_value=FakeProc()):
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                        with unittest.mock.patch.object(launcher, "test_cloud_connection", return_value=recovery):
                            try:
                                launcher.start_cloud_login(
                                    "onedrive",
                                    rclone_exe,
                                    rclone_conf,
                                    workdir,
                                    oauth_client_file,
                                    cancel_event=cancel_event,
                                    confirm=confirm,
                                    open_terminal=opened.append,
                                )
                            except OperationCancelled:
                                pass
                            else:
                                self.fail("cancelled confirmation returned normally")
            self.assertEqual(opened, [])

    def test_cloud_oauth_secret_files_are_gitignored(self):
        git = shutil.which("git")
        if git is None:
            self.skipTest("git unavailable")
        for name in ("oauth_client.json", "rclone.conf", "rclone/oauth_client.json", "rclone/rclone.conf", "VACT-Portable/rclone/oauth_client.json"):
            with self.subTest(name=name):
                result = subprocess.run(
                    [git, "check-ignore", "-q", name],
                    cwd=ROOT,
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.assertEqual(result.returncode, 0, name)


class ServerLifecycleTests(unittest.TestCase):
    def test_server_command_uses_isolated_uvicorn_module(self):
        python_exe = Path("VACT-Portable") / "venv" / "bin" / "python"
        self.assertEqual(
            launcher.server_command(python_exe),
            [
                str(python_exe),
                "-m",
                "uvicorn",
                "app:app",
                "--host",
                "0.0.0.0",
                "--port",
                "8000",
            ],
        )

    def test_spawn_server_uses_web_cwd_private_log_and_scrubbed_secrets(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_root = Path(tmp)
            web_dir = app_root / "vact-web"
            web_dir.mkdir()
            env_file = web_dir / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "SECRET_KEY=dotenv-secret",
                        "SITE_PASSWORD=site-secret",
                        "ADMIN_PASSWORD=admin-secret",
                        "client_secret=oauth-secret",
                        "access_token=access-secret",
                        "refresh_token=refresh-secret",
                        "UNRELATED=not-secret",
                    ]
                ),
                encoding="utf-8",
            )
            log_file = app_root / "vact_server.log"
            proc = unittest.mock.Mock()
            proc.stdout = []

            with unittest.mock.patch.dict(os.environ, {"SECRET_KEY": "environment-secret"}, clear=False):
                with unittest.mock.patch.object(launcher.subprocess, "Popen", return_value=proc) as popen:
                    with unittest.mock.patch.object(launcher, "_server_output") as output_reader:
                        with unittest.mock.patch("builtins.print") as printed:
                            returned = launcher.spawn_server(
                                python_exe=app_root / "venv" / "bin" / "python",
                                web_dir=web_dir,
                                log_file=log_file,
                                extra_secrets=["caller-secret"],
                            )

            self.assertIs(returned, proc)
            self.assertTrue(log_file.exists())
            self.assertEqual(log_file.read_text(encoding="utf-8"), "")
            kwargs = popen.call_args.kwargs
            self.assertEqual(popen.call_args.args[0] if popen.call_args.args else kwargs["args"], launcher.server_command(app_root / "venv" / "bin" / "python"))
            self.assertEqual(kwargs["cwd"], web_dir)
            self.assertIs(kwargs["shell"], False)
            self.assertIs(kwargs["start_new_session"], True)
            self.assertIs(kwargs["stdout"], launcher.subprocess.PIPE)
            self.assertIs(kwargs["stderr"], launcher.subprocess.STDOUT)
            self.assertIs(kwargs["text"], True)
            self.assertEqual(kwargs["bufsize"], 1)
            self.assertNotIn("PYTHONPATH", kwargs.get("env", {}))
            extra = output_reader.call_args.args[2] if len(output_reader.call_args.args) >= 3 else output_reader.call_args.kwargs["extra_secrets"]
            for secret in (
                "caller-secret",
                "environment-secret",
                "dotenv-secret",
                "site-secret",
                "admin-secret",
                "oauth-secret",
                "access-secret",
                "refresh-secret",
            ):
                self.assertIn(secret, extra)
            self.assertNotIn("not-secret", extra)
            printed.assert_not_called()
            proc._server_output_thread.join(timeout=1)
            if output_reader.call_args is not None:
                output_reader.call_args.args[1].close()

    def test_server_output_scrubs_multiline_secrets_in_raw_and_returned_log(self):
        class Sink:
            def __init__(self):
                self.parts = []

            def write(self, text):
                self.parts.append(text)

            def flush(self):
                pass

            def close(self):
                pass

        sink = Sink()
        launcher._server_output(iter(["alpha\n", "beta\n", "safe\n"]), sink, ["alpha\nbeta"])
        written = "".join(sink.parts)
        self.assertNotIn("alpha", written)
        self.assertNotIn("beta", written)
        self.assertIn("safe", written)

        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "vact_server.log"
            with log_file.open("w", encoding="utf-8", errors="replace") as output_log:
                launcher._server_output(iter(["alpha\n", "beta\n", "safe\n"]), output_log, ["alpha\nbeta"])
            raw = log_file.read_text(encoding="utf-8")
            tail = launcher.get_log_tail(log_file)
        self.assertNotIn("alpha", raw)
        self.assertNotIn("beta", raw)
        self.assertNotIn("alpha", tail)
        self.assertNotIn("beta", tail)
        self.assertIn("safe", raw)
        self.assertIn("safe", tail)

    def test_read_env_supplies_multiline_private_key_without_printing_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text('PRIVATE_KEY="alpha\\nbeta"\nUNRELATED=safe\n', encoding="utf-8")
            secrets = launcher._sensitive_env_values(launcher._read_env(env_file))
        self.assertIn("alpha\nbeta", secrets)
        self.assertNotIn("safe", secrets)

    def test_server_output_streams_safe_output_before_eof_and_flushes(self):
        class Sink:
            def __init__(self):
                self.parts = []
                self.flushes = 0
                self.closed = False

            def write(self, text):
                self.parts.append(text)

            def flush(self):
                self.flushes += 1

            def close(self):
                self.closed = True

        class Source:
            def __init__(self, chunks, sink):
                self.chunks = list(chunks)
                self.sink = sink
                self.observations = []
                self.closed = False

            def read(self, size=-1):
                self.observations.append("".join(self.sink.parts))
                if self.chunks:
                    return self.chunks.pop(0)
                return ""

            def close(self):
                self.closed = True

        sink = Sink()
        source = Source(["safe line\n", "safe tail\n"], sink)
        launcher._server_output(source, sink, ["alpha\nbeta"])
        written = "".join(sink.parts)
        self.assertIn("safe line\n", source.observations)
        self.assertIn("safe line\nsafe tail\n", source.observations[-1])
        self.assertIn("safe line\n", written)
        self.assertIn("safe tail\n", written)
        self.assertGreaterEqual(sink.flushes, 2)
        self.assertTrue(source.closed)
        self.assertTrue(sink.closed)

    def test_streaming_scrubber_multiline_known_secrets_across_chunks_and_bounded_pending(self):
        scrubber = launcher._StreamingScrubber(["alpha\nbeta"])
        pieces = [scrubber.feed("safe\nalp"), scrubber.feed("ha\nbe"), scrubber.feed("ta\n")]
        pieces.append(scrubber.flush())
        output = "".join(pieces)
        self.assertIn("safe\n", output)
        self.assertNotIn("alpha", output)
        self.assertNotIn("beta", output)
        self.assertIn(REDACTED, output)
        self.assertLessEqual(len(scrubber.pending), len("alpha\nbeta") - 1)

        bounded = launcher._StreamingScrubber(["alpha\nbeta"])
        bounded_output = bounded.feed("x" * 10000 + "a")
        self.assertIn("x" * 100, bounded_output)
        self.assertLessEqual(len(bounded.pending), len("alpha\nbeta") - 1)
        self.assertEqual(bounded.flush(), "a") if bounded.pending else None

    def test_streaming_scrubber_sensitive_key_value_across_chunks(self):
        scrubber = launcher._StreamingScrubber()
        output = "".join(
            [
                scrubber.feed("SEC"),
                scrubber.feed("RET_KEY=f"),
                scrubber.feed("oo\n"),
                scrubber.flush(),
            ]
        )
        self.assertIn("SECRET_KEY=", output)
        self.assertIn(REDACTED, output)
        self.assertNotIn("foo", output)
        self.assertNotIn("fo\n", output)
        self.assertNotIn("oo", output)

    def test_streaming_scrubber_incomplete_key_equals_value_and_arbitrary_splits(self):
        for chunks in (
            list("SECRET_KEY=foo\n"),
            ["SECRET_KEY=", "foo"],
            ["SECRET_KEY", "=foo"],
            ["SECRET_KEY=", "foo"],
            ["SEC", "RET_KEY=", "f", "oo"],
        ):
            with self.subTest(chunks=len(chunks)):
                scrubber = launcher._StreamingScrubber()
                output = "".join(scrubber.feed(chunk) for chunk in chunks)
                output += scrubber.flush()
                self.assertIn("SECRET_KEY=", output)
                self.assertIn(REDACTED, output)
                self.assertNotIn("foo", output)
                self.assertNotIn("f\n", output)
                self.assertNotIn("fo", output)
                self.assertNotIn("oo", output)
                self.assertNotIn("SECRET_KEY=f", output)
                self.assertNotIn("SECRET_KEY=" + "foo", output)

    def test_streaming_scrubber_incomplete_sensitive_value_drop_redact_and_bounded_pending(self):
        scrubber = launcher._StreamingScrubber()
        output_parts = [scrubber.feed("SECRET_KEY=a")]
        for _ in range(10000):
            output_parts.append(scrubber.feed("a"))
            self.assertLessEqual(len(scrubber.pending), scrubber.max_pending)
        output = "".join(output_parts) + scrubber.flush()
        self.assertIn("SECRET_KEY=", output)
        self.assertIn(REDACTED, output)
        self.assertNotIn("SECRET_KEY=a", output)
        self.assertNotIn("a", output.replace(REDACTED, "").replace("SECRET_KEY", "").replace("=", ""))
        self.assertLessEqual(len(scrubber.pending), scrubber.max_pending)

    def test_streaming_scrubber_incomplete_quoted_value_across_chunks(self):
        # Incomplete sensitive key + opening quote held back until closing quote arrives.
        for openq, closeq in (('"', '"'), ("'", "'")):
            with self.subTest(quote=openq):
                scrubber = launcher._StreamingScrubber()
                output = "".join(
                    [
                        scrubber.feed(f"SECRET_KEY={openq}"),
                        scrubber.feed(f"foo{closeq}"),
                        scrubber.flush(),
                    ]
                )
                self.assertIn("SECRET_KEY=", output)
                self.assertIn(REDACTED, output)
                self.assertNotIn("foo", output)
                self.assertNotIn(openq + "foo", output)
                self.assertNotIn(f"SECRET_KEY={openq}foo", output)

    def test_streaming_scrubber_sensitive_key_with_known_secret_value(self):
        # Sensitive key whose value is a known secret, split across chunks.
        scrubber = launcher._StreamingScrubber(["mysecret"])
        output = "".join(
            [
                scrubber.feed("SECRET_KEY="),
                scrubber.feed("my"),
                scrubber.feed("secret"),
                scrubber.flush(),
            ]
        )
        self.assertIn("SECRET_KEY=", output)
        self.assertIn(REDACTED, output)
        self.assertNotIn("mysecret", output)
        self.assertNotIn("SECRET_KEY=mysecret", output)

    def test_streaming_scrubber_incomplete_sensitive_held_until_flush(self):
        # Incomplete sensitive key=value with no terminator is held, never emitted raw,
        # and scrubbed at flush.
        scrubber = launcher._StreamingScrubber()
        output_parts = [scrubber.feed("SECRET_KEY=incomplete-value")]
        for _ in range(100):
            output_parts.append(scrubber.feed("-"))
            self.assertLessEqual(len(scrubber.pending), scrubber.max_pending)
        output = "".join(output_parts) + scrubber.flush()
        self.assertIn("SECRET_KEY=", output)
        self.assertIn(REDACTED, output)
        self.assertNotIn("incomplete-value", output)
        self.assertNotIn("-" * 10, output.replace(REDACTED, ""))

    def test_server_output_uses_bounded_read_chunks_not_unterminated_readline(self):
        class Sink:
            def __init__(self):
                self.parts = []

            def write(self, text):
                self.parts.append(text)

            def flush(self):
                pass

            def close(self):
                pass

        class Source:
            def __init__(self):
                self.chunks = ["SECRET_KEY=a", "a" * 5000, "a" * 5000, ""]
                self.sizes = []
                self.closed = False

            def readline(self, *args, **kwargs):
                raise AssertionError("unbounded readline must not be used")

            def read(self, size=-1):
                self.sizes.append(size)
                return self.chunks.pop(0)

            def close(self):
                self.closed = True

        source = Source()
        sink = Sink()
        launcher._server_output(source, sink, [])
        output = "".join(sink.parts)
        self.assertTrue(source.sizes)
        self.assertEqual(set(source.sizes), {4096})
        self.assertTrue(source.closed)
        self.assertIn(REDACTED, output)
        self.assertNotIn("a" * 2, output.replace(REDACTED, "").replace("SECRET_KEY", "").replace("=", ""))
        self.assertIn("SECRET_KEY=", output)

    def test_server_output_scrubs_complete_lines_flushes_and_closes(self):
        class Sink:
            def __init__(self):
                self.parts = []
                self.flushes = 0
                self.closed = False

            def write(self, text):
                self.parts.append(text)

            def flush(self):
                self.flushes += 1

            def close(self):
                self.closed = True

        class Source:
            def __init__(self, lines):
                self.lines = iter(lines)
                self.closed = False

            def __iter__(self):
                return self

            def __next__(self):
                return next(self.lines)

            def close(self):
                self.closed = True

        source = Source(["hello secret-token\n", "SECRET_KEY=secret-token\n", "safe tail\n"])
        sink = Sink()
        launcher._server_output(source, sink, ["secret-token"])
        written = "".join(sink.parts)
        self.assertNotIn("secret-token", written)
        self.assertIn(REDACTED, written)
        self.assertIn("safe tail\n", written)
        self.assertGreaterEqual(sink.flushes, 1)
        self.assertTrue(source.closed)
        self.assertTrue(sink.closed)

    def test_get_log_tail_scrubs_before_bounding_and_keeps_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "server.log"
            log_file.write_text("SECRET_KEY=log-secret\n" + "x" * 100 + "log-secret-end", encoding="utf-8")
            tail = launcher.get_log_tail(log_file, max_chars=30)
        self.assertLessEqual(len(tail) - 3, 30)
        self.assertNotIn("SECRET_KEY=log-secret", tail)
        self.assertNotIn("log-secret\n", tail)
        self.assertTrue(tail.startswith("..."))
        self.assertIn("log-secret-end", tail) if len("log-secret-end") <= 27 else None

    def test_show_server_failure_scrubs_and_includes_log_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_file = Path(tmp) / "vact_server.log"
            log_file.write_text("SECRET_KEY=show-secret\nserver exploded", encoding="utf-8")
            messages = []
            launcher.show_server_failure(3, log_file=log_file, show_message=messages.append)
        self.assertEqual(len(messages), 1)
        message = messages[0]
        self.assertIn("mã 3", message)
        self.assertIn("server exploded", message)
        self.assertIn(str(log_file), message)
        self.assertNotIn("show-secret", message)
        self.assertIn(REDACTED, message)

    def test_test_server_responding_accepts_http_responses_and_rejects_connection_errors(self):
        import urllib.error

        request = unittest.mock.Mock()
        for error in (
            urllib.error.HTTPError("http://127.0.0.1:8000/", 500, "bad", {}, None),
            urllib.error.HTTPError("http://127.0.0.1:8000/", 302, "redirect", {}, None),
        ):
            with self.subTest(error=error.code):
                opener = unittest.mock.Mock()
                opener.open.side_effect = error
                with unittest.mock.patch.object(launcher.urllib.request, "build_opener", return_value=opener):
                    self.assertTrue(launcher.test_server_responding())

        for error in (urllib.error.URLError("refused"), TimeoutError(), OSError(), ValueError(), Exception()):
            with self.subTest(error=type(error).__name__):
                opener = unittest.mock.Mock()
                opener.open.side_effect = error
                with unittest.mock.patch.object(launcher.urllib.request, "build_opener", return_value=opener):
                    self.assertFalse(launcher.test_server_responding())
        _ = request

    def test_wait_server_ready_states_cancellation_and_checks(self):
        cancel = threading.Event()
        self.assertEqual(launcher.wait_server_ready(server_proc=None, cancel_event=cancel), "stopped")
        cancel.set()
        self.assertEqual(launcher.wait_server_ready(server_proc=None, cancel_event=cancel), "cancelled")
        cancel.clear()

        proc = unittest.mock.Mock()
        proc.poll.return_value = None
        with unittest.mock.patch.object(launcher, "test_server_responding", return_value=True):
            self.assertEqual(launcher.wait_server_ready(server_proc=proc, cancel_event=cancel), "ready")

        proc.poll.return_value = 2
        self.assertEqual(launcher.wait_server_ready(server_proc=proc), "exited")
        proc.poll.return_value = None

        def cancel_during_check(url="http://127.0.0.1:8000/", timeout=1.2):
            cancel.set()
            return True

        cancel.clear()
        with unittest.mock.patch.object(launcher, "test_server_responding", side_effect=cancel_during_check):
            self.assertEqual(launcher.wait_server_ready(server_proc=proc, cancel_event=cancel), "cancelled")
        cancel.clear()

        with unittest.mock.patch.object(launcher, "test_server_responding", return_value=False):
            self.assertEqual(launcher.wait_server_ready(timeout_seconds=0, server_proc=proc), "timeout")

    def test_terminate_process_tree_sigterm_then_sigkill_and_reused_pid_guard(self):
        if not hasattr(launcher.os, "killpg"):
            killpg_target = launcher.os
            killpg_name = "killpg"
            create = True
        else:
            killpg_target = launcher.os
            killpg_name = "killpg"
            create = False
        sigkill = getattr(launcher.signal, "SIGKILL", launcher.signal.SIGTERM)

        proc = unittest.mock.Mock()
        proc.pid = 4242
        proc.poll.return_value = None
        proc.wait.side_effect = [subprocess.TimeoutExpired("uvicorn", 1), 0]
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(launcher, "_process_group_exists", return_value=False):
                with unittest.mock.patch.object(killpg_target, killpg_name, create=create, return_value=None) as killpg:
                    launcher.terminate_process_tree(proc, timeout=0.01)
        self.assertEqual(
            [call for call in killpg.call_args_list if call.args[1] != 0],
            [unittest.mock.call(4242, launcher.signal.SIGTERM), unittest.mock.call(4242, sigkill)],
        )

        done = unittest.mock.Mock()
        done.pid = 4243
        done.poll.return_value = 0
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(killpg_target, killpg_name, create=create, return_value=None) as killpg:
                launcher.terminate_process_tree(done)
        killpg.assert_not_called()

    def test_terminate_process_tree_kill_errors_fall_back_and_do_not_raise(self):
        proc = unittest.mock.Mock()
        proc.pid = 5150
        proc.poll.return_value = None
        proc.wait.side_effect = OSError("wait failed")
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(launcher.os, "killpg", create=True, side_effect=PermissionError("no")) as killpg:
                launcher.terminate_process_tree(proc)
        killpg.assert_called()
        proc.terminate.assert_called()
        proc.kill.assert_called()

    def test_nonfinite_readiness_timeouts_are_bounded(self):
        proc = unittest.mock.Mock()
        proc.poll.return_value = None
        for bad_timeout in (float("inf"), float("nan"), float("-inf")):
            with self.subTest(timeout=bad_timeout):
                with unittest.mock.patch.object(launcher, "test_server_responding", return_value=False):
                    with unittest.mock.patch.object(launcher.time, "sleep") as sleep:
                        result = launcher.wait_server_ready(timeout_seconds=bad_timeout, server_proc=proc)
                self.assertEqual(result, "timeout")
                sleep.assert_not_called()

    def test_nonfinite_terminate_timeouts_use_finite_graceful_and_kill_waits(self):
        for bad_timeout in (float("inf"), float("nan"), float("-inf")):
            with self.subTest(timeout=bad_timeout):
                proc = unittest.mock.Mock()
                proc.pid = 4242
                proc.poll.return_value = None
                proc.wait.return_value = 0
                with unittest.mock.patch.object(launcher.os, "name", "posix"):
                    with unittest.mock.patch.object(launcher.os, "killpg", create=True):
                        with unittest.mock.patch.object(launcher, "_process_group_exists", return_value=False):
                            launcher.terminate_process_tree(proc, timeout=bad_timeout)
                wait_timeouts = [call.kwargs["timeout"] for call in proc.wait.call_args_list]
                self.assertTrue(wait_timeouts)
                for value in wait_timeouts:
                    self.assertIsInstance(value, float)
                    self.assertTrue(value == value)
                    self.assertNotIn(value, (float("inf"), float("-inf")))
                    self.assertGreaterEqual(value, 0.0)

    def test_kill_wait_timeout_is_finite_after_nonfinite_graceful_timeout(self):
        proc = unittest.mock.Mock()
        proc.pid = 4242
        proc.poll.return_value = None
        proc.wait.side_effect = [subprocess.TimeoutExpired("uvicorn", 0), 0]
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(launcher.os, "killpg", create=True) as killpg:
                with unittest.mock.patch.object(launcher, "_wait_for_process_group_exit", return_value=True):
                    launcher.terminate_process_tree(proc, timeout=float("nan"))
        killpg.assert_called_with(4242, launcher._SIGKILL)
        kill_wait = proc.wait.call_args_list[1].kwargs["timeout"]
        self.assertTrue(kill_wait == kill_wait)
        self.assertNotIn(kill_wait, (float("inf"), float("-inf")))
        self.assertGreaterEqual(kill_wait, 0.0)

    def test_terminate_process_tree_does_not_kill_reused_pid_after_graceful_timeout(self):
        proc = unittest.mock.Mock()
        proc.pid = 4242
        proc.poll.return_value = None
        reused = {"value": False}

        def wait_then_reuse(timeout=None):
            reused["value"] = True
            raise subprocess.TimeoutExpired("original", timeout)

        proc.wait.side_effect = wait_then_reuse
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(launcher, "_pid_reused", side_effect=lambda pid, start: reused["value"]):
                with unittest.mock.patch.object(launcher, "_process_group_exists", return_value=True):
                    with unittest.mock.patch.object(launcher.os, "killpg", create=True, return_value=None) as killpg:
                        launcher.terminate_process_tree(proc, timeout=0.01)

        kill_calls = [call for call in killpg.call_args_list if call.args[1] != 0]
        self.assertEqual(kill_calls, [unittest.mock.call(4242, launcher.signal.SIGTERM)])
        proc.kill.assert_not_called()

    def test_existing_cancel_kill_remains_hard_sigkill(self):
        proc = unittest.mock.Mock()
        proc.pid = 777
        proc.poll.return_value = None
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(launcher.os, "killpg", create=True) as killpg:
                with unittest.mock.patch.object(launcher, "terminate_process_tree") as graceful:
                    launcher._kill_process_tree(proc)
        killpg.assert_called_once_with(777, launcher._SIGKILL)
        graceful.assert_not_called()

    def test_process_group_exists_reads_linux_pgrp_not_ppid(self):
        proc_dir = Path("/proc") / "123"
        stat_text = "123 (python child) S 1 456 456 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0"
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(Path, "is_dir", return_value=True):
                with unittest.mock.patch.object(Path, "iterdir", return_value=[proc_dir]):
                    with unittest.mock.patch.object(Path, "read_text", return_value=stat_text):
                        self.assertTrue(launcher._process_group_exists(456))
                        self.assertFalse(launcher._process_group_exists(1))

    def test_process_group_exists_falls_back_when_proc_stats_cannot_be_read(self):
        meminfo_dir = Path("proc") / "meminfo"
        proc_dir = Path("proc") / "123"
        killpg_target = launcher.os
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(Path, "is_dir", return_value=True):
                with unittest.mock.patch.object(Path, "iterdir", return_value=[meminfo_dir, proc_dir]):
                    with unittest.mock.patch.object(Path, "read_text", side_effect=OSError("no stat")):
                        with unittest.mock.patch.object(killpg_target, "killpg", create=True, return_value=None) as killpg:
                            self.assertTrue(launcher._process_group_exists(456))
        killpg.assert_called_once_with(456, 0)

    def test_process_group_exists_falls_back_with_only_nonnumeric_proc_entries(self):
        meminfo_dir = Path("proc") / "meminfo"
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(Path, "is_dir", return_value=True):
                with unittest.mock.patch.object(Path, "iterdir", return_value=[meminfo_dir]):
                    with unittest.mock.patch.object(launcher.os, "killpg", create=True, return_value=None) as killpg:
                        self.assertTrue(launcher._process_group_exists(456))
        killpg.assert_called_once_with(456, 0)

    def test_process_group_exists_returns_false_only_after_reading_stat_with_no_match(self):
        proc_dir = Path("/proc") / "123"
        stat_text = "123 (python child) S 1 456 456 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0"
        with unittest.mock.patch.object(launcher.os, "name", "posix"):
            with unittest.mock.patch.object(Path, "is_dir", return_value=True):
                with unittest.mock.patch.object(Path, "iterdir", return_value=[proc_dir]):
                    with unittest.mock.patch.object(Path, "read_text", return_value=stat_text):
                        with unittest.mock.patch.object(launcher.os, "killpg", create=True, return_value=None) as killpg:
                            self.assertFalse(launcher._process_group_exists(999))
        killpg.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "POSIX process-group test")
    def test_posix_child_ignoring_sigterm_is_killed_with_process_group(self):
        python_exe = os.sys.executable
        child_code = """
import signal, sys, time
from pathlib import Path
signal.signal(signal.SIGTERM, signal.SIG_IGN)
Path(sys.argv[1]).write_text("ready", encoding="utf-8")
time.sleep(30)
"""
        parent_code = """
import subprocess, sys, time
from pathlib import Path
subprocess.Popen(
    [sys.argv[1], "-c", sys.argv[2], sys.argv[3]],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
ready = Path(sys.argv[3])
deadline = time.monotonic() + 5
while time.monotonic() < deadline:
    if ready.exists():
        break
    time.sleep(0.05)
time.sleep(30)
"""
        with tempfile.TemporaryDirectory() as tmp:
            ready = Path(tmp) / "ready"
            proc = subprocess.Popen(
                [python_exe, "-c", parent_code, python_exe, child_code, str(ready)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                for _ in range(100):
                    if ready.exists():
                        break
                    time.sleep(0.05)
                else:
                    self.fail("POSIX test child did not start")

                launcher.terminate_process_tree(proc, timeout=0.2)
                self.assertFalse(launcher._process_group_exists(proc.pid))
            finally:
                try:
                    os.killpg(proc.pid, launcher._SIGKILL)
                except (ProcessLookupError, PermissionError, OSError):
                    pass
                try:
                    proc.wait(timeout=1)
                except Exception:
                    pass

    def _stop_launcher(self, tmp, *, proc=None, cloud=False, db=True, cancelled=False):
        app_root = Path(tmp)
        paths = Paths(app_root=app_root)
        db_file = app_root / "vact-web" / "vact.db"
        if db:
            db_file.parent.mkdir(parents=True, exist_ok=True)
            db_file.write_bytes(b"sqlite")
        cancel_event = threading.Event()
        if cancelled:
            cancel_event.set()
        status = []
        progress = []
        updates = []
        instance = launcher.Launcher(
            app_root=app_root,
            paths=paths,
            storage_mode="dropbox" if cloud else "local",
            rclone_exe=app_root / "rclone" / "rclone",
            rclone_conf=app_root / "rclone" / "rclone.conf",
            workdir=app_root,
            db_file=db_file,
            status=status.append,
            progress=progress.append,
            update=updates.append,
            cancel_event=cancel_event,
            server_proc=proc,
        )
        return instance, db_file, status, progress, updates

    def test_stop_local_and_cloud_push_order_statuses_and_reset(self):
        for cloud, checkpoint_ok, wal, rc, expected in [
            (False, True, False, 0, "Đã tắt máy chủ Web."),
            (True, True, False, 0, "Đã tắt máy chủ và đồng bộ vact.db lên Dropbox!"),
            (True, True, False, 4, "Đã tắt máy chủ nhưng đồng bộ Dropbox gặp lỗi (mã 4). Dữ liệu vẫn còn trên máy."),
            (True, True, True, 4, "Đã tắt máy chủ nhưng đồng bộ Dropbox gặp lỗi (mã 4). Dữ liệu vẫn còn trên máy."),
            (True, True, True, 0, "Đã đẩy vact.db lên Dropbox, nhưng WAL còn dữ liệu chưa gộp - nên kiểm tra lại."),
            (True, False, True, 0, "Đã đẩy vact.db lên Dropbox, nhưng WAL còn dữ liệu chưa gộp - nên kiểm tra lại."),
            (True, False, False, 0, "Đã đẩy vact.db lên Dropbox, nhưng không gộp được WAL - hãy kiểm tra lại dữ liệu."),
        ]:
            with self.subTest(cloud=cloud, checkpoint_ok=checkpoint_ok, wal=wal, rc=rc):
                with tempfile.TemporaryDirectory() as tmp:
                    proc = unittest.mock.Mock()
                    proc.poll.return_value = None
                    instance, db_file, status, progress, updates = self._stop_launcher(tmp, proc=proc, cloud=cloud, cancelled=True)
                    order = []
                    with unittest.mock.patch.object(launcher, "terminate_process_tree", side_effect=lambda p: order.append("kill")) as kill:
                        with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=cloud) as ready:
                            with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=checkpoint_ok) as checkpoint:
                                with unittest.mock.patch.object(launcher, "wal_left", return_value=wal):
                                    with unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=rc) as upload:
                                        with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "x")) as address:
                                            instance.stop_server_and_push()
                    kill.assert_called_once_with(proc)
                    ready.assert_called_once_with(instance.storage_mode, instance.rclone_exe, instance.rclone_conf)
                    self.assertIsNone(instance.server_proc)
                    self.assertEqual(progress[-1], 0)
                    self.assertEqual(updates, [False])
                    address.assert_called_once_with(False)
                    self.assertEqual(status[-1], expected)
                    if cloud:
                        remote_db = cloud_remote_path("vact.db", "dropbox")
                        upload.assert_called_once_with(
                            instance.rclone_exe,
                            instance.rclone_conf,
                            instance.workdir,
                            ["copyto", str(db_file), remote_db],
                            cancel_event=None,
                        )
                        checkpoint.assert_called_once_with(db_file)
                    else:
                        upload.assert_not_called()
                        checkpoint.assert_not_called()
                    if cloud and order:
                        order.append("checkpoint")
                    _ = checkpoint_ok

    def test_stop_local_and_cloud_process_checkpoint_upload_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = unittest.mock.Mock()
            proc.poll.return_value = None
            instance, db_file, status, progress, updates = self._stop_launcher(tmp, proc=proc, cloud=True)
            order = []
            with unittest.mock.patch.object(launcher, "terminate_process_tree", side_effect=lambda p: order.append("kill")):
                with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                    with unittest.mock.patch.object(launcher, "sqlite_checkpoint", side_effect=lambda p: order.append("checkpoint") or True):
                        with unittest.mock.patch.object(launcher, "wal_left", side_effect=lambda p: order.append("wal") or False):
                            with unittest.mock.patch.object(launcher, "run_rclone_sync", side_effect=lambda *a, **k: order.append("upload") or 0):
                                instance.stop_server_and_push(trigger_close=True)
            self.assertEqual(order, ["kill", "checkpoint", "wal", "upload"])
            _ = status, progress, updates, db_file

    def test_stop_local_and_cloud_failures_and_conditions(self):
        for mode in ("kill-error", "checkpoint-error", "checkpoint-false", "upload-error"):
            with self.subTest(mode=mode):
                with tempfile.TemporaryDirectory() as tmp:
                    proc = unittest.mock.Mock()
                    proc.poll.return_value = None
                    instance, db_file, status, progress, updates = self._stop_launcher(tmp, proc=proc, cloud=True)
                    kill = unittest.mock.patch.object(launcher, "terminate_process_tree", side_effect=OSError("kill failed") if mode == "kill-error" else None)
                    checkpoint_value = RuntimeError("checkpoint failed") if mode == "checkpoint-error" else False
                    checkpoint = unittest.mock.patch.object(
                        launcher,
                        "sqlite_checkpoint",
                        side_effect=checkpoint_value if isinstance(checkpoint_value, Exception) else None,
                        return_value=None if isinstance(checkpoint_value, Exception) else checkpoint_value,
                    )
                    upload_side_effect = RuntimeError("upload failed") if mode == "upload-error" else None
                    upload = unittest.mock.patch.object(launcher, "run_rclone_sync", side_effect=upload_side_effect, return_value=0)
                    with kill, checkpoint, upload:
                        with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                            with unittest.mock.patch.object(launcher, "wal_left", return_value=False):
                                instance.stop_server_and_push()
                    self.assertIsNone(instance.server_proc)
                    self.assertEqual(progress[-1], 0)
                    self.assertEqual(updates[-1], False)
                    self.assertTrue(status)
                    self.assertNotIn("kill failed", "\n".join(status))
                    self.assertNotIn("checkpoint failed", "\n".join(status))
                    self.assertNotIn("upload failed", "\n".join(status))

        for condition in ("local", "db-absent", "cloud-not-ready", "cancelled", "server-not-running", "server-exited"):
            with self.subTest(condition=condition):
                with tempfile.TemporaryDirectory() as tmp:
                    proc = None
                    if condition != "server-not-running":
                        proc = unittest.mock.Mock()
                        proc.poll.return_value = 1 if condition == "server-exited" else None
                    instance, db_file, status, progress, updates = self._stop_launcher(
                        tmp,
                        proc=proc,
                        cloud=condition not in {"local", "cloud-not-ready"},
                        db=condition != "db-absent",
                        cancelled=condition == "cancelled",
                    )
                    if condition == "local":
                        instance.storage_mode = "local"
                    server_running = condition not in {"server-not-running", "server-exited"}
                    kill = unittest.mock.patch.object(launcher, "terminate_process_tree")
                    checkpoint = unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True)
                    upload = unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=0)
                    with kill as kill_mock, checkpoint as checkpoint_mock, upload as upload_mock:
                        with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=condition not in {"cloud-not-ready", "local"}) as ready:
                            instance.stop_server_and_push(trigger_close=condition == "cancelled")
                    if not server_running:
                        kill_mock.assert_not_called()
                        checkpoint_mock.assert_not_called()
                        upload_mock.assert_not_called()
                        ready.assert_not_called()
                    elif condition == "cancelled":
                        kill_mock.assert_called_once_with(proc)
                        checkpoint_mock.assert_called_once_with(db_file)
                        upload_mock.assert_called_once()
                        ready.assert_called_once()
                    elif condition in {"local", "db-absent", "cloud-not-ready"}:
                        kill_mock.assert_called_once_with(proc)
                        checkpoint_mock.assert_not_called()
                        upload_mock.assert_not_called()
                    _ = status, progress, updates

    def test_stop_server_not_running_is_noop_and_exited_clears_proc(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, db_file, status, progress, updates = self._stop_launcher(tmp, proc=None, cloud=True)
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True) as ready:
                instance.stop_server_and_push()
            ready.assert_not_called()
            self.assertEqual(status, [])
            self.assertEqual(progress, [])
            self.assertEqual(updates, [])

            exited = unittest.mock.Mock()
            exited.poll.return_value = 0
            instance.server_proc = exited
            instance.stop_server_and_push()
            self.assertIsNone(instance.server_proc)
            _ = db_file

    def test_stop_called_twice_is_idempotent_and_no_server_does_not_reset_or_push(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = unittest.mock.Mock()
            proc.poll.return_value = None
            instance, db_file, status, progress, updates = self._stop_launcher(tmp, proc=proc, cloud=True)
            kill = unittest.mock.patch.object(launcher, "terminate_process_tree")
            checkpoint = unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True)
            upload = unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=0)
            address = unittest.mock.patch.object(launcher, "update_address_display")
            with kill as kill_mock, checkpoint as checkpoint_mock, upload as upload_mock, address as address_mock:
                with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                    instance.stop_server_and_push()
                    first_status_len = len(status)
                    first_progress_len = len(progress)
                    first_updates_len = len(updates)
                    instance.stop_server_and_push(trigger_close=True)
            kill_mock.assert_called_once_with(proc)
            checkpoint_mock.assert_called_once_with(db_file)
            upload_mock.assert_called_once()
            address_mock.assert_called_once_with(False)
            self.assertEqual(len(status), first_status_len + 0)
            self.assertEqual(len(progress), first_progress_len + 0)
            self.assertEqual(len(updates), first_updates_len + 0)
            _ = first_progress_len, first_updates_len

    def test_lan_urls_primary_fallback_filter_and_duplicates(self):
        class FakeSocket:
            def __init__(self, ip=None, error=None):
                self.ip = ip
                self.error = error
                self.closed = False

            def connect(self, address):
                if self.error is not None:
                    raise self.error
                self.destination = address

            def getsockname(self):
                return (self.ip or "0.0.0.0", 0)

            def close(self):
                self.closed = True

        accepted = ["192.168.1.20", "10.0.0.4", "172.16.2.3", "100.64.1.2"]
        rejected = ["127.0.0.1", "127.1.2.3", "169.254.1.2", "0.0.0.0", "8.8.8.8"]
        for ip in accepted + rejected:
            with self.subTest(ip=ip):
                fake = FakeSocket(ip)
                with unittest.mock.patch.object(launcher.socket, "socket", return_value=fake):
                    with unittest.mock.patch.object(launcher.socket, "getaddrinfo", side_effect=AssertionError("fallback not needed")):
                        urls = launcher.lan_urls()
                self.assertEqual(urls[0], launcher.LOCAL_URL)
                expected = [launcher.LOCAL_URL] if ip in rejected else [launcher.LOCAL_URL, f"http://{ip}:8000"]
                self.assertEqual(urls, expected)
                self.assertTrue(fake.closed)

        with unittest.mock.patch.object(launcher.socket, "socket", return_value=FakeSocket(error=OSError("no network"))):
            with unittest.mock.patch.object(launcher.socket, "getaddrinfo", side_effect=OSError("no network")):
                self.assertEqual(launcher.lan_urls(), [launcher.LOCAL_URL])

        fallback = [
            (launcher.socket.AF_INET, 0, 0, "", ("192.168.1.20", 0)),
            (launcher.socket.AF_INET, 0, 0, "", ("192.168.1.20", 0)),
            (launcher.socket.AF_INET, 0, 0, "", ("127.0.0.1", 0)),
            (launcher.socket.AF_INET, 0, 0, "", ("169.254.2.3", 0)),
            (launcher.socket.AF_INET, 0, 0, "", ("8.8.8.8", 0)),
            (launcher.socket.AF_INET, 0, 0, "", ("10.0.0.8", 0)),
        ]
        with unittest.mock.patch.object(launcher.socket, "socket", return_value=FakeSocket(error=OSError())):
            with unittest.mock.patch.object(launcher.socket, "gethostname", return_value="host"):
                with unittest.mock.patch.object(launcher.socket, "getaddrinfo", return_value=fallback):
                    urls = launcher.lan_urls()
        self.assertEqual(urls, [launcher.LOCAL_URL, "http://192.168.1.20:8000", "http://10.0.0.8:8000"])
        self.assertEqual(len(urls), len(set(urls)))

    def test_update_address_display_and_open_browser(self):
        with unittest.mock.patch.object(
            launcher,
            "lan_urls",
            return_value=["http://127.0.0.1:8000", "http://192.168.1.20:8000"],
        ):
            self.assertEqual(
                launcher.update_address_display(True),
                ("http://127.0.0.1:8000", "http://192.168.1.20:8000"),
            )
            self.assertEqual(
                launcher.update_address_display(False),
                ("http://127.0.0.1:8000", "http://192.168.1.20:8000"),
            )
        with unittest.mock.patch.object(launcher, "lan_urls", return_value=["http://127.0.0.1:8000"]):
            self.assertEqual(launcher.update_address_display(True), ("http://127.0.0.1:8000", "Chưa có kết nối LAN"))
        with unittest.mock.patch.object(launcher.webbrowser, "open") as opened:
            launcher.open_browser()
            opened.assert_called_once_with("http://127.0.0.1:8000")
        with unittest.mock.patch.object(launcher.webbrowser, "open") as opened:
            launcher.open_browser("http://127.0.0.1:8000/path")
            opened.assert_called_once_with("http://127.0.0.1:8000/path")


class _FakeVar:
    def __init__(self, value=None):
        self._value = value

    def get(self):
        return self._value

    def set(self, value):
        self._value = value


class _FakeWidget:
    def __init__(self, parent=None, text="", command=None, **kwargs):
        self.parent = parent
        self.text = text
        self.command = command
        self.state = kwargs.pop("state", "normal")
        self.value = kwargs.pop("value", None)
        self.kwargs = dict(kwargs)
        self.destroyed = False
        self.layout = None
        self.bindings = {}
        for key, value in kwargs.items():
            setattr(self, key, value)

    def configure(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)
            if key == "text":
                self.text = value
            elif key == "state":
                self.state = value
            elif key == "value":
                self.value = value
        return self

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def pack(self, **kwargs):
        self.layout = ("pack", kwargs)

    def grid(self, **kwargs):
        self.layout = ("grid", kwargs)

    def place(self, **kwargs):
        self.layout = ("place", kwargs)

    def bind(self, sequence, callback):
        self.bindings[sequence] = callback

    def destroy(self):
        self.destroyed = True

    def get(self):
        return self.text

    def wait_window(self):
        return None

    # Nested widgets are created under their parent frame but recorded on the
    # single root so tests can inspect every widget the launcher builds.
    def _top_root(self):
        node = self
        while getattr(node, "parent", None) is not None:
            node = node.parent
        return node

    def _child(self, **kwargs):
        widget = _FakeWidget(self, **kwargs)
        created = getattr(self._top_root(), "created", None)
        if created is not None:
            created.append(widget)
        return widget

    def Button(self, parent=None, **kwargs):
        return self._child(**kwargs)

    def Label(self, parent=None, **kwargs):
        return self._child(**kwargs)

    def Frame(self, parent=None, **kwargs):
        return self._child(**kwargs)

    def Entry(self, parent=None, **kwargs):
        return self._child(**kwargs)

    def Progressbar(self, parent=None, **kwargs):
        return self._child(**kwargs)

    def Toplevel(self, parent=None, **kwargs):
        return self._child(**kwargs)

    def Canvas(self, parent=None, **kwargs):
        return self._child(**kwargs)

    def Scrollbar(self, parent=None, **kwargs):
        return self._child(**kwargs)


class _FakeRoot(_FakeWidget):
    def __init__(self):
        super().__init__(None)
        self.title_text = ""
        self.protocol_callbacks = {}
        self.bindings = {}
        self.destroy_calls = 0
        self.after_calls = []
        self.created = []

    def _factory(self, **kwargs):
        widget = _FakeWidget(self, **kwargs)
        self.created.append(widget)
        return widget

    def Button(self, parent=None, **kwargs):
        return self._factory(**kwargs)

    def Label(self, parent=None, **kwargs):
        return self._factory(**kwargs)

    def Frame(self, parent=None, **kwargs):
        return self._factory(**kwargs)

    def Entry(self, parent=None, **kwargs):
        return self._factory(**kwargs)

    def Progressbar(self, parent=None, **kwargs):
        return self._factory(**kwargs)

    def Toplevel(self, parent=None, **kwargs):
        return self._factory(**kwargs)

    def StringVar(self, value=None):
        return _FakeVar(value)

    def IntVar(self, value=None):
        return _FakeVar(value)

    def after(self, delay, callback, *args):
        self.after_calls.append((delay, callback, args))
        if callable(callback):
            callback(*args)
        return len(self.after_calls)

    def title(self, text=None):
        if text is not None:
            self.title_text = text
        return self.title_text

    def protocol(self, name, callback):
        self.protocol_callbacks[name] = callback

    def mainloop(self):
        return None

    def destroy(self):
        self.destroy_calls += 1
        self.destroyed = True


class LauncherGuiTests(unittest.TestCase):
    def _make_launcher(self, tmp, mode="local", *, env_ready=True, pass_ready=True, rclone=True):
        app_root = Path(tmp)
        paths = Paths(app_root=app_root)
        paths.web_dir.mkdir(parents=True, exist_ok=True)
        if env_ready:
            (paths.web_dir / "app.py").write_text("", encoding="utf-8")
            paths.python_exe.parent.mkdir(parents=True, exist_ok=True)
            paths.python_exe.write_text("", encoding="utf-8")
            try:
                os.chmod(paths.python_exe, 0o755)
            except OSError:
                pass
        if pass_ready:
            paths.env_file.write_text(
                "SECRET_KEY=env-secret-should-not-echo\nSITE_PASSWORD=site-secret-value\n",
                encoding="utf-8",
            )
        if rclone:
            paths.rclone_exe.parent.mkdir(parents=True, exist_ok=True)
            paths.rclone_exe.write_text("", encoding="utf-8")
        root = _FakeRoot()
        statuses, progresses, updates = [], [], []
        instance = launcher.Launcher(
            root=root,
            app_root=app_root,
            paths=paths,
            storage_mode=mode,
            status=statuses.append,
            progress=progresses.append,
            update=updates.append,
        )
        instance.async_runner = lambda target: target()
        instance.build_ui()
        return instance, root, statuses, progresses, updates

    def _fake_running_proc(self, poll_value=None):
        proc = unittest.mock.Mock()
        proc.poll.return_value = poll_value
        proc.pid = 4242
        return proc

    def test_launcher_init_state_and_run_async_serializes_and_clears_busy(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, root, statuses, progresses, _updates = self._make_launcher(tmp)
            self.assertIs(instance.root, root)
            self.assertFalse(instance.is_busy)
            self.assertFalse(instance.shutdown_requested)
            self.assertIs(instance.cancel_requested, instance.cancel_event)
            self.assertIsNone(instance.oauth_proc)
            self.assertIsNone(instance.oauth_mode)
            self.assertEqual(instance.operation_token, 0)
            self.assertEqual(instance.active_token, 0)
            for key in ("btnInstall", "btnDrive", "btnPass", "btnStart", "btnStop", "btnOpenBrowser", "btnUpload", "btnAbort"):
                self.assertIn(key, instance.widgets)
            results = []
            token = instance.run_async("op", lambda: 42, on_done=lambda result, error: results.append((result, error)))
            self.assertTrue(token)
            self.assertEqual(results, [(42, None)])
            self.assertFalse(instance.is_busy)
            self.assertEqual(progresses[-1], 0)

            called = []
            instance.is_busy = True
            self.assertFalse(instance.run_async("second", lambda: called.append(True)))
            self.assertEqual(called, [])
            instance.is_busy = False
            instance.shutdown_requested = True
            self.assertFalse(instance.run_async("after-close", lambda: called.append(True)))
            self.assertEqual(called, [])

    def test_run_async_cancelled_error_scrubbed_and_stale_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, statuses, progresses, _updates = self._make_launcher(tmp)

            def raise_cancelled():
                raise OperationCancelled()

            instance.run_async("cancelled", raise_cancelled)
            self.assertFalse(instance.is_busy)
            self.assertEqual(progresses[-1], 0)
            self.assertIn("Đã ngắt quá trình.", statuses)

            statuses.clear()

            def raise_secret():
                raise RuntimeError("password=super-secret-value")

            instance.run_async("error", raise_secret)
            rendered = "\n".join(statuses)
            self.assertNotIn("super-secret-value", rendered)
            self.assertIn(REDACTED, rendered)
            self.assertFalse(instance.is_busy)

            targets = []
            instance.async_runner = targets.append
            stale_done = []
            token_a = instance.run_async("a", lambda: "a", on_done=lambda r, e: stale_done.append(r))
            self.assertTrue(instance.is_busy)
            self.assertTrue(instance.stop_current_operation())
            self.assertFalse(instance.is_busy)
            token_b = instance.run_async("b", lambda: "b", on_done=lambda r, e: None)
            self.assertGreater(token_b, token_a)
            self.assertTrue(instance.is_busy)
            statuses.clear()
            targets[0]()
            self.assertTrue(instance.is_busy)
            self.assertEqual(stale_done, [])
            self.assertNotIn("Đã ngắt quá trình.", statuses)
            targets[1]()
            self.assertFalse(instance.is_busy)

    def test_post_call_ui_and_escape_only_when_busy(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, statuses, progresses, _updates = self._make_launcher(tmp)
            instance.post(status="Xin chào password=abc-secret", progress=42)
            self.assertEqual(instance.progress_var.get(), 42)
            self.assertEqual(progresses[-1], 42)
            self.assertNotIn("abc-secret", statuses[-1])
            self.assertNotIn("abc-secret", str(instance.status_var.get()))
            self.assertEqual(instance.call_ui(lambda value: value + 1, 1), 2)
            self.assertEqual(instance.ui_call(lambda value: value + 2, 1), 3)

            self.assertIsNone(instance._on_escape())
            self.assertFalse(instance.cancel_requested.is_set())
            oauth = self._fake_running_proc()
            instance.oauth_proc = oauth
            instance.is_busy = True
            with unittest.mock.patch.object(launcher, "_kill_process_tree") as kill_tree:
                instance._on_escape()
            self.assertTrue(instance.cancel_requested.is_set())
            self.assertIsNone(instance.oauth_proc)
            kill_tree.assert_called_once_with(oauth)

    def test_refresh_ui_local_ready_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(tmp, mode="local")
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=False):
                instance.refresh_ui()
            widgets = instance.widgets
            self.assertEqual(widgets["btnInstall"].state, "normal")
            self.assertEqual(widgets["btnInstall"].text, "1. Cập nhật / Tải lại từ Repo")
            self.assertEqual(widgets["btnDrive"].state, "disabled")
            self.assertEqual(widgets["btnDrive"].text, "2. Đăng nhập Cloud (không cần)")
            self.assertEqual(widgets["btnPass"].state, "normal")
            self.assertEqual(widgets["btnPass"].text, "3. Đổi mật khẩu Web (.env)")
            self.assertEqual(widgets["btnStart"].state, "normal")
            self.assertEqual(widgets["btnStart"].text, "Bật Web (Local)")
            self.assertEqual(widgets["btnStop"].state, "disabled")
            self.assertEqual(widgets["btnStop"].text, "Tắt Web")
            self.assertEqual(widgets["btnOpenBrowser"].state, "disabled")
            self.assertEqual(widgets["btnUpload"].state, "normal")
            self.assertEqual(widgets["btnUpload"].text, "Nạp vact.db vào local")
            self.assertEqual(widgets["btnAbort"].state, "disabled")
            self.assertNotIn("env-secret-should-not-echo", instance.env_label.text)
            self.assertNotIn("site-secret-value", instance.pass_label.text)

    def test_refresh_ui_cloud_ready_not_ready_running_and_busy(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(Path(tmp) / "cloud-not-ready", mode="dropbox")
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=False):
                instance.refresh_ui()
            widgets = instance.widgets
            self.assertEqual(widgets["btnStart"].state, "disabled")
            self.assertEqual(widgets["btnStart"].text, "Bật Web & Kéo dữ liệu")
            self.assertEqual(widgets["btnUpload"].state, "disabled")
            self.assertEqual(widgets["btnDrive"].state, "normal")
            self.assertEqual(widgets["btnDrive"].text, "2. Đăng nhập Dropbox")

        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(Path(tmp) / "cloud-ready", mode="dropbox")
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                instance.refresh_ui()
            self.assertEqual(instance.widgets["btnStart"].state, "normal")
            self.assertEqual(instance.widgets["btnUpload"].state, "normal")
            self.assertEqual(instance.widgets["btnDrive"].text, "2. Đổi tài khoản / Đăng nhập lại")
            self.assertEqual(instance.widgets["btnStop"].text, "Tắt Web & Lưu lên Cloud")

            instance.server_proc = self._fake_running_proc()
            instance.refresh_ui()
            self.assertEqual(instance.widgets["btnStop"].state, "normal")
            self.assertEqual(instance.widgets["btnOpenBrowser"].state, "normal")
            self.assertEqual(instance.widgets["btnStart"].state, "disabled")
            self.assertEqual(instance.widgets["btnInstall"].state, "disabled")

            instance.server_proc = None
            instance.is_busy = True
            instance.refresh_ui()
            self.assertEqual(instance.widgets["btnAbort"].state, "normal")
            self.assertEqual(instance.widgets["btnStart"].state, "disabled")
            self.assertEqual(instance.widgets["btnOpenBrowser"].state, "disabled")

    def test_set_storage_mode_persists_rejects_invalid_and_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(tmp, mode="dropbox")
            mode_file = instance.paths.storage_mode_file
            self.assertTrue(instance.set_storage_mode("gdrive"))
            self.assertEqual(instance.storage_mode, "gdrive")
            self.assertEqual(load_storage_mode(mode_file), "gdrive")
            self.assertFalse(instance.set_storage_mode("bogus"))
            self.assertEqual(instance.storage_mode, "gdrive")
            self.assertEqual(load_storage_mode(mode_file), "gdrive")
            instance.is_busy = True
            self.assertFalse(instance.set_storage_mode("local"))
            instance.is_busy = False
            instance.server_proc = self._fake_running_proc()
            self.assertFalse(instance.set_storage_mode("local"))
            self.assertEqual(instance.storage_mode, "gdrive")

    def test_password_dialog_validation_cancel_masking_and_launcher_flow(self):
        self.assertTrue(launcher.PasswordDialog.validate_passwords("abc", "12345"))
        self.assertTrue(launcher.PasswordDialog.validate_passwords("abcde", "1234"))
        self.assertIsNone(launcher.PasswordDialog.validate_passwords("abcde", "12345"))
        fake_root = _FakeRoot()
        dialog = launcher.PasswordDialog(fake_root)
        self.assertEqual(dialog.site_entry.kwargs.get("show"), "*")
        self.assertEqual(dialog.admin_entry.kwargs.get("show"), "*")
        dialog.site_entry.text = "abcde"
        dialog.admin_entry.text = "12345"
        self.assertTrue(dialog.accept())
        self.assertEqual(dialog.result, ("abcde", "12345"))
        dialog2 = launcher.PasswordDialog(fake_root)
        dialog2.cancel()
        self.assertIsNone(dialog2.result)

        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, statuses, _p, _u = self._make_launcher(tmp, mode="local", pass_ready=False)
            instance.password_dialog_hook = lambda: None
            instance.start_password_setup()
            self.assertFalse(instance.paths.env_file.exists())
            instance.password_dialog_hook = lambda: ("site-pass", "admin-pass")
            instance.start_password_setup()
            self.assertTrue(instance.paths.env_file.exists())
            self.assertIn("Đã lưu cấu hình bảo mật vào .env.", statuses)

    def test_drive_client_dialog_validation_trim_cancel_and_guide(self):
        self.assertIsNone(launcher.DriveClientDialog.validate_client("", ""))
        self.assertTrue(launcher.DriveClientDialog.validate_client("only-id", ""))
        self.assertTrue(launcher.DriveClientDialog.validate_client("bad id!", "secret-1"))
        self.assertIsNone(launcher.DriveClientDialog.validate_client("id-1.2_3", "secret-1"))

        opened = []
        dialog = launcher.DriveClientDialog(_FakeRoot(), open_url=opened.append)
        dialog.client_id_entry.text = "  id-1  "
        dialog.client_secret_entry.text = "  secret-1  "
        self.assertTrue(dialog.accept())
        self.assertEqual(dialog.result, {"client_id": "id-1", "client_secret": "secret-1"})
        dialog.open_guide()
        self.assertEqual(opened, [launcher.GOOGLE_CLIENT_GUIDE_URL])

        cancelled = launcher.DriveClientDialog(_FakeRoot())
        cancelled.client_id_entry.text = "id-1"
        cancelled.cancel()
        self.assertIsNone(cancelled.result)

    def test_remote_data_dialog_and_show_helpers(self):
        dialog = launcher.RemoteDataDialog(
            _FakeRoot(),
            is_error=True,
            detail="failed token=leak-secret-value",
            remote_path="vactcloud:VACT-Data/vact.db",
            label="Dropbox",
        )
        self.assertNotIn("leak-secret-value", dialog.detail)
        self.assertTrue(dialog.is_error)
        dialog.choose_continue()
        self.assertTrue(dialog.result)
        stopped = launcher.RemoteDataDialog(_FakeRoot(), is_error=False, detail="", remote_path="x")
        stopped.choose_stop()
        self.assertFalse(stopped.result)

        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(tmp)
            seen = {}

            def fake_remote(is_error=False, detail="", **kwargs):
                seen.update(is_error=is_error, detail=detail, kwargs=kwargs)
                return True

            instance.show_drive_data_dialog_hook = fake_remote
            self.assertTrue(instance.show_drive_data_dialog(is_error=True, detail="token=leak-secret"))
            self.assertTrue(seen["is_error"])
            self.assertNotIn("leak-secret", seen["detail"])

            messages = []
            instance.show_message_hook = lambda message, title=None: messages.append((message, title))
            instance.show_message("hello token=leak-secret", title="T")
            self.assertNotIn("leak-secret", messages[-1][0])

            instance.ask_yes_no_hook = lambda message, title=None: True
            self.assertTrue(instance.ask_yes_no("continue?"))
            instance.ask_open_file_hook = lambda title="", initial_dir=None, filetypes=None: "/some/vact.db"
            self.assertEqual(instance.ask_open_file(initial_dir=Path(tmp)), "/some/vact.db")

    def test_start_web_local_ready_spawns_and_opens_browser(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, statuses, progresses, _u = self._make_launcher(tmp, mode="local")
            proc = self._fake_running_proc()
            with unittest.mock.patch.object(launcher, "test_drive_data_present", side_effect=AssertionError("local must not check cloud")) as drive_data:
                with unittest.mock.patch.object(launcher, "pull_cloud_db", side_effect=AssertionError("local must not pull")) as pull:
                    with unittest.mock.patch.object(launcher, "spawn_server", return_value=proc) as spawn:
                        with unittest.mock.patch.object(launcher, "wait_server_ready", return_value="ready") as wait:
                            with unittest.mock.patch.object(launcher, "open_browser") as opened:
                                with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "Chưa có kết nối LAN")):
                                    self.assertTrue(instance.start_web())
            drive_data.assert_not_called()
            pull.assert_not_called()
            spawn.assert_called_once_with(instance.paths.python_exe, instance.paths.web_dir, instance.paths.log_file, extra_secrets=[])
            self.assertEqual(wait.call_args.kwargs["timeout_seconds"], 60)
            self.assertIs(wait.call_args.kwargs["cancel_event"], instance.cancel_requested)
            self.assertIs(wait.call_args.kwargs["server_proc"], proc)
            opened.assert_called_once_with(launcher.LOCAL_URL)
            self.assertIn(100, progresses)
            self.assertIs(instance.server_proc, proc)
            self.assertFalse(instance._server_starting)
            self.assertTrue(any("đang chạy (Local)" in message for message in statuses))

    def test_start_web_cloud_not_ready_yes_local_and_no_cancels(self):
        for answer, expected in ((True, True), (False, False)):
            with self.subTest(answer=answer):
                with tempfile.TemporaryDirectory() as tmp:
                    instance, _root, statuses, _p, _u = self._make_launcher(Path(tmp) / ("yes" if answer else "no"), mode="dropbox")
                    prompts = []
                    instance.ask_yes_no_hook = lambda message, title=None: prompts.append(message) or answer
                    proc = self._fake_running_proc()
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=False):
                        with unittest.mock.patch.object(launcher, "test_drive_data_present", side_effect=AssertionError("must not check when not ready")) as drive_data:
                            with unittest.mock.patch.object(launcher, "spawn_server", return_value=proc) as spawn:
                                with unittest.mock.patch.object(launcher, "wait_server_ready", return_value="ready"):
                                    with unittest.mock.patch.object(launcher, "open_browser") as opened:
                                        with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "x")):
                                            self.assertIs(instance.start_web(), expected)
                    self.assertEqual(instance.storage_mode, "dropbox")
                    self.assertTrue(prompts)
                    self.assertNotIn("qwerty", "\n".join(prompts))
                    drive_data.assert_not_called()
                    if answer:
                        spawn.assert_called_once()
                        opened.assert_called_once()
                    else:
                        spawn.assert_not_called()
                        opened.assert_not_called()
                        self.assertTrue(any("Đã hủy khởi động" in message for message in statuses))

    def test_start_web_cloud_absent_and_error_dialogs(self):
        remote_db = launcher.cloud_remote_path("vact.db", "dropbox")
        scenarios = [
            (launcher.RemoteFileStatus(False, False, 4, "not found", remote_db), False),
            (launcher.RemoteFileStatus(False, False, 4, "not found", remote_db), True),
            (launcher.RemoteFileStatus(False, True, 1, "token=leak-secret", remote_db), True),
        ]
        for index, (remote, answer) in enumerate(scenarios):
            with self.subTest(index=index):
                with tempfile.TemporaryDirectory() as tmp:
                    instance, _root, _s, _p, _u = self._make_launcher(Path(tmp) / str(index), mode="dropbox")
                    seen = {}

                    def fake_dialog(is_error=False, detail="", **kwargs):
                        seen.update(is_error=is_error, detail=detail, kwargs=kwargs)
                        return answer

                    instance.show_drive_data_dialog_hook = fake_dialog
                    proc = self._fake_running_proc()
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                        with unittest.mock.patch.object(launcher, "test_drive_data_present", return_value=remote) as drive_data:
                            with unittest.mock.patch.object(launcher, "pull_cloud_db", side_effect=AssertionError("no pull when absent")) as pull:
                                with unittest.mock.patch.object(launcher, "spawn_server", return_value=proc) as spawn:
                                    with unittest.mock.patch.object(launcher, "wait_server_ready", return_value="ready"):
                                        with unittest.mock.patch.object(launcher, "open_browser"):
                                            with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "x")):
                                                self.assertIs(instance.start_web(), answer)
                    drive_data.assert_called_once()
                    pull.assert_not_called()
                    self.assertIs(seen["is_error"], remote.is_error)
                    self.assertNotIn("leak-secret", seen["detail"])
                    if answer:
                        spawn.assert_called_once()
                    else:
                        spawn.assert_not_called()

    def test_start_web_cloud_exists_pull_sources_failure_and_cancel(self):
        primary = launcher.cloud_remote_path("vact.db", "dropbox")
        legacy = "vactcloud:vact.db"
        scenarios = [
            ("primary-ok", launcher.RemoteFileStatus(True, False, 0, "", primary), True, True),
            ("legacy-ok", launcher.RemoteFileStatus(True, False, 0, "old", legacy), True, True),
            ("pull-failed", launcher.RemoteFileStatus(True, False, 0, "", primary), False, True),
        ]
        for name, remote, pull_result, expected in scenarios:
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as tmp:
                    instance, _root, statuses, _p, _u = self._make_launcher(Path(tmp) / name, mode="dropbox")
                    order = []
                    captured = {}

                    def fake_pull(db_file, remote_source, remote_db, run_rclone, cancel_event=None, status=None):
                        order.append("pull")
                        captured.update(db_file=db_file, source=remote_source, remote_db=remote_db, cancel_event=cancel_event, status=status)
                        self.assertEqual(run_rclone(["copyto", remote_source, "dest"]), 0)
                        return pull_result

                    proc = self._fake_running_proc()
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                        with unittest.mock.patch.object(launcher, "test_drive_data_present", return_value=remote):
                            dialog_calls = []
                            instance.show_drive_data_dialog_hook = lambda **kwargs: dialog_calls.append(kwargs) or True
                            with unittest.mock.patch.object(launcher, "pull_cloud_db", side_effect=fake_pull):
                                with unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=0) as sync:
                                    with unittest.mock.patch.object(launcher, "spawn_server", side_effect=lambda *a, **k: order.append("spawn") or proc):
                                        with unittest.mock.patch.object(launcher, "wait_server_ready", return_value="ready"):
                                            with unittest.mock.patch.object(launcher, "open_browser"):
                                                with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "x")):
                                                    self.assertIs(instance.start_web(), expected)
                    self.assertEqual(dialog_calls, [])
                    self.assertEqual(captured["db_file"], instance.db_file)
                    self.assertEqual(captured["source"], remote.path)
                    self.assertEqual(captured["remote_db"], primary)
                    self.assertIs(captured["cancel_event"], instance.cancel_requested)
                    self.assertEqual(order, ["pull", "spawn"])
                    sync.assert_called_once_with(instance.rclone_exe, instance.rclone_conf, instance.workdir, ["copyto", remote.path, "dest"], cancel_event=instance.cancel_requested)
                    rendered = "\n".join(statuses)
                    if remote.path == legacy:
                        self.assertIn(legacy, rendered)
                    if not pull_result:
                        self.assertIn("vẫn tiếp tục khởi động", rendered)

        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(Path(tmp) / "cancel-pull", mode="dropbox")

            def cancelling_pull(*args, **kwargs):
                instance.cancel_requested.set()
                raise OperationCancelled()

            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                with unittest.mock.patch.object(launcher, "test_drive_data_present", return_value=launcher.RemoteFileStatus(True, False, 0, "", primary)):
                    with unittest.mock.patch.object(launcher, "pull_cloud_db", side_effect=cancelling_pull):
                        with unittest.mock.patch.object(launcher, "spawn_server", side_effect=AssertionError("no spawn after cancel")) as spawn:
                            with unittest.mock.patch.object(launcher, "open_browser") as opened:
                                self.assertFalse(instance.start_web())
            spawn.assert_not_called()
            opened.assert_not_called()

    def test_start_web_cancel_exited_and_timeout_after_spawn(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(Path(tmp) / "cancel", mode="local")
            instance.cancel_requested.set()
            with unittest.mock.patch.object(launcher, "spawn_server", side_effect=AssertionError("no spawn when cancelled")) as spawn:
                self.assertFalse(instance.start_web())
            spawn.assert_not_called()

        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(Path(tmp) / "cancelled-wait", mode="local")
            proc = self._fake_running_proc()

            def cancelling_wait(**kwargs):
                instance.cancel_requested.set()
                return "cancelled"

            with unittest.mock.patch.object(launcher, "spawn_server", return_value=proc):
                with unittest.mock.patch.object(launcher, "wait_server_ready", side_effect=cancelling_wait):
                    with unittest.mock.patch.object(launcher, "_kill_process_tree") as kill_tree:
                        with unittest.mock.patch.object(launcher, "show_server_failure") as failure:
                            with unittest.mock.patch.object(launcher, "open_browser") as opened:
                                self.assertFalse(instance.start_web())
            kill_tree.assert_called_once_with(proc)
            failure.assert_not_called()
            opened.assert_not_called()
            self.assertIsNone(instance.server_proc)

        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, _p, _u = self._make_launcher(Path(tmp) / "exited", mode="local")
            proc = self._fake_running_proc(poll_value=7)
            messages = []
            instance.show_message_hook = lambda message, title=None: messages.append(message)
            with unittest.mock.patch.object(launcher, "spawn_server", return_value=proc):
                with unittest.mock.patch.object(launcher, "wait_server_ready", return_value="exited"):
                    with unittest.mock.patch.object(launcher, "show_server_failure") as failure:
                        with unittest.mock.patch.object(launcher, "open_browser") as opened:
                            self.assertFalse(instance.start_web())
            failure.assert_called_once()
            self.assertEqual(failure.call_args.args[0], 7)
            opened.assert_not_called()
            self.assertIsNone(instance.server_proc)

        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, statuses, _p, _u = self._make_launcher(Path(tmp) / "timeout", mode="local")
            proc = self._fake_running_proc()
            messages = []
            instance.show_message_hook = lambda message, title=None: messages.append(message)
            with unittest.mock.patch.object(launcher, "spawn_server", return_value=proc):
                with unittest.mock.patch.object(launcher, "wait_server_ready", return_value="timeout"):
                    with unittest.mock.patch.object(launcher, "open_browser") as opened:
                        self.assertFalse(instance.start_web())
            opened.assert_not_called()
            self.assertIs(instance.server_proc, proc)
            self.assertTrue(messages)
            self.assertTrue(any("60 giây" in message for message in statuses))

    def test_push_db_to_drive_local_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            instance, _root, statuses, _p, _u = self._make_launcher(base / "app", mode="local")
            docs = base / "Documents"
            docs.mkdir()
            source = docs / "chosen.db"
            source.write_bytes(b"chosen-db")
            dest = instance.db_file
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"old-db")
            prompts = []
            instance.ask_open_file_hook = lambda title="", initial_dir=None, filetypes=None: prompts.append((title, initial_dir)) or str(source)
            instance.ask_yes_no_hook = lambda message, title=None: True
            messages = []
            instance.show_message_hook = lambda message, title=None: messages.append(message)
            self.assertTrue(instance.push_db_to_drive())
            self.assertEqual(dest.read_bytes(), b"chosen-db")
            self.assertFalse(Path(str(dest) + ".prev").exists())
            self.assertTrue(prompts)
            self.assertEqual(prompts[0][1], Path.home() / "Documents")
            self.assertTrue(messages)

            instance.ask_open_file_hook = lambda **kwargs: str(dest)
            messages.clear()
            with unittest.mock.patch.object(launcher.shutil, "copy2") as copy2:
                self.assertFalse(instance.push_db_to_drive())
            copy2.assert_not_called()
            self.assertTrue(any("đúng thư mục" in message for message in messages))

            instance.ask_yes_no_hook = lambda message, title=None: False
            instance.ask_open_file_hook = lambda **kwargs: str(source)
            self.assertFalse(instance.push_db_to_drive())
            self.assertEqual(dest.read_bytes(), b"chosen-db")

            def cancelling_open(**kwargs):
                instance.cancel_requested.set()
                return str(source)

            instance.ask_open_file_hook = cancelling_open
            instance.ask_yes_no_hook = lambda message, title=None: True
            source.write_bytes(b"newer-db")
            with unittest.mock.patch.object(launcher.shutil, "copy2") as copy2:
                self.assertFalse(instance.push_db_to_drive())
            copy2.assert_not_called()
            self.assertEqual(dest.read_bytes(), b"chosen-db")
            self.assertTrue(any("Đã ngắt" in message for message in statuses))

    def test_push_db_to_drive_cloud_upload_verify_errors_and_cancel(self):
        remote_db = launcher.cloud_remote_path("vact.db", "dropbox")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            instance, _root, statuses, _p, _u = self._make_launcher(base / "app", mode="dropbox")
            source = instance.paths.web_dir / "manual.db"
            source.write_bytes(b"manual-db")
            instance.ask_open_file_hook = lambda title="", initial_dir=None, filetypes=None: str(source)
            instance.ask_yes_no_hook = lambda message, title=None: True
            messages = []
            instance.show_message_hook = lambda message, title=None: messages.append(message)
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                with unittest.mock.patch.object(launcher, "run_rclone_capture", return_value=launcher.ProcessResult(0, "", "")) as capture:
                    with unittest.mock.patch.object(launcher, "test_remote_file_present", return_value=launcher.RemoteFileStatus(True, False, 0, "", remote_db)) as verify:
                        self.assertTrue(instance.push_db_to_drive())
            capture.assert_called_once_with(instance.rclone_exe, instance.rclone_conf, instance.workdir, ["copyto", str(source), remote_db], cancel_event=instance.cancel_requested)
            verify.assert_called_once_with(instance.rclone_exe, instance.rclone_conf, instance.workdir, remote_db, cancel_event=instance.cancel_requested)
            self.assertFalse(Path(str(instance.db_file) + ".prev").exists())

            leak_detail = "token=leak-secret-value " + ("x" * 900)
            messages.clear()
            statuses.clear()
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                with unittest.mock.patch.object(launcher, "run_rclone_capture", return_value=launcher.ProcessResult(3, "", leak_detail)):
                    with unittest.mock.patch.object(launcher, "test_remote_file_present") as verify:
                        self.assertFalse(instance.push_db_to_drive())
            verify.assert_not_called()
            rendered = "\n".join(statuses + messages)
            self.assertNotIn("leak-secret-value", rendered)
            self.assertLessEqual(max(len(message) for message in messages), 900)

            messages.clear()
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                with unittest.mock.patch.object(launcher, "run_rclone_capture", return_value=launcher.ProcessResult(0, "", "")):
                    with unittest.mock.patch.object(launcher, "test_remote_file_present", return_value=launcher.RemoteFileStatus(False, True, 1, "verify detail", remote_db)):
                        self.assertFalse(instance.push_db_to_drive())
            self.assertTrue(any("chưa xác minh" in message for message in messages))

            opened = []
            instance.ask_open_file_hook = lambda **kwargs: opened.append(True) or str(source)
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=False):
                self.assertFalse(instance.push_db_to_drive())
            self.assertEqual(opened, [])

    def test_start_install_downloads_installs_progress_and_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, _s, progresses, _u = self._make_launcher(Path(tmp) / "app")
            calls = []
            installed = {}

            def fake_download(url, dest, cancel_event=None, progress_cb=None, progress_base=0, progress_span=100):
                calls.append((url, Path(dest)))
                if progress_cb is not None:
                    progress_cb(100)
                Path(dest).write_bytes(b"zip")
                return None

            def fake_install(repo_zip, rclone_zip, app_root, launcher_dir, cancel_event=None, progress=None, status=None):
                installed.update(repo=Path(repo_zip), rclone=Path(rclone_zip), app_root=Path(app_root), launcher_dir=Path(launcher_dir), cancel_event=cancel_event)
                self.assertTrue(Path(repo_zip).exists())
                self.assertTrue(Path(rclone_zip).exists())
                if progress is not None:
                    progress(100)
                if status is not None:
                    status("installed")

            with unittest.mock.patch.object(launcher, "download_file", side_effect=fake_download):
                with unittest.mock.patch.object(launcher, "rclone_download_url", return_value="https://example/rclone.zip"):
                    with unittest.mock.patch.object(launcher, "install_from_downloaded", side_effect=fake_install):
                        self.assertTrue(instance.start_install())
            self.assertEqual(calls[0][0], launcher.REPO_ZIP_URL)
            self.assertEqual(calls[1][0], "https://example/rclone.zip")
            self.assertIn(70, progresses)
            self.assertIn(90, progresses)
            self.assertEqual(installed["app_root"], instance.app_root)
            self.assertIs(installed["cancel_event"], instance.cancel_requested)
            self.assertFalse(installed["repo"].exists())

            instance.cancel_requested.clear()

            def cancelling_download(*args, **kwargs):
                instance.cancel_requested.set()
                raise OperationCancelled()

            with unittest.mock.patch.object(launcher, "download_file", side_effect=cancelling_download):
                with unittest.mock.patch.object(launcher, "install_from_downloaded") as install:
                    self.assertFalse(instance.start_install())
            install.assert_not_called()

    def test_start_cloud_login_wrapper_mode_callback_google_cancel_and_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, statuses, _p, _u = self._make_launcher(Path(tmp) / "app", mode="onedrive")
            captured = {}
            oauth_proc = self._fake_running_proc()

            def fake_login(mode, rclone_exe, rclone_conf, workdir, oauth_client_file, **kwargs):
                captured.update(mode=mode, kwargs=kwargs)
                kwargs["process_callback"](oauth_proc)
                captured["during"] = instance.oauth_proc
                kwargs["process_callback"](None)

            with unittest.mock.patch.object(launcher, "start_cloud_login", side_effect=fake_login) as login:
                self.assertTrue(instance.start_cloud_login())
            login.assert_called_once()
            self.assertEqual(captured["mode"], "onedrive")
            self.assertIs(captured["during"], oauth_proc)
            self.assertIsNone(instance.oauth_proc)
            self.assertIsNone(instance.oauth_mode)
            self.assertIs(captured["kwargs"]["cancel_event"], instance.cancel_requested)

            with unittest.mock.patch.object(launcher, "start_cloud_login", side_effect=fake_login):
                self.assertFalse(instance.start_cloud_login("local"))
            self.assertTrue(any("Hãy chọn Dropbox" in message for message in statuses))

            instance.drive_client_dialog_hook = None
            self.assertIsNone(instance.show_drive_client_dialog())
            instance.drive_client_dialog_hook = lambda: {"client_id": "id-1", "client_secret": "secret-1"}
            self.assertEqual(instance.show_drive_client_dialog()["client_id"], "id-1")

    def test_stop_current_operation_kills_oauth_active_but_not_ready_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, _root, statuses, progresses, _u = self._make_launcher(tmp)
            self.assertFalse(instance.stop_current_operation())
            oauth = self._fake_running_proc()
            active = self._fake_running_proc()
            server = self._fake_running_proc()
            instance.oauth_proc = oauth
            instance.oauth_mode = "dropbox"
            instance.active_proc = active
            instance.server_proc = server
            instance.is_busy = True
            with unittest.mock.patch.object(launcher, "_kill_process_tree") as kill_tree:
                self.assertTrue(instance.stop_current_operation())
            self.assertEqual({call.args[0] for call in kill_tree.call_args_list}, {oauth, active})
            self.assertIsNone(instance.oauth_proc)
            self.assertIsNone(instance.active_proc)
            self.assertIsNone(instance.oauth_mode)
            self.assertIs(instance.server_proc, server)
            self.assertTrue(instance.cancel_requested.is_set())
            self.assertFalse(instance.is_busy)
            self.assertEqual(progresses[-1], 0)
            self.assertIn("Đã ngắt quá trình.", statuses)

            instance.cancel_requested.clear()
            instance.is_busy = True
            instance._server_starting = True
            with unittest.mock.patch.object(launcher, "_kill_process_tree") as kill_tree:
                self.assertTrue(instance.stop_current_operation())
            kill_tree.assert_called_once_with(server)
            self.assertIsNone(instance.server_proc)

    def test_on_close_pushes_running_server_is_idempotent_and_no_server_no_push(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, root, _s, _p, _u = self._make_launcher(Path(tmp) / "running", mode="dropbox")
            proc = self._fake_running_proc()
            instance.server_proc = proc
            instance.db_file.parent.mkdir(parents=True, exist_ok=True)
            instance.db_file.write_bytes(b"sqlite")
            instance.cancel_requested.set()
            with unittest.mock.patch.object(launcher, "terminate_process_tree") as kill:
                with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                    with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True) as checkpoint:
                        with unittest.mock.patch.object(launcher, "wal_left", return_value=False):
                            with unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=0) as upload:
                                with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "x")):
                                    instance.on_close()
                                    instance.on_close()
            kill.assert_called_once_with(proc)
            checkpoint.assert_called_once_with(instance.db_file)
            upload.assert_called_once()
            self.assertEqual(root.destroy_calls, 1)
            self.assertTrue(instance.shutdown_requested)

        with tempfile.TemporaryDirectory() as tmp:
            instance, root, _s, _p, _u = self._make_launcher(Path(tmp) / "no-server", mode="dropbox")
            with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                with unittest.mock.patch.object(launcher, "run_rclone_sync") as upload:
                    instance.on_close()
            upload.assert_not_called()
            self.assertEqual(root.destroy_calls, 1)

    def test_on_close_busy_cancelled_other_op_still_pushes_but_cancelled_startup_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, root, _s, _p, _u = self._make_launcher(Path(tmp) / "busy-other", mode="dropbox")
            server = self._fake_running_proc()
            oauth = self._fake_running_proc()
            instance.server_proc = server
            instance.oauth_proc = oauth
            instance.is_busy = True
            instance.db_file.parent.mkdir(parents=True, exist_ok=True)
            instance.db_file.write_bytes(b"sqlite")
            with unittest.mock.patch.object(launcher, "_kill_process_tree") as kill_tree:
                with unittest.mock.patch.object(launcher, "terminate_process_tree") as kill_server:
                    with unittest.mock.patch.object(launcher, "test_drive_ready", return_value=True):
                        with unittest.mock.patch.object(launcher, "sqlite_checkpoint", return_value=True):
                            with unittest.mock.patch.object(launcher, "wal_left", return_value=False):
                                with unittest.mock.patch.object(launcher, "run_rclone_sync", return_value=0) as upload:
                                    with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "x")):
                                        instance.on_close()
            kill_tree.assert_called_with(oauth)
            kill_server.assert_called_once_with(server)
            upload.assert_called_once()
            self.assertEqual(root.destroy_calls, 1)

        with tempfile.TemporaryDirectory() as tmp:
            instance, root, _s, _p, _u = self._make_launcher(Path(tmp) / "starting", mode="dropbox")
            server = self._fake_running_proc()
            instance.server_proc = server
            instance.is_busy = True
            instance._server_starting = True
            instance.db_file.parent.mkdir(parents=True, exist_ok=True)
            instance.db_file.write_bytes(b"sqlite")
            with unittest.mock.patch.object(launcher, "_kill_process_tree") as kill_tree:
                with unittest.mock.patch.object(launcher, "terminate_process_tree") as kill_server:
                    with unittest.mock.patch.object(launcher, "run_rclone_sync") as upload:
                        instance.on_close()
            kill_tree.assert_called_once_with(server)
            kill_server.assert_not_called()
            upload.assert_not_called()
            self.assertEqual(root.destroy_calls, 1)

    def test_build_ui_labels_bindings_and_main_with_fake_tk(self):
        with tempfile.TemporaryDirectory() as tmp:
            instance, root, _s, _p, _u = self._make_launcher(tmp)
            texts = [widget.text for widget in root.created]
            self.assertEqual(root.title_text, "V-ACT Portable Launcher")
            for expected in (
                "V-ACT Web",
                "Máy chủ web & đồng bộ dữ liệu Cloud",
                "PORTABLE",
                "Thiết lập lần đầu",
                "Môi trường",
                "Nơi lưu dữ liệu",
                "Mật khẩu Web",
                "LOCAL",
                "LAN",
                "Local",
                "Dropbox",
                "OneDrive",
                "Google Drive",
                "Ngắt (Esc)",
            ):
                self.assertIn(expected, texts)
            self.assertEqual(root.bindings["<Escape>"](), None)
            self.assertFalse(instance.cancel_requested.is_set())

            fake_root = _FakeRoot()
            with unittest.mock.patch.object(launcher.tk, "Tk", return_value=fake_root):
                with unittest.mock.patch.object(launcher, "update_address_display", return_value=(launcher.LOCAL_URL, "Chưa có kết nối LAN")):
                    launcher.main()
            self.assertEqual(fake_root.title_text, "V-ACT Portable Launcher")
            self.assertIn("WM_DELETE_WINDOW", fake_root.protocol_callbacks)
            self.assertTrue(fake_root.created)


class DocumentationTests(unittest.TestCase):
    """README.md must document the Linux launcher completely and safely."""

    @classmethod
    def _readme(cls) -> str:
        with open("README.md", encoding="utf-8") as fh:
            return fh.read()

    def test_readme_documents_linux_launcher(self):
        readme = self._readme()
        required = (
            "VACT_Launcher_Linux.sh",
            "./VACT_Launcher_Linux.sh",
            "Linux amd64",
            "Linux arm64",
            "amd64 + arm64",
            "1. Tải Python, Web & Rclone",
            "không cần cài đặt Python",
            "không cần cài Python",
            "python3-tk",
            "xdg-open",
            "curl",
            "wget",
            "Rclone",
            "VACT-Portable",
            "Local",
            "Dropbox",
            "OneDrive",
            "Google Drive",
            "VACT-Data/vact.db",
            "Tắt Web & Lưu lên Cloud",
            ".prev",
            ".pull",
            "WAL",
            "Ngắt (Esc)",
            ".desktop",
            "DATABASE_URL",
            "sudo",
            "python-3.14.10-embed-amd64",
            "Windows",
        )
        for token in required:
            with self.subTest(token=token):
                self.assertIn(token, readme, f"README.md thiếu nội dung: {token!r}")

    def test_readme_linux_uses_embedded_python_not_windows_package(self):
        readme = self._readme()
        # Embedded portable Python 3.12 for Linux is provided by the single download button.
        self.assertIn("python3.12", readme)
        self.assertIn("3.12", readme)
        self.assertIn("VACT-Portable", readme)
        # The Linux section explicitly states the Windows embedded package is not reused on Linux.
        self.assertIn("không được dùng trên Linux", readme)

    def test_gitignore_ignores_linux_generated_artifacts(self):
        with open(".gitignore", encoding="utf-8") as fh:
            gitignore = fh.read()
        for artifact in ("VACT-Portable/", "oauth_client.json", "rclone.conf", "*.desktop"):
            with self.subTest(artifact=artifact):
                self.assertIn(artifact, gitignore)


def _value_for(env_text, key):
    match = re.search(rf"(?m)^{re.escape(key)}=(.*)$", env_text)
    if match is None:
        raise AssertionError("missing generated environment key")
    return match.group(1)


if __name__ == "__main__":
    unittest.main()
