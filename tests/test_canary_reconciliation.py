from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.campaigns import retoma_dev_real as campaign_model
from app.config import settings
from app.pipeline.video_provider import FalProvider, VideoRequest
from scripts import campaign_retoma_dev_real as cli

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "campaigns/retoma-dev-real/campaign.json"
NOW = datetime(2026, 8, 7, 17, 0, tzinfo=timezone.utc)


def plan():
    return campaign_model.build_plan(campaign_model.load_campaign(CAMPAIGN), ROOT)


def attempt(tmp_path: Path) -> Path:
    target = tmp_path / "attempt-0002"
    target.mkdir()
    (target / "attempt.json").write_text(json.dumps({
        "attempt_id": "attempt-0002", "job_id": "retoma-dev-real-pilot-canary-56238667",
        "scene_id": "shared_lia_hook", "status": "running", "request_id": None,
        "started_at": "2026-08-07T16:15:19.551010+00:00", "finished_at": None,
    }) + "\n", encoding="utf-8")
    return target


class Response:
    def __init__(self, status: int, body):
        self.status_code = status
        self.body = body

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class Client:
    def __init__(self, responses=None, error=None):
        self.responses = list(responses or [])
        self.error = error
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        if self.error:
            raise self.error
        return self.responses.pop(0)


def reconcile(tmp_path, monkeypatch, requests, billing, *, request_status=200, billing_status=200):
    monkeypatch.setattr(settings, "fal_key", "secret-never-serialize")
    client = Client([Response(request_status, requests), Response(billing_status, billing)])
    result = cli.reconcile_canary(confirm_provider_read=True, attempt_dir=attempt(tmp_path),
                                  client_factory=lambda: client, now=NOW)
    return result, client


def test_dry_run_nao_acessa_rede_nem_grava(tmp_path):
    target = attempt(tmp_path)
    result = cli.reconcile_canary(confirm_provider_read=False, attempt_dir=target,
                                  client_factory=lambda: pytest.fail("rede acessada"), now=NOW)
    assert result["dry_run"] is True
    assert result["retry_allowed"] is False
    assert not (target / "reconciliation.json").exists()


def test_consulta_usa_somente_get_e_sem_expand_payloads(tmp_path, monkeypatch):
    result, client = reconcile(tmp_path, monkeypatch, {"requests": []}, {"billing_events": []})
    assert [method for method, _, _ in client.calls] == ["GET", "GET"]
    assert [url for _, url, _ in client.calls] == [cli.FAL_REQUESTS_URL, cli.FAL_BILLING_URL]
    assert all("expand" not in call[2]["params"] for call in client.calls)
    assert all(call[2]["params"]["endpoint_id"] == cli.CANARY_ENDPOINT for call in client.calls)
    assert result["conclusion"] == "no_submission_detected"


def test_chave_nunca_aparece_em_saida_ou_arquivo(tmp_path, monkeypatch, capsys):
    target = attempt(tmp_path)
    secret = "secret-never-serialize"
    monkeypatch.setattr(settings, "fal_key", secret)
    client = Client([Response(200, {"requests": []}), Response(200, {"billing_events": []})])
    cli.reconcile_canary(confirm_provider_read=True, attempt_dir=target,
                         client_factory=lambda: client, now=NOW)
    print(json.loads((target / "reconciliation.json").read_text()))
    assert secret not in capsys.readouterr().out
    assert secret not in (target / "reconciliation.json").read_text()


@pytest.mark.parametrize("status, conclusion", [
    ("RUNNING", "provider_pending"), ("COMPLETED", "provider_completed"),
    ("FAILED", "provider_failed"),
])
def test_uma_requisicao_registra_id_horario_endpoint_status(tmp_path, monkeypatch, status, conclusion):
    item = {"request_id": "req-1", "endpoint_id": cli.CANARY_ENDPOINT, "status": status,
            "created_at": "2026-08-07T16:16:00Z", "payload": {"secret": "omit"}}
    result, _ = reconcile(tmp_path, monkeypatch, {"requests": [item]}, {"billing_events": []})
    assert result["conclusion"] == conclusion
    assert result["request_candidates"] == [{key: item[key] for key in ("request_id", "endpoint_id", "status", "created_at")}]


