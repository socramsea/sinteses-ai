"""Modo anúncio vertical (totem 1080x1920): compositor de texto, montagem e orquestração."""
from __future__ import annotations

import hashlib
import json
import shutil

import pytest

from app.api.schemas import JobRequest, Scene
from app.config import settings
from app.core.state import Job
from app.pipeline import orchestrator, overlay
from app.pipeline.overlay import AdOverlay, OverlayTextTooLong
from app.pipeline.video_provider import FalProvider

# reaproveita fixtures (Redis falso, settings fixos, espiões) do teste do orquestrador
from tests.test_orchestrator import _pin_settings, _redis, new_job, spy  # noqa: F401

SIZE = (1080, 1920)
FULL = AdOverlay(
    headline="Clínica Sorriso Pleno",
    subheadline="Avaliação completa para toda a família",
    offer="Check-up com 20% de desconto",
    price="R$ 99",
    cta="Agende pelo WhatsApp",
    info="Galeria Central, loja 12 · Seg a Sáb, 8h às 19h",
)


# ------------------------------ compositor -------------------------------- #

def test_todos_os_blocos_ficam_dentro_da_area_segura():
    x0, y0, x1, y1 = overlay.safe_rect(SIZE)
    blocks = overlay.layout(FULL, SIZE)
    assert [b.name for b in blocks] == ["headline", "subheadline", "offer", "price", "cta", "info"]
    for b in blocks:
        bx0, by0, bx1, by1 = b.box
        assert x0 <= bx0 and bx1 <= x1 and y0 <= by0 and by1 <= y1, b.name
    # blocos empilhados sem sobreposição
    for a, b in zip(blocks, blocks[1:]):
        assert a.box[3] <= b.box[1]


def test_texto_nunca_e_cortado_longo_demais_levanta_erro():
    with pytest.raises(OverlayTextTooLong):
        overlay.layout(AdOverlay(headline="Palavra" * 40), SIZE)
    with pytest.raises(OverlayTextTooLong):
        overlay.layout(AdOverlay(headline="x " * 400), SIZE)


def test_fonte_reduz_para_caber_em_vez_de_cortar():
    curto = overlay.layout(AdOverlay(headline="Promoção"), SIZE)[0]
    longo = overlay.layout(AdOverlay(headline="Promoção imperdível de inauguração da loja"), SIZE)[0]
    assert longo.size <= curto.size


def test_render_png_transparente_no_topo_e_texto_embaixo(tmp_path):
    from PIL import Image
    png = overlay.render(FULL, str(tmp_path / "o.png"), SIZE)
    img = Image.open(png)
    assert img.size == SIZE and img.mode == "RGBA"
    alpha = img.getchannel("A")
    assert alpha.crop((0, 0, SIZE[0], 300)).getextrema() == (0, 0)       # topo livre p/ a cena
    assert alpha.crop((0, 1200, SIZE[0], 1700)).getextrema()[1] > 100     # texto/degradê embaixo
    # nada desenhado sobre a barra de disclosure (rodapé)
    x0, y0, x1, y1 = overlay.safe_rect(SIZE)
    assert y1 <= SIZE[1] - 48 - 40


def test_overlay_vazio_nao_tem_conteudo():
    assert not AdOverlay().has_content()
    assert FULL.has_content()


# ------------------------------ idempotência ------------------------------ #

def test_id_de_job_antigo_nao_muda_e_ad_diferencia():
    sem_ad = JobRequest(topic="promo teste", mode="creative",
                        scenes=[Scene(visual_prompt="plano aberto da loja", duration_s=3)])
    payload = {"mode": "creative", "topic": "promo teste", "lang": "pt-BR",
               "formats": ["16:9", "9:16"], "disclosure": True,
               "scenes": [{"visual_prompt": "plano aberto da loja", "duration_s": 3.0,
                           "overlay": None, "narration": None}]}
    esperado = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                         separators=(",", ":")).encode()).hexdigest()[:16]
    assert sem_ad.idempotency_id() == esperado

    com_ad = JobRequest(topic="promo teste", mode="creative",
                        scenes=[Scene(visual_prompt="plano aberto da loja", duration_s=3,
                                      ad=AdOverlay(headline="Oferta"))])
    assert com_ad.idempotency_id() != esperado


# ------------------------------ provider ---------------------------------- #

