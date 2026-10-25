from __future__ import annotations

import copy
import socket
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from app.campaigns import retoma_dev_real as model
from scripts import campaign_retoma_dev_real as cli

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "campaigns" / "retoma-dev-real" / "campaign.json"
PRICING = ROOT / "campaigns" / "retoma-dev-real" / "pricing.json"
AS_OF = datetime.fromisoformat("2026-08-06T21:00:00-03:00")


def campaign():
    return model.load_campaign(CAMPAIGN)


def snapshot():
    return model.load_pricing(PRICING).model_copy(deep=True)


def executable_snapshot(monkeypatch):
    pricing = snapshot()
    for entry in pricing.prices:
        entry.confirmed = True
    pricing.prices[0].aspect_ratio = "9:16"
    monkeypatch.setattr(model, "ACTUAL_VIDEO_ASPECT_RATIO", "9:16")
    return pricing


def test_modelo_configurado_corresponde_ao_snapshot():
    pricing = snapshot()
    video = next(p for p in pricing.prices if p.purpose == "video")
    assert video.model_id == model.VIDEO_ENDPOINT == "fal-ai/veo3.1/fast/image-to-video"


def test_snapshot_vencido_bloqueia_execucao(monkeypatch):
    pricing = executable_snapshot(monkeypatch)
    plan = model.build_plan(campaign(), ROOT, pricing=pricing,
                            as_of=datetime.fromisoformat("2026-08-14T00:00:00-03:00"))
    assert any("snapshot vencido" in blocker for blocker in plan.blockers)


def test_snapshot_nao_confirmado_bloqueia_execucao():
    pricing = snapshot()
    next(p for p in pricing.prices if p.purpose == "video").confirmed = False
    plan = model.build_plan(campaign(), ROOT, pricing=pricing, as_of=AS_OF)
    assert any("preço não confirmado" in blocker for blocker in plan.blockers)


def test_preco_ausente_bloqueia_execucao(monkeypatch):
    pricing = executable_snapshot(monkeypatch)
    next(p for p in pricing.prices if p.purpose == "voice").unit_price = None
    plan = model.build_plan(campaign(), ROOT, pricing=pricing, as_of=AS_OF)
    assert any("preço ausente" in blocker for blocker in plan.blockers)


def test_cambio_ausente_nao_e_inventado(monkeypatch):
    pricing = executable_snapshot(monkeypatch)
    pricing.exchange_rate = None
    plan = model.build_plan(campaign(), ROOT, pricing=pricing, as_of=AS_OF)
    assert plan.exchange_rate is None and plan.total is None
    assert any("câmbio USD/BRL ausente" in blocker for blocker in plan.blockers)


def test_cenas_reutilizadas_nao_sao_cobradas_novamente():
    plan = model.build_plan(campaign(), ROOT, pricing=snapshot(), as_of=AS_OF)
    video = next(line for line in plan.cost_lines if line.provider_id == "video")
    assert video.units == Decimal("48.0")
    assert sum(plan.episode_durations.values()) == 80


def test_caracteres_da_voz_sao_calculados_exatamente():
    counts = model.narration_character_counts(campaign())
    assert counts == {
        "ep01-14-arquivos": 362,
        "ep02-continuar-de-qual-estado": 426,
        "ep03-amanha-sem-ajuda": 425,
    }
    assert sum(counts.values()) == 1213


def test_trilha_compartilhada_nao_e_cobrada_repetidamente():
    plan = model.build_plan(campaign(), ROOT, pricing=snapshot(), as_of=AS_OF)
    music = next(line for line in plan.cost_lines if line.provider_id == "music")
    assert music.units == Decimal("1")
    assert music.subtotal == Decimal("0.200000")


def test_contingencia_e_calculada_separadamente():
    plan = model.build_plan(campaign(), ROOT, pricing=snapshot(), as_of=AS_OF)
    assert plan.subtotal_original == Decimal("5.121300")
    assert plan.contingency_original == Decimal("0.768195")
    assert plan.total_original == Decimal("5.889495")


def test_arredondamento_financeiro_e_deterministico():
    first = model.build_plan(campaign(), ROOT, pricing=snapshot(), as_of=AS_OF)
    second = model.build_plan(campaign(), ROOT, pricing=snapshot(), as_of=AS_OF)
    assert first.total == second.total == Decimal("30.046437")


def test_total_acima_de_200_reais_bloqueia(monkeypatch):
    pricing = executable_snapshot(monkeypatch)
    next(p for p in pricing.prices if p.purpose == "video").unit_price = Decimal("100")
    plan = model.build_plan(campaign(), ROOT, pricing=pricing, as_of=AS_OF)
    assert plan.total > Decimal("200")
    assert any("excede teto" in blocker for blocker in plan.blockers)


def test_dry_run_permanece_sem_rede_e_sem_provider(monkeypatch):
    monkeypatch.setattr(socket, "create_connection", lambda *_a, **_k: pytest.fail("rede acessada"))
    monkeypatch.setattr("app.pipeline.video_provider.get_provider", lambda: pytest.fail("provider chamado"))
    monkeypatch.setattr(cli, "enqueue_with_motor", lambda *_a: pytest.fail("job enfileirado"))
    assert cli.main([]) == 0


def test_nenhuma_credencial_aparece_na_saida(monkeypatch, capsys):
    secret = "CREDENCIAL-FINANCEIRA-SECRETA"
    monkeypatch.setattr(model.settings, "fal_key", secret)
    assert cli.main([]) == 0
    assert secret not in capsys.readouterr().out
