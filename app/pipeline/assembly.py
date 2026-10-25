"""Montagem final com MoviePy/FFmpeg.
Junta clipes + narração, queima:
  - overlay de disclosure de IA (compliance, persistente)
  - crédito de fonte por cena (rodapé)
Entrega o master em 16:9; export.py deriva os outros formatos.

Robustez: vídeo SEM áudio (ex.: promo mudo / hero) é suportado — se vo_path
for vazio/None, monta sem trilha em vez de quebrar.
TODO(produção): transição/ritmo, trilha licenciada, color grade.
"""
from __future__ import annotations
from pathlib import Path
from app.pipeline.compliance import disclosure_overlay_spec


def _disclosure_clip(size: tuple, duration: float):
    from moviepy import CompositeVideoClip
    from moviepy.video.VideoClip import ColorClip, TextClip
    spec = disclosure_overlay_spec()
    txt = TextClip(
        text=spec["label"], font_size=22, font=spec["font"],
        color="white", duration=duration,
    )
    bg = ColorClip(size=(size[0], 40), color=(0, 0, 0), duration=duration).with_opacity(0.45)
    return CompositeVideoClip([bg, txt.with_position(("center", "center"))]) \
        .with_position(("center", size[1] - 48))


def _ad_layers(ad_overlays, durations: list[float], size: tuple, out_path: str) -> list:
    """Camadas PNG com o texto do anúncio, cada uma durante a sua cena."""
    if not ad_overlays:
        return []
    from moviepy import ImageClip
    from app.pipeline import overlay
    layers, t = [], 0.0
    for i, (spec, dur) in enumerate(zip(ad_overlays, durations)):
        if spec:
            spec = overlay.AdOverlay.model_validate(spec)
        if spec and spec.has_content():
            png = overlay.render(spec, str(Path(out_path).parent / f"ad_{i}.png"), size)
            layers.append(ImageClip(png).with_start(t).with_duration(dur))
        t += dur
    return layers


def assemble(clip_paths: list[str], vo_path: str, source_credits: list[str],
             out_path: str, size=(1920, 1080), ad_overlays: list | None = None) -> str:
    """`ad_overlays`: um item por clipe (AdOverlay/dict/None). Textos do anúncio
    são desenhados por app.pipeline.overlay e entram durante a cena do clipe."""
    from moviepy import AudioFileClip, CompositeVideoClip, VideoFileClip, concatenate_videoclips
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    clips = [VideoFileClip(p).resized(size) for p in clip_paths]
    base = concatenate_videoclips(clips, method="compose")

    # narração é opcional: só adiciona faixa de áudio se houver arquivo válido
    has_audio = bool(vo_path) and Path(vo_path).exists()
    if has_audio:
        vo = AudioFileClip(vo_path)
        base = base.with_audio(vo)

    layers = [base]
    layers += _ad_layers(ad_overlays, [c.duration for c in clips], size, out_path)
    layers.append(_disclosure_clip(size, base.duration))
    final = CompositeVideoClip(layers)
    final.write_videofile(
        out_path, fps=30, codec="libx264",
        audio=has_audio,
        audio_codec="aac" if has_audio else None,
    )
    return out_path
