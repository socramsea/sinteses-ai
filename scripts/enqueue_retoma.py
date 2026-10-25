"""Campanha Retoma Reels v1 — aquisição da turma Beta 10.

Uso seguro:
    python -m scripts.enqueue_retoma --dry-run

Geração paga, somente após revisar custo e limite de cenas:
    python -m scripts.enqueue_retoma --enqueue

Os clipes não contêm texto nem logotipo gerado pelo provider. A identidade e os
textos entram na pós-produção com ``python -m scripts.render_retoma_reels``.
"""
from __future__ import annotations

import argparse

from app.api.schemas import JobRequest, Scene
from app.core import budget
from app.core.state import Job, enqueue

LOOK = (
    "premium cinematic technology commercial, photorealistic, controlled slow "
    "camera movement, realistic developer workspace, deep forest green and warm "
    "paper-white practical lighting with one subtle coral accent, shallow depth "
    "of field, natural skin and hands, precise composition for a vertical social "
    "media ad, no readable text, no captions, no subtitles, no logos, no brands, "
    "no watermarks"
)

# Kling aceita 4/6/8s. Seis planos de 4s produzem um Reels de 24s.
SHOTS: list[dict[str, object]] = [
    {
        "duration": 4.0,
        "prompt": (
            "Night interior. A junior software developer returns to a quiet desk "
            "after time away and sits before a large monitor filled with softly "
            "blurred code-like shapes. The person pauses, unsure where to begin. "
            "Slow push-in from behind, face not identifiable"
        ),
        "narration": "Você volta ao projeto. Mas o contexto ficou para trás.",
        "purpose": "gancho: reconhecer a desorientação",
    },
    {
        "duration": 4.0,
        "prompt": (
            "Extreme close-up of hands hovering over a keyboard while several "
            "abstract terminal windows and branching version-control shapes glow "
            "out of focus on the monitor. Subtle tension, restrained motion, dark "
            "room, coral warning reflection on one key"
        ),
        "narration": "E a dúvida vira risco no código, no Git e no deploy.",
        "purpose": "risco operacional",
    },
    {
        "duration": 4.0,
        "prompt": (
            "The monitor clears into a calm terminal-like dark interface with one "
            "empty command line and structured blank panels. The developer types "
            "a short command, but every character remains intentionally unreadable. "
            "Lighting changes from anxious red to stable deep green"
        ),
        "narration": "A Retoma recupera o estado real do trabalho.",
        "purpose": "virada: comando retoma status",
    },
    {
        "duration": 4.0,
        "prompt": (
            "Four precise modular blocks organize around a clear central corridor "
            "on a dark digital workspace, inspired by operational evidence and "
            "continuity but not forming any logo. One small coral module marks the "
            "current position. Elegant macro camera movement"
        ),
        "narration": "Tarefa, decisões, evidências e próximo passo.",
        "purpose": "prova do produto",
    },
    {
        "duration": 4.0,
        "prompt": (
            "The same developer now works with confidence and deliberate rhythm. "
            "A clean single window is in focus but contains no readable text. Calm "
            "morning light enters the workspace, stabilized side tracking shot, "
            "subtle sense of forward momentum"
        ),
        "narration": "Você continua do ponto certo, com direção verificável.",
        "purpose": "resultado humano",
    },
    {
        "duration": 4.0,
        "prompt": (
            "Minimal deep forest-green studio background, nearly flat, with a "
            "soft paper-white pool of light and generous centered negative space. "
            "A small coral square enters and stops once near the lower center. "
            "Premium brand-film ending, no objects, no typography"
        ),
        "narration": "Retoma. Seu projeto lembra. Você continua.",
        "purpose": "assinatura e chamada Beta 10",
    },
]

TOPIC = "Retoma — Reels Beta 10 — Seu projeto lembra"
FORMATS = ["9:16"]


