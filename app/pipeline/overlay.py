"""Compositor de texto para anúncios verticais (totem 1080x1920).

A IA de vídeo NUNCA escreve texto (erra ortografia). Todo texto do anúncio —
título, oferta, preço, CTA, endereço — é desenhado aqui, em pt-BR digitado por
nós, como um PNG transparente que a montagem sobrepõe à cena.

Regra de ouro: texto nunca é cortado. Cada bloco é ajustado (fonte reduz até
caber na largura e na altura do seu orçamento); se nem no tamanho mínimo couber,
levanta `OverlayTextTooLong` em vez de entregar um anúncio com texto cortado.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

FONT_BOLD_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "DejaVuSans-Bold.ttf",
)
FONT_REG_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "DejaVuSans.ttf",
)

# margens seguras (fração do quadro): totem corta bordas e a barra de disclosure
# de IA ocupa o rodapé, então o conteúdo fica acima dela.
SAFE_X = 0.07
SAFE_TOP = 0.06
SAFE_BOTTOM = 0.10


class OverlayTextTooLong(ValueError):
    """O texto não cabe na área segura nem no menor tamanho de fonte."""


class AdOverlay(BaseModel):
    """Textos de uma cena de anúncio. Tudo opcional; só o que existir é desenhado."""
    headline: str | None = None
    subheadline: str | None = None
    offer: str | None = None       # ex.: "20% OFF na primeira consulta"
    price: str | None = None       # ex.: "R$ 99"
    cta: str | None = None         # ex.: "Agende pelo WhatsApp"
    info: str | None = None        # endereço / horário
    logo_path: str | None = None   # PNG com fundo transparente (cliente fornece)
    accent: str = "#FFB800"        # cor de destaque (#RRGGBB)

    def has_content(self) -> bool:
        return any([self.headline, self.subheadline, self.offer, self.price,
                    self.cta, self.info, self.logo_path])


@dataclass
class Block:
    name: str
    lines: list[str]
    font_path: str
    size: int
    box: tuple[int, int, int, int]   # x0, y0, x1, y1 (área ocupada, com padding)
    fill: tuple | None = None        # fundo do bloco (chip/pílula), se houver
    color: tuple = (255, 255, 255, 255)


def _font_path(candidates: tuple[str, ...]) -> str:
    from PIL import ImageFont
    for p in candidates:
        try:
            ImageFont.truetype(p, 12)
            return p
        except OSError:
            continue
    raise RuntimeError("fonte DejaVuSans não encontrada (instale fonts-dejavu-core)")


def _hex(c: str, alpha: int = 255) -> tuple:
    c = c.lstrip("#")
    if len(c) != 6:
        raise ValueError(f"cor inválida: {c!r} (use #RRGGBB)")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def _wrap(draw, text: str, font, max_w: int) -> list[str] | None:
    """Quebra por palavras; None se alguma palavra sozinha excede a largura."""
    lines: list[str] = []
    cur = ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
            continue
        if not cur or draw.textlength(word, font=font) > max_w:
            return None
        lines.append(cur)
        cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text: str, font_path: str, max_w: int, max_h: int,
             max_size: int, min_size: int):
    """Maior fonte (max_size→min_size) em que o texto cabe em max_w x max_h."""
    from PIL import ImageFont
    size = max_size
    while size >= min_size:
        font = ImageFont.truetype(font_path, size)
        lines = _wrap(draw, text, font, max_w)
        if lines is not None:
            line_h = int(size * 1.18)
            if line_h * len(lines) <= max_h:
                return font, lines, size, line_h
        size -= 2
    raise OverlayTextTooLong(
        f"texto não cabe na área segura nem com fonte {min_size}px: {text!r}")


def safe_rect(size: tuple[int, int]) -> tuple[int, int, int, int]:
    w, h = size
    return (int(w * SAFE_X), int(h * SAFE_TOP), int(w * (1 - SAFE_X)), int(h * (1 - SAFE_BOTTOM)))


# (campo, fonte, tamanho máx, mín, orçamento de altura em px @1920, estilo)
_PLAN = (
    ("headline", "bold", 96, 52, 330, "text"),
    ("subheadline", "reg", 52, 32, 170, "text"),
    ("offer", "bold", 62, 36, 190, "chip"),
    ("price", "bold", 190, 90, 240, "text"),
    ("cta", "bold", 56, 34, 120, "pill"),
    ("info", "reg", 38, 26, 130, "text"),
)


def layout(spec: AdOverlay, size: tuple[int, int] = (1080, 1920)) -> list[Block]:
    """Posiciona os blocos de baixo para cima, dentro da área segura."""
    from PIL import Image, ImageDraw
    sx0, sy0, sx1, sy1 = safe_rect(size)
    scale = size[1] / 1920
    max_w = sx1 - sx0
    bold, reg = _font_path(FONT_BOLD_CANDIDATES), _font_path(FONT_REG_CANDIDATES)
    draw = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    accent = _hex(spec.accent)
    gap = int(26 * scale)
    pad_x, pad_y = int(34 * scale), int(18 * scale)

    blocks: list[Block] = []
    y = sy1  # cursor: borda inferior do próximo bloco
    for name, kind, mx, mn, budget_h, style in reversed(_PLAN):
        text = getattr(spec, name)
        if not text:
            continue
        pad = (pad_x, pad_y) if style in ("chip", "pill") else (0, 0)
        font, lines, fsize, line_h = fit_text(
            draw, text, bold if kind == "bold" else reg,
            max_w - 2 * pad[0], int(budget_h * scale) - 2 * pad[1],
            int(mx * scale), int(mn * scale))
        text_w = max(int(draw.textlength(ln, font=font)) for ln in lines)
        h = line_h * len(lines) + 2 * pad[1]
        w = text_w + 2 * pad[0]
        y0 = y - h
        if y0 < sy0:
            raise OverlayTextTooLong("textos somados excedem a área segura; encurte o anúncio")
        if style == "pill":
            fill, color = accent, (20, 20, 20, 255)
        elif style == "chip":
            fill, color = (0, 0, 0, 170), accent
        else:
            fill, color = None, (255, 255, 255, 255)
        blocks.append(Block(name, lines, bold if kind == "bold" else reg, fsize,
                            (sx0, y0, sx0 + min(w, max_w), y), fill, color))
        y = y0 - gap
    blocks.reverse()
    return blocks


def render(spec: AdOverlay, out_png: str, size: tuple[int, int] = (1080, 1920)) -> str:
    """Desenha o overlay num PNG RGBA do tamanho do quadro."""
    from PIL import Image, ImageDraw, ImageFont
    blocks = layout(spec, size)
    img = Image.new("RGBA", size, (0, 0, 0, 0))

    # degradê escuro na parte de baixo para dar leitura sobre qualquer cena
    if blocks:
        top = max(0, min(b.box[1] for b in blocks) - int(size[1] * 0.08))
        scrim = Image.new("RGBA", size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(scrim)
        span = max(1, size[1] - top)
        for yy in range(top, size[1]):
            a = int(185 * ((yy - top) / span) ** 0.8)
            sd.line([(0, yy), (size[0], yy)], fill=(0, 0, 0, a))
        img = Image.alpha_composite(img, scrim)

    d = ImageDraw.Draw(img)
    scale = size[1] / 1920
    pad_x, pad_y = int(34 * scale), int(18 * scale)
    for b in blocks:
        font = ImageFont.truetype(b.font_path, b.size)
        x0, y0, x1, y1 = b.box
        if b.fill:
            d.rounded_rectangle(b.box, radius=int((y1 - y0) / 2) if b.name == "cta" else int(18 * scale),
                                fill=b.fill)
            tx, ty = x0 + pad_x, y0 + pad_y
        else:
            tx, ty = x0, y0
        line_h = int(b.size * 1.18)
        for i, ln in enumerate(b.lines):
            if not b.fill:  # sombra leve só em texto solto
                d.text((tx + 3, ty + i * line_h + 3), ln, font=font, fill=(0, 0, 0, 160))
            d.text((tx, ty + i * line_h), ln, font=font, fill=b.color)

    if spec.logo_path:
        logo = Image.open(spec.logo_path).convert("RGBA")
        sx0, sy0, sx1, _ = safe_rect(size)
        lw = int(size[0] * 0.34)
        logo.thumbnail((lw, int(size[1] * 0.12)))
        img.alpha_composite(logo, (sx0, sy0))

    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    return out_png
