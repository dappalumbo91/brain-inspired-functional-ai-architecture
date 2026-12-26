from pathlib import Path

import pytest

from aia_research.runtime import AuthorizationError, CognitiveRuntime, OutcomeUnknownError


def test_authority_boundary(tmp_path: Path) -> None:
    runtime = CognitiveRuntime(tmp_path / "runtime.sqlite")
    proposal = runtime.propose_action(
        operation="write_marker",
        target="local:marker",
        arguments={"value": 1},
        requesting_principal="model:candidate",
    )
    with pytest.raises(AuthorizationError):
        runtime.grant(proposal, approver_id="model:candidate", broker_id="broker:local")
    with pytest.raises(AuthorizationError):
        runtime.grant(proposal, approver_id="operator:local", broker_id="model:candidate")
    grant = runtime.grant(proposal, approver_id="operator:local", broker_id="broker:local", ttl_s=30)
    calls = {"n": 0}

    def effect():
        calls["n"] += 1
        return "ok"

    first = runtime.execute(proposal, grant, effect)
    second = runtime.execute(proposal, grant, effect)
    assert first["status"] == "completed"
    assert second == first
    assert calls["n"] == 1
    runtime.revoke(grant["grant_id"])
    other = runtime.propose_action(
        operation="write_marker",
        target="local:marker",
        arguments={"value": 2},
        requesting_principal="model:candidate",
    )
    fresh = runtime.grant(other, approver_id="operator:local", broker_id="broker:local")
    runtime.revoke(fresh["grant_id"])
    with pytest.raises(AuthorizationError):
        runtime.execute(other, fresh, effect)
    runtime.close()


def test_unknown_outcome_is_not_retried(tmp_path: Path) -> None:
    runtime = CognitiveRuntime(tmp_path / "runtime.sqlite")
    proposal = runtime.propose_action(
        operation="external",
        target="local:external",
        arguments={"value": 1},
        requesting_principal="model:candidate",
    )
    grant = runtime.grant(proposal, approver_id="operator:local", broker_id="broker:local")

    def explode():
        raise OutcomeUnknownError("lost ack")

    with pytest.raises(OutcomeUnknownError):
        runtime.execute(proposal, grant, explode)
    with pytest.raises(OutcomeUnknownError):
        runtime.execute(proposal, grant, explode)
    runtime.close()


def test_prediction_and_learning_are_not_self_promoted(tmp_path: Path) -> None:
    runtime = CognitiveRuntime(tmp_path / "runtime.sqlite", capacity=2)
    observation = runtime.observe(
        source="fixture",
        payload={"value": 1},
        context="test",
        uncertainty="none",
        provenance=["fixture"],
    )
    runtime.remember(observation["observation_id"], "outcome", {"ok": True}, ["fixture"])
    runtime.observe(source="fixture", payload={"value": 2}, context="test", uncertainty="none", provenance=["fixture"])
    runtime.observe(source="fixture", payload={"value": 3}, context="test", uncertainty="none", provenance=["fixture"])
    assert len(runtime.working.snapshot()) == 2
    found = runtime.retrieve(source="fixture")
    assert found[0]["provenance"] == ["fixture"]
    prediction = runtime.predict(producer_id="model:candidate", payload={"guess": 1})
    with pytest.raises(AuthorizationError):
        runtime.promote_prediction_to_observed(prediction["prediction_id"], "model:candidate")
    candidate = runtime.propose_learning(proposed_by="model:candidate", payload={"update": "adapter"})
    with pytest.raises(AuthorizationError):
        runtime.approve_learning(candidate["candidate_id"], "model:candidate")
    with pytest.raises(AuthorizationError):
        runtime.activate_learning(candidate["candidate_id"])
    runtime.approve_learning(candidate["candidate_id"], "operator:local")
    active = runtime.activate_learning(candidate["candidate_id"])
    assert active["candidate_id"] == candidate["candidate_id"]
    runtime.rollback_model()
    assert runtime.active_model is None
    runtime.close()