def build() -> tuple[JobRequest, list[dict]]:
    scenes: list[Scene] = []
    for shot in SHOTS:
        scene = Scene(
            visual_prompt=f"{shot['prompt']}, {LOOK}",
            duration_s=float(shot["duration"]),
        )
        scene.narration = str(shot["narration"])
        scenes.append(scene)

    request = JobRequest(
        topic=TOPIC,
        lang="pt-BR",
        formats=FORMATS,
        mode="creative",
        scenes=scenes,
        disclosure=True,
    )
    return request, [scene.model_dump() for scene in request.scenes]


def estimate() -> tuple[int, float, int]:
    cap = budget.settings.job_max_scenes
    generated = min(len(SHOTS), cap)
    return generated, generated * budget.COST_PER_CLIP_BRL, cap


def print_plan(request: JobRequest) -> None:
    generated, estimated, cap = estimate()
    print("RETOMA REELS V1 — PLANO DE GERAÇÃO\n")
    for index, shot in enumerate(SHOTS, start=1):
        marker = "OK" if index <= cap else "X "
        print(
            f"{marker}  {index}/6  {shot['duration']:.0f}s  "
            f"{shot['purpose']}\n"
            f"      VO: {shot['narration']}"
        )

    print(
        f"\n{generated} de {len(SHOTS)} planos · "
        f"{sum(float(s['duration']) for s in SHOTS[:generated]):.0f}s · "
        f"estimativa R${estimated:.2f}"
    )
    print(
        f"referência do motor: R${budget.COST_PER_CLIP_BRL:.2f}/clipe "
        "(o custo real do provider pode ser maior)"
    )
    print(f"teto por job: R${budget.settings.job_budget_brl_max:.2f}")
    print(f"job_id: {request.idempotency_id()}")
    print(f"saída esperada: out/{request.idempotency_id()}/video_9x16.mp4")

    if len(SHOTS) > cap:
        print(
            f"\nBLOQUEIO: JOB_MAX_SCENES={cap}, mas a campanha exige "
            f"{len(SHOTS)} cenas. Ajuste o teto para {len(SHOTS)} antes de "
            "enfileirar; do contrário, o CTA final será cortado."
        )
    elif estimated > budget.settings.job_budget_brl_max:
        print(
            "\nBLOQUEIO: a estimativa ultrapassa JOB_BUDGET_BRL_MAX. "
            "Aumente o teto apenas se você aceitar conscientemente o custo."
        )
    else:
        print("\nPLANO APTO PARA ENFILEIRAMENTO.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Planeja ou enfileira a campanha Retoma Reels v1."
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--dry-run",
        action="store_true",
        help="exibe planos, custo, limites e job_id sem chamar provider",
    )
    action.add_argument(
        "--enqueue",
        action="store_true",
        help="enfileira a geração paga depois das validações",
    )
    args = parser.parse_args()

    request, scene_dicts = build()
    print_plan(request)

    # Segurança: sem --enqueue, o comportamento é sempre dry-run.
    if not args.enqueue:
        return

    generated, estimated, cap = estimate()
    if len(SHOTS) > cap:
        raise SystemExit("Geração cancelada: JOB_MAX_SCENES cortaria a campanha.")
    if estimated > budget.settings.job_budget_brl_max:
        raise SystemExit("Geração cancelada: custo estimado acima do teto do job.")

    job = Job(
        job_id=request.idempotency_id(),
        topic=request.topic,
        lang=request.lang,
        formats=request.formats,
        mode=request.mode,
        scenes=scene_dicts,
        disclosure=request.disclosure,
    )
    enqueue(job)
    print(f"\nENFILEIRADO: job_id={job.job_id}")
    print(f"Acompanhe a geração e aguarde: out/{job.job_id}/video_9x16.mp4")
    print("Depois execute:")
    print(f"  python -m scripts.render_retoma_reels --job-id {job.job_id}")


if __name__ == "__main__":
    main()
