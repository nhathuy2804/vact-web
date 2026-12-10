import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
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
        self.assertIsNone(main())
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


def _value_for(env_text, key):
    match = re.search(rf"(?m)^{re.escape(key)}=(.*)$", env_text)
    if match is None:
        raise AssertionError("missing generated environment key")
    return match.group(1)


if __name__ == "__main__":
    unittest.main()
