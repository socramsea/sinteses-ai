"""Pillow frames piped to local FFmpeg. Only a 20-second preview is exposed."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageOps

from app.campaigns.jacob_soul_bastidores import build_plan

SIZE = (1920, 1080)
FPS = 30
TRANSITION = 0.8
PREVIEW_RELATIVE = Path("out/jacob-soul-bastidores/previews/ep01-preview-20s.mp4")


def photo_frame(image, motion, progress, scene_id):
    """Crop in source coordinates; identical x/y scale prevents distortion."""
    progress = max(0.0, min(1.0, progress))
    amount = 0.025 if scene_id in {"cold_open_cafe", "reveal", "vocal_search"} else 0.045
    zoom = 1.015 + amount * progress
    if motion == "pull_out":
        zoom = 1.015 + amount * (1 - progress)
    if motion in {"pan_left", "pan_right", "ken_burns"}:
        zoom += 0.025
    width = min(image.width, image.height * SIZE[0] / SIZE[1]) / zoom
    height = width * SIZE[1] / SIZE[0]
    x_fraction = 0.5
    if motion == "pan_left":
        x_fraction = 0.8 - 0.6 * progress
    elif motion in {"pan_right", "ken_burns"}:
        x_fraction = 0.2 + 0.6 * progress
    left = (image.width - width) * x_fraction
    top = (image.height - height) * (0.4 + 0.2 * progress if motion == "ken_burns" else 0.5)
    return image.resize(SIZE, Image.Resampling.LANCZOS, box=(left, top, left + width, top + height))


class Timeline:
    def __init__(self, campaign, root):
        self.scenes = campaign.scenes
        self.starts = []
        self.images = {}
        start = 0
        for scene in self.scenes:
            self.starts.append(start)
            start += scene.editorial_duration_s
            for photo in scene.photos:
                with Image.open(root / photo) as image:
                    self.images[photo] = ImageOps.exif_transpose(image).convert("RGB")

    def scene_frame(self, index, time):
        scene = self.scenes[index]
        local = max(0, min(scene.editorial_duration_s, time - self.starts[index]))
        progress = local / scene.editorial_duration_s
        first = photo_frame(self.images[scene.photos[0]], scene.motion, progress, scene.id)
        if scene.motion != "crossfade":
            return first
        # Internal crossfade centered in the scene, without changing its duration.
        alpha = max(0, min(1, (local - scene.editorial_duration_s / 2) / TRANSITION + 0.5))
        if alpha == 0:
            return first
        second = photo_frame(self.images[scene.photos[1]], "push_in", progress, scene.id)
        return Image.blend(first, second, alpha)

    def frame(self, time):
        # Centered overlaps preserve all editorial boundaries and total runtime.
        for i, boundary in enumerate(self.starts[1:], 1):
            if boundary - TRANSITION / 2 <= time < boundary + TRANSITION / 2:
                alpha = (time - boundary + TRANSITION / 2) / TRANSITION
                return Image.blend(self.scene_frame(i - 1, time), self.scene_frame(i, time), alpha)
        index = max(i for i, start in enumerate(self.starts) if start <= time)
        return self.scene_frame(index, time)


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                             "-of", "json", str(path)], check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def render_preview(campaign, root):
    root = Path(root).resolve()
    plan = build_plan(campaign, root)
    if plan["blockers"]:
        raise ValueError("Preview blocked: " + " | ".join(plan["blockers"]))
    output = root / PREVIEW_RELATIVE
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Existing preview preserved: {output}")
    temporary = output.with_suffix(".partial.mp4")
    timeline = Timeline(campaign, root)
    # Preview ends with a listening fade. A future master must fade at the real
    # audio end, retain the full track, and never loop or time-stretch it.
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", "30", "-i", "pipe:0",
               "-protocol_whitelist", "file", "-i", str(root / campaign.music.path),
               "-map", "0:v:0", "-map", "1:a:0", "-t", "20",
               "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-threads", "2",
               "-pix_fmt", "yuv420p", "-r", "30",
               "-af", "afade=t=in:st=0:d=0.3,afade=t=out:st=19.5:d=0.5",
               "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
               "-movflags", "+faststart", str(temporary)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for frame in range(20 * FPS):
            process.stdin.write(timeline.frame(frame / FPS).tobytes())
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError("Local FFmpeg render failed")
    except BaseException:
        process.terminate()
        process.wait()
        raise
    info = probe(temporary)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    if not (video["width"] == 1920 and video["height"] == 1080
            and video["avg_frame_rate"] == "30/1" and video["codec_name"] == "h264"
            and video["pix_fmt"] == "yuv420p" and audio["codec_name"] == "aac"
            and audio["channels"] == 2 and audio["sample_rate"] == "48000"
            and abs(float(info["format"]["duration"]) - 20) <= 0.1):
        raise RuntimeError("Preview failed media validation; partial preserved")
    temporary.rename(output)
    return output
