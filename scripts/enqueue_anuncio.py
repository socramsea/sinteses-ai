"""Enfileira um anúncio vertical (totem 1080x1920) a partir de um briefing JSON.

Uso:
    python -m scripts.enqueue_anuncio campaigns/anuncios/exemplo-loja.json            # só valida e estima
    python -m scripts.enqueue_anuncio campaigns/anuncios/exemplo-loja.json --confirmar # gasta de verdade

Regras:
  - A IA nunca escreve texto: todo prompt visual termina com NO_TEXT e os textos
    (título, oferta, preço, CTA, endereço) são desenhados por app.pipeline.overlay.
  - Os textos são validados ANTES de gastar: texto que não cabe na área segura aborta.
  - Sem --confirmar nada é enfileirado (nem gasto).
"""
from __future__ import annotations

import argparse
import json
import sys

from app.api.schemas import JobRequest, Scene
from app.core import budget
from app.pipeline import overlay

NO_TEXT = (" Sem qualquer texto, letras, palavras, placas, legendas, números "
           "ou marcas escritas visíveis na cena. Nenhuma tela com texto legível.")

CATEGORIAS_REGULADAS = {
    "saude": "Publicidade de serviços de saúde é restrita pelos conselhos (CFM/CRO/CRN…): "
             "confirme preço, promoção, 'antes e depois' e promessas de resultado antes de veicular.",
}


def build_request(brief: dict) -> JobRequest:
    scenes = []
    for c in brief["cenas"]:
        ad = overlay.AdOverlay(**c["ad"]) if c.get("ad") else None
        if ad:
            overlay.layout(ad)          # levanta OverlayTextTooLong se o texto não couber
        scenes.append(Scene(visual_prompt=c["visual"].rstrip() + NO_TEXT,
                            duration_s=float(c.get("segundos", 4)),
                            narration=c.get("narracao"), ad=ad))
    return JobRequest(topic=brief["topic"], mode="creative", formats=["9:16"], scenes=scenes)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("briefing")
    ap.add_argument("--confirmar", action="store_true", help="enfileira e gasta de verdade")
    args = ap.parse_args(argv)
    brief = json.load(open(args.briefing, encoding="utf-8"))
    req = build_request(brief)
    custo = len(req.scenes) * budget.COST_PER_CLIP_BRL
    aviso = CATEGORIAS_REGULADAS.get(brief.get("categoria", ""))
    print(f"job_id: {req.idempotency_id()}  cenas: {len(req.scenes)}  custo estimado: R$ {custo:.2f}")
    if aviso:
        print("ATENÇÃO:", aviso)
    if not args.confirmar:
        print("Validado. Nada foi enfileirado (use --confirmar).")
        return 0
    from app.core.state import Job, enqueue
    enqueue(Job(job_id=req.idempotency_id(), topic=req.topic, lang=req.lang, formats=req.formats,
                mode=req.mode, scenes=[s.model_dump(mode="json") for s in req.scenes],
                disclosure=req.disclosure))
    print("Enfileirado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
