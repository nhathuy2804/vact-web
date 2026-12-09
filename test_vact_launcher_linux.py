import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

from dotenv import dotenv_values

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
