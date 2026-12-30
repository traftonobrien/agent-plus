# Web security example

Run these checks with Python 3 from this directory.

```sh
python3 -I -B check.py permissions
python3 -I -B check.py readiness
python3 -I -B check.py permissions-readiness
```

`permissions` checks whether an owner can read and edit a document and whether a
different signed-in account, a signed-out caller, and a revoked session are
denied. It queries SQLite after the requests to confirm which edits persisted.

`readiness` checks session lookup, request responses, a SQLite backup and
restore after deleting the original rows, and a repeated fictional payment
request. The retry uses a separate database connection and must leave exactly
one ledger entry.

Each command prints one JSON object with the passed check IDs on success. If a
check fails, the command exits with an error and prints a diagnostic to standard
error. Each run creates and removes its own temporary database files.

The combined command returns both sets of observations in one process. It gives each
group a separate database. It demonstrates the output contract. For a project that
already exercises both groups in one rehearsal, collect all observations during that
rehearsal. Follow the [review protocol](../../bootstrap/base/.agent-plus/SECURITY.md#web-checks)
before enabling combined checks.

Use this sample only with disposable fixtures. Keep production data,
credentials, endpoints, and payment providers out of the sample. The example
uses local function calls and SQLite. Its results cover only this fixture.
