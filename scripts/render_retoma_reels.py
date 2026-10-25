"""Aplica textos e identidade oficial ao vídeo Retoma Reels v1.

Aceita uma montagem vertical já concluída pelo Motor Síntese:

    python -m scripts.render_retoma_reels --input out/ID/video_9x16.mp4
    python -m scripts.render_retoma_reels --job-id ID

O renderer usa Pillow para tipografia e MoviePy para composição, evitando a
dependência do ImageMagick e mantendo todo texto determinístico.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1080
HEIGHT = 1920
INK = "#102D2A"
PAPER = "#F5F1E7"
CURRENT = "#FF6258"
MIST = "#AAA8BA"

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAMPAIGN = ROOT / "campaigns" / "retoma-reels-v1" / "campaign.json"
DEFAULT_LOGO = ROOT / "assets" / "retoma" / "retoma-logo-inverse.png"
DEFAULT_OUTPUT = ROOT / "out" / "retoma" / "retoma-reels-v1.mp4"


def font_path(mono: bool = False, bold: bool = False) -> str:
    candidates = []
    if mono:
        candidates.extend(
            [
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
                if bold
                else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            ]
        )
    else:
        candidates.extend(
            [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
                if bold
                else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            ]
        )
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Nenhuma fonte DejaVu Sans compatível foi encontrada.")


def load_font(size: int, *, mono: bool = False, bold: bool = False):
    return ImageFont.truetype(font_path(mono=mono, bold=bold), size=size)


def text_size(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0], box[3] - box[1]


def wrap_text(
    draw: ImageDraw.ImageDraw, text: str, font, max_width: int
) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if text_size(draw, candidate, font)[0] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def draw_lines(
    draw: ImageDraw.ImageDraw,
    lines: Iterable[str],
    xy: tuple[int, int],
    font,
    fill: str,
    gap: int,
) -> int:
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += text_size(draw, line or "Ag", font)[1] + gap
    return y


def scrim(draw: ImageDraw.ImageDraw, *, top: int = 980, alpha: int = 218) -> None:
    # O gradiente deixa o rosto/cenário visível e sustenta contraste AA no rodapé.
    for y in range(top, HEIGHT):
        progress = (y - top) / max(1, HEIGHT - top)
        opacity = int(alpha * min(1.0, progress * 1.8))
        draw.rectangle((0, y, WIDTH, y + 1), fill=(16, 45, 42, opacity))


def base_overlay() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image, "RGBA")


def brand_label(draw: ImageDraw.ImageDraw, y: int = 122) -> None:
    font = load_font(28, bold=True)
    draw.rounded_rectangle((72, y, 260, y + 58), radius=10, fill=CURRENT)
    draw.text((94, y + 12), "RETOMA", font=font, fill=INK)


def render_hook(cue: dict, output: Path) -> None:
    image, draw = base_overlay()
    scrim(draw, top=790)
    brand_label(draw)
    draw.rectangle((72, 1085, 86, 1515), fill=CURRENT)
    title = load_font(82, bold=True)
    lines = wrap_text(draw, cue["headline"], title, 850)
    y = draw_lines(draw, lines, (120, 1090), title, PAPER, 22)
    subtitle = load_font(38)
    draw_lines(draw, wrap_text(draw, cue["subheadline"], subtitle, 850), (120, y + 28), subtitle, MIST, 14)
    image.save(output)


def render_risk(cue: dict, output: Path) -> None:
    image, draw = base_overlay()
    scrim(draw, top=760)
    small = load_font(32, bold=True)
    draw.text((72, 1040), "DESORIENTAÇÃO OPERACIONAL", font=small, fill=CURRENT)
    title = load_font(78, bold=True)
    y = draw_lines(draw, wrap_text(draw, cue["headline"], title, 890), (72, 1115), title, PAPER, 20)
    mono = load_font(37, mono=True)
    draw_lines(draw, [cue["subheadline"]], (72, y + 38), mono, MIST, 12)
    image.save(output)


def render_terminal(cue: dict, output: Path) -> None:
    image, draw = base_overlay()
    scrim(draw, top=550, alpha=190)
    card = (72, 875, 1008, 1465)
    draw.rounded_rectangle(card, radius=28, fill=(16, 45, 42, 238), outline=(170, 168, 186, 130), width=2)
    draw.ellipse((112, 920, 132, 940), fill=CURRENT)
    draw.ellipse((144, 920, 164, 940), fill="#B47B16")
    draw.ellipse((176, 920, 196, 940), fill="#2F7D64")
    mono = load_font(48, mono=True, bold=True)
    draw.text((112, 1000), cue["headline"], font=mono, fill=PAPER)
    body = load_font(34, mono=True)
    y = 1115
    for line in cue["lines"]:
        color = CURRENT if line.startswith("→") else PAPER
        draw.text((112, y), line, font=body, fill=color)
        y += 72
    image.save(output)


def render_evidence(cue: dict, output: Path) -> None:
    image, draw = base_overlay()
    scrim(draw, top=600)
    title = load_font(52, bold=True)
    title_lines = wrap_text(draw, cue["headline"], title, 900)
    title_end = draw_lines(draw, title_lines, (72, 865), title, PAPER, 14)
    body = load_font(41, bold=True)
    y = title_end + 30
    for index, line in enumerate(cue["lines"]):
        color = CURRENT if index == len(cue["lines"]) - 1 else PAPER
        draw.rounded_rectangle((72, y, 1008, y + 104), radius=18, fill=(16, 45, 42, 225))
        draw.rectangle((72, y, 84, y + 104), fill=color)
        draw.text((116, y + 25), line, font=body, fill=color)
        y += 126
    image.save(output)


def render_beta(cue: dict, output: Path) -> None:
    image, draw = base_overlay()
    scrim(draw, top=620)
    number = load_font(156, bold=True)
    draw.text((72, 900), cue["headline"], font=number, fill=CURRENT)
    title = load_font(66, bold=True)
    y = draw_lines(draw, wrap_text(draw, cue["subheadline"], title, 900), (72, 1090), title, PAPER, 18)
    detail = load_font(34)
    draw.text((72, y + 34), "Beta privado • gratuito • para devs", font=detail, fill=MIST)
    image.save(output)


def render_end(cue: dict, output: Path, logo_path: Path) -> None:
    image = Image.new("RGBA", (WIDTH, HEIGHT), INK)
    draw = ImageDraw.Draw(image, "RGBA")
    logo = Image.open(logo_path).convert("RGBA")
    logo.thumbnail((780, 220), Image.Resampling.LANCZOS)
    image.alpha_composite(logo, ((WIDTH - logo.width) // 2, 580))
    title = load_font(54, bold=True)
    title_width = text_size(draw, cue["headline"], title)[0]
    draw.text(((WIDTH - title_width) // 2, 870), cue["headline"], font=title, fill=PAPER)
    subtitle = load_font(37)
    subtitle_width = text_size(draw, cue["subheadline"], subtitle)[0]
    draw.text(((WIDTH - subtitle_width) // 2, 970), cue["subheadline"], font=subtitle, fill=MIST)
    cta = load_font(44, mono=True, bold=True)
    cta_text = cue["cta"]
    cta_width = text_size(draw, cta_text, cta)[0]
    pad_x = 46
    x = (WIDTH - cta_width - 2 * pad_x) // 2
    draw.rounded_rectangle((x, 1120, x + cta_width + 2 * pad_x, 1210), radius=18, fill=CURRENT)
    draw.text((x + pad_x, 1138), cta_text, font=cta, fill=INK)
    image.save(output)


RENDERERS = {
    "hook": render_hook,
    "risk": render_risk,
    "terminal": render_terminal,
    "evidence": render_evidence,
    "beta": render_beta,
}


def render_overlay(cue: dict, output: Path, logo_path: Path) -> None:
    layout = cue["layout"]
    if layout == "end":
        render_end(cue, output, logo_path)
        return
    renderer = RENDERERS.get(layout)
    if not renderer:
        raise ValueError(f"Layout desconhecido: {layout}")
    renderer(cue, output)


def resolve_input(input_arg: str | None, job_id: str | None) -> Path:
    if input_arg:
        candidate = Path(input_arg).expanduser().resolve()
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"Vídeo não encontrado: {candidate}")

    if not job_id:
        raise ValueError("Informe --input ou --job-id.")

    job_dir = ROOT / "out" / job_id
    preferred = [
        job_dir / "video_9x16.mp4",
        job_dir / "video-9x16.mp4",
        job_dir / "final_9x16.mp4",
    ]
    for candidate in preferred:
        if candidate.is_file():
            return candidate
    matches = sorted(job_dir.rglob("*9x16*.mp4")) if job_dir.is_dir() else []
    if matches:
        return matches[-1]
    raise FileNotFoundError(f"Nenhum vídeo 9x16 encontrado em {job_dir}")


def fit_vertical(video):
    width, height = video.size
    scale = max(WIDTH / width, HEIGHT / height)
    resized = video.resized(new_size=(round(width * scale), round(height * scale)))
    return resized.cropped(
        x_center=resized.w / 2,
        y_center=resized.h / 2,
        width=WIDTH,
        height=HEIGHT,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Finaliza a campanha Retoma Reels v1 em 1080x1920."
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", help="vídeo vertical já montado")
    source.add_argument("--job-id", help="job_id impresso pelo enfileirador")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--campaign", default=str(DEFAULT_CAMPAIGN))
    parser.add_argument("--logo", default=str(DEFAULT_LOGO))
    args = parser.parse_args()

    input_path = resolve_input(args.input, args.job_id)
    output_path = Path(args.output).expanduser().resolve()
    campaign_path = Path(args.campaign).expanduser().resolve()
    logo_path = Path(args.logo).expanduser().resolve()

    if not campaign_path.is_file():
        raise FileNotFoundError(f"Campanha não encontrada: {campaign_path}")
    if not logo_path.is_file():
        raise FileNotFoundError(f"Logotipo não encontrado: {logo_path}")

    campaign = json.loads(campaign_path.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)

    from moviepy import CompositeVideoClip, ImageClip, VideoFileClip

    with VideoFileClip(str(input_path)) as source_video:
        video = fit_vertical(source_video)
        layers = [video]
        with tempfile.TemporaryDirectory(prefix="retoma-reels-") as temp_dir:
            temp = Path(temp_dir)
            for index, cue in enumerate(campaign["cues"]):
                start = float(cue["start"])
                end = min(float(cue["end"]), float(video.duration))
                if end <= start:
                    continue
                overlay_path = temp / f"cue-{index:02d}.png"
                render_overlay(cue, overlay_path, logo_path)
                layer = (
                    ImageClip(str(overlay_path))
                    .with_start(start)
                    .with_duration(end - start)
                    .with_position((0, 0))
                )
                layers.append(layer)

            disclosure_path = temp / "disclosure.png"
            disclosure, draw = base_overlay()
            disclosure_font = load_font(22)
            draw.text(
                (72, HEIGHT - 70),
                campaign["disclosure"],
                font=disclosure_font,
                fill=(245, 241, 231, 175),
            )
            disclosure.save(disclosure_path)
            layers.append(
                ImageClip(str(disclosure_path))
                .with_start(0)
                .with_duration(video.duration)
                .with_position((0, 0))
            )

            final = CompositeVideoClip(layers, size=(WIDTH, HEIGHT))
            final.write_videofile(
                str(output_path),
                codec="libx264",
                audio_codec="aac",
                fps=30,
                preset="medium",
                threads=4,
            )
            final.close()

    print("\nRETOMA REELS V1 FINALIZADO")
    print(f"Entrada: {input_path}")
    print(f"Saída:   {output_path}")
    print("Próximo passo: assistir até o fim e validar voz, texto e CTA.")


if __name__ == "__main__":
    main()
