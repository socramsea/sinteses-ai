"""Finaliza a campanha PT-BR usando os clipes já gerados, sem provider."""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parents[1]
POST = ROOT / "campaigns" / "retoma-beta10" / "post.json"
CAMPAIGN = ROOT / "campaigns" / "retoma-beta10" / "campaign.json"
LOGO = ROOT / "assets" / "retoma" / "retoma-logo-inverse.png"
VOICE = ROOT / "out" / "retoma-beta10" / "vo-bela-recruitment-48s.mp3"
SOURCE_DIR = ROOT / "out" / "d4e39d99249160ab"
OUT = ROOT / "out" / "retoma-beta10" / "final"
INK, PAPER, CURRENT, MIST = "#102D2A", "#F5F1E7", "#FF6258", "#AAA8BA"


def normalize_audio(video: Path) -> None:
    """Padroniza a entrega social em AAC estéreo 48 kHz sem recodificar o vídeo."""
    temporary = video.with_name(f".{video.stem}-audio{video.suffix}")
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-i", str(video), "-map", "0:v:0", "-map", "0:a:0",
        "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
        "-movflags", "+faststart", str(temporary),
    ], check=True)
    temporary.replace(video)


def font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)


def wrap(draw, text: str, face, width: int) -> list[str]:
    words, lines, line = text.split(), [], ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if not line or draw.textbbox((0, 0), candidate, font=face)[2] <= width:
            line = candidate
        else:
            lines.append(line); line = word
    if line: lines.append(line)
    return lines


