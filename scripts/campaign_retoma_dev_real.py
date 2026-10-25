"""Piloto da série Mente Operacional na Era da IA.

Sem ``--execute`` este comando é estritamente local: valida manifesto/assets,
calcula o plano e imprime bloqueios. Não importa Redis nem instancia providers.
``--execute`` só enfileira no Motor Síntese depois de todos os gates passarem.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Callable

from app.campaigns.retoma_dev_real import (
    CampaignPlan, build_plan, load_campaign, narration_character_counts,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAMPAIGN = ROOT / "campaigns" / "retoma-dev-real" / "campaign.json"
CANARY_MAX_COST_BRL = Decimal("3.00")
CANARY_ENDPOINT = "fal-ai/veo3.1/fast/image-to-video"
FAL_REQUESTS_URL = "https://api.fal.ai/v1/models/requests/by-endpoint"
FAL_BILLING_URL = "https://api.fal.ai/v1/models/billing-events"


def _money(value: float | None) -> str:
    return "NÃO CONFIRMADO" if value is None else f"R${value:.2f}"


def _price(value, currency: str) -> str:
    if value is None:
        return "NÃO CONFIRMADO"
    prefix = "US$" if currency == "USD" else "R$"
    return f"{prefix}{value:.6f}"


def print_plan(plan: CampaignPlan) -> None:
    campaign = plan.campaign
    scenes = {scene.id: scene for scene in campaign.scenes}
    print("RETOMA DEV REAL — PILOTO")
    print(f"série:       {campaign.series.name} ({campaign.series.type})")
    print(f"personagem:  {campaign.positioning.character_intro}")
    print(f"referência:  {campaign.character.visual_reference}")
    print(f"voz:         {campaign.voice.name} • {campaign.voice.config_asset}")
    print(f"cenário:     {campaign.world.name} • {campaign.world.reference}")
    print(f"formato:     {campaign.format.primary} • {campaign.format.width}x{campaign.format.height}")
    print(f"disclosure:  {campaign.positioning.ai_disclosure}")
    if plan.pricing:
        print(f"snapshot:    campaigns/retoma-dev-real/pricing.json • consulta={plan.pricing.retrieved_at.isoformat()}")
    print("\nEPISÓDIOS")
    for index, episode in enumerate(campaign.episodes, 1):
        print(f"{index}. {episode.title}")
        print(f"   id={episode.id} job_id={plan.job_ids[episode.id]} duração={plan.episode_durations[episode.id]:.0f}s")
        print(f"   comandos: {', '.join(episode.commands)}")
        print(f"   saída: {episode.output_manifest}")
        print(f"   voz: {narration_character_counts(campaign)[episode.id]} caracteres")
        episode_cost = plan.episode_costs[episode.id]
        if episode_cost is None:
            print("   custo alocado: NÃO CONFIRMADO")
        else:
            percent = plan.pricing.contingency.percent if plan.pricing else 0
            with_margin = episode_cost * (1 + percent / 100)
            in_brl = with_margin * plan.exchange_rate if plan.exchange_rate is not None else None
            print(
                f"   custo alocado: base US${episode_cost:.6f} • com margem US${with_margin:.6f} • "
                f"BRL {'NÃO CONFIRMADO' if in_brl is None else f'R${in_brl:.6f}'}"
            )
    print("\nCENAS ÚNICAS")
    for scene in campaign.scenes:
        use = [episode.id for episode in campaign.episodes if scene.id in episode.scene_ids]
        status = "REUTILIZADA" if scene.id in plan.reused_scene_ids else "NOVA"
        print(f"- {scene.id} • {scene.duration_s:.0f}s • {status} • episódios={','.join(use)}")
        print(f"  fingerprint={plan.scene_fingerprints[scene.id]} • {scene.kind}")
        print(f"  prompt={scene.visual_prompt}")
        print(f"  overlay={scene.overlay_plan}")
    print(f"\nnovas: {len(plan.new_scene_ids)} • reutilizadas: {len(plan.reused_scene_ids)} • únicas: {len(scenes)}")
    print("\nPROVIDERS E CUSTO")
    for line in plan.cost_lines:
        status = "confirmado" if line.confirmed else "NÃO CALIBRADO"
        print(
            f"- {line.provider_name}: {line.units:.3f} {line.unit} × "
            f"{_price(line.unit_amount, line.currency)} = {_price(line.subtotal, line.currency)} [{status}]"
        )
        if line.note:
            print(f"  observação: {line.note}")
    print(f"caracteres TTS: {sum(narration_character_counts(campaign).values())}")
    if plan.pricing:
        print(f"trilha compartilhada: {plan.pricing.inventory.music_renders} × {plan.pricing.inventory.music_duration_seconds}s")
    print(f"subtotal original provisório: {'NÃO CONFIRMADO' if plan.subtotal_original is None else f'US${plan.subtotal_original:.6f}'}")
    print(f"margem operacional: {'NÃO CONFIRMADO' if plan.contingency_original is None else f'US${plan.contingency_original:.6f}'} (15%)")
    print(f"total original: {'NÃO CONFIRMADO' if plan.total_original is None else f'US${plan.total_original:.6f}'}")
    print(f"câmbio PTAX venda: {'NÃO CONFIRMADO' if plan.exchange_rate is None else f'R${plan.exchange_rate:.4f}/US$'}")
    print(f"contingência em reais: {_money(plan.contingency)}")
    print(f"TOTAL EM REAIS: {_money(plan.total)}")
    print(f"teto configurado: R${plan.budget_limit_brl:.2f}")
    print("\nMANIFESTOS DE SAÍDA")
    for episode_id, manifest in plan.output_manifests.items():
        print(f"- {episode_id}: {manifest['duration_s']:.0f}s • {manifest['format']} • {manifest['status']}")
        print(f"  {next(ep.output_manifest for ep in campaign.episodes if ep.id == episode_id)}")
    print("\nBLOQUEIOS")
    if plan.blockers:
        for blocker in plan.blockers:
            print(f"- {blocker}")
    else:
        print("- nenhum")


def enqueue_with_motor(plan: CampaignPlan, enqueue_fn: Callable | None = None) -> list[str]:
    """Enfileira jobs criativos no motor existente; import é tardio por segurança."""
    if not plan.executable:
        raise RuntimeError("execução bloqueada: " + " | ".join(plan.blockers))
    from app.core.state import Job, enqueue  # Redis só entra no caminho --execute aprovado

    submit = enqueue if enqueue_fn is None else enqueue_fn
    campaign = plan.campaign
    scene_map = {scene.id: scene for scene in campaign.scenes}
    enqueued = []
    for episode in campaign.episodes:
        raw_scenes = []
        for scene_id, narration in zip(episode.scene_ids, episode.narration):
            scene = scene_map[scene_id]
            raw_scenes.append({
                "scene_id": scene.id,
                "reuse_key": plan.scene_fingerprints[scene.id],
                "image_url": campaign.character.visual_reference,
                "visual_prompt": scene.visual_prompt,
                "duration_s": scene.duration_s,
                "narration": narration,
                "overlay": scene.overlay_plan,
            })
        job = Job(
            job_id=plan.job_ids[episode.id], topic=episode.title, lang=campaign.series.language,
            formats=[campaign.format.primary], mode="creative", scenes=raw_scenes, disclosure=True,
            artifacts={
                "campaign_id": campaign.campaign_id,
                "episode_id": episode.id,
                "voice_plan": campaign.voice.model_dump(mode="json"),
                "sound_plan": campaign.brand.sound_identity.model_dump(mode="json"),
                "output_manifest": plan.output_manifests[episode.id],
            },
        )
        submit(job)
        enqueued.append(job.job_id)
    return enqueued


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_new_json(path: Path, value: dict) -> None:
    """Cria evidência nova, recusando qualquer sobrescrita."""
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def _replace_attempt_json(path: Path, value: dict) -> None:
    """Atualiza somente o manifesto da tentativa corrente."""
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _write_atomic_json(path: Path, value: dict) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _canary_identity(plan: CampaignPlan) -> tuple[object, str, str]:
    scene = next(scene for scene in plan.campaign.scenes if scene.id == "shared_lia_hook")
    fingerprint = plan.scene_fingerprints[scene.id]
    return scene, fingerprint, f"{plan.campaign.campaign_id}-canary-{fingerprint[:8]}"


def _attempt_number(path: Path) -> int | None:
    if path.is_dir() and path.name.startswith("attempt-") and path.name[8:].isdigit():
        return int(path.name[8:])
    return None


def inspect_canary_history(job_dir: Path, *, job_id: str, scene_id: str, reference: str) -> dict:
    attempts = []
    for path in sorted(job_dir.glob("attempt-*")) if job_dir.exists() else []:
        number = _attempt_number(path)
        if number is None:
            continue
        manifest_path = path / "attempt.json"
        manifest = _read_json(manifest_path) if manifest_path.is_file() else {}
        attempts.append({"number": number, "dir": path, "manifest": manifest, "legacy": False})

    legacy_failure = job_dir / "failure.json"
    legacy = None
    if legacy_failure.is_file():
        failure = _read_json(legacy_failure)
        # O registro legado é logicamente a primeira tentativa, sem mover nem editar o arquivo.
        legacy = {
            "number": 1, "dir": job_dir, "legacy": True, "failure": failure,
            "manifest": {
                "status": "failed", "job_id": failure.get("job_id", job_id),
                "scene_id": failure.get("scene_id", scene_id), "attempt_id": "attempt-0001",
                "reference": reference, "started_at": failure.get("started_at"),
                "finished_at": failure.get("finished_at"),
                "request_id": failure.get("request_id"),
                "cost_registered_brl": failure.get("cost_registered_brl", "0.000000"),
                "max_authorized_cost_brl": "3.00", "legacy_failure": str(legacy_failure),
            },
        }
        if not any(item["number"] == 1 for item in attempts):
            attempts.insert(0, legacy)

    highest = max((item["number"] for item in attempts), default=0)
    return {"attempts": attempts, "legacy": legacy, "next_number": highest + 1}


def _retry_blockers(history: dict) -> list[str]:
    attempts = [item for item in history["attempts"]
                if item["manifest"].get("status") != "blocked_pre_submit"]
    if not attempts:
        return ["não existe falha anterior"]
    latest = max(attempts, key=lambda item: item["number"])
    manifest = latest["manifest"]
    blockers = []
    if manifest.get("status") not in {
        "failed", "failed_before_provider_response", "failed_visual_validation",
        "confirmed_not_submitted",
    }:
        blockers.append("a tentativa anterior não foi reconciliada/encerrada")
    if not manifest.get("finished_at") and not latest.get("legacy"):
        blockers.append("a tentativa anterior ainda não terminou")
    request_id = manifest.get("request_id")
    request_status = manifest.get("request_status")
    visual_retry = manifest.get("status") == "failed_visual_validation"
    if request_id and not visual_retry and request_status not in {"failed", "cancelled", "not_submitted"}:
        blockers.append("request pendente ou de estado desconhecido; reconcilie com o provider")
    try:
        previous_cost = Decimal(str(manifest.get("cost_registered_brl", "0")))
    except Exception:
        blockers.append("custo anterior inválido; reconciliação obrigatória")
    else:
        if previous_cost != Decimal("0") and not visual_retry:
            blockers.append("custo registrado anteriormente é diferente de R$ 0,00")
    job_dir = latest["dir"] if latest.get("legacy") else latest["dir"].parent
    approved_artifact = any(
        item["manifest"].get("status") != "failed_visual_validation"
        and any(item["dir"].glob("*.mp4"))
        for item in history["attempts"] if not item.get("legacy")
    )
    if approved_artifact:
        blockers.append("já existe MP4 aprovado")
    return blockers


def _finalize_reserved_refusals(history: dict) -> None:
    """Fecha reservas antigas sem apagar arquivos nem transformar isso em retry."""
    for item in history["attempts"]:
        manifest = item["manifest"]
        if manifest.get("status") not in {"refused", "planned"} or item.get("legacy"):
            continue
        path = item["dir"] / "attempt.json"
        value = dict(manifest)
        value.update(status="blocked_pre_submit", phase="blocked_pre_submit",
                     finished_at=value.get("finished_at") or _now(),
                     cost_brl=0, cost_registered_brl="0.000000", request_id=None,
                     request_status="not_submitted")
        _write_atomic_json(path, value)


_TERMINAL_ATTEMPT_STATUSES = {
    "completed", "failed", "failed_before_provider_response", "confirmed_not_submitted",
    "blocked_pre_submit", "interrupted_pre_submit", "reconciliation_required",
}


def _parse_timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} ausente ou inválido")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} inválido") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} sem timezone")
    return parsed.astimezone(timezone.utc)


def _latest_nonterminal_attempt(history: dict) -> dict:
    candidates = [item for item in history["attempts"]
                  if item["manifest"].get("status") not in _TERMINAL_ATTEMPT_STATUSES]
    if not candidates:
        raise RuntimeError("não existe tentativa anterior não terminal para reconciliar")
    return max(candidates, key=lambda item: item["number"])


def _validate_reconciliation(attempt: dict, reconciliation: dict) -> None:
    if reconciliation.get("conclusion") != "no_submission_detected":
        raise ValueError("reconciliação inválida: conclusão não confirma ausência de submissão")
    if reconciliation.get("request_candidates") != []:
        raise ValueError("reconciliação inválida: request encontrado ou lista ambígua")
    if reconciliation.get("billing_events") != []:
        raise ValueError("reconciliação inválida: cobrança encontrada")
    started = _parse_timestamp(attempt["manifest"].get("started_at"), "started_at")
    reconciled = _parse_timestamp(reconciliation.get("reconciled_at"), "reconciled_at")
    query_start = _parse_timestamp(reconciliation.get("consulta_start"), "consulta_start")
    query_end = _parse_timestamp(reconciliation.get("consulta_end"), "consulta_end")
    if reconciled <= started:
        raise ValueError("reconciliação inválida: posterior ao início é obrigatório")
    if not (query_start <= started <= query_end):
        raise ValueError("reconciliação inválida: janela da consulta não cobre a tentativa")


def promote_reconciled_canary(*, canary_root: Path | None = None,
                              confirm_spend: bool = False,
                              now: datetime | None = None) -> dict:
    """Promove administrativamente uma tentativa sem chamar rede ou provider."""
    if not confirm_spend:
        return {"status": "blocked", "reason": "ausência de --confirm-spend"}
    root = canary_root or ROOT / "out" / "retoma-dev-real" / "canary"
    job_dir = root / "retoma-dev-real-pilot-canary-56238667"
    history = inspect_canary_history(
        job_dir, job_id=job_dir.name, scene_id="shared_lia_hook",
        reference="assets/retoma/lia-reference-black-symbol-v2.png",
    )
    attempt = _latest_nonterminal_attempt(history)
    attempt_dir = attempt["dir"]
    reconciliation_path = attempt_dir / "reconciliation.json"
    if not reconciliation_path.is_file():
        raise ValueError("reconciliação ausente")
    reconciliation = _read_json(reconciliation_path)
    _validate_reconciliation(attempt, reconciliation)
    manifest_path = attempt_dir / "attempt.json"
    manifest = _read_json(manifest_path)
    finished_at = _iso(now or datetime.now(timezone.utc))
    digest = hashlib.sha256(reconciliation_path.read_bytes()).hexdigest()
    manifest.update(status="confirmed_not_submitted", phase="confirmed_not_submitted",
                    finished_at=finished_at, cost_brl=0, cost_registered_brl="0.000000",
                    request_id=None, request_status="not_submitted",
                    reconciliation_sha256=digest)
    _write_atomic_json(manifest_path, manifest)
    closure = {
        "decision": "confirmed_not_submitted", "attempt_id": manifest.get("attempt_id"),
        "closed_at": finished_at, "cost_brl": 0, "request_id": None,
        "reconciliation_sha256": digest,
        "evidence": {"reconciliation": str(reconciliation_path),
                      "conclusion": reconciliation["conclusion"],
                      "request_candidates": reconciliation["request_candidates"],
                      "billing_events": reconciliation["billing_events"],
                      "reconciled_at": reconciliation["reconciled_at"],
                      "consulta_start": reconciliation["consulta_start"],
                      "consulta_end": reconciliation["consulta_end"]},
    }
    _write_new_json(attempt_dir / "closure.json", closure)
    return {"status": "confirmed_not_submitted", "attempt_id": manifest.get("attempt_id"),
            "reconciliation_sha256": digest, "cost_brl": 0, "request_id": None}


def mark_canary_visual_failure(*, canary_root: Path | None = None,
                               attempt_id: str = "attempt-0003",
                               reason: str = "falha na validação visual") -> dict:
    """Registra reprovação visual sem apagar ou alterar o MP4 já produzido."""
    root = canary_root or ROOT / "out" / "retoma-dev-real" / "canary"
    attempt_dir = root / "retoma-dev-real-pilot-canary-56238667" / attempt_id
    manifest_path = attempt_dir / "attempt.json"
    manifest = _read_json(manifest_path)
    if manifest.get("status") != "completed":
        raise RuntimeError("somente canário completed pode ser reprovado visualmente")
    manifest.update(status="failed_visual_validation", phase="failed_visual_validation",
                    visual_validation="rejected", visual_failure_reason=reason)
    _write_atomic_json(manifest_path, manifest)
    failure = {"attempt_id": attempt_id, "status": "failed_visual_validation",
               "reason": reason, "artifact": manifest.get("artifact"),
               "request_id": manifest.get("request_id"),
               "cost_registered_brl": manifest.get("cost_registered_brl")}
    _write_new_json(attempt_dir / "failure.json", failure)
    return manifest


def _materialize_legacy_attempt(history: dict, job_dir: Path) -> None:
    """Indexa a falha antiga como attempt-0001 sem modificar a evidência original."""
    legacy = history.get("legacy")
    attempt_dir = job_dir / "attempt-0001"
    if not legacy or attempt_dir.exists():
        return
    attempt_dir.mkdir(exist_ok=False)
    manifest = dict(legacy["manifest"])
    manifest["legacy_failure"] = str(job_dir / "failure.json")
    _write_new_json(attempt_dir / "attempt.json", manifest)
    source = job_dir / "failure.json"
    with source.open("rb") as reader, (attempt_dir / "failure.json").open("xb") as writer:
        shutil.copyfileobj(reader, writer)


class _FalCanaryBackend:
    def __init__(self):
        from app.pipeline.video_provider import FalProvider
        self.provider = FalProvider()

    def generate_scene(self, scene, fingerprint, image_url, job_id, attempt_dir, lifecycle=None):
        from app.pipeline.video_provider import VideoRequest, VEO31_FAST_I2V
        target_dir = Path(attempt_dir)
        target = target_dir / f"{scene.id}.mp4"
        reference_target = target_dir / "reference.png"
        ffprobe_path = target_dir / "ffprobe.json"
        cost_path = target_dir / "cost.json"
        if any(path.exists() for path in (target, reference_target, ffprobe_path, cost_path)):
            raise FileExistsError(f"canário já existe, recusa sobrescrita: {target_dir}")
        generated = self.provider.generate_i2v(VideoRequest(
            prompt=scene.visual_prompt, image_url=image_url, scene_id=scene.id,
            job_id=job_id, negative_prompt="readable text, logo distortion",
        ), work_dir=str(target_dir / "provider"), retry_submit=False, lifecycle=lifecycle)
        generated_path = Path(generated)
        if not generated_path.is_file() or generated_path.stat().st_size == 0:
            raise RuntimeError("provider não produziu arquivo de vídeo válido")
        if target.exists():
            raise FileExistsError(f"recusa sobrescrita do canário: {target}")
        shutil.move(str(generated_path), str(target))
        shutil.copy2(ROOT / image_url, reference_target)
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(target)],
            check=True, capture_output=True, text=True,
        )
        ffprobe_path.write_text(probe.stdout, encoding="utf-8")
        cost = {"currency": "USD", "video_seconds": 4, "unit_price": "0.10",
                "subtotal": "0.400000", "exchange_rate_brl_per_usd": "5.1017",
                "subtotal_brl": "2.040680", "margin_percent": "15", "registered_at": "offline-at-generation"}
        cost_path.write_text(json.dumps(cost, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return str(target)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def _items(body: object, keys: tuple[str, ...]) -> list[dict]:
    if isinstance(body, list):
        return [item for item in body if isinstance(item, dict)]
    if isinstance(body, dict):
        for key in keys:
            value = body.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    raise ValueError("resposta incompleta")


def _sanitize_requests(items: list[dict]) -> list[dict]:
    allowed = ("request_id", "requestId", "endpoint_id", "endpoint", "status",
               "created_at", "createdAt", "started_at", "completed_at", "updated_at")
    clean = []
    for item in items:
        row = {key: item[key] for key in allowed if key in item}
        alias = row.pop("requestId", None)
        if alias is not None:
            row.setdefault("request_id", alias)
        clean.append(row)
    return clean


def _sanitize_billing(items: list[dict]) -> list[dict]:
    allowed = ("request_id", "requestId", "amount", "cost", "currency", "created_at",
               "timestamp", "endpoint_id", "endpoint")
    clean = []
    for item in items:
        row = {key: item[key] for key in allowed if key in item}
        alias = row.pop("requestId", None)
        if alias is not None:
            row.setdefault("request_id", alias)
        clean.append(row)
    return clean


def reconcile_canary(*, confirm_provider_read: bool, attempt_dir: Path,
                     client_factory=None, now: datetime | None = None) -> dict:
    """Reconcilia por leituras sanitizadas; nunca altera a tentativa nem libera retry."""
    manifest = _read_json(attempt_dir / "attempt.json")
    started = datetime.fromisoformat(manifest["started_at"])
    current = now or datetime.now(timezone.utc)
    query_start = started - timedelta(minutes=15)
    query_end = max(started, current) + timedelta(minutes=15)
    result = {
        "reconciled_at": _iso(current), "attempt_id": manifest["attempt_id"],
        "endpoint_id": CANARY_ENDPOINT, "consulta_start": _iso(query_start),
        "consulta_end": _iso(query_end), "request_candidates": [], "billing_events": [],
        "conclusion": "unresolved", "retry_allowed": False,
    }
    if not confirm_provider_read:
        result["dry_run"] = True
        return result

    from app.config import settings
    if not settings.fal_key:
        result["error"] = "authentication_missing"
        _write_atomic_json(attempt_dir / "reconciliation.json", result)
        return result
    if client_factory is None:
        import httpx
        client_factory = lambda: httpx.Client(timeout=60)
    headers = {"Authorization": f"Key {settings.fal_key}"}
    params = {"endpoint_id": CANARY_ENDPOINT, "start_time": _iso(query_start), "end_time": _iso(query_end)}
    billing_denied = False
    try:
        with client_factory() as client:
            response = client.get(FAL_REQUESTS_URL, params=params, headers=headers)
            if response.status_code == 401:
                raise PermissionError("authentication_failed")
            response.raise_for_status()
            requests = _sanitize_requests(_items(response.json(), ("requests", "data", "items")))
            requests = [item for item in requests if item.get("endpoint_id", item.get("endpoint", CANARY_ENDPOINT)) == CANARY_ENDPOINT]
            # O endpoint administrativo pode ignorar a janela e devolver histórico.
            # Quando a tentativa já tem request_id, a reconciliação deve ser exata.
            persisted_request_id = manifest.get("request_id")
            if persisted_request_id:
                requests = [item for item in requests
                            if item.get("request_id") == persisted_request_id]
            billing = client.get(FAL_BILLING_URL, params=params, headers=headers)
            if billing.status_code == 403:
                billing_denied = True
                events = []
            elif billing.status_code == 401:
                raise PermissionError("authentication_failed")
            else:
                billing.raise_for_status()
                events = _sanitize_billing(_items(billing.json(), ("billing_events", "events", "data", "items")))
                request_ids = {item.get("request_id") for item in requests if item.get("request_id")}
                if request_ids:
                    events = [item for item in events if item.get("request_id") in request_ids]
        result["request_candidates"] = requests
        result["billing_events"] = events
        if len(requests) > 1:
            result["conclusion"] = "ambiguous"
        elif billing_denied:
            result["conclusion"] = "billing_permission_denied"
        elif events:
            result["conclusion"] = "billed"
        elif not requests:
            result["conclusion"] = "no_submission_detected"
        else:
            status = str(requests[0].get("status", "")).lower()
            if status in {"completed", "succeeded", "success"}:
                result["conclusion"] = "provider_completed"
            elif status in {"failed", "error", "cancelled"}:
                result["conclusion"] = "provider_failed"
            elif status in {"pending", "queued", "running", "in_progress"}:
                result["conclusion"] = "provider_pending"
            else:
                result["conclusion"] = "unresolved"
    except PermissionError:
        result["error"] = "authentication_failed"
    except Exception:
        result["error"] = "provider_read_failed"
    _write_atomic_json(attempt_dir / "reconciliation.json", result)
    return result


def run_canary(plan: CampaignPlan, *, confirm_spend: bool, backend=None,
               retry_canary: bool = False, canary_root: Path | None = None) -> dict:
    """Gera isoladamente uma cena compartilhada; não narra, trilha ou monta."""
    scene, fingerprint, job_id = _canary_identity(plan)
    root = canary_root or ROOT / "out" / "retoma-dev-real" / "canary"
    job_dir = root / job_id
    history = inspect_canary_history(
        job_dir, job_id=job_id, scene_id=scene.id,
        reference=plan.campaign.character.visual_reference,
    )
    if retry_canary:
        _finalize_reserved_refusals(history)
        history = inspect_canary_history(
            job_dir, job_id=job_id, scene_id=scene.id,
            reference=plan.campaign.character.visual_reference,
        )
    attempt_number = history["next_number"]
    attempt_id = f"attempt-{attempt_number:04d}"
    blockers = _retry_blockers(history) if retry_canary else []
    if history["attempts"] and not retry_canary:
        blockers.append("já existe histórico; use exclusivamente --retry-canary")
    result = {
        "status": "refused" if not confirm_spend else "planned",
        "scene_id": scene.id, "fingerprint": fingerprint,
        "job_id": job_id, "attempt_id": attempt_id,
        "duration_s": 4, "format": "9:16", "resolution": "1080x1920",
        "image_url": plan.campaign.character.visual_reference,
        "estimated_cost_usd": "0.400000",
        "voice": False, "music": False, "episodes": False,
        "output_dir": str(job_dir / attempt_id), "max_authorized_cost_brl": "3.00",
        "previous_attempts": len(history["attempts"]),
        "legacy_failure": str(history["legacy"]["dir"] / "failure.json") if history["legacy"] else None,
    }
    if plan.exchange_rate is not None:
        max_brl = plan.exchange_rate * 4 * Decimal("0.10") * Decimal("1.15")
        if max_brl > CANARY_MAX_COST_BRL:
            raise RuntimeError(f"canário excede teto absoluto de R$3,00: R${max_brl:.6f}")
    if blockers:
        result["status"] = "blocked"
        result["blockers"] = blockers
        return result
    if not confirm_spend:
        result["reason"] = "plano somente; use --confirm-spend para autorizar uma única chamada paga"
        return result
    if not plan.executable:
        raise RuntimeError("canário bloqueado: " + " | ".join(plan.blockers))
    # Preflight local: carrega transporte e fecha o cliente sem qualquer request.
    import httpcore
    import httpx
    _ = httpcore
    with httpx.Client(timeout=60) as _preflight_client:
        pass
    # Inicializa imports/configuração HTTP antes de persistir qualquer fase ativa.
    backend = backend or _FalCanaryBackend()
    if job_dir.exists() and not job_dir.is_dir():
        raise FileExistsError(f"caminho do job não é diretório: {job_dir}")
    job_dir.mkdir(parents=True, exist_ok=True)
    _materialize_legacy_attempt(history, job_dir)
    attempt_dir = job_dir / attempt_id
    attempt_dir.mkdir(exist_ok=False)
    started_at = _now()
    manifest_path = attempt_dir / "attempt.json"
    manifest = {
        "status": "prepared", "phase": "prepared", "started_at": started_at, "finished_at": None,
        "scene_id": scene.id, "job_id": job_id, "attempt_id": attempt_id,
        "reference": plan.campaign.character.visual_reference,
        "max_authorized_cost_brl": "3.00", "request_id": None,
        "request_status": "not_submitted", "cost_registered_brl": "0.000000",
    }
    _write_new_json(manifest_path, manifest)

    def lifecycle(phase: str, details: dict) -> None:
        if phase not in {"submitting", "submitted", "polling"}:
            raise ValueError(f"fase inválida: {phase}")
        manifest.update(status=phase, phase=phase)
        if "request_id" in details:
            manifest["request_id"] = details["request_id"]
            manifest["request_status"] = "submitted"
        for key in ("status_url", "response_url"):
            if details.get(key):
                manifest[key] = details[key]
        _replace_attempt_json(manifest_path, manifest)

    try:
        result["artifact"] = backend.generate_scene(
            scene, fingerprint, plan.campaign.character.visual_reference, job_id, attempt_dir,
            lifecycle=lifecycle,
        )
    except BaseException as exc:
        request_id = getattr(backend, "last_request_id", None)
        if request_id is None:
            request_id = getattr(getattr(backend, "provider", None), "last_request_id", None)
        interrupted = isinstance(exc, KeyboardInterrupt)
        phase = manifest.get("phase")
        if interrupted and phase == "prepared":
            status = "interrupted_pre_submit"
        elif interrupted and phase == "submitting" and not request_id:
            status = "reconciliation_required"
        else:
            status = "failed"
        manifest.update(status=status, phase=status, finished_at=_now(), request_id=request_id,
                        request_status="unknown" if request_id or status == "reconciliation_required" else "not_submitted")
        failure = {**manifest, "error_type": f"{type(exc).__module__}.{type(exc).__name__}", "error": str(exc)}
        _write_new_json(attempt_dir / "failure.json", failure)
        _replace_attempt_json(manifest_path, manifest)
        raise
    cost_path = attempt_dir / "cost.json"
    registered_cost = "0.000000"
    if cost_path.is_file():
        registered_cost = str(_read_json(cost_path).get("subtotal_brl", registered_cost))
    manifest.update(status="completed", phase="completed", finished_at=_now(),
                    request_id=getattr(getattr(backend, "provider", None), "last_request_id", None),
                    request_status="complete", artifact=result["artifact"],
                    ffprobe=str(attempt_dir / "ffprobe.json"),
                    cost_registered_brl=registered_cost)
    _replace_attempt_json(manifest_path, manifest)
    result["manifest"] = str(manifest_path)
    result["status"] = "complete"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default=str(DEFAULT_CAMPAIGN))
    parser.add_argument("--execute", action="store_true", help="enfileira apenas se todos os gates passarem")
    parser.add_argument("--canary", action="store_true", help="planeja/gera somente a cena compartilhada do canário")
    parser.add_argument("--retry-canary", action="store_true", help="planeja uma nova tentativa explícita após falha")
    parser.add_argument("--retry-reconciled-canary", action="store_true",
                        help="promove uma tentativa reconciliada sem executar retry")
    parser.add_argument("--reconcile-canary", action="store_true", help="reconcilia attempt-0002 somente por leitura")
    parser.add_argument("--confirm-provider-read", action="store_true", help="autoriza exclusivamente GETs de reconciliação")
    parser.add_argument("--confirm-spend", action="store_true", help="autoriza a única chamada paga do canário")
    parser.add_argument("--json", action="store_true", help="imprime resumo JSON após o plano")
    args = parser.parse_args(argv)

    if args.retry_reconciled_canary:
        try:
            promoted = promote_reconciled_canary(confirm_spend=args.confirm_spend)
        except (RuntimeError, ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
            print(f"PROMOÇÃO RECUSADA: {exc}")
            return 2
        print("AUTORIZAÇÃO ACEITA: " + json.dumps(promoted, ensure_ascii=False, indent=2))
        print("PROVIDER NÃO CHAMADO: transição terminal registrada; retry futuro exige comando explícito.")
        return 0

    if args.reconcile_canary:
        attempt_dir = (ROOT / "out" / "retoma-dev-real" / "canary" /
                       "retoma-dev-real-pilot-canary-56238667" / "attempt-0002")
        reconciliation = reconcile_canary(
            confirm_provider_read=args.confirm_provider_read, attempt_dir=attempt_dir,
        )
        print("RECONCILIAÇÃO DO CANÁRIO: " + json.dumps(reconciliation, ensure_ascii=False, indent=2))
        if not args.confirm_provider_read:
            print("DRY-RUN: nenhuma rede acessada e nenhum arquivo alterado.")
        return 2 if reconciliation.get("error") else 0

    campaign = load_campaign(Path(args.campaign))
    plan = build_plan(campaign, ROOT)
    print_plan(plan)
    if args.json:
        print(json.dumps({
            "job_ids": plan.job_ids, "blockers": plan.blockers,
            "total_usd": str(plan.total_original) if plan.total_original is not None else None,
            "total_brl": str(plan.total) if plan.total is not None else None,
            "budget_limit_brl": plan.budget_limit_brl,
        }, ensure_ascii=False, indent=2))
    if not args.execute:
        if args.canary or args.retry_canary:
            canary = run_canary(plan, confirm_spend=args.confirm_spend, retry_canary=args.retry_canary)
            print("\nCANÁRIO: " + json.dumps(canary, ensure_ascii=False, indent=2))
            if not args.confirm_spend:
                print("CANÁRIO RECUSADO: ausência de --confirm-spend; nenhum provider foi chamado.")
                return 2
            if canary["status"] == "blocked":
                print("CANÁRIO RECUSADO: tentativa anterior não reconciliada ou bloqueada; nenhum provider foi chamado.")
                return 2
            return 0
        print("\nDRY-RUN: Redis não foi acessado; rede e providers não foram chamados; custo consumido R$0,00.")
        return 0
    if not plan.executable:
        print("\nEXECUÇÃO RECUSADA: corrija todos os bloqueios antes de usar --execute.")
        return 2
    job_ids = enqueue_with_motor(plan)
    print("\nENFILEIRADO NO MOTOR: " + ", ".join(job_ids))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
