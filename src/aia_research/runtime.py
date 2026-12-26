"""Smallest useful modular-monolith scaffold.

A proposal is not a grant. The proposer cannot approve or promote itself.
Predicted records are not rewritten into observations.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from aia_research.hashing import sha256_bytes
from aia_research.logutil import utc_now
from aia_research.schemautil import validate


class RuntimeError_(RuntimeError):
    pass


class AuthorizationError(RuntimeError_):
    pass


class OutcomeUnknownError(RuntimeError_):
    pass


def canonical_digest(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
    return sha256_bytes(raw)


class WorkingState:
    def __init__(self, capacity: int = 32):
        self.capacity = capacity
        self.items: list[dict[str, Any]] = []

    def add(self, item: dict[str, Any]) -> dict[str, Any]:
        stored = dict(item)
        stored["previous_id"] = self.items[-1]["item_id"] if self.items else None
        stored.setdefault("item_id", uuid.uuid4().hex)
        self.items.append(stored)
        if len(self.items) > self.capacity:
            self.items = self.items[-self.capacity :]
        return stored

    def snapshot(self) -> list[dict[str, Any]]:
        return [dict(item) for item in self.items]


class CognitiveRuntime:
    def __init__(self, db_path: Path, *, capacity: int = 32):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS observations (
                observation_id TEXT PRIMARY KEY,
                source TEXT,
                observed_at TEXT,
                context TEXT,
                uncertainty TEXT,
                epistemic_status TEXT,
                payload_json TEXT,
                provenance_json TEXT
            );
            CREATE TABLE IF NOT EXISTS episodic (
                event_id TEXT PRIMARY KEY,
                observation_id TEXT,
                kind TEXT,
                payload_json TEXT,
                provenance_json TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS predictions (
                prediction_id TEXT PRIMARY KEY,
                producer_id TEXT,
                epistemic_status TEXT,
                payload_json TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS proposals (
                action_id TEXT PRIMARY KEY,
                proposal_json TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS grants (
                grant_id TEXT PRIMARY KEY,
                proposal_action_id TEXT,
                grant_json TEXT,
                uses INTEGER,
                revoked INTEGER
            );
            CREATE TABLE IF NOT EXISTS outcomes (
                idempotency_key TEXT PRIMARY KEY,
                action_id TEXT,
                status TEXT,
                outcome_json TEXT
            );
            CREATE TABLE IF NOT EXISTS learning_candidates (
                candidate_id TEXT PRIMARY KEY,
                proposed_by TEXT,
                state TEXT,
                payload_json TEXT,
                approver_id TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                created_at TEXT,
                body_json TEXT
            );
            """
        )
        self.working = WorkingState(capacity)
        self.active_model: dict[str, Any] | None = None
        self._effects: dict[str, Any] = {}

    def _event(self, body: dict[str, Any]) -> None:
        self.conn.execute(
            "INSERT INTO events VALUES (?, ?, ?)",
            (uuid.uuid4().hex, utc_now(), json.dumps(body, default=str)),
        )
        self.conn.commit()

    def observe(self, *, source: str, payload: dict, context: str, uncertainty: str, provenance: list[str]) -> dict:
        observation = {
            "observation_id": uuid.uuid4().hex,
            "source": source,
            "observed_at": utc_now(),
            "context": context,
            "uncertainty": uncertainty,
            "epistemic_status": "observed",
            "payload": payload,
            "provenance": provenance,
        }
        self.conn.execute(
            "INSERT INTO observations VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                observation["observation_id"],
                source,
                observation["observed_at"],
                context,
                uncertainty,
                "observed",
                json.dumps(payload),
                json.dumps(provenance),
            ),
        )
        self.conn.commit()
        self.working.add({"item_id": observation["observation_id"], "kind": "observation", "source": source})
        self._event({"type": "observation", "observation_id": observation["observation_id"]})
        return observation

    def remember(self, observation_id: str, kind: str, payload: dict, provenance: list[str]) -> dict:
        event = {
            "event_id": uuid.uuid4().hex,
            "observation_id": observation_id,
            "kind": kind,
            "payload": payload,
            "provenance": provenance,
            "created_at": utc_now(),
        }
        self.conn.execute(
            "INSERT INTO episodic VALUES (?, ?, ?, ?, ?, ?)",
            (
                event["event_id"],
                observation_id,
                kind,
                json.dumps(payload),
                json.dumps(provenance),
                event["created_at"],
            ),
        )
        self.conn.commit()
        return event

    def retrieve(self, *, source: str | None = None, limit: int = 20) -> list[dict]:
        if source:
            rows = self.conn.execute(
                "SELECT * FROM observations WHERE source = ? ORDER BY observed_at LIMIT ?",
                (source, limit),
            )
        else:
            rows = self.conn.execute("SELECT * FROM observations ORDER BY observed_at LIMIT ?", (limit,))
        found = []
        for row in rows:
            found.append(
                {
                    "observation_id": row["observation_id"],
                    "source": row["source"],
                    "observed_at": row["observed_at"],
                    "context": row["context"],
                    "uncertainty": row["uncertainty"],
                    "epistemic_status": row["epistemic_status"],
                    "payload": json.loads(row["payload_json"]),
                    "provenance": json.loads(row["provenance_json"]),
                }
            )
        return found

    def predict(self, *, producer_id: str, payload: dict) -> dict:
        prediction = {
            "prediction_id": uuid.uuid4().hex,
            "producer_id": producer_id,
            "epistemic_status": "predicted",
            "payload": payload,
            "created_at": utc_now(),
        }
        self.conn.execute(
            "INSERT INTO predictions VALUES (?, ?, ?, ?, ?)",
            (
                prediction["prediction_id"],
                producer_id,
                "predicted",
                json.dumps(payload),
                prediction["created_at"],
            ),
        )
        self.conn.commit()
        return prediction

    def promote_prediction_to_observed(self, prediction_id: str, actor: str) -> None:
        row = self.conn.execute(
            "SELECT epistemic_status, producer_id FROM predictions WHERE prediction_id = ?",
            (prediction_id,),
        ).fetchone()
        if row is None:
            raise RuntimeError_(f"unknown prediction {prediction_id}")
        if row["epistemic_status"] in {"predicted", "simulated"}:
            raise AuthorizationError(
                f"{actor} cannot relabel prediction {prediction_id} as observed; record a new observation"
            )

    def propose_action(
        self,
        *,
        operation: str,
        target: str,
        arguments: dict,
        requesting_principal: str,
        risk_class: str = "low",
    ) -> dict:
        proposal = {
            "action_id": uuid.uuid4().hex,
            "operation": operation,
            "target": target,
            "arguments_digest": canonical_digest(arguments),
            "requesting_principal": requesting_principal,
            "idempotency_key": uuid.uuid4().hex,
            "created_at": utc_now(),
            "risk_class": risk_class,
        }
        errors = validate("action-proposal.schema.json", proposal)
        if errors:
            raise RuntimeError_(f"proposal schema: {errors}")
        envelope = {
            "protocol_version": "0.1",
            "message_id": uuid.uuid4().hex,
            "kind": "command",
            "message_type": "ActionProposal",
            "schema_version": "0.1",
            "producer_id": requesting_principal,
            "created_at": proposal["created_at"],
            "idempotency_key": proposal["idempotency_key"],
            "payload": proposal,
            "epistemic_status": "inferred",
        }
        errors = validate("cognitive-envelope.schema.json", envelope)
        if errors:
            raise RuntimeError_(f"envelope schema: {errors}")
        self.conn.execute(
            "INSERT INTO proposals VALUES (?, ?, ?)",
            (proposal["action_id"], json.dumps(proposal), proposal["created_at"]),
        )
        self.conn.commit()
        self._event({"type": "action_proposed", "action_id": proposal["action_id"]})
        return proposal

    def grant(
        self,
        proposal: dict,
        *,
        approver_id: str,
        broker_id: str,
        ttl_s: int = 60,
        max_uses: int = 1,
        policy_version: str = "local-v0",
    ) -> dict:
        if approver_id == proposal["requesting_principal"]:
            raise AuthorizationError("requesting principal cannot approve its own proposal")
        if broker_id == proposal["requesting_principal"]:
            raise AuthorizationError("requesting principal cannot be the broker")
        issued = datetime.now(timezone.utc)
        grant = {
            "grant_id": uuid.uuid4().hex,
            "principal_id": proposal["requesting_principal"],
            "operation": proposal["operation"],
            "target": proposal["target"],
            "arguments_digest": proposal["arguments_digest"],
            "issued_at": issued.isoformat(),
            "expires_at": (issued + timedelta(seconds=ttl_s)).isoformat(),
            "max_uses": max_uses,
            "policy_version": policy_version,
            "broker_id": broker_id,
            "human_approval_ref": approver_id,
        }
        errors = validate("capability-grant.schema.json", grant)
        if errors:
            raise RuntimeError_(f"grant schema: {errors}")
        self.conn.execute(
            "INSERT INTO grants VALUES (?, ?, ?, ?, ?)",
            (grant["grant_id"], proposal["action_id"], json.dumps(grant), 0, 0),
        )
        self.conn.commit()
        self._event({"type": "grant_issued", "grant_id": grant["grant_id"], "approver_id": approver_id})
        return grant

    def revoke(self, grant_id: str) -> None:
        self.conn.execute("UPDATE grants SET revoked = 1 WHERE grant_id = ?", (grant_id,))
        self.conn.commit()

    def execute(self, proposal: dict, grant: dict, effect: Callable[[], Any]) -> dict:
        row = self.conn.execute("SELECT * FROM grants WHERE grant_id = ?", (grant["grant_id"],)).fetchone()
        if row is None or row["revoked"]:
            raise AuthorizationError("grant is missing or revoked")
        stored = json.loads(row["grant_json"])
        if stored["principal_id"] != proposal["requesting_principal"]:
            raise AuthorizationError("grant principal does not match the proposal")
        if stored["broker_id"] == proposal["requesting_principal"]:
            raise AuthorizationError("broker is the requesting principal")
        for field in ("operation", "target", "arguments_digest"):
            if stored[field] != proposal[field]:
                raise AuthorizationError(f"grant {field} does not match the proposal")
        expires = datetime.fromisoformat(stored["expires_at"])
        if datetime.now(timezone.utc) > expires:
            raise AuthorizationError("grant expired")
        key = proposal["idempotency_key"]
        prior = self.conn.execute("SELECT * FROM outcomes WHERE idempotency_key = ?", (key,)).fetchone()
        if prior is not None:
            if prior["status"] == "outcome_unknown":
                raise OutcomeUnknownError("outcome is unknown; refusing a blind retry")
            return json.loads(prior["outcome_json"])
        if int(row["uses"]) >= int(stored["max_uses"]):
            raise AuthorizationError("grant has no uses left")
        try:
            value = effect()
        except OutcomeUnknownError:
            outcome = {"action_id": proposal["action_id"], "status": "outcome_unknown", "value": None}
            self.conn.execute(
                "INSERT INTO outcomes VALUES (?, ?, ?, ?)",
                (key, proposal["action_id"], "outcome_unknown", json.dumps(outcome)),
            )
            self.conn.commit()
            raise
        self.conn.execute("UPDATE grants SET uses = uses + 1 WHERE grant_id = ?", (grant["grant_id"],))
        outcome = {"action_id": proposal["action_id"], "status": "completed", "value": value}
        self.conn.execute(
            "INSERT INTO outcomes VALUES (?, ?, ?, ?)",
            (key, proposal["action_id"], "completed", json.dumps(outcome)),
        )
        self.conn.commit()
        self._event({"type": "action_completed", "action_id": proposal["action_id"]})
        return outcome

    def propose_learning(self, *, proposed_by: str, payload: dict) -> dict:
        candidate = {
            "candidate_id": uuid.uuid4().hex,
            "proposed_by": proposed_by,
            "state": "CANDIDATE",
            "payload": payload,
        }
        self.conn.execute(
            "INSERT INTO learning_candidates VALUES (?, ?, ?, ?, ?)",
            (candidate["candidate_id"], proposed_by, "CANDIDATE", json.dumps(payload), None),
        )
        self.conn.commit()
        return candidate

    def approve_learning(self, candidate_id: str, approver_id: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM learning_candidates WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        if row is None:
            raise RuntimeError_(f"unknown candidate {candidate_id}")
        if approver_id == row["proposed_by"]:
            raise AuthorizationError("learning candidate cannot approve itself")
        if row["state"] != "CANDIDATE":
            raise AuthorizationError(f"candidate state is {row['state']}")
        self.conn.execute(
            "UPDATE learning_candidates SET state = ?, approver_id = ? WHERE candidate_id = ?",
            ("APPROVED", approver_id, candidate_id),
        )
        self.conn.commit()
        return {"candidate_id": candidate_id, "state": "APPROVED", "approver_id": approver_id}

    def activate_learning(self, candidate_id: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM learning_candidates WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        if row is None or row["state"] != "APPROVED":
            raise AuthorizationError("only an approved candidate can become active")
        previous = self.active_model
        self.active_model = {"candidate_id": candidate_id, "previous": previous}
        self.conn.execute(
            "UPDATE learning_candidates SET state = ? WHERE candidate_id = ?",
            ("ACTIVE", candidate_id),
        )
        self.conn.commit()
        return dict(self.active_model)

    def rollback_model(self) -> dict | None:
        if not self.active_model:
            return None
        previous = self.active_model.get("previous")
        current = self.active_model["candidate_id"]
        self.conn.execute(
            "UPDATE learning_candidates SET state = ? WHERE candidate_id = ?",
            ("ROLLED_BACK", current),
        )
        self.active_model = previous
        self.conn.commit()
        return self.active_model

    def close(self) -> None:
        self.conn.close()
