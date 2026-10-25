import builtins
import wave
import json
import runpy
import socket
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.campaigns import jacob_soul_bastidores as model
from scripts import campaign_jacob_soul as cli


def manifest():
    return json.loads(cli.DEFAULT_CAMPAIGN.read_text(encoding="utf-8"))


def test_manifest_and_timeline(tmp_path):
    campaign = model.load_campaign(cli.DEFAULT_CAMPAIGN)
    assert campaign.format.model_dump() == dict(aspect_ratio="16:9", width=1920, height=1080, fps=30)
    plan = model.build_plan(campaign, tmp_path)
    assert plan["editorial_duration_s"] == 162
    assert plan["total_frames"] == 4860
    assert [s["start_frame"] for s in plan["scenes"]] == [0, 300, 750, 1290, 1890, 2430, 2970, 3510, 4410]
    assert all(s["provider_duration_s"] is None for s in plan["scenes"])
    assert model.Campaign.model_validate_json(campaign.model_dump_json()) == campaign


@pytest.mark.parametrize("mutation", [
    lambda d: d["format"].update(aspect_ratio="9:16"),
    lambda d: d["format"].update(width=1080),
    lambda d: d["format"].update(fps=24),
    lambda d: d["scenes"][0].update(provider_duration_s=8),
    lambda d: d["scenes"][0].update(editorial_duration_s=0),
    lambda d: d["scenes"][0].update(kind="veo"),
    lambda d: d["music"].update(kind="stable_audio"),
    lambda d: d["music"].update(path="https://example.com/music.wav"),
    lambda d: d["scenes"][0].update(photos=["assets/jacob-soul/../../secret"]),
    lambda d: d["scenes"].pop(),
    lambda d: d["scenes"][6].update(photos=["assets/jacob-soul/photos/one.jpg"]),
])
def test_invalid_manifests(mutation):
    data = manifest()
    mutation(data)
    with pytest.raises(ValidationError):
        model.Campaign.model_validate(data)


