"""Independent, local-only contracts and planning for Jacob Soul."""
from __future__ import annotations

import hashlib
import json
import wave
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Format(Contract):
    aspect_ratio: Literal["16:9"]
    width: Literal[1920]
    height: Literal[1080]
    fps: Literal[30]


def local_path(value: str) -> str:
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or not value.startswith("assets/jacob-soul/") or ":" in value:
        raise ValueError("asset must be local under assets/jacob-soul")
    return value


class Music(Contract):
    kind: Literal["external"]
    path: str

    @model_validator(mode="after")
    def validate_path(self):
        local_path(self.path)
        return self


class Episode(Contract):
    number: Literal[1]
    title: Literal["Ainda Tem Café"]


class Scene(Contract):
    id: str = Field(min_length=1)
    kind: Literal["photo_motion"]
    motion: Literal["push_in", "pull_out", "pan_left", "pan_right", "ken_burns", "crossfade"]
    editorial_duration_s: int = Field(gt=0)
    provider_duration_s: None = None
    photos: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_photos(self):
        for photo in self.photos:
            local_path(photo)
        if self.motion == "crossfade" and len(self.photos) < 2:
            raise ValueError("crossfade requires at least two photos")
        return self


SCENE_SCHEDULE = (
    ("cold_open_cafe", 10), ("jacob_reflection", 15), ("first_chords", 18),
    ("groove_build", 20), ("lyrics_notebook", 18), ("vocal_search", 18),
    ("layers", 18), ("reveal", 30), ("endcard", 15),
)


class Campaign(Contract):
    campaign_id: Literal["jacob-soul-bastidores"]
    title: Literal["Jacob Soul — Bastidores da Criação"]
    episode: Episode
    format: Format
    music: Music
    scenes: list[Scene]

    @model_validator(mode="after")
    def validate_schedule(self):
        if tuple((s.id, s.editorial_duration_s) for s in self.scenes) != SCENE_SCHEDULE:
            raise ValueError("invalid episode scene order or editorial durations")
        return self


def load_campaign(path: Path) -> Campaign:
    return Campaign.model_validate(json.loads(path.read_text(encoding="utf-8")))


def fingerprint(value: object) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_plan(campaign: Campaign, root: Path) -> dict:
    """Read local assets and return a plan; never render, enqueue or write."""
    campaign = Campaign.model_validate(campaign.model_dump())
    root = root.resolve()
    assets = {}
    blockers = []
    paths = sorted({campaign.music.path, *(p for s in campaign.scenes for p in s.photos)})
    for relative in paths:
        path = (root / relative).resolve()
        status, digest = "missing", None
        if not path.is_relative_to(root / "assets" / "jacob-soul"):
            status = "outside_asset_root"
        elif path.is_file():
            try:
                content = path.read_bytes()
                status = "present" if content else "empty"
                digest = hashlib.sha256(content).hexdigest()
            except OSError:
                status = "unreadable"
        assets[relative] = {"status": status, "sha256": digest}
        if status != "present":
            blockers.append(f"{status}: {relative}")
    timeline = []
    frame = 0
    for scene in campaign.scenes:
        frames = scene.editorial_duration_s * campaign.format.fps
        timeline.append({**scene.model_dump(), "renderer": "local_photo_motion",
                         "start_frame": frame, "frame_count": frames,
                         "fingerprint": fingerprint({"scene": scene.model_dump(),
                             "format": campaign.format.model_dump(),
                             "assets": {p: assets[p] for p in scene.photos}})})
        frame += frames
    duration = frame / campaign.format.fps
    audio_duration = None
    difference = None
    if assets[campaign.music.path]["status"] == "present":
        try:
            with wave.open(str(root / campaign.music.path), "rb") as audio:
                audio_duration = audio.getnframes() / audio.getframerate()
            difference = abs(duration - audio_duration)
            if difference > 1.0:
                blockers.append(f"editorial_duration_mismatch: timeline={duration:.6f}s audio={audio_duration:.6f}s difference={difference:.6f}s exceeds 1.0s")
        except (OSError, EOFError, wave.Error):
            blockers.append("invalid_audio: expected readable PCM WAV")
    return {"audio_duration_s": audio_duration, "duration_difference_s": difference,
            "mode": "dry-run", "campaign_id": campaign.campaign_id,
            "title": campaign.title, "episode": campaign.episode.model_dump(),
            "format": campaign.format.model_dump(), "scenes": timeline,
            "music": campaign.music.model_dump(), "assets": assets,
            "total_frames": frame, "editorial_duration_s": frame // campaign.format.fps,
            "fingerprint": fingerprint({"campaign": campaign.model_dump(), "assets": assets}),
            "provider_calls": [], "paid_cost_brl": "0.00", "blockers": blockers,
            "status": "blocked" if blockers else "planned"}
