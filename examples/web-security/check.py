"""Run web checks against a disposable SQLite fixture."""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

DOCUMENTS = ((1, "alice", "Owner draft"), (2, "bob", "Other draft"))
SESSIONS = (
    ("owner-session", "alice", 1),
    ("other-session", "bob", 1),
    ("revoked-session", "alice", 0),
)


def require(condition: bool, check_id: str) -> None:
    if not condition:
        raise ValueError(f"{check_id} failed")


def create_fixture(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE documents (
            id INTEGER PRIMARY KEY, owner TEXT NOT NULL, body TEXT NOT NULL
        );
        CREATE TABLE sessions (
            token TEXT PRIMARY KEY, account TEXT NOT NULL, active INTEGER NOT NULL
        );
        CREATE TABLE ledger (
            operation TEXT PRIMARY KEY, amount_cents INTEGER NOT NULL
        );
    """)
    with db:
        db.executemany("INSERT INTO documents VALUES (?, ?, ?)", DOCUMENTS)
        db.executemany("INSERT INTO sessions VALUES (?, ?, ?)", SESSIONS)


def authenticate(db: sqlite3.Connection, token: str | None) -> str | None:
    row = db.execute(
        "SELECT account FROM sessions WHERE token = ? AND active = 1", (token,)
    ).fetchone()
    return None if row is None else row[0]


def request(
    db: sqlite3.Connection, token: str | None, method: str, document: int, body: str = ""
) -> tuple[int, str | None]:
    account = authenticate(db, token)
    if account is None:
        return 401, None
    if method == "GET":
        row = db.execute(
            "SELECT body FROM documents WHERE id = ? AND owner = ?", (document, account)
        ).fetchone()
        return (404, None) if row is None else (200, row[0])
    if method == "PATCH":
        with db:
            count = db.execute(
                "UPDATE documents SET body = ? WHERE id = ? AND owner = ?",
                (body, document, account),
            ).rowcount
        return (204, None) if count == 1 else (404, None)
    return 405, None


def documents(db: sqlite3.Connection) -> tuple:
    return tuple(db.execute("SELECT id, owner, body FROM documents ORDER BY id"))


def permissions(db: sqlite3.Connection) -> dict[str, bool]:
    require(request(db, "owner-session", "GET", 1) == (200, "Owner draft"), "owner")
    require(request(db, "owner-session", "PATCH", 1, "Revised draft") == (204, None), "owner")
    stored = ((1, "alice", "Revised draft"), DOCUMENTS[1])
    require(documents(db) == stored, "write")
    for check_id, token, status in (
        ("other", "other-session", 404),
        ("anonymous", None, 401),
        ("revoked", "revoked-session", 401),
    ):
        require(request(db, token, "GET", 1) == (status, None), check_id)
        require(documents(db) == stored, "write")
        require(request(db, token, "PATCH", 1, "Unexpected edit") == (status, None), check_id)
        require(documents(db) == stored, "write")
    return dict.fromkeys(("owner", "other", "anonymous", "revoked", "write"), True)


def check_recovery(path: Path, check_id: str) -> None:
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as recovered:
        require(recovered.execute("PRAGMA integrity_check").fetchone() == ("ok",), check_id)
        require(documents(recovered) == DOCUMENTS, check_id)
        sessions = tuple(recovered.execute("SELECT token, account, active FROM sessions ORDER BY token"))
        require(sessions == tuple(sorted(SESSIONS)), check_id)


def restore(backup: Path, target: Path) -> None:
    with (
        closing(sqlite3.connect(f"{backup.as_uri()}?mode=ro", uri=True)) as source,
        closing(sqlite3.connect(target)) as restored,
    ):
        source.backup(restored)


def post_payment(db: sqlite3.Connection, operation: str, amount_cents: int) -> int:
    with db:
        db.execute(
            "INSERT INTO ledger VALUES (?, ?) ON CONFLICT(operation) DO NOTHING",
            (operation, amount_cents),
        )
        (stored_amount,) = db.execute(
            "SELECT amount_cents FROM ledger WHERE operation = ?", (operation,)
        ).fetchone()
        require(stored_amount == amount_cents, "payment amount")
    return stored_amount


def readiness(db: sqlite3.Connection, scratch: Path) -> dict[str, bool]:
    require(
        authenticate(db, "owner-session") == "alice"
        and authenticate(db, "other-session") == "bob"
        and authenticate(db, "revoked-session") is None
        and authenticate(db, "unknown-session") is None,
        "auth",
    )
    require(
        request(db, "other-session", "GET", 2) == (200, "Other draft")
        and request(db, "other-session", "GET", 999) == (404, None)
        and request(db, "other-session", "DELETE", 2) == (405, None),
        "api",
    )
    backup = scratch / "backup.sqlite"
    with closing(sqlite3.connect(backup)) as target:
        db.backup(target)
    check_recovery(backup, "backup")
    with db:
        db.execute("DELETE FROM documents")
    require(not documents(db), "restore source documents")
    target_path = scratch / "restored.sqlite"
    restore(backup, target_path)
    check_recovery(target_path, "restore")

    operation = "sample-order"
    require(post_payment(db, operation, 1250) == 1250, "payments")
    with closing(sqlite3.connect(scratch / "fixture.sqlite")) as retry_db:
        require(post_payment(retry_db, operation, 1250) == 1250, "payments")
        require(tuple(retry_db.execute("SELECT * FROM ledger")) == ((operation, 1250),), "payments")
    return dict.fromkeys(("auth", "api", "backup", "restore", "payments"), True)


def run_group(group: str) -> dict[str, bool]:
    with TemporaryDirectory(prefix="agent-plus-web-example-") as temp:
        scratch = Path(temp).resolve()
        with closing(sqlite3.connect(scratch / "fixture.sqlite")) as db:
            create_fixture(db)
            return permissions(db) if group == "permissions" else readiness(db, scratch)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=("permissions", "readiness", "permissions-readiness"))
    args = parser.parse_args()
    try:
        if args.check == "permissions-readiness":
            result = run_group("permissions") | run_group("readiness")
        else:
            result = run_group(args.check)
    except (ValueError, sqlite3.Error, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
