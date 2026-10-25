from __future__ import annotations

import copy
import json
import socket
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.campaigns import retoma_dev_real as model
from scripts import campaign_retoma_dev_real as cli

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN_PATH = ROOT / "campaigns" / "retoma-dev-real" / "campaign.json"


def load():
    return model.load_campaign(CAMPAIGN_PATH)


def calibrated(monkeypatch):
    campaign = load().model_copy(deep=True)
    pricing = model.load_pricing(ROOT / "campaigns" / "retoma-dev-real" / "pricing.json").model_copy(deep=True)
    for price in pricing.prices:
        price.confirmed = True
    pricing.prices[0].aspect_ratio = "9:16"
    monkeypatch.setattr(model, "ACTUAL_VIDEO_ASPECT_RATIO", "9:16")
    monkeypatch.setattr(model, "load_pricing", lambda _path: pricing)
    return campaign


class FakeBackend:
    def __init__(self, fail_episode: str | None = None):
        self.scene_calls = []
        self.voice_calls = []
        self.music_calls = 0
        self.assemble_calls = []
        self.fail_episode = fail_episode

    def generate_scene(self, scene, fingerprint):
        self.scene_calls.append((scene.id, fingerprint))
        return f"fake/scenes/{fingerprint}.mp4"

    def synthesize_voice(self, episode, voice):
        self.voice_calls.append((episode.id, voice.name))
        return f"fake/voice/{episode.id}.aac"

    def generate_music(self, campaign):
        self.music_calls += 1
        return "fake/audio/identity.wav"

    def assemble_episode(self, manifest):
        episode_id = manifest["episode_id"]
        self.assemble_calls.append(episode_id)
        if self.fail_episode == episode_id:
            self.fail_episode = None
            raise RuntimeError("falha simulada")
        return {name: f"fake/out/{episode_id}/{name}" for name in manifest["outputs"]}


def test_01_json_valido_e_aceito():
    campaign = load()
    assert campaign.campaign_id == "retoma-dev-real-pilot"
    assert len(campaign.episodes) == 3


def test_02_json_incompleto_e_recusado():
    data = json.loads(CAMPAIGN_PATH.read_text(encoding="utf-8"))
    del data["positioning"]["ai_disclosure"]
    with pytest.raises(ValidationError):
        model.Campaign.model_validate(data)


def test_03_dry_run_nao_chama_provider(monkeypatch):
    monkeypatch.setattr("app.pipeline.video_provider.get_provider", lambda: pytest.fail("provider chamado"))
    assert cli.main([]) == 0


def test_04_dry_run_nao_enfileira_job(monkeypatch):
    monkeypatch.setattr(cli, "enqueue_with_motor", lambda *_: pytest.fail("enqueue chamado"))
    assert cli.main([]) == 0


def test_05_dry_run_nao_faz_rede(monkeypatch):
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: pytest.fail("rede acessada"))
    assert cli.main([]) == 0


def test_06_execute_e_obrigatorio_para_enfileirar(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "enqueue_with_motor", lambda plan: calls.append(plan))
    assert cli.main([]) == 0
    assert calls == []


def test_07_snapshot_migrado_e_calibrado():
    plan = model.build_plan(load(), ROOT)
    assert plan.executable
    assert next(line for line in plan.cost_lines if line.provider_id == "video").confirmed


def test_08_orcamento_excedido_bloqueia_execucao(monkeypatch):
    plan = model.build_plan(calibrated(monkeypatch), ROOT, budget_limit_brl=1.0)
    assert any("excede teto" in blocker for blocker in plan.blockers)


def test_09_limite_de_cenas_bloqueia_campanha_incompleta(monkeypatch):
    plan = model.build_plan(calibrated(monkeypatch), ROOT, scene_limit=11)
    assert any("12 cenas únicas" in blocker for blocker in plan.blockers)


def test_10_job_ids_sao_deterministicos():
    a = model.build_plan(load(), ROOT)
    b = model.build_plan(load(), ROOT)
    assert a.job_ids == b.job_ids
    assert len(set(a.job_ids.values())) == 3


