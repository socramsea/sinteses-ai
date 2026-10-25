import copy
import json

import pytest

from scripts import campaign_retoma


def campaign():
    return campaign_retoma.load_campaign(campaign_retoma.DEFAULT_CAMPAIGN)


def test_manifesto_preserva_conceito_assinatura_e_cta():
    data = campaign()
    assert data["concept"] == "Você não perdeu o código. Perdeu o contexto."
    assert data["signature"] == "Seu projeto lembra. Você continua."
    assert data["destination"] == "https://129.212.147.66/get"
    assert data["protocol"]["participant_limit"] == 10
    assert data["protocol"]["minimum_interval_hours"] == 24
    assert data["protocol"]["confidential_code_required"] is False
    assert len(data["validation_evidence"]) == 4


def test_campanha_tem_avatar_cenario_e_arco_completo():
    data = campaign()
    assert data["avatar"]["name"] == "Lia"
    assert data["world"]["name"] == "Sala de Continuidade"
    assert len(data["scenes"]) == 12
    assert data["avatar"]["voice"] == "Bela"
    assert {s["purpose"] for s in data["scenes"]} >= {
        "retorno", "risco", "conceito obrigatório", "comando",
        "evidências", "cta e assinatura",
    }


def test_bela_e_a_voz_global_da_lia():
    path = campaign_retoma.ROOT / "assets" / "retoma" / "ambassador.json"
    ambassador = json.loads(path.read_text(encoding="utf-8"))
    assert ambassador["ambassador"]["name"] == "Lia"
    assert ambassador["voice"]["public_name"] == "Bela"
    assert ambassador["voice"]["voice_id"] == "ttv-voice-2026071207181826-s42lgYmp"
    assert ambassador["voice"]["mapping_status"] == "verified_by_acoustic_match"


def test_lia_usa_uniforme_preto_com_marca_retoma():
    path = campaign_retoma.ROOT / "assets" / "retoma" / "ambassador.json"
    ambassador = json.loads(path.read_text(encoding="utf-8"))
    wardrobe = ambassador["ambassador"]["wardrobe"]
    assert "black" in wardrobe
    assert "Retoma symbol" in wardrobe
    assert "no RETOMA wordmark" in wardrobe
    reference = campaign_retoma.ROOT / ambassador["ambassador"]["visual_reference"]
    assert reference.exists()


def test_estimativa_fica_abaixo_de_14_dolares():
    estimate = campaign_retoma.estimate_usd(campaign())
    assert estimate["seconds"] == 48
    assert estimate["total"] <= 14


def test_hash_muda_quando_narracao_muda():
    data = campaign()
    original = campaign_retoma.build_request(data)
    changed = copy.deepcopy(data)
    changed["scenes"][0]["narration"] += " Agora."
    assert original.idempotency_id() != campaign_retoma.build_request(changed).idempotency_id()


def test_valida_teto_de_cenas(monkeypatch):
    data = campaign()
    request = campaign_retoma.build_request(data)
    monkeypatch.setattr(campaign_retoma.budget.settings, "job_max_scenes", 11)
    with pytest.raises(ValueError, match="JOB_MAX_SCENES"):
        campaign_retoma.validate(data, request)
