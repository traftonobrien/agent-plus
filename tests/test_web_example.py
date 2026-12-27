"""Exercise the disposable fixture and verify that broken behavior fails."""

import importlib.util
import json
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "web-security"
SPEC = importlib.util.spec_from_file_location("web_example", EXAMPLE / "check.py")
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Cannot load the web example")
web = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(web)


class WebExampleTests(unittest.TestCase):
    def test_cli_reports_only_passed_check_ids(self):
        for mode, expected in (
            ("permissions", ("owner", "other", "anonymous", "revoked", "write")),
            ("readiness", ("auth", "api", "backup", "restore", "payments")),
        ):
            with self.subTest(mode=mode):
                result = subprocess.run(
                    [sys.executable, "-I", "-B", "check.py", mode],
                    cwd=EXAMPLE,
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                passed = json.loads(result.stdout)
                self.assertEqual(set(passed), set(expected))
                self.assertTrue(all(value is True for value in passed.values()))
                self.assertEqual(result.stderr, "")

    def test_permissions_detect_wrong_account_grant(self):
        with closing(sqlite3.connect(":memory:")) as db:
            web.create_fixture(db)
            with db:
                db.execute("UPDATE sessions SET account = 'alice' WHERE token = 'other-session'")
            with self.assertRaisesRegex(ValueError, "^other failed$"):
                web.permissions(db)

    def test_permissions_detect_disallowed_change_behind_denial(self):
        def change_behind_denial(db, token, method, document, body=""):
            status = original_request(db, token, method, document, body)
            if token == "other-session" and method == "PATCH":
                with db:
                    db.execute("UPDATE documents SET body = ? WHERE id = ?", (body, document))
            return status

        original_request = web.request
        with closing(sqlite3.connect(":memory:")) as db:
            web.create_fixture(db)
            with (
                patch.object(web, "request", side_effect=change_behind_denial),
                self.assertRaisesRegex(ValueError, "^write failed$"),
            ):
                web.permissions(db)

    def test_readiness_detects_restore_missing_fixture_rows(self):
        def restore_without_documents(backup, target):
            original_restore(backup, target)
            with closing(sqlite3.connect(target)) as restored, restored:
                restored.execute("DELETE FROM documents")

        original_restore = web.restore
        with TemporaryDirectory() as temp:
            scratch = Path(temp).resolve()
            with closing(sqlite3.connect(scratch / "fixture.sqlite")) as db:
                web.create_fixture(db)
                with (
                    patch.object(web, "restore", side_effect=restore_without_documents),
                    self.assertRaisesRegex(ValueError, "^restore failed$"),
                ):
                    web.readiness(db, scratch)

    def test_readiness_requires_source_documents_to_be_deleted_before_restore(self):
        with TemporaryDirectory() as temp:
            scratch = Path(temp).resolve()
            with closing(sqlite3.connect(scratch / "fixture.sqlite")) as db:
                web.create_fixture(db)
                db.execute(
                    "CREATE TRIGGER keep_documents BEFORE DELETE ON documents "
                    "BEGIN SELECT RAISE(IGNORE); END"
                )
                with (
                    patch.object(web, "restore", wraps=web.restore) as restore,
                    self.assertRaisesRegex(ValueError, "^restore source documents failed$"),
                ):
                    web.readiness(db, scratch)
                restore.assert_not_called()