def overlay(cue: dict, size: tuple[int, int], path: Path) -> None:
    w, h = size
    image = Image.new("RGBA", size, (0, 0, 0, 0)); draw = ImageDraw.Draw(image, "RGBA")
    if cue.get("endcard"):
        draw.rectangle((0, 0, w, h), fill=INK)
        logo = Image.open(LOGO).convert("RGBA"); logo.thumbnail((int(w * .55), int(h * .13)))
        image.alpha_composite(logo, ((w - logo.width)//2, int(h * .18)))
    else:
        top = int(h * .46)
        for y in range(top, h):
            a = int(225 * (y-top) / max(1, h-top))
            draw.line((0, y, w, y), fill=(16,45,42,a))
    margin = int(w * .067); y = int(h * (.48 if not cue.get("endcard") else .43))
    kicker = font(max(22, int(w * .026)), True)
    draw.text((margin, y), cue["kicker"], font=kicker, fill=CURRENT); y += int(h*.055)
    title = font(max(40, int(w * .052)), True)
    for line in wrap(draw, cue["headline"], title, w - 2*margin):
        draw.text((margin, y), line, font=title, fill=PAPER)
        y += int(title.size * 1.22)
    body = font(max(25, int(w * .028)))
    for line in wrap(draw, cue["body"], body, w - 2*margin):
        draw.text((margin, y + int(h*.018)), line, font=body, fill=MIST)
        y += int(body.size * 1.25)
    disclosure = font(max(16, int(w*.014)))
    draw.text((margin, h-int(h*.04)), "Imagens geradas por IA", font=disclosure, fill=(245,241,231,170))
    image.save(path)


def render_format(fmt: str, post: dict) -> Path:
    source = SOURCE_DIR / f"video_{fmt.replace(':','x')}.mp4"
    target = OUT / f"filme-recrutamento-{fmt.replace(':','x')}.mp4"
    size = {"16:9": (1920,1080), "9:16": (1080,1920), "1:1": (1080,1080)}[fmt]
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="retoma-post-") as td:
        pngs, segments = [], []
        for i, cue in enumerate(post["cues"]):
            png = Path(td) / f"{i:02d}.png"; overlay(cue, size, png); pngs.append(png)
        for i, (cue, png) in enumerate(zip(post["cues"], pngs)):
            duration = cue["end"] - cue["start"]
            segment = Path(td) / f"segment-{i:02d}.mp4"; segments.append(segment)
            subprocess.run([
                "ffmpeg", "-y", "-v", "error", "-ss", str(cue["start"]), "-i", str(source),
                "-loop", "1", "-i", str(png), "-filter_complex", "[0:v][1:v]overlay=0:0[v]",
                "-map", "[v]", "-t", str(duration), "-r", "30", "-an", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", str(segment),
            ], check=True)
        command = ["ffmpeg", "-y", "-v", "error"]
        for segment in segments:
            command.extend(["-i", str(segment)])
        command.extend(["-i", str(VOICE), "-filter_complex",
            f"{''.join(f'[{i}:v]' for i in range(len(segments)))}concat=n={len(segments)}:v=1:a=0[v]",
            "-map", "[v]", "-map", f"{len(segments)}:a:0", "-t", "48", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(target),
        ])
        subprocess.run(command, check=True)
    return target


def frame_asset(video_path: Path, out: Path, title: str, subtitle: str) -> None:
    from moviepy import VideoFileClip
    with VideoFileClip(str(video_path)) as clip:
        arr = clip.get_frame(min(2.0, clip.duration-.1))
    image = Image.fromarray(arr).convert("RGBA"); image = ImageEnhance.Brightness(image).enhance(.42)
    draw = ImageDraw.Draw(image, "RGBA"); w,h=image.size; margin=int(w*.07)
    draw.rectangle((0,0,w,h), fill=(16,45,42,70)); draw.rectangle((margin,int(h*.18),margin+18,int(h*.78)),fill=CURRENT)
    face=font(max(50,int(w*.065)),True); y=int(h*.2)
    for line in wrap(draw,title,face,w-2*margin-40):
        draw.text((margin+45,y),line,font=face,fill=PAPER); y+=int(face.size*1.18)
    small=font(max(28,int(w*.03))); draw.text((margin+45,y+25),subtitle,font=small,fill=MIST)
    out.parent.mkdir(parents=True,exist_ok=True); image.convert("RGB").save(out,quality=94)


def derivatives(vertical: Path, post: dict) -> None:
    campaign = json.loads(CAMPAIGN.read_text(encoding="utf-8"))
    encode = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-c:a", "aac", "-b:a", "160k"]
    def cut(start: float, duration: float, target: Path) -> None:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", str(start), "-i", str(vertical),
             "-t", str(duration), *encode, str(target)], check=True
        )
    cut(0, 30, OUT/"reels-30s.mp4")
    concat = (
        "[0:v]trim=0:5,setpts=PTS-STARTPTS[v0];[0:a]atrim=0:5,asetpts=PTS-STARTPTS[a0];"
        "[0:v]trim=16:21,setpts=PTS-STARTPTS[v1];[0:a]atrim=16:21,asetpts=PTS-STARTPTS[a1];"
        "[0:v]trim=42.98:47.98,setpts=PTS-STARTPTS[v2];"
        "[0:a]atrim=42.98:47.98,asetpts=PTS-STARTPTS[a2];"
        "[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[v][a]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(vertical), "-filter_complex", concat,
         "-map", "[v]", "-map", "[a]", *encode, str(OUT/"reels-15s.mp4")], check=True
    )
    with tempfile.TemporaryDirectory(prefix="retoma-hooks-") as td:
        for i, hook in enumerate(campaign["hooks"], 1):
            cue = {"kicker": f"BETA 10 • GANCHO {i}", "headline": hook.upper(),
                   "body": "10 vagas • privado e gratuito"}
            png = Path(td) / f"hook-{i}.png"; overlay(cue, (1080, 1920), png)
            intro = Path(td) / f"hook-intro-{i}.mp4"
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(vertical), "-loop", "1", "-i", str(png),
                 "-filter_complex", "[0:v][1:v]overlay=0:0[v]", "-map", "[v]", "-t", "4",
                 "-an", "-c:v", "libx264", "-threads", "1", "-preset", "veryfast", "-crf", "20",
                 "-pix_fmt", "yuv420p", str(intro)], check=True,
            )
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(intro), "-i", str(vertical),
                 "-filter_complex", "[1:v]trim=4:30,setpts=PTS-STARTPTS[tail];"
                 "[0:v][tail]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "1:a",
                 "-t", "30", "-c:v", "libx264", "-threads", "1", "-preset", "veryfast",
                 "-crf", "20", "-c:a", "copy", "-movflags", "+faststart",
                 str(OUT/f"reels-hook-{i}.mp4")],
                check=True,
            )
    for i,(start,duration) in enumerate(((0,15),(15,15),(32.98,15)),1):
        cut(start,duration,OUT/f"story-{i}.mp4")
    frame_asset(vertical, OUT/"arte-instagram.jpg", "PROCURAMOS 10 DEVS", "Beta gratuito • 129.212.147.66/get")
    frame_asset(vertical, OUT/"thumbnail.jpg", "TENTE QUEBRAR A RETOMA", "10 desenvolvedores • Beta 10")
    (OUT/"legenda.txt").write_text(post["caption"],encoding="utf-8")


def main() -> None:
    ap=argparse.ArgumentParser(); ap.add_argument("--dry-run",action="store_true")
    ap.add_argument("--derivatives-only", action="store_true"); args=ap.parse_args()
    post=json.loads(POST.read_text(encoding="utf-8"))
    required=[VOICE,*[SOURCE_DIR/f"video_{f.replace(':','x')}.mp4" for f in ("16:9","9:16","1:1")]]
    missing=[str(p) for p in required if not p.exists()]
    print(f"12 cues • 3 formatos • 2 Reels • 3 ganchos • 3 Stories • 2 artes • provider=nenhum")
    if missing: raise SystemExit(f"faltando: {missing}")
    if args.dry_run: return
    vertical = OUT / "filme-recrutamento-9x16.mp4"
    if not args.derivatives_only:
        outputs=[render_format(f,post) for f in ("16:9","9:16","1:1")]
        vertical = outputs[1]
    elif not vertical.exists():
        raise SystemExit(f"faltando filme vertical: {vertical}")
    derivatives(vertical,post)
    for video in OUT.glob("*.mp4"):
        normalize_audio(video)
    print(f"campanha finalizada em {OUT}")


if __name__ == "__main__": main()
