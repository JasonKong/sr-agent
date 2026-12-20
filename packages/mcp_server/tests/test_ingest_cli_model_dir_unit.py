"""`sr-ingest` looks for the embedding model where the MCP server does: MCP_MODEL_DIR."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import psycopg
import pytest

from sr_mcp.knowledge import cli


class _Counts:
    inserted = 0
    updated = 0
    unchanged = 0
    deleted = 0


class _Embedder:
    name = "fake"


class _Connection:
    def __enter__(self) -> _Connection:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def test_ingest_reads_the_model_folder_from_mcp_model_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: dict[str, Any] = {}

    def fake_make_embedder(name: str, *, cache_dir: Path | None = None) -> _Embedder:
        seen["cache_dir"] = cache_dir
        return _Embedder()

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@localhost:5432/db")
    monkeypatch.setenv("MCP_MODEL_DIR", str(tmp_path))
    monkeypatch.setattr(cli, "make_embedder", fake_make_embedder)
    monkeypatch.setattr(psycopg, "connect", lambda *args, **kwargs: _Connection())
    monkeypatch.setattr(cli, "ingest", lambda conn, embedder, max_chars: _Counts())

    assert cli.main([]) == 0
    assert seen["cache_dir"] == tmp_path
