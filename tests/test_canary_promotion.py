from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from scripts import campaign_retoma_dev_real as cli


START = "2026-08-07T16:15:19.551010+00:00"
NOW = datetime(2026, 8, 7, 17, 0, tzinfo=timezone.utc)


def make_attempt(root: Path, *, reconciliation: dict | None = None) -> tuple[Path, bytes]:
    job = root / "retoma-dev-real-pilot-canary-56238667"
    attempt = job / "attempt-0002"
    attempt.mkdir(parents=True)
    (attempt / "attempt.json").write_text(json.dumps({
        "attempt_id": "attempt-0002", "status": "running", "phase": "submitting",
        "started_at": START, "finished_at": None, "request_id": None,
        "request_status": "not_submitted", "cost_registered_brl": "0.000000",
    }) + "\n", encoding="utf-8")
    failure = job / "failure.json"
    failure.write_bytes(b'{"legacy":true}\n')
    value = reconciliation or {
        "reconciled_at": "2026-08-07T16:56:25.680843+00:00",
        "attempt_id": "attempt-0002", "consulta_start": "2026-08-07T16:00:19.551010+00:00",
        "consulta_end": "2026-08-07T17:11:25.680843+00:00",
        "request_candidates": [], "billing_events": [],
        "conclusion": "no_submission_detected", "retry_allowed": False,
    }
    path = attempt / "reconciliation.json"
    path.write_text(json.dumps(value) + "\n", encoding="utf-8")
    return attempt, failure.read_bytes()


def test_promocao_valida_registra_hash_e_preserva_legado(tmp_path):
    attempt, legacy = make_attempt(tmp_path)
    digest = hashlib.sha256((attempt / "reconciliation.json").read_bytes()).hexdigest()
    result = cli.promote_reconciled_canary(canary_root=tmp_path, confirm_spend=True, now=NOW)
    manifest = json.loads((attempt / "attempt.json").read_text())
    closure = json.loads((attempt / "closure.json").read_text())
    assert result["status"] == manifest["status"] == closure["decision"] == "confirmed_not_submitted"
    assert manifest["cost_brl"] == 0 and manifest["request_id"] is None
    assert manifest["reconciliation_sha256"] == closure["reconciliation_sha256"] == digest
    assert (tmp_path / "retoma-dev-real-pilot-canary-56238667" / "failure.json").read_bytes() == legacy


@pytest.mark.parametrize("change", [
    {"conclusion": "ambiguous"},
    {"request_candidates": [{"request_id": "r"}]},
    {"billing_events": [{"amount": "1"}]},
    {"reconciled_at": "2026-08-07T15:00:00+00:00"},
    {"consulta_start": "2026-08-07T16:20:00+00:00"},
])
def test_promocao_recusa_reconciliacao_invalida(tmp_path, change):
    value = {
        "reconciled_at": "2026-08-07T16:56:25+00:00", "consulta_start": "2026-08-07T16:00:00+00:00",
        "consulta_end": "2026-08-07T17:00:00+00:00", "request_candidates": [],
        "billing_events": [], "conclusion": "no_submission_detected",
    }
    value.update(change)
    make_attempt(tmp_path, reconciliation=value)
    with pytest.raises(ValueError):
        cli.promote_reconciled_canary(canary_root=tmp_path, confirm_spend=True, now=NOW)


def test_flag_ausente_nao_altera_arquivos(tmp_path):
    attempt, _ = make_attempt(tmp_path)
    before = (attempt / "attempt.json").read_bytes()
    result = cli.promote_reconciled_canary(canary_root=tmp_path, confirm_spend=False)
    assert result["reason"] == "ausência de --confirm-spend"
    assert (attempt / "attempt.json").read_bytes() == before


def test_attempt_0003_reservado_e_bloqueado_sem_sobrescrever(tmp_path):
    job = tmp_path / "retoma-dev-real-pilot-canary-56238667"
    job.mkdir(parents=True)
    reserved = job / "attempt-0003"
    reserved.mkdir()
    original = {"attempt_id": "attempt-0003", "status": "refused", "request_id": "bad"}
    (reserved / "attempt.json").write_text(json.dumps(original) + "\n")
    history = cli.inspect_canary_history(job, job_id=job.name, scene_id="shared_lia_hook", reference="ref")
    cli._finalize_reserved_refusals(history)
    result = json.loads((reserved / "attempt.json").read_text())
    assert result["status"] == "blocked_pre_submit"
    assert result["request_id"] is None and result["cost_brl"] == 0
