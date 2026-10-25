"""Entrada única da campanha cinematográfica Retoma Beta 10.

Sem opção, ou com --dry-run, apenas valida e imprime o plano. --execute persiste
o mesmo Job criativo consumido pelo worker do Motor Síntese; não chama a fal
diretamente e não cria um pipeline paralelo.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.api.schemas import JobRequest, Scene
from app.core import budget
from app.core.state import Job, enqueue

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAMPAIGN = ROOT / "campaigns" / "retoma-beta10" / "campaign.json"
USD_CAP = 14.0
VIDEO_USD_PER_SECOND = 0.10  # Veo Fast 720/1080p, áudio explicitamente desligado
MINIMAX_USD_PER_1K_CHARS = 0.10
STABLE_AUDIO_USD_PER_RENDER = 0.20
CONTINGENCY_USD = 3.50


def load_campaign(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    required = {"concept", "signature", "destination", "offer", "avatar", "world", "scenes"}
    missing = required - data.keys()
    if missing:
        raise ValueError(f"campanha incompleta: {sorted(missing)}")
    if data["concept"] != "Você não perdeu o código. Perdeu o contexto.":
        raise ValueError("conceito obrigatório foi alterado")
    if data["signature"] != "Seu projeto lembra. Você continua.":
        raise ValueError("assinatura obrigatória foi alterada")
    if data["destination"] != "https://129.212.147.66/get":
        raise ValueError("destino do Beta 10 foi alterado")
    return data


def build_request(campaign: dict) -> JobRequest:
    continuity = ", ".join([
        campaign["avatar"]["continuity"],
        campaign["world"]["continuity"],
        campaign["look"],
    ])
    scenes = [
        Scene(
            visual_prompt=f"{scene['visual']} {continuity}",
            duration_s=float(scene["duration_s"]),
            narration=scene.get("narration"),
            overlay=scene.get("purpose"),
        )
        for scene in campaign["scenes"]
    ]
    return JobRequest(
        topic="Retoma — campanha cinematográfica Beta 10",
        mode="creative",
        lang="pt-BR",
        formats=["16:9", "9:16", "1:1"],
        scenes=scenes,
        disclosure=True,
    )


def estimate_usd(campaign: dict) -> dict[str, float]:
    seconds = sum(float(scene["duration_s"]) for scene in campaign["scenes"])
    chars = sum(len(scene.get("narration") or "") for scene in campaign["scenes"])
    video = seconds * VIDEO_USD_PER_SECOND
    voice = (chars / 1000.0) * MINIMAX_USD_PER_1K_CHARS
    music = STABLE_AUDIO_USD_PER_RENDER
    return {
        "seconds": seconds,
        "video": video,
        "voice": voice,
        "music": music,
        "contingency": CONTINGENCY_USD,
        "total": video + voice + music + CONTINGENCY_USD,
    }


def validate(campaign: dict, request: JobRequest) -> dict[str, float]:
    estimate = estimate_usd(campaign)
    if len(request.scenes or []) > budget.settings.job_max_scenes:
        raise ValueError(
            f"campanha tem {len(request.scenes or [])} cenas, acima de "
            f"JOB_MAX_SCENES={budget.settings.job_max_scenes}"
        )
    if estimate["total"] > USD_CAP:
        raise ValueError(
            f"estimativa US${estimate['total']:.2f} excede teto US${USD_CAP:.2f}"
        )
    internal_brl = len(request.scenes or []) * budget.COST_PER_CLIP_BRL
    if internal_brl > budget.settings.job_budget_brl_max:
        raise ValueError(
            f"guard interno R${internal_brl:.2f} excede teto "
            f"R${budget.settings.job_budget_brl_max:.2f}"
        )
    return estimate


def print_plan(campaign: dict, request: JobRequest, estimate: dict[str, float]) -> None:
    print("RETOMA BETA 10 — CAMPANHA-MÃE")
    print(f"conceito:   {campaign['concept']}")
    print(f"assinatura: {campaign['signature']}")
    print(f"avatar:     {campaign['avatar']['name']}")
    print(f"cenário:    {campaign['world']['name']}")
    print(f"job_id:     {request.idempotency_id()}\n")
    for index, scene in enumerate(campaign["scenes"], 1):
        print(f"{index:02d}  {scene['duration_s']}s  {scene['purpose']}")
        print(f"    VO: {scene['narration']}")
    print(f"\nvídeo:       US${estimate['video']:.2f} ({estimate['seconds']:.0f}s)")
    print(f"voz:         US${estimate['voice']:.2f}")
    print(f"trilha:      US${estimate['music']:.2f}")
    print(f"contingência: US${estimate['contingency']:.2f}")
    print(f"TOTAL MÁX.:  US${estimate['total']:.2f} / teto US${USD_CAP:.2f}")
    print(f"guard motor: R${len(request.scenes or []) * budget.COST_PER_CLIP_BRL:.2f}")
    print("derivados: 16:9, 9:16, 1:1, Reels e Stories sem nova geração")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default=str(DEFAULT_CAMPAIGN))
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--dry-run", action="store_true")
    action.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    campaign = load_campaign(Path(args.campaign))
    request = build_request(campaign)
    estimate = validate(campaign, request)
    print_plan(campaign, request, estimate)
    if not args.execute:
        print("\nDRY-RUN: nenhum provider foi chamado.")
        return

    scenes = [scene.model_dump(mode="json") for scene in request.scenes or []]
    job = Job(
        job_id=request.idempotency_id(), topic=request.topic, lang=request.lang,
        formats=request.formats, mode=request.mode, scenes=scenes,
        disclosure=request.disclosure,
    )
    enqueue(job)
    print(f"\nENFILEIRADO NO MOTOR: {job.job_id}")
    print(f"acompanhe em GET /jobs/{job.job_id}")


if __name__ == "__main__":
    main()
