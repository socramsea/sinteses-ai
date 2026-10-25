"""Renderiza o cue sheet em janelas, com retomada.

Uso:
    python -m scripts.render_segmentado                  # filme inteiro
    python -m scripts.render_segmentado --janela 10      # tamanho do segmento

Por que existe: render_cue.py faz o filme num unico write_videofile de ~80min
sem checkpoint. Um reboot em 04/08 matou o render aos 52% e levou tudo.
Aqui cada janela vira um arquivo; queda custa uma janela, nao o filme.

Nao duplica a montagem: importa montar_video/montar_audio de render_cue e
recorta com subclipped, exatamente como o --from/--until de la. Cada segmento
e fatia identica ao render definitivo.

O audio e renderizado UMA vez, inteiro, e so entra no mux final. Segmentar o
audio produziria um clique em cada emenda: o AAC insere priming samples no
inicio de cada arquivo, e o concat os torna audiveis.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import subprocess

FPS_AUDIO = 48000


def duracao(caminho: pathlib.Path) -> float | None:
    """Duracao real via ffprobe. None se o arquivo nao existe ou esta truncado."""
    if not caminho.exists():
        return None
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(caminho)],
        capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def janelas(total: float, passo: float) -> list[tuple[float, float]]:
    saida, t = [], 0.0
    while t < total:
        saida.append((t, min(t + passo, total)))
        t += passo
    return saida


def render_segmento(cue_sheet: dict, inicio: float, fim: float,
                    destino: pathlib.Path) -> None:
    """Monta o filme completo e grava so a janela [inicio, fim).

    Remonta a cada segmento de proposito: reaproveitar os VideoFileClip entre
    dois write_videofile deixa os leitores do ffmpeg posicionados no fim do
    trecho anterior. O custo do setup e de segundos.
    """
    from scripts.render_cue import montar_video, sobrepor_cartao, sobrepor_disclosure

    video = montar_video(cue_sheet)
    video = sobrepor_disclosure(video, cue_sheet)
    video = sobrepor_cartao(video, cue_sheet)
    video = video.subclipped(inicio, fim)

    # grava em .tmp e so renomeia no fim: um processo morto no meio nao pode
    # deixar para tras um arquivo truncado com cara de segmento pronto
    tmp = destino.with_suffix(".tmp.mp4")
    video.write_videofile(
        str(tmp), fps=cue_sheet["master"]["fps"], codec="libx264",
        audio=False, preset="medium", threads=4, logger=None,
    )
    video.close()
    tmp.rename(destino)


def render_audio(cue_sheet: dict, destino: pathlib.Path) -> None:
    from scripts.render_cue import montar_audio

    audio = montar_audio(cue_sheet)
    if audio is None:
        raise SystemExit("cue sheet sem audio: nada em 'vo' nem em 'bed'")
    tmp = destino.with_suffix(".tmp.wav")
    audio.write_audiofile(str(tmp), fps=FPS_AUDIO, logger=None)
    audio.close()
    tmp.rename(destino)


def concatenar(segmentos: list[pathlib.Path], destino: pathlib.Path) -> None:
    """Concat demuxer: os segmentos sairam do mesmo encoder com os mesmos
    parametros, entao emendam sem recodificar."""
    lista = destino.with_name("segmentos.txt")
    lista.write_text("".join(f"file '{s.resolve()}'\n" for s in segmentos))
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", str(lista), "-c", "copy", str(destino)],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"concat falhou:\n{r.stderr[:800]}")


def mux(video: pathlib.Path, audio: pathlib.Path, destino: pathlib.Path) -> None:
    """Junta imagem e som normalizando o loudness. Video e copiado, nao
    recodificado — so o audio passa pelo encoder."""
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(video), "-i", str(audio),
         "-map", "0:v:0", "-map", "1:a:0",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
         # -ar explicito: o loudnorm processa a 192kHz e, sem isso, o stream sai
         # no teto do AAC (96kHz). Fora do padrao pra video social.
         "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
         "-shortest", str(destino)],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"mux falhou:\n{r.stderr[:800]}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Renderiza o cue sheet em janelas.")
    ap.add_argument("--cue", default="out/motor-cue.json")
    ap.add_argument("--out", default="out/motor/filme-motor-9x16.mp4")
    ap.add_argument("--janela", type=float, default=10.0)
    ap.add_argument("--refazer", action="store_true",
                    help="ignora segmentos ja prontos e refaz todos")
    args = ap.parse_args()

    cue_sheet = json.loads(pathlib.Path(args.cue).read_text())
    total = cue_sheet["duration"]
    destino = pathlib.Path(args.out)
    dir_seg = destino.parent / "seg"
    dir_seg.mkdir(parents=True, exist_ok=True)

    lista = janelas(total, args.janela)
    print(f"filme {total:.2f}s em {len(lista)} janelas de ate {args.janela:.0f}s "
          f"({cue_sheet['master']['w']}x{cue_sheet['master']['h']} "
          f"@ {cue_sheet['master']['fps']}fps)", flush=True)

    segmentos = []
    for i, (inicio, fim) in enumerate(lista):
        seg = dir_seg / f"seg-{i:03d}.mp4"
        segmentos.append(seg)
        esperado = fim - inicio
        real = None if args.refazer else duracao(seg)
        if real is not None and abs(real - esperado) < 0.1:
            print(f"[{i+1}/{len(lista)}] {inicio:6.2f}..{fim:6.2f}s  ja pronto "
                  f"({real:.2f}s)", flush=True)
            continue
        print(f"[{i+1}/{len(lista)}] {inicio:6.2f}..{fim:6.2f}s  renderizando...",
              flush=True)
        render_segmento(cue_sheet, inicio, fim, seg)
        print(f"[{i+1}/{len(lista)}] {inicio:6.2f}..{fim:6.2f}s  ok "
              f"({duracao(seg):.2f}s, {seg.stat().st_size/1e6:.1f} MB)", flush=True)

    wav = destino.parent / "audio-motor.wav"
    if args.refazer or duracao(wav) is None:
        print("audio: renderizando trilha + VO inteiros...", flush=True)
        render_audio(cue_sheet, wav)
    print(f"audio: {wav} ({duracao(wav):.2f}s)", flush=True)

    mudo = destino.with_name(destino.stem + "-mudo" + destino.suffix)
    print("concatenando segmentos...", flush=True)
    concatenar(segmentos, mudo)
    print(f"imagem: {mudo} ({duracao(mudo):.2f}s)", flush=True)

    print("mux + loudnorm...", flush=True)
    mux(mudo, wav, destino)
    print(f"master: {destino} ({duracao(destino):.2f}s, "
          f"{destino.stat().st_size/1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    main()
