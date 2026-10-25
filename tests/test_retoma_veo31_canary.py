from __future__ import annotations

from pathlib import Path
import json

import pytest

from app.campaigns import retoma_dev_real as campaign_model
from app.pipeline.video_provider import FalProvider, VideoRequest, VEO31_FAST_I2V
from scripts import campaign_retoma_dev_real as cli

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "campaigns/retoma-dev-real/campaign.json"


def plan():
    return campaign_model.build_plan(campaign_model.load_campaign(CAMPAIGN), ROOT)


def test_endpoint_antigo_e_rejeitado():
    provider = object.__new__(FalProvider)
    with pytest.raises(ValueError, match="endpoint I2V"):
        provider.generate_i2v(VideoRequest(
            prompt="x", image_url="assets/retoma/lia-reference-black-symbol-v2.png",
            endpoint="fal-ai/veo3/fast",
        ))


def test_endpoint_novo_e_aceito_e_transporta_payload(monkeypatch):
    provider = object.__new__(FalProvider)
    captured = {}
    monkeypatch.setattr(provider, "_submit", lambda endpoint, payload: captured.update(endpoint=endpoint, payload=payload) or {"status_url": "s", "response_url": "r"})
    monkeypatch.setattr(provider, "_poll", lambda *_: "https://example.invalid/video.mp4")
    monkeypatch.setattr(provider, "_download", lambda url, work_dir: "out/canary.mp4")
    result = provider.generate_i2v(VideoRequest(
        prompt="Lia na Sala de Continuidade",
        image_url="assets/retoma/lia-reference-black-symbol-v2.png",
        negative_prompt="texto ilegível", seed=7, scene_id="shared_lia_hook", job_id="canary-1",
    ))
    assert result == "out/canary.mp4"
    assert captured["endpoint"] == VEO31_FAST_I2V
    assert captured["payload"]["aspect_ratio"] == "9:16"
    assert captured["payload"]["resolution"] == "1080p"
    assert captured["payload"]["duration"] == "4s"
    assert captured["payload"]["generate_audio"] is False
    assert captured["payload"]["negative_prompt"] == "texto ilegível"
    assert captured["payload"]["seed"] == 7
    assert captured["payload"]["image_url"].startswith("data:image/png;base64,")


def test_image_url_e_obrigatoria_sem_fallback():
    provider = object.__new__(FalProvider)
    with pytest.raises(ValueError, match="image_url é obrigatório"):
        provider.generate_i2v(VideoRequest(prompt="Lia", image_url=""))


def test_referencia_horizontal_bloqueia_antes_do_provider():
    campaign = campaign_model.load_campaign(CAMPAIGN).model_copy(deep=True)
    campaign.character.visual_reference = "assets/retoma/retoma-symbol-square.png"
    result = campaign_model.build_plan(campaign, ROOT)
    assert any("não é vertical 9:16" in blocker for blocker in result.blockers)


def test_referencia_acima_de_8mb_bloqueia(monkeypatch):
    campaign = campaign_model.load_campaign(CAMPAIGN)
    original = Path(ROOT / campaign.character.visual_reference).stat().st_size
    real_stat = Path.stat
    def fake_stat(self):
        value = real_stat(self)
        if self == ROOT / campaign.character.visual_reference:
            return type("S", (), {"st_size": 9 * 1024 * 1024, "st_mode": value.st_mode})()
        return value
    monkeypatch.setattr(Path, "stat", fake_stat)
    result = campaign_model.build_plan(campaign, ROOT)
    assert any("excede o limite de 8 MB" in blocker for blocker in result.blockers)
    assert original < 8 * 1024 * 1024


class CanaryFake:
    def __init__(self):
        self.calls = []

    def generate_scene(self, scene, fingerprint, image_url, job_id, attempt_dir, lifecycle=None):
        self.calls.append((scene.id, fingerprint, image_url, job_id, Path(attempt_dir)))
        if lifecycle:
            lifecycle("submitting", {})
            lifecycle("submitted", {"request_id": "fake-request"})
            lifecycle("polling", {"request_id": "fake-request"})
        target = Path(attempt_dir) / f"{scene.id}.mp4"
        target.write_bytes(b"fake-mp4")
        (Path(attempt_dir) / "ffprobe.json").write_text("{}\n", encoding="utf-8")
        return str(target)