def test_11_cenas_compartilhadas_sao_reutilizadas(monkeypatch):
    plan = model.build_plan(calibrated(monkeypatch), ROOT)
    backend = FakeBackend()
    model.execute_plan(plan, backend)
    assert len(backend.scene_calls) == len(plan.campaign.scenes) == 12
    assert set(plan.reused_scene_ids) == {
        "shared_lia_hook", "shared_terminal_state", "shared_evidence", "shared_endcard"
    }


def test_12_lia_mantem_mesma_referencia():
    plan = model.build_plan(load(), ROOT)
    refs = {m["character"]["reference"] for m in plan.output_manifests.values()}
    assert refs == {"assets/retoma/lia-reference-black-symbol-v2.png"}


def test_13_bela_mantem_mesma_configuracao():
    plan = model.build_plan(load(), ROOT)
    voices = {(m["voice"]["name"], m["voice"]["config"]) for m in plan.output_manifests.values()}
    assert voices == {("Bela", "assets/retoma/ambassador.json")}


def test_14_sala_mantem_mesma_referencia():
    plan = model.build_plan(load(), ROOT)
    rooms = {(m["world"]["name"], m["world"]["reference"]) for m in plan.output_manifests.values()}
    assert rooms == {("Sala de Continuidade", "assets/retoma/lia-reference-black-symbol-v2.png")}


def test_15_todos_episodios_sao_9x16():
    plan = model.build_plan(load(), ROOT)
    assert {m["format"] for m in plan.output_manifests.values()} == {"9:16"}


def test_16_duracoes_sao_aceitas_pelo_provider():
    campaign = load()
    assert {scene.duration_s for scene in campaign.scenes} <= model.SUPPORTED_SCENE_DURATIONS
    assert all(duration in {24.0, 28.0} for duration in model.build_plan(campaign, ROOT).episode_durations.values())


def test_17_cta_beta10_esta_presente():
    campaign = load()
    assert campaign.beta10.cta == "Candidate-se ao Beta 10."
    assert campaign.beta10.destination == "https://129.212.147.66/get"
    assert campaign.episodes[-1].cta == campaign.beta10.cta


def test_18_disclosure_ia_esta_presente():
    campaign = load()
    assert "personagem digital" in campaign.positioning.ai_disclosure
    assert all(m["disclosure"] for m in model.build_plan(campaign, ROOT).output_manifests.values())


def test_19_terminal_nao_expoe_credencial(monkeypatch, capsys):
    secret = "SEGREDO-QUE-NAO-PODE-APARECER"
    monkeypatch.setattr(model.settings, "fal_key", secret)
    assert cli.main([]) == 0
    assert secret not in capsys.readouterr().out


def test_20_providers_simulados_permitem_fluxo_sem_custo(monkeypatch):
    plan = model.build_plan(calibrated(monkeypatch), ROOT, budget_limit_brl=1000)
    assert plan.executable
    result = model.execute_plan(plan, FakeBackend())
    assert set(result) == {episode.id for episode in plan.campaign.episodes}
    assert all(manifest["status"] == "complete" for manifest in result.values())


def test_21_falha_retomada_nao_regenera_cenas_aprovadas(monkeypatch):
    plan = model.build_plan(calibrated(monkeypatch), ROOT, budget_limit_brl=1000)
    checkpoint = model.ExecutionCheckpoint()
    backend = FakeBackend(fail_episode="ep02-continuar-de-qual-estado")
    with pytest.raises(RuntimeError, match="falha simulada"):
        model.execute_plan(plan, backend, checkpoint)
    generated_before = list(backend.scene_calls)
    assert checkpoint.completed_episodes.keys() == {"ep01-14-arquivos"}
    model.execute_plan(plan, backend, checkpoint)
    generated_after = backend.scene_calls[len(generated_before):]
    assert {scene_id for scene_id, _ in generated_after} == {
        "ep3_close_project", "ep3_time_passage", "ep3_next"
    }


def test_22_tres_manifestos_de_saida_sao_completos():
    manifests = model.build_plan(load(), ROOT).output_manifests
    assert len(manifests) == 3
    required = {
        "episode_id", "job_id", "format", "duration_s", "character", "voice", "world",
        "scene_artifacts", "outputs", "thumbnail", "instagram_caption", "linkedin_text",
        "cta", "disclosure", "source_refs", "status",
    }
    assert all(required <= set(manifest) for manifest in manifests.values())
    assert all(set(manifest["outputs"]) == set(load().assembly.outputs) for manifest in manifests.values())
