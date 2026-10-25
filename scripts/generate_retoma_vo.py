"""Gera a locução definitiva da campanha Retoma com a voz global da Lia/Bela."""
from __future__ import annotations

import argparse
import json
import pathlib
import time
import urllib.request

from app.config import settings
from scripts.generate_vo import MODEL, _req

ROOT = pathlib.Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "campaigns" / "retoma-beta10" / "campaign.json"
AMBASSADOR = ROOT / "assets" / "retoma" / "ambassador.json"
OUTPUT = ROOT / "out" / "retoma-beta10" / "vo-bela-recruitment.mp3"


def build_text(campaign: dict) -> str:
    lines = [scene["narration"].strip() for scene in campaign["scenes"]]
    # A pausa central sustenta o conceito; as demais apenas separam os beats.
    parts = []
    for index, line in enumerate(lines):
        parts.append(line)
        parts.append("<#0.8#>" if index == 4 else "<#0.35#>")
    return " ".join(parts[:-1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    campaign = json.loads(CAMPAIGN.read_text(encoding="utf-8"))
    ambassador = json.loads(AMBASSADOR.read_text(encoding="utf-8"))
    voice = ambassador["voice"]
    if voice.get("mapping_status") != "verified_by_acoustic_match":
        raise SystemExit("voice ID da Bela ainda não foi verificado")
    text = build_text(campaign)
    estimated_usd = len(text) / 1000 * 0.10
    print(f"voz={voice['public_name']} chars={len(text)} estimativa=US${estimated_usd:.3f}")
    if args.dry_run:
        print(text)
        return
    if OUTPUT.exists() and not args.force:
        print(f"[skip] locução já existe: {OUTPUT}")
        return
    if not settings.fal_key:
        raise SystemExit("FAL_KEY ausente")

    payload = {
        "text": text,
        "voice_setting": {
            "voice_id": voice["voice_id"],
            "speed": voice["default_speed"],
            "emotion": voice["default_emotion"],
        },
    }
    sub = _req(f"https://queue.fal.run/{MODEL}", settings.fal_key, payload)
    while True:
        status = _req(sub["status_url"], settings.fal_key)
        if status.get("status") == "COMPLETED":
            break
        if status.get("status") in ("FAILED", "ERROR"):
            raise SystemExit(f"falhou: {status.get('status')}")
        time.sleep(2)
    result = _req(sub["response_url"], settings.fal_key)
    audio = result.get("audio") or {}
    url = audio.get("url") if isinstance(audio, dict) else audio
    if not url:
        raise SystemExit("provider não retornou URL de áudio")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=180) as response:
        OUTPUT.write_bytes(response.read())
    print(f"locução salva: {OUTPUT}")


if __name__ == "__main__":
    main()