def legacy_failure(root: Path, *, cost="0.000000", request_id=None):
    job_id = "retoma-dev-real-pilot-canary-56238667"
    job_dir = root / job_id
    job_dir.mkdir(parents=True)
    value = {
        "status": "failed_before_provider_response", "job_id": job_id,
        "scene_id": "shared_lia_hook", "error": "dns", "request_id": request_id,
        "cost_registered_brl": cost,
    }
    path = job_dir / "failure.json"
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    return job_dir, path


def failed_attempt(job_dir: Path, number: int, **overrides):
    attempt = job_dir / f"attempt-{number:04d}"
    attempt.mkdir()
    value = {
        "status": "failed", "started_at": "2026-08-07T10:00:00+00:00",
        "finished_at": "2026-08-07T10:01:00+00:00", "scene_id": "shared_lia_hook",
        "job_id": job_dir.name, "attempt_id": attempt.name, "reference": "ref.png",
        "max_authorized_cost_brl": "3.00", "request_id": None,
        "request_status": "not_submitted", "cost_registered_brl": "0.000000",
    }
    value.update(overrides)
    (attempt / "attempt.json").write_text(json.dumps(value) + "\n", encoding="utf-8")
    (attempt / "failure.json").write_text('{"failed": true}\n', encoding="utf-8")
    return attempt


def test_canario_sem_confirm_spend_nao_chama_backend(tmp_path):
    backend = CanaryFake()
    result = cli.run_canary(plan(), confirm_spend=False, backend=backend, canary_root=tmp_path)
    assert result["status"] == "refused"
    assert result["estimated_cost_usd"] == "0.400000"
    assert backend.calls == []


def test_canario_simulado_gera_somente_uma_cena(tmp_path):
    backend = CanaryFake()
    result = cli.run_canary(plan(), confirm_spend=True, backend=backend, canary_root=tmp_path)
    assert result["status"] == "complete"
    assert len(backend.calls) == 1
    assert backend.calls[0][0] == "shared_lia_hook"
    assert result["duration_s"] == 4
    assert result["resolution"] == "1080x1920"
    assert result["voice"] is False and result["music"] is False
    assert result["episodes"] is False


def test_dry_run_canario_nao_faz_upload_ou_chamada(monkeypatch):
    monkeypatch.setattr(cli, "_FalCanaryBackend", lambda: pytest.fail("provider chamado"))
    assert cli.main(["--canary"]) == 2


def test_campanha_tem_referencia_em_todos_os_manifestos():
    manifests = plan().output_manifests
    assert all(item["image_url"] for manifest in manifests.values() for item in manifest["scene_artifacts"])


def test_job_existente_preserva_legado_e_cria_attempt_incremental(tmp_path):
    job_dir, legacy = legacy_failure(tmp_path)
    original = legacy.read_bytes()
    backend = CanaryFake()
    result = cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                            backend=backend, canary_root=tmp_path)
    assert result["job_id"] == job_dir.name == "retoma-dev-real-pilot-canary-56238667"
    assert result["attempt_id"] == "attempt-0002"
    assert legacy.read_bytes() == original
    assert (job_dir / "attempt-0001" / "failure.json").read_bytes() == original
    assert json.loads((job_dir / "attempt-0001" / "attempt.json").read_text())["legacy_failure"] == str(legacy)
    assert (job_dir / "attempt-0002" / "attempt.json").is_file()


def test_attempt_0001_nunca_e_sobrescrito_e_manifestos_sao_separados(tmp_path):
    job_dir = tmp_path / "retoma-dev-real-pilot-canary-56238667"
    job_dir.mkdir()
    first = failed_attempt(job_dir, 1)
    original = (first / "attempt.json").read_bytes()
    result = cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                            backend=CanaryFake(), canary_root=tmp_path)
    assert result["attempt_id"] == "attempt-0002"
    assert (first / "attempt.json").read_bytes() == original
    assert (job_dir / "attempt-0002" / "attempt.json").is_file()
    assert json.loads((first / "attempt.json").read_text())["attempt_id"] != json.loads(
        (job_dir / "attempt-0002" / "attempt.json").read_text())["attempt_id"]


