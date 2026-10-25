"""Interface VideoProvider + implementação fal.ai por POLLING (ADR-01).

Usa as URLs que o próprio fal devolve no submit (status_url/response_url),
em vez de montar o caminho na mão — o caminho de status do fal usa só o
prefixo base do modelo, não o slug completo.
"""
from __future__ import annotations

import time
import base64
import mimetypes
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.core.errors import ProviderTimeout

FAL_BASE = "https://queue.fal.run"
VEO31_FAST_I2V = "fal-ai/veo3.1/fast/image-to-video"


@dataclass(frozen=True)
class VideoRequest:
    prompt: str
    image_url: str
    aspect_ratio: str = "9:16"
    resolution: str = "1080p"
    duration: str = "4s"
    generate_audio: bool = False
    negative_prompt: str | None = None
    seed: int | None = None
    scene_id: str = ""
    job_id: str = ""
    endpoint: str = VEO31_FAST_I2V


def _reference_as_data_uri(image_url: str) -> str:
    """Converte referência local em data URI somente no caminho de execução."""
    path = Path(image_url)
    if not path.is_file():
        return image_url
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("referência visual excede 8 MB")
    try:
        from PIL import Image
        with Image.open(path) as image:
            width, height = image.size
            if abs((width / height) - (9 / 16)) > 0.01:
                raise ValueError(f"referência visual não é vertical 9:16: {width}x{height}")
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001 - provider gate fail-closed
        raise ValueError("referência visual inválida") from exc
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


class VideoProvider(ABC):
    @abstractmethod
    def generate(self, prompt: str, image_url: str | None, duration_s: float,
                 work_dir: str = ".work/clips", aspect_ratio: str = "16:9") -> str:
        ...


