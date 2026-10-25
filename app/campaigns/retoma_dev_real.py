"""Validação e planejamento fail-closed do piloto Retoma Dev Real.

Este módulo não conhece Redis, HTTP ou SDK de provider. Execução é feita por
um backend injetado; o CLI importa o backend do Motor apenas depois de todos os
gates de custo e segurança terem passado.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.config import settings

SUPPORTED_FORMATS = {"9:16", "16:9", "1:1"}
SUPPORTED_SCENE_DURATIONS = {4.0, 6.0, 8.0}
MONEY_QUANTUM = Decimal("0.000001")
# Retrata o payload efetivamente montado em app.pipeline.video_provider.
ACTUAL_VIDEO_RESOLUTION = "1080p"
VIDEO_ENDPOINT = "fal-ai/veo3.1/fast/image-to-video"
ACTUAL_VIDEO_ASPECT_RATIO = "9:16"
ACTUAL_VIDEO_DURATION = "4s"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Series(StrictModel):
    name: str = Field(min_length=4)
    type: str
    must_not_be_called: str
    language: str


class Positioning(StrictModel):
    promise: str
    signature: str
    character_intro: str
    ai_disclosure: str
    ethical_limits: list[str] = Field(min_length=1)


class FormatSpec(StrictModel):
    primary: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    fps: int = Field(gt=0)
    caption_safe_zone: bool


class CharacterSpec(StrictModel):
    name: str
    role: str
    ambassador_asset: str
    visual_reference: str
    symbol_reference: str
    continuity: str


class VoiceSpec(StrictModel):
    name: str
    config_asset: str
    plan: str
    output_format: str


class WorldSpec(StrictModel):
    name: str
    reference: str
    continuity: str


class SoundIdentity(StrictModel):
    motif: str
    resolution: str
    bed: str
    effects: list[str] = Field(min_length=1)


class BrandSpec(StrictModel):
    palette: dict[str, str]
    sound_identity: SoundIdentity


class Beta10Spec(StrictModel):
    cta: str
    destination: str
    central_call: str
    truths: list[str] = Field(min_length=5)


class ProviderPrice(StrictModel):
    id: str
    name: str
    purpose: str
    model_source: str
    pricing_source: str | None
    unit: str
    configured_amount: float | None = Field(default=None, ge=0)
    currency: str
    calibrated: bool
    calibration_note: str | None

    @model_validator(mode="after")
    def calibrated_price_has_value(self):
        if self.calibrated and self.configured_amount is None:
            raise ValueError(f"provider {self.id}: preço calibrado exige valor")
        if not self.calibrated and not self.calibration_note:
            raise ValueError(f"provider {self.id}: preço não calibrado exige instrução")
        return self


class Contingency(StrictModel):
    percent: float = Field(ge=0)
    confirmed: bool
    note: str


class PriceSnapshotEntry(StrictModel):
    provider: str
    purpose: str
    model_id: str
    variant: str
    resolution: str | None = None
    aspect_ratio: str | None = None
    generate_audio: bool | None = None
    accepted_durations_seconds: list[int] | None = None
    billing_unit: str
    unit_price: Decimal | None = Field(default=None, ge=0)
    currency: str
    source_url: str
    retrieved_at: datetime
    valid_until: datetime
    confirmed: bool
    notes: str


class ExchangeRateSnapshot(StrictModel):
    provider: str
    model_id: str
    billing_unit: str
    unit_price: Decimal | None = Field(default=None, ge=0)
    currency: str
    source_url: str
    retrieved_at: datetime
    valid_until: datetime
    confirmed: bool
    notes: str


class ContingencyPolicy(StrictModel):
    percent: Decimal = Field(ge=0)
    confirmed: bool
    notes: str


class PricingInventory(StrictModel):
    unique_scenes: int
    exclusive_scenes: int
    reused_scenes: int
    unique_video_seconds: int
    episode_durations_seconds: list[int]
    music_renders: int
    music_duration_seconds: int
    formats: list[str]


class PricingSnapshot(StrictModel):
    schema_version: str
    campaign_id: str
    retrieved_at: datetime
    prices: list[PriceSnapshotEntry]
    exchange_rate: ExchangeRateSnapshot | None
    contingency: ContingencyPolicy
    inventory: PricingInventory

    @model_validator(mode="after")
    def unique_purposes(self):
        purposes = [entry.purpose for entry in self.prices]
        if len(purposes) != len(set(purposes)):
            raise ValueError("snapshot contém purpose duplicado")
        return self


class SceneSpec(StrictModel):
    id: str
    reuse_group: str | None
    duration_s: float
    shared: bool
    kind: str
    visual_prompt: str = Field(min_length=20)
    overlay_plan: str
    audio_plan: str
    required_assets: list[str] = Field(min_length=1)


class EpisodeSpec(StrictModel):
    id: str
    title: str
    hook: str
    principle: str
    source_refs: list[str] = Field(min_length=1)
    scene_ids: list[str] = Field(min_length=1)
    commands: list[str] = Field(min_length=1)
    narration: list[str] = Field(min_length=1)
    cta: str
    thumbnail: str
    instagram_caption: str
    linkedin_text: str
    output_manifest: str


class AssemblySpec(StrictModel):
    master_format: str
    scene_reuse: str
    timeline: str
    captions: str
    thumbnail: str
    outputs: list[str] = Field(min_length=6)


class Campaign(StrictModel):
    schema_version: str
    campaign_id: str
    series: Series
    positioning: Positioning
    format: FormatSpec
    character: CharacterSpec
    voice: VoiceSpec
    world: WorldSpec
    brand: BrandSpec
    beta10: Beta10Spec
    providers: list[ProviderPrice] = Field(min_length=1)
    contingency: Contingency
    scenes: list[SceneSpec] = Field(min_length=1)
    episodes: list[EpisodeSpec] = Field(min_length=3, max_length=3)
    assembly: AssemblySpec

    @model_validator(mode="after")
    def campaign_invariants(self):
        if self.series.name != "Mente Operacional na Era da IA":
            raise ValueError("nome obrigatório da série foi alterado")
        if self.series.type != "educational_series" or self.series.must_not_be_called != "curso":
            raise ValueError("a campanha deve ser série educativa, não curso")
        if self.positioning.character_intro != "Lia, personagem digital da Retoma.":
            raise ValueError("apresentação transparente da Lia ausente")
        if not self.positioning.ai_disclosure:
            raise ValueError("disclosure de IA ausente")
        if self.format.primary not in SUPPORTED_FORMATS or self.assembly.master_format not in SUPPORTED_FORMATS:
            raise ValueError("formato não suportado")
        if self.format.primary != "9:16" or self.assembly.master_format != "9:16":
            raise ValueError("todos os episódios do piloto devem ser 9:16")
        if self.character.name != "Lia" or self.voice.name != "Bela":
            raise ValueError("personagem Lia e voz Bela são obrigatórias")
        if self.world.name != "Sala de Continuidade" or not self.world.reference:
            raise ValueError("Sala de Continuidade não definida")
        if self.beta10.cta != "Candidate-se ao Beta 10.":
            raise ValueError("CTA do Beta 10 ausente")
        if self.beta10.destination != "https://129.212.147.66/get":
            raise ValueError("destino do Beta 10 inválido")
        ids = [scene.id for scene in self.scenes]
        if len(ids) != len(set(ids)):
            raise ValueError("scene ids duplicados")
        known = set(ids)
        for scene in self.scenes:
            if scene.duration_s not in SUPPORTED_SCENE_DURATIONS:
                raise ValueError(f"cena {scene.id}: duração não aceita pelo provider")
            if scene.shared and not scene.reuse_group:
                raise ValueError(f"cena {scene.id}: cena compartilhada sem reuse_group")
        for episode in self.episodes:
            missing = set(episode.scene_ids) - known
            if missing:
                raise ValueError(f"episódio {episode.id}: cenas inexistentes {sorted(missing)}")
            if len(episode.scene_ids) != len(episode.narration):
                raise ValueError(f"episódio {episode.id}: narração deve corresponder às cenas")
            if not episode.output_manifest.endswith(".json"):
                raise ValueError(f"episódio {episode.id}: manifesto de saída inválido")
        return self


@dataclass(frozen=True)
class CostLine:
    provider_id: str
    provider_name: str
    currency: str
    unit: str
    units: Decimal
    unit_amount: Decimal | None
    subtotal: Decimal | None
    confirmed: bool
    note: str | None


@dataclass
class CampaignPlan:
    campaign: Campaign
    root: Path
    job_ids: dict[str, str]
    scene_fingerprints: dict[str, str]
    new_scene_ids: list[str]
    reused_scene_ids: list[str]
    episode_durations: dict[str, float]
    cost_lines: list[CostLine]
    episode_costs: dict[str, Decimal | None]
    confirmed_subtotal: Decimal
    provisional_subtotal: Decimal
    subtotal_original: Decimal | None
    contingency_original: Decimal | None
    total_original: Decimal | None
    total: Decimal | None
    contingency: Decimal | None
    exchange_rate: Decimal | None
    budget_limit_brl: float
    pricing: PricingSnapshot | None = None
    blockers: list[str] = field(default_factory=list)
    output_manifests: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def executable(self) -> bool:
        return not self.blockers


class ExecutionBackend(Protocol):
    def generate_scene(self, scene: SceneSpec, fingerprint: str) -> str: ...
    def synthesize_voice(self, episode: EpisodeSpec, voice: VoiceSpec) -> str: ...
    def generate_music(self, campaign: Campaign) -> str: ...
    def assemble_episode(self, manifest: dict[str, Any]) -> dict[str, str]: ...


@dataclass
class ExecutionCheckpoint:
    approved_scene_artifacts: dict[str, str] = field(default_factory=dict)
    completed_episodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    music_artifact: str | None = None


def load_campaign(path: Path) -> Campaign:
    return Campaign.model_validate_json(path.read_text(encoding="utf-8"))


def load_pricing(path: Path) -> PricingSnapshot:
    return PricingSnapshot.model_validate_json(path.read_text(encoding="utf-8"))


def _q(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _canonical_hash(payload: Any, length: int = 16) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()[:length]


def scene_fingerprint(campaign: Campaign, scene: SceneSpec) -> str:
    return _canonical_hash({
        "scene": scene.model_dump(mode="json"),
        "character": campaign.character.model_dump(mode="json"),
        "world": campaign.world.model_dump(mode="json"),
        "format": campaign.format.model_dump(mode="json"),
    })


def episode_job_id(campaign: Campaign, episode: EpisodeSpec) -> str:
    scenes = {s.id: s for s in campaign.scenes}
    return _canonical_hash({
        "campaign": campaign.campaign_id,
        "schema": campaign.schema_version,
        "series": campaign.series.model_dump(mode="json"),
        "episode": episode.model_dump(mode="json"),
        "scenes": [scenes[sid].model_dump(mode="json") for sid in episode.scene_ids],
        "character": campaign.character.model_dump(mode="json"),
        "voice": campaign.voice.model_dump(mode="json"),
        "world": campaign.world.model_dump(mode="json"),
        "disclosure": campaign.positioning.ai_disclosure,
    })


def validate_assets(campaign: Campaign, root: Path) -> list[str]:
    assets = {
        "ambassador": campaign.character.ambassador_asset,
        "Lia": campaign.character.visual_reference,
        "símbolo": campaign.character.symbol_reference,
        "voz Bela": campaign.voice.config_asset,
        "Sala de Continuidade": campaign.world.reference,
    }
    blockers = []
    for label, relative in assets.items():
        if not (root / relative).is_file():
            blockers.append(f"asset obrigatório ausente ({label}): {relative}")
    reference_path = root / campaign.character.visual_reference
    if reference_path.is_file():
        if reference_path.stat().st_size > 8 * 1024 * 1024:
            blockers.append("referência da Lia excede o limite de 8 MB")
        try:
            from PIL import Image
            with Image.open(reference_path) as image:
                width, height = image.size
                ratio = width / height
                if abs(ratio - (9 / 16)) > 0.01:
                    blockers.append(f"referência da Lia não é vertical 9:16: {width}x{height}")
        except Exception as exc:  # noqa: BLE001 - gate fail-closed
            blockers.append(f"referência da Lia é inválida: {type(exc).__name__}")
    if not blockers:
        ambassador = json.loads((root / campaign.character.ambassador_asset).read_text(encoding="utf-8"))
        voice = ambassador.get("voice", {})
        if voice.get("public_name") != "Bela" or not voice.get("voice_id"):
            blockers.append("voz Bela não está configurada com voice_id")
        if voice.get("mapping_status") != "verified_by_acoustic_match":
            blockers.append("configuração da voz Bela não está verificada")
        if ambassador.get("ambassador", {}).get("visual_reference") != campaign.character.visual_reference:
            blockers.append("referência da Lia diverge do ambassador.json")
        if ambassador.get("world", {}).get("home_set") != campaign.world.name:
            blockers.append("referência da Sala de Continuidade diverge do ambassador.json")
    return blockers


def narration_character_counts(campaign: Campaign) -> dict[str, int]:
    """Conta exatamente o texto enviado ao TTS: blocos unidos por um espaço."""
    return {episode.id: len(" ".join(episode.narration)) for episode in campaign.episodes}


def _provider_costs(campaign: Campaign, pricing: PricingSnapshot | None) -> list[CostLine]:
    if pricing is None:
        return []
    char_count = sum(narration_character_counts(campaign).values())
    units = {
        "video": Decimal(str(sum(scene.duration_s for scene in campaign.scenes))),
        "voice": Decimal(char_count) / Decimal(1000),
        "music": Decimal(pricing.inventory.music_renders),
        "post": Decimal(1),
    }
    lines = []
    for entry in pricing.prices:
        quantity = units.get(entry.purpose, Decimal(1))
        subtotal = None if entry.unit_price is None else _q(quantity * entry.unit_price)
        lines.append(CostLine(
            provider_id=entry.purpose, provider_name=entry.provider, currency=entry.currency,
            unit=entry.billing_unit, units=quantity, unit_amount=entry.unit_price,
            subtotal=subtotal, confirmed=entry.confirmed, note=entry.notes,
        ))
    return lines


def _episode_costs(campaign: Campaign, lines: list[CostLine]) -> dict[str, Decimal | None]:
    video = next((line for line in lines if line.provider_id == "video"), None)
    voice = next((line for line in lines if line.provider_id == "voice"), None)
    music = next((line for line in lines if line.provider_id == "music"), None)
    if not video or not voice or not music or any(x.unit_amount is None for x in (video, voice, music)):
        return {episode.id: None for episode in campaign.episodes}
    references = {scene.id: sum(scene.id in ep.scene_ids for ep in campaign.episodes) for scene in campaign.scenes}
    chars_by_episode = narration_character_counts(campaign)
    result = {}
    for episode in campaign.episodes:
        seconds = sum(
            Decimal(str(next(s.duration_s for s in campaign.scenes if s.id == sid)))
            / Decimal(references[sid]) for sid in episode.scene_ids
        )
        chars = Decimal(chars_by_episode[episode.id]) / Decimal(1000)
        result[episode.id] = _q(
            seconds * (video.unit_amount or Decimal(0))
            + chars * (voice.unit_amount or Decimal(0))
            + (music.unit_amount or Decimal(0)) / Decimal(len(campaign.episodes))
        )
    return result


def build_output_manifest(campaign: Campaign, episode: EpisodeSpec, job_id: str,
                          fingerprints: dict[str, str]) -> dict[str, Any]:
    scene_map = {scene.id: scene for scene in campaign.scenes}
    return {
        "schema_version": campaign.schema_version,
        "campaign_id": campaign.campaign_id,
        "episode_id": episode.id,
        "job_id": job_id,
        "series": campaign.series.name,
        "format": campaign.format.primary,
        "duration_s": sum(scene_map[sid].duration_s for sid in episode.scene_ids),
        "character": {"name": campaign.character.name, "reference": campaign.character.visual_reference},
        "voice": {"name": campaign.voice.name, "config": campaign.voice.config_asset},
        "world": {"name": campaign.world.name, "reference": campaign.world.reference},
        "scene_artifacts": [
            {"scene_id": sid, "fingerprint": fingerprints[sid], "path": None,
             "image_url": campaign.character.visual_reference, "status": "planned"}
            for sid in episode.scene_ids
        ],
        "voice_artifact": None,
        "music_artifact": None,
        "outputs": {name: None for name in campaign.assembly.outputs},
        "thumbnail": episode.thumbnail,
        "instagram_caption": episode.instagram_caption,
        "linkedin_text": episode.linkedin_text,
        "cta": episode.cta,
        "destination": campaign.beta10.destination if episode.id.startswith("ep03") else None,
        "disclosure": campaign.positioning.ai_disclosure,
        "source_refs": episode.source_refs,
        "status": "planned",
    }


def build_plan(campaign: Campaign, root: Path, *, budget_limit_brl: float | None = None,
               scene_limit: int | None = None, pricing: PricingSnapshot | None = None,
               pricing_path: Path | None = None, as_of: datetime | None = None) -> CampaignPlan:
    budget_limit = settings.job_budget_brl_max if budget_limit_brl is None else budget_limit_brl
    max_scenes = settings.job_max_scenes if scene_limit is None else scene_limit
    blockers = validate_assets(campaign, root)
    snapshot_path = pricing_path or root / "campaigns" / "retoma-dev-real" / "pricing.json"
    if pricing is None:
        if snapshot_path.is_file():
            pricing = load_pricing(snapshot_path)
        else:
            blockers.append(f"snapshot de preços ausente: {snapshot_path.relative_to(root)}")
    now = as_of or datetime.now().astimezone()
    if len(campaign.scenes) > max_scenes:
        blockers.append(f"campanha tem {len(campaign.scenes)} cenas únicas; limite configurado={max_scenes}")
    fingerprints = {scene.id: scene_fingerprint(campaign, scene) for scene in campaign.scenes}
    jobs = {episode.id: episode_job_id(campaign, episode) for episode in campaign.episodes}
    counts = {scene.id: sum(scene.id in ep.scene_ids for ep in campaign.episodes) for scene in campaign.scenes}
    reused = [scene.id for scene in campaign.scenes if counts[scene.id] > 1]
    new = [scene.id for scene in campaign.scenes if counts[scene.id] == 1]
    durations = {
        ep.id: sum(next(s.duration_s for s in campaign.scenes if s.id == sid) for sid in ep.scene_ids)
        for ep in campaign.episodes
    }
    if pricing is not None:
        if pricing.campaign_id != campaign.campaign_id:
            blockers.append("snapshot de preços incompatível com campaign_id")
        actual_models = {
            "video": VIDEO_ENDPOINT,
            "voice": json.loads((root / campaign.voice.config_asset).read_text(encoding="utf-8"))["voice"]["model"],
            "music": "fal-ai/stable-audio-25/text-to-audio",
            "post": "ffmpeg+pillow",
        }
        by_purpose = {entry.purpose: entry for entry in pricing.prices}
        for purpose in ("video", "voice", "music", "post"):
            entry = by_purpose.get(purpose)
            if entry is None:
                blockers.append(f"preço ausente no snapshot: {purpose}")
                continue
            if entry.model_id != actual_models[purpose]:
                blockers.append(
                    f"modelo incompatível no snapshot ({purpose}): configurado={actual_models[purpose]} snapshot={entry.model_id}"
                )
            if entry.valid_until < now:
                blockers.append(f"snapshot vencido: {purpose} expirou em {entry.valid_until.isoformat()}")
            if not entry.confirmed:
                blockers.append(f"preço não confirmado: {entry.provider}/{entry.model_id}. {entry.notes}")
            if entry.unit_price is None:
                blockers.append(f"preço ausente no snapshot: {purpose}/{entry.model_id}")
        video_price = by_purpose.get("video")
        if video_price:
            if video_price.model_id != VIDEO_ENDPOINT:
                blockers.append(f"endpoint de vídeo antigo ou incompatível: {video_price.model_id}")
            if video_price.resolution != ACTUAL_VIDEO_RESOLUTION:
                blockers.append("resolução do snapshot não corresponde ao payload 1080p do motor")
            if video_price.aspect_ratio != ACTUAL_VIDEO_ASPECT_RATIO:
                blockers.append("aspect ratio do snapshot não corresponde ao payload 9:16 do motor")
            if campaign.format.primary != video_price.aspect_ratio:
                blockers.append(
                    f"formato real do provider ({video_price.aspect_ratio}) diverge da campanha ({campaign.format.primary})"
                )
            accepted = set(video_price.accepted_durations_seconds or [])
            if not {int(scene.duration_s) for scene in campaign.scenes} <= accepted:
                blockers.append("duração de cena incompatível com snapshot do modelo de vídeo")
            if any(scene.duration_s != 4.0 for scene in campaign.scenes):
                blockers.append("a campanha Veo 3.1 I2V exige duração de 4s por cena")
        inventory = pricing.inventory
        computed_inventory = (
            len(campaign.scenes), len(new), len(reused),
            int(sum(scene.duration_s for scene in campaign.scenes)),
            [int(durations[ep.id]) for ep in campaign.episodes],
        )
        snap_inventory = (
            inventory.unique_scenes, inventory.exclusive_scenes, inventory.reused_scenes,
            inventory.unique_video_seconds, inventory.episode_durations_seconds,
        )
        if computed_inventory != snap_inventory:
            blockers.append("inventário do snapshot diverge dos ativos únicos da campanha")
    costs = _provider_costs(campaign, pricing)
    for line in costs:
        if line.unit_amount is None:
            blockers.append(f"preço ausente: {line.provider_name}/{line.unit}")
    confirmed_subtotal = _q(sum((line.subtotal or Decimal(0) for line in costs if line.confirmed), Decimal(0)))
    provisional_subtotal = _q(sum((line.subtotal or Decimal(0) for line in costs), Decimal(0)))
    currencies = {line.currency for line in costs if line.subtotal and line.provider_id != "post"}
    subtotal_original = provisional_subtotal if currencies == {"USD"} else None
    contingency_original = None
    total_original = None
    exchange_rate = None
    contingency = None
    total = None
    if pricing is not None:
        policy = pricing.contingency
        if not policy.confirmed:
            blockers.append(f"contingência não confirmada: {policy.notes}")
        if subtotal_original is not None and policy.confirmed:
            contingency_original = _q(subtotal_original * policy.percent / Decimal(100))
            total_original = _q(subtotal_original + contingency_original)
        fx = pricing.exchange_rate
        if fx is None or fx.unit_price is None:
            blockers.append("câmbio USD/BRL ausente; conversão para reais não foi inventada")
        else:
            if not fx.confirmed:
                blockers.append("câmbio USD/BRL não confirmado")
            if fx.valid_until < now:
                blockers.append(f"snapshot de câmbio vencido em {fx.valid_until.isoformat()}")
            if fx.confirmed and fx.valid_until >= now:
                exchange_rate = fx.unit_price
                if contingency_original is not None and total_original is not None:
                    contingency = _q(contingency_original * exchange_rate)
                    total = _q(total_original * exchange_rate)
    if total is not None and total > budget_limit:
        blockers.append(f"custo total R${total:.2f} excede teto R${budget_limit:.2f}")
    manifests = {
        ep.id: build_output_manifest(campaign, ep, jobs[ep.id], fingerprints)
        for ep in campaign.episodes
    }
    return CampaignPlan(
        campaign=campaign, root=root, job_ids=jobs, scene_fingerprints=fingerprints,
        new_scene_ids=new, reused_scene_ids=reused, episode_durations=durations,
        cost_lines=costs, episode_costs=_episode_costs(campaign, costs),
        confirmed_subtotal=confirmed_subtotal, provisional_subtotal=provisional_subtotal,
        subtotal_original=subtotal_original, contingency_original=contingency_original,
        total_original=total_original,
        total=total, contingency=contingency, exchange_rate=exchange_rate,
        budget_limit_brl=budget_limit, pricing=pricing,
        blockers=list(dict.fromkeys(blockers)), output_manifests=manifests,
    )


def execute_plan(plan: CampaignPlan, backend: ExecutionBackend,
                 checkpoint: ExecutionCheckpoint | None = None) -> dict[str, dict[str, Any]]:
    if not plan.executable:
        raise RuntimeError("execução bloqueada: " + " | ".join(plan.blockers))
    campaign = plan.campaign
    checkpoint = checkpoint or ExecutionCheckpoint()
    scenes = {scene.id: scene for scene in campaign.scenes}
    artifact_by_fingerprint = checkpoint.approved_scene_artifacts
    if checkpoint.music_artifact is None:
        checkpoint.music_artifact = backend.generate_music(campaign)
    music = checkpoint.music_artifact
    completed = checkpoint.completed_episodes
    for episode in campaign.episodes:
        if episode.id in completed:
            continue
        manifest = json.loads(json.dumps(plan.output_manifests[episode.id]))
        for item in manifest["scene_artifacts"]:
            fingerprint = item["fingerprint"]
            if fingerprint not in artifact_by_fingerprint:
                artifact_by_fingerprint[fingerprint] = backend.generate_scene(
                    scenes[item["scene_id"]], fingerprint
                )
            item.update(path=artifact_by_fingerprint[fingerprint], status="approved")
        manifest["voice_artifact"] = backend.synthesize_voice(episode, campaign.voice)
        manifest["music_artifact"] = music
        manifest["outputs"] = backend.assemble_episode(manifest)
        manifest["status"] = "complete"
        completed[episode.id] = manifest
    return dict(completed)