def test_attempt_id_unico_em_tentativas_sucessivas(tmp_path):
    job_dir, _ = legacy_failure(tmp_path)
    first = cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                           backend=CanaryFake(), canary_root=tmp_path)
    # Converte o sucesso simulado em falha terminada para autorizar outra tentativa controlada.
    (job_dir / "attempt-0002" / "shared_lia_hook.mp4").unlink()
    manifest_path = job_dir / "attempt-0002" / "attempt.json"
    manifest = json.loads(manifest_path.read_text())
    manifest.update(status="failed", request_status="failed")
    manifest_path.write_text(json.dumps(manifest) + "\n")
    second = cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                            backend=CanaryFake(), canary_root=tmp_path)
    assert {first["attempt_id"], second["attempt_id"]} == {"attempt-0002", "attempt-0003"}


@pytest.mark.parametrize("change, expected", [
    ({"cost_registered_brl": "0.01"}, "custo registrado"),
    ({"request_id": "req-1", "request_status": "unknown"}, "reconcilie"),
])
def test_retry_bloqueado_por_custo_ou_request(tmp_path, change, expected):
    job_dir, _ = legacy_failure(tmp_path)
    failed_attempt(job_dir, 2, **change)
    backend = CanaryFake()
    result = cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                            backend=backend, canary_root=tmp_path)
    assert result["status"] == "blocked"
    assert expected in " ".join(result["blockers"])
    assert backend.calls == []


def test_retry_bloqueado_por_mp4_existente(tmp_path):
    job_dir, _ = legacy_failure(tmp_path)
    attempt = failed_attempt(job_dir, 2)
    (attempt / "approved.mp4").write_bytes(b"video")
    backend = CanaryFake()
    result = cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                            backend=backend, canary_root=tmp_path)
    assert result["status"] == "blocked"
    assert "MP4 aprovado" in " ".join(result["blockers"])
    assert backend.calls == []


def test_retry_autorizado_chama_exatamente_uma_vez(tmp_path):
    legacy_failure(tmp_path)
    backend = CanaryFake()
    cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                   backend=backend, canary_root=tmp_path)
    assert len(backend.calls) == 1


def test_retry_sem_confirmacao_apenas_mostra_plano(tmp_path):
    legacy_failure(tmp_path)
    backend = CanaryFake()
    result = cli.run_canary(plan(), confirm_spend=False, retry_canary=True,
                            backend=backend, canary_root=tmp_path)
    assert result["status"] == "refused"
    assert result["attempt_id"] == "attempt-0002"
    assert backend.calls == []
    assert not (tmp_path / result["job_id"] / "attempt-0002").exists()


def test_historico_exige_interface_retry_explicita(tmp_path):
    legacy_failure(tmp_path)
    backend = CanaryFake()
    result = cli.run_canary(plan(), confirm_spend=True, backend=backend, canary_root=tmp_path)
    assert result["status"] == "blocked"
    assert "--retry-canary" in " ".join(result["blockers"])
    assert backend.calls == []


def test_falha_nao_causa_retry_automatico(tmp_path):
    legacy_failure(tmp_path)
    class Failing(CanaryFake):
        def generate_scene(self, *args, **kwargs):
            self.calls.append(args)
            raise RuntimeError("falha simulada")
    backend = Failing()
    with pytest.raises(RuntimeError, match="falha simulada"):
        cli.run_canary(plan(), confirm_spend=True, retry_canary=True,
                       backend=backend, canary_root=tmp_path)
    assert len(backend.calls) == 1
    attempt = tmp_path / "retoma-dev-real-pilot-canary-56238667" / "attempt-0002"
    assert (attempt / "failure.json").is_file()
    assert json.loads((attempt / "attempt.json").read_text())["status"] == "failed"


def test_teto_continua_tres_reais(tmp_path):
    result = cli.run_canary(plan(), confirm_spend=False, canary_root=tmp_path)
    assert result["max_authorized_cost_brl"] == "3.00"
    assert cli.CANARY_MAX_COST_BRL == cli.Decimal("3.00")
