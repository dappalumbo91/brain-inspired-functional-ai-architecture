"""SQLite lineage for raw files and derived transforms."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from aia_research.logutil import utc_now


class ProvenanceStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS artifacts (
                artifact_id TEXT PRIMARY KEY,
                role TEXT NOT NULL,
                path TEXT,
                sha256 TEXT,
                byte_length INTEGER,
                media_type TEXT,
                source_id TEXT,
                license TEXT,
                doi TEXT,
                version TEXT,
                retrieved_at TEXT,
                notes TEXT
            );
            CREATE TABLE IF NOT EXISTS transforms (
                transform_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                software_version TEXT,
                parameters_json TEXT,
                status TEXT,
                started_at TEXT,
                finished_at TEXT,
                inputs_json TEXT,
                outputs_json TEXT,
                notes TEXT
            );
            """
        )

    def add_artifact(self, artifact_id: str, **fields: Any) -> None:
        columns = [
            "role",
            "path",
            "sha256",
            "byte_length",
            "media_type",
            "source_id",
            "license",
            "doi",
            "version",
            "retrieved_at",
            "notes",
        ]
        values = [fields.get(column) for column in columns]
        self.conn.execute(
            f"""INSERT OR REPLACE INTO artifacts
                (artifact_id, {", ".join(columns)})
                VALUES (?, {", ".join("?" for _ in columns)})""",
            [artifact_id, *values],
        )
        self.conn.commit()

    def add_transform(
        self,
        transform_id: str,
        name: str,
        *,
        software_version: str,
        parameters: dict,
        status: str,
        inputs: list[str],
        outputs: list[str],
        notes: str = "",
        started_at: str | None = None,
        finished_at: str | None = None,
    ) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO transforms VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                transform_id,
                name,
                software_version,
                json.dumps(parameters, sort_keys=True),
                status,
                started_at or utc_now(),
                finished_at or utc_now(),
                json.dumps(inputs),
                json.dumps(outputs),
                notes,
            ),
        )
        self.conn.commit()

    def artifacts(self) -> list[dict]:
        return [dict(row) for row in self.conn.execute("SELECT * FROM artifacts ORDER BY artifact_id")]

    def transforms(self) -> list[dict]:
        return [dict(row) for row in self.conn.execute("SELECT * FROM transforms ORDER BY transform_id")]

    def close(self) -> None:
        self.conn.close()