def test_dry_run_without_network_providers_or_retoma(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        pytest.fail("external operation attempted")

    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        assert not any(word in name.lower() for word in (
            "retoma", "provider", "fal_client", "redis", "stable_audio", "veo", "subprocess"
        )), name
        return original(name, *args, **kwargs)

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(builtins, "__import__", guarded)
    # Fresh module evaluation also checks imports, not just the cached CLI.
    namespace = runpy.run_path(str(Path(cli.__file__)))
    runpy.run_path(str(Path(model.__file__)))
    assert namespace["main"]([]) == 0
    assert "Custo pago R$ 0,00" in capsys.readouterr().out


def test_photo_motion_and_external_music_have_no_provider(tmp_path):
    plan = model.build_plan(model.load_campaign(cli.DEFAULT_CAMPAIGN), tmp_path)
    assert plan["provider_calls"] == []
    assert plan["paid_cost_brl"] == "0.00"
    assert all(s["renderer"] == "local_photo_motion" for s in plan["scenes"])
    assert plan["music"]["kind"] == "external"


def test_fingerprints_and_missing_assets(tmp_path):
    campaign = model.load_campaign(cli.DEFAULT_CAMPAIGN)
    first = model.build_plan(campaign, tmp_path)
    assert first == model.build_plan(campaign, tmp_path)
    assert len(first["blockers"]) == 12
    assert first["status"] == "blocked"
    assert model.fingerprint({"a": 1, "b": 2}) == model.fingerprint({"b": 2, "a": 1})
    for relative in first["assets"]:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test fixture; not certified media")
    write_wav(tmp_path / campaign.music.path, 162)
    complete = model.build_plan(campaign, tmp_path)
    assert complete["blockers"] == []
    assert complete["fingerprint"] != first["fingerprint"]
    photo = tmp_path / campaign.scenes[0].photos[0]
    photo.write_bytes(b"changed content")
    changed = model.build_plan(campaign, tmp_path)
    assert changed["scenes"][0]["fingerprint"] != complete["scenes"][0]["fingerprint"]
    assert changed["scenes"][1]["fingerprint"] == complete["scenes"][1]["fingerprint"]


def test_empty_and_escaped_assets_are_blockers(tmp_path):
    campaign = model.load_campaign(cli.DEFAULT_CAMPAIGN)
    photo = tmp_path / campaign.scenes[0].photos[0]
    photo.parent.mkdir(parents=True)
    photo.touch()
    assert f"empty: {campaign.scenes[0].photos[0]}" in model.build_plan(campaign, tmp_path)["blockers"]
    photo.unlink()
    photo.symlink_to(tmp_path / "outside.jpg")
    assert f"outside_asset_root: {campaign.scenes[0].photos[0]}" in model.build_plan(campaign, tmp_path)["blockers"]


def test_no_retoma_invariants():
    for path in (Path(model.__file__), Path(cli.__file__), cli.DEFAULT_CAMPAIGN):
        text = path.read_text(encoding="utf-8").lower()
        assert all(word not in text for word in ("retoma_dev_real", "lia", "bela", "beta10", "beta 10", "sala de continuidade", "9:16"))


def test_cli_invalid_manifest(tmp_path, capsys):
    path = tmp_path / "invalid.json"
    path.write_text("{}")
    assert cli.main(["--campaign", str(path)]) == 2
    assert "MANIFESTO INVÁLIDO" in capsys.readouterr().out


@pytest.mark.parametrize("name", [
    "test_manifesto_preserva_conceito_assinatura_e_cta",
    "test_campanha_tem_avatar_cenario_e_arco_completo",
    "test_hash_muda_quando_narracao_muda",
])
def test_existing_retoma_regressions(name):
    # Execute existing assertions unchanged, within the requested single test command.
    existing = runpy.run_path(str(cli.ROOT / "tests/test_campaign_retoma.py"))
    existing[name]()


def write_wav(path, duration):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\0\0" * round(8000 * duration))


@pytest.mark.parametrize("duration,blocked", [(161, False), (162, False), (163, False), (160.9, True), (163.1, True)])
def test_editorial_audio_tolerance(tmp_path, duration, blocked):
    campaign = model.load_campaign(cli.DEFAULT_CAMPAIGN)
    write_wav(tmp_path / campaign.music.path, duration)
    plan = model.build_plan(campaign, tmp_path)
    assert plan["audio_duration_s"] == duration
    assert any("editorial_duration_mismatch" in b for b in plan["blockers"]) == blocked


def test_real_audio_alignment():
    plan = model.build_plan(model.load_campaign(cli.DEFAULT_CAMPAIGN), cli.ROOT)
    assert plan["duration_difference_s"] <= 1
    assert plan["blockers"] == []


def test_local_motion_without_provider(monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert not any(s in name for s in ("provider", "fal_client", "redis", "retoma", "veo", "stable_audio"))
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    from app.campaigns.jacob_soul_local import Timeline
    campaign = model.load_campaign(cli.DEFAULT_CAMPAIGN)
    timeline = Timeline(campaign, cli.ROOT)
    for time in (0, 9.6, 10, 10.4, 30, 50, 70, 90, 107.6, 108, 108.4, 130, 154.1, 154.5, 154.9):
        assert timeline.frame(time).size == (1920, 1080)
    assert timeline.frame(0).tobytes() != timeline.frame(9).tobytes()
    assert timeline.frame(11).tobytes() != timeline.frame(19).tobytes()


def test_render_refuses_editorial_blocker(tmp_path):
    from app.campaigns.jacob_soul_local import render_preview
    campaign = model.load_campaign(cli.DEFAULT_CAMPAIGN)
    write_wav(tmp_path / campaign.music.path, 150)
    with pytest.raises(ValueError, match="editorial_duration_mismatch"):
        render_preview(campaign, tmp_path)


def test_preview_media():
    from app.campaigns.jacob_soul_local import PREVIEW_RELATIVE, probe
    path = cli.ROOT / PREVIEW_RELATIVE
    if not path.exists():
        pytest.skip("Generate the local 20s preview before media integration validation")
    info = probe(path)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert (video["width"], video["height"]) == (1920, 1080)
    assert video["avg_frame_rate"] == "30/1"
    assert video["nb_frames"] == "600"
    assert video["codec_name"] == "h264"
    assert video["pix_fmt"] == "yuv420p"
    assert (audio["codec_name"], audio["channels"], audio["sample_rate"]) == ("aac", 2, "48000")
    assert abs(float(info["format"]["duration"]) - 20) < 0.1
    data = path.read_bytes()
    assert data.index(b"moov") < data.index(b"mdat")