@pytest.mark.parametrize("aspect,esperado", [(None, "16:9"), ("9:16", "9:16")])
def test_provider_veo_envia_aspecto(monkeypatch, aspect, esperado):
    monkeypatch.setattr(settings, "fal_model_t2v", "fal-ai/veo3/fast")
    enviados = {}
    p = FalProvider.__new__(FalProvider)
    monkeypatch.setattr(p, "_submit", lambda m, payload: enviados.update(payload) or
                        {"status_url": "s", "response_url": "r"}, raising=False)
    monkeypatch.setattr(p, "_poll", lambda s, r: "http://x/v.mp4", raising=False)
    monkeypatch.setattr(FalProvider, "_download", staticmethod(lambda u, d: "clip.mp4"))
    kw = {"aspect_ratio": aspect} if aspect else {}
    p.generate("cena", None, 4, **kw)
    assert enviados["aspect_ratio"] == esperado


# ------------------------------ orquestração ------------------------------ #

def _scenes():
    return [{"visual_prompt": "fachada da clínica ao amanhecer", "duration_s": 4,
             "ad": FULL.model_dump()},
            {"visual_prompt": "recepção acolhedora e iluminada", "duration_s": 4}]


def test_somente_9x16_gera_vertical_nativo(spy, monkeypatch):
    aspectos, chamadas = [], []

    class P:
        def generate(self, prompt, image_url=None, duration_s=None, work_dir=None, aspect_ratio="16:9"):
            aspectos.append(aspect_ratio)
            return f"{work_dir}/c{len(aspectos)}.mp4"

    monkeypatch.setattr(orchestrator, "get_provider", lambda: P())
    monkeypatch.setattr(orchestrator.assembly, "assemble",
                        lambda *a, **k: chamadas.append((a, k)) or a[3])
    job = new_job(mode="creative", formats=["9:16"], scenes=_scenes())
    orchestrator.run(job)
    assert aspectos == ["9:16", "9:16"]
    (args, kw), = chamadas
    assert kw["size"] == (1080, 1920)
    assert kw["ad_overlays"][0]["headline"] == "Clínica Sorriso Pleno" and kw["ad_overlays"][1] is None
    assert job.stage == "DONE"


def test_formatos_antigos_seguem_16x9(spy):
    job = new_job(mode="creative", formats=["16:9", "9:16"], scenes=_scenes())
    orchestrator.run(job)
    assert len(spy.assembled) == 1            # chamada antiga, sem size/ad_overlays
    assert job.stage == "DONE"


# ------------------------------ montagem real ----------------------------- #

@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg ausente")
def test_montagem_real_1080x1920_com_texto(tmp_path):
    from moviepy import ColorClip, VideoFileClip
    from app.pipeline import assembly
    clips = []
    for i in range(2):
        p = str(tmp_path / f"c{i}.mp4")
        ColorClip(size=(540, 960), color=(30, 60, 90), duration=1).write_videofile(
            p, fps=10, codec="libx264", audio=False, logger=None)
        clips.append(p)
    out = assembly.assemble(clips, "", [], str(tmp_path / "m.mp4"), size=SIZE,
                            ad_overlays=[FULL.model_dump(), None])
    v = VideoFileClip(out)
    assert tuple(v.size) == SIZE
    com_texto = v.get_frame(0.5)      # cena 1 tem anúncio
    sem_texto = v.get_frame(1.5)      # cena 2 não tem (só a barra de disclosure)
    faixa = slice(1300, 1700)
    assert abs(com_texto[faixa].astype(int) - sem_texto[faixa].astype(int)).mean() > 5
    # topo da cena intocado pelo overlay
    assert abs(com_texto[:300].astype(int) - sem_texto[:300].astype(int)).mean() < 2
    v.close()


# ------------------------------ briefing ---------------------------------- #

def test_briefing_exemplo_valida_e_todo_prompt_proibe_texto():
    import json as _json
    from scripts.enqueue_anuncio import NO_TEXT, build_request
    brief = _json.load(open("campaigns/anuncios/exemplo-loja.json", encoding="utf-8"))
    req = build_request(brief)
    assert req.formats == ["9:16"] and req.mode == "creative"
    assert all(s.visual_prompt.endswith(NO_TEXT) for s in req.scenes)


def test_briefing_com_texto_longo_aborta_antes_de_gastar():
    from scripts.enqueue_anuncio import build_request
    with pytest.raises(OverlayTextTooLong):
        build_request({"topic": "teste longo", "cenas": [
            {"visual": "plano aberto qualquer", "ad": {"headline": "Z" * 200}}]})