class FalProvider(VideoProvider):
    def __init__(self) -> None:
        if not settings.fal_key:
            raise RuntimeError("FAL_KEY ausente")
        self._headers = {"Authorization": f"Key {settings.fal_key}"}

    @retry(stop=stop_after_attempt(settings.job_max_retries + 1),
           wait=wait_exponential(min=2, max=20))
    def _submit(self, model: str, payload: dict) -> dict:
        with httpx.Client(timeout=60) as c:
            r = c.post(f"{FAL_BASE}/{model}", json=payload, headers=self._headers)
            r.raise_for_status()
            return r.json()  # contém request_id, status_url, response_url

    def _submit_once(self, model: str, payload: dict) -> dict:
        """Submissão sem retry; usado exclusivamente pelo canário autorizado."""
        with httpx.Client(timeout=60) as c:
            r = c.post(f"{FAL_BASE}/{model}", json=payload, headers=self._headers)
            r.raise_for_status()
            return r.json()

    def _poll(self, status_url: str, response_url: str) -> str:
        deadline = time.time() + settings.provider_poll_timeout_s
        with httpx.Client(timeout=60) as c:
            while time.time() < deadline:
                r = c.get(status_url, headers=self._headers)
                r.raise_for_status()
                st = r.json()
                status = st.get("status")
                if status == "COMPLETED":
                    out = c.get(response_url, headers=self._headers).json()
                    return self._extract_url(out)
                if status in ("FAILED", "ERROR"):
                    raise RuntimeError(f"fal job FAILED: {st}")
                time.sleep(settings.provider_poll_interval_s)
        raise ProviderTimeout("fal job estourou o timeout")

    @staticmethod
    def _extract_url(out: dict) -> str:
        # Kling/Veo variam o formato; cobre os casos conhecidos.
        v = out.get("video")
        if isinstance(v, dict) and v.get("url"):
            return v["url"]
        if isinstance(v, str):
            return v
        vids = out.get("videos")
        if isinstance(vids, list) and vids and isinstance(vids[0], dict):
            return vids[0]["url"]
        raise RuntimeError(f"URL de vídeo não encontrada na resposta: {out}")

    @staticmethod
    def _kling_duration(duration_s: float) -> str:
        """Kling aceita somente '4s', '6s' ou '8s'."""
        if duration_s <= 5:
            return "4s"
        if duration_s <= 7:
            return "6s"
        return "8s"

    @staticmethod
    def _download(url: str, dest_dir: str) -> str:
        import hashlib
        from pathlib import Path
        Path(dest_dir).mkdir(parents=True, exist_ok=True)
        fname = hashlib.md5(url.encode()).hexdigest()[:12] + ".mp4"
        dest = str(Path(dest_dir) / fname)
        timeout = httpx.Timeout(connect=30.0, read=300.0, write=60.0, pool=30.0)
        last_err = None
        dest_p = Path(dest)
        for attempt in range(1, 4):
            try:
                with httpx.Client(timeout=timeout, follow_redirects=True) as c:
                    with c.stream("GET", url) as r:
                        r.raise_for_status()
                        tmp = dest_p.with_suffix(".part")
                        with open(tmp, "wb") as f:
                            for chunk in r.iter_bytes(chunk_size=65536):
                                f.write(chunk)
                        tmp.rename(dest_p)
                return dest
            except (httpx.HTTPError, OSError) as e:
                last_err = e
                time.sleep(5 * attempt)
        raise RuntimeError(f"download falhou apos 3 tentativas: {last_err}")

    def generate(self, prompt: str, image_url: str | None, duration_s: float,
                 work_dir: str = ".work/clips", aspect_ratio: str = "16:9") -> str:
        model = settings.fal_model_i2v if image_url else settings.fal_model_t2v
        if not model:
            raise RuntimeError("slug do modelo fal não configurado (FAL_MODEL_*)")
        payload = {"prompt": prompt, "duration": self._kling_duration(duration_s)}
        if image_url:
            payload["image_url"] = image_url
        # Veo Fast gera áudio nativo por padrão em algumas versões e isso muda
        # a tarifa por segundo. O Motor monta VO/trilha separadamente, portanto
        # pedir áudio aqui só duplicaria som e custo.
        if "veo3" in model.lower():
            payload.update({
                "generate_audio": False,
                "aspect_ratio": aspect_ratio,
                "resolution": "1080p",
            })
        elif aspect_ratio != "16:9" and not image_url:
            payload["aspect_ratio"] = aspect_ratio
        sub = self._submit(model, payload)
        video_url = self._poll(sub["status_url"], sub["response_url"])
        return self._download(video_url, work_dir)

    def generate_i2v(self, request: VideoRequest, work_dir: str = ".work/clips",
                     retry_submit: bool = True,
                     lifecycle: Callable[[str, dict], None] | None = None) -> str:
        """Executa somente Veo 3.1 Fast I2V; nunca cai para T2V."""
        if request.endpoint != VEO31_FAST_I2V:
            raise ValueError(f"endpoint I2V não permitido: {request.endpoint}")
        if not request.image_url:
            raise ValueError("image_url é obrigatório para Veo 3.1 I2V")
        if request.aspect_ratio != "9:16" or request.resolution != "1080p":
            raise ValueError("Veo 3.1 I2V da campanha exige 9:16 e 1080p")
        if request.duration != "4s" or request.generate_audio is not False:
            raise ValueError("Veo 3.1 I2V da campanha exige 4s e áudio desligado")
        payload = {
            "prompt": request.prompt,
            "image_url": _reference_as_data_uri(request.image_url),
            "aspect_ratio": request.aspect_ratio,
            "resolution": request.resolution,
            "duration": request.duration,
            "generate_audio": False,
        }
        if request.negative_prompt:
            payload["negative_prompt"] = request.negative_prompt
        if request.seed is not None:
            payload["seed"] = request.seed
        self.last_request_context = {
            "endpoint": request.endpoint, "scene_id": request.scene_id,
            "job_id": request.job_id, "image_url": request.image_url,
        }
        if lifecycle:
            lifecycle("submitting", {})
        sub = self._submit(request.endpoint, payload) if retry_submit else self._submit_once(request.endpoint, payload)
        self.last_request_id = sub.get("request_id") or sub.get("requestId")
        if lifecycle:
            lifecycle("submitted", {
                "request_id": self.last_request_id,
                "status_url": sub.get("status_url"),
                "response_url": sub.get("response_url"),
            })
            lifecycle("polling", {"request_id": self.last_request_id})
        return self._download(self._poll(sub["status_url"], sub["response_url"]), work_dir)


def get_provider() -> VideoProvider:
    return FalProvider()