def test_multiplas_requisicoes_sao_ambiguas(tmp_path, monkeypatch):
    items = [{"request_id": "a", "status": "FAILED"}, {"request_id": "b", "status": "FAILED"}]
    result, _ = reconcile(tmp_path, monkeypatch, {"requests": items}, {"billing_events": []})
    assert result["conclusion"] == "ambiguous"


def test_cobranca_associada_e_registrada(tmp_path, monkeypatch):
    requests = {"requests": [{"request_id": "req-1", "status": "COMPLETED"}]}
    billing = {"billing_events": [{"request_id": "req-1", "amount": "0.40", "currency": "USD"},
                                   {"request_id": "outra", "amount": "99", "currency": "USD"}]}
    result, _ = reconcile(tmp_path, monkeypatch, requests, billing)
    assert result["conclusion"] == "billed"
    assert result["billing_events"] == [{"request_id": "req-1", "amount": "0.40", "currency": "USD"}]


def test_cobranca_403_nao_e_custo_zero(tmp_path, monkeypatch):
    result, _ = reconcile(tmp_path, monkeypatch, {"requests": []}, {}, billing_status=403)
    assert result["conclusion"] == "billing_permission_denied"
    assert result["billing_events"] == []
    assert "cost" not in result


def test_autenticacao_401_mantem_nao_resolvido(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "fal_key", "secret")
    target = attempt(tmp_path)
    client = Client([Response(401, {})])
    result = cli.reconcile_canary(confirm_provider_read=True, attempt_dir=target,
                                  client_factory=lambda: client, now=NOW)
    assert result["conclusion"] == "unresolved"
    assert result["error"] == "authentication_failed"


def test_falha_de_rede_mantem_nao_resolvido(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "fal_key", "secret")
    result = cli.reconcile_canary(confirm_provider_read=True, attempt_dir=attempt(tmp_path),
                                  client_factory=lambda: Client(error=OSError("offline")), now=NOW)
    assert result["conclusion"] == "unresolved"
    assert result["retry_allowed"] is False


@pytest.mark.parametrize("phase, expected", [
    (None, "interrupted_pre_submit"), ("submitting", "reconciliation_required"),
])
def test_interrupcao_persiste_fase_segura(tmp_path, phase, expected):
    class Interrupting:
        def generate_scene(self, *args, lifecycle=None, **kwargs):
            if phase:
                lifecycle(phase, {})
            raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        cli.run_canary(plan(), confirm_spend=True, backend=Interrupting(), canary_root=tmp_path)
    manifest = json.loads(next(tmp_path.rglob("attempt.json")).read_text())
    assert manifest["status"] == expected
    assert manifest["finished_at"]


def test_request_id_e_persistido_antes_do_polling(monkeypatch, tmp_path):
    provider = object.__new__(FalProvider)
    monkeypatch.setattr(provider, "_submit_once", lambda *_: {
        "request_id": "req-immediate", "status_url": "status", "response_url": "response"})
    phases = []
    def lifecycle(phase, details):
        phases.append((phase, details.copy()))
        if phase == "polling":
            assert phases[-2][0] == "submitted"
            assert phases[-2][1]["request_id"] == "req-immediate"
            raise RuntimeError("stop before network polling")
    with pytest.raises(RuntimeError, match="stop before"):
        provider.generate_i2v(VideoRequest(prompt="x", image_url="assets/retoma/lia-reference-black-symbol-v2.png"),
                              work_dir=str(tmp_path), retry_submit=False, lifecycle=lifecycle)
    assert provider.last_request_id == "req-immediate"


def test_failure_legado_preserva_sha256_e_retry_sempre_falso(tmp_path, monkeypatch):
    legacy = tmp_path / "failure.json"
    legacy.write_bytes(b'{"immutable":true}\n')
    before = hashlib.sha256(legacy.read_bytes()).hexdigest()
    result, _ = reconcile(tmp_path, monkeypatch, {"requests": []}, {"billing_events": []})
    after = hashlib.sha256(legacy.read_bytes()).hexdigest()
    assert before == after
    assert result["retry_allowed"] is False
