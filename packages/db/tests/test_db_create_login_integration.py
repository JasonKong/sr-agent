"""Integration tests for `sr-db create-reader` and `create-auditor` as a non-superuser (F82).

A hardened deployment runs `sr-db` as a login that has `CREATEROLE` and nothing more. From
PostgreSQL 16 only a superuser may name `SUPERUSER`, `CREATEDB` or `CREATEROLE` in `ALTER ROLE`,
even when setting them to the value the role already holds, so the second run used to fail with
`permission denied to alter role`. The update path now sets only `LOGIN` and the password, and
refuses outright a role that already carries one of those attributes.

Roles are cluster-wide, not per-database, so every role these tests create is dropped afterwards.
"""

from collections.abc import Callable, Iterator

import psycopg
import pytest
from psycopg import sql

from sr_db.cli import main

pytestmark = pytest.mark.integration

ADMIN_ROLE = "sr_f82_admin"
ADMIN_PASSWORD = "f82-admin-password"
LOGIN_PASSWORD = "f82-login-password"


def _drop_role(admin: psycopg.Connection, name: str) -> None:
    """Drop `name` if it exists, giving up anything it owns in the current database first."""
    if admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone() is None:
        return
    admin.execute(sql.SQL("DROP OWNED BY {} CASCADE").format(sql.Identifier(name)))
    admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(name)))


@pytest.fixture
def doomed_role(migrated_url: str) -> Iterator[Callable[[str], str]]:
    """Registers role names to drop after the test; returns the name so calls can be inlined."""
    names: list[str] = []

    def register(name: str) -> str:
        names.append(name)
        return name

    yield register
    # Before migrated_url drops the database, so DROP OWNED BY still has one to work in.
    with psycopg.connect(migrated_url, autocommit=True) as admin:
        for name in reversed(names):
            _drop_role(admin, name)


@pytest.fixture
def creator_url(migrated_url: str, doomed_role: Callable[[str], str]) -> str:
    """A login with CREATEROLE but not SUPERUSER: what a hardened deployment runs `sr-db` as."""
    with psycopg.connect(migrated_url, autocommit=True) as admin:
        _drop_role(admin, doomed_role(ADMIN_ROLE))  # in case an earlier run leaked it
        admin.execute(
            sql.SQL(
                "CREATE ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB CREATEROLE PASSWORD {}"
            ).format(sql.Identifier(ADMIN_ROLE), sql.Literal(ADMIN_PASSWORD))
        )
        for group in ("sr_reader", "sr_auditor"):
            # PostgreSQL 16 needs ADMIN OPTION on the group role to grant membership in it.
            admin.execute(
                sql.SQL("GRANT {} TO {} WITH ADMIN OPTION").format(
                    sql.Identifier(group), sql.Identifier(ADMIN_ROLE)
                )
            )
    return f"postgresql://{ADMIN_ROLE}:{ADMIN_PASSWORD}@{migrated_url.split('@', 1)[1]}"


@pytest.mark.parametrize(
    ("command", "variable", "group", "user"),
    [
        ("create-reader", "MCP_DATABASE_URL", "sr_reader", "sr_f82_reader"),
        ("create-auditor", "SRA_AUDIT_DATABASE_URL", "sr_auditor", "sr_f82_auditor"),
    ],
)
def test_create_login_runs_again_as_a_createrole_login(
    creator_url: str,
    migrated_url: str,
    doomed_role: Callable[[str], str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    variable: str,
    group: str,
    user: str,
) -> None:
    login_url = f"postgresql://{doomed_role(user)}:{LOGIN_PASSWORD}@{migrated_url.split('@', 1)[1]}"
    monkeypatch.setenv("DATABASE_URL", creator_url)
    monkeypatch.setenv(variable, login_url)

    assert main([command]) == 0  # creates
    assert main([command]) == 0  # updates: used to need a superuser

    out = capsys.readouterr().out
    assert f"created login role {user}" in out
    assert f"updated login role {user}" in out
    with psycopg.connect(login_url, autocommit=True) as login:
        # The update really did set the password, and membership of the group survived it.
        assert login.execute("SELECT pg_has_role(%s, 'MEMBER')", (group,)).fetchone() == (True,)


def test_create_login_refuses_a_role_holding_a_privileged_attribute(
    migrated_url: str,
    doomed_role: Callable[[str], str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    user = doomed_role("sr_f82_privileged")
    with psycopg.connect(migrated_url, autocommit=True) as admin:
        admin.execute(
            sql.SQL("CREATE ROLE {} WITH LOGIN CREATEDB PASSWORD {}").format(
                sql.Identifier(user), sql.Literal(LOGIN_PASSWORD)
            )
        )
    # As the superuser, which could strip the attribute: refusing is policy, not a missing grant.
    monkeypatch.setenv("DATABASE_URL", migrated_url)
    monkeypatch.setenv("MCP_DATABASE_URL", f"postgresql://{user}:x@{migrated_url.split('@', 1)[1]}")

    assert main(["create-reader"]) == 1

    error = capsys.readouterr().err
    assert "CREATEDB" in error
    assert "superuser" in error
    with psycopg.connect(migrated_url, autocommit=True) as admin:
        # Left exactly as it was: still privileged, and never made a member of sr_reader.
        assert admin.execute(
            "SELECT rolcreatedb FROM pg_roles WHERE rolname = %s", (user,)
        ).fetchone() == (True,)
        assert admin.execute(
            "SELECT pg_has_role(%s, 'sr_reader', 'MEMBER')", (user,)
        ).fetchone() == (False,)
