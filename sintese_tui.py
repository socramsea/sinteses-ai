#!/usr/bin/env python3
"""
Síntese Harness — TUI de orquestração
=====================================
Cliente de terminal para o pipeline Síntese (FastAPI + Redis + fal.ai).

Uso:
    source .venv/bin/activate
    pip install textual httpx
    python sintese_tui.py

Modos:
    - DEMO (padrão se a API não responder): simula os jobs localmente.
      Perfeito para gravar conteúdo e testar a interface.
    - REAL: define SINTESE_API no ambiente ou no .env e ajuste os
      endpoints marcados com  # TODO(api)  abaixo.

Comandos dentro do TUI:
    /model            seleciona o motor de geração
    /help             ajuda
    gerar clipe "Nome" --cenas 6 --estilo neon-carioca
    q / Ctrl+C        sair
"""

from __future__ import annotations

import asyncio
import os
import random
import re
import shlex
from dataclasses import dataclass, field

try:
    import httpx
except ImportError:  # httpx só é necessário no modo real
    httpx = None

from textual import work
from textual.app import App, ComposeResult
from textual.containers import Container, Vertical
from textual.screen import ModalScreen
from textual.widgets import Footer, Input, OptionList, RichLog, Static
from textual.widgets.option_list import Option

# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------

API_BASE = os.environ.get("SINTESE_API", "http://localhost:8000")

# Endpoints reais, conferidos em app/main.py e app/api/routes_jobs.py.
EP_HEALTH     = "/health"          # GET   -> {status, service}
EP_CREATE_JOB = "/jobs"            # POST  JobRequest -> 202 {job_id, stage}
EP_JOB_STATUS = "/jobs/{job_id}"   # GET   -> {job_id, stage, cost_brl, error, artifacts}

# A API não expõe progresso por cena — só o estágio do pipeline. A barra do
# modo real deriva a porcentagem da posição nesta ordem (Stage, app/core/state.py).
ORDEM_STAGES = [
    "QUEUED", "RESEARCHING", "SCRIPTING", "GENERATING",
    "NARRATING", "ASSEMBLING", "EXPORTING", "PUBLISHING", "DONE",
]
STAGES_FINAIS = {"DONE", "FAILED"}

MOTORES = [
    ("fal/veo-3",       "vídeo 8s · áudio nativo"),
    ("fal/veo-3-fast",  "rascunho barato"),
    ("fal/kling-2.5",   "movimento longo"),
    ("fal/flux-pro",    "imagem · keyframes"),
    ("local/ffmpeg",    "corte + concat"),
    ("local/tts-pt-br", "narração"),
]

BANNER = r"""
    [#FF5D3A]    ▄▄    [/]
    [#FF5D3A]   ▄██▄   [/]      [b #FF9E4F]Síntese Harness[/] [dim]·[/] [#6E9BFF]v0.1.0[/]
    [#FF9E4F]  ▄████▄  [/]      [b]Do roteiro ao corte[/] [dim]· forja o bruto[/]
    [#FF9E4F] ▄██[#FFD27A]██[/]██▄ [/]      [dim]/model · /help · q sair[/]
    [#FF5D3A]  ▀████▀  [/]
"""


@dataclass
class Estado:
    motor: str = "fal/veo-3"
    api_online: bool = False
    job_ativo: str | None = None
    cenas_demo: list = field(default_factory=list)


# ---------------------------------------------------------------------------
# Modal do seletor de motores  (/model)
# ---------------------------------------------------------------------------

class SeletorMotor(ModalScreen[str | None]):
    BINDINGS = [("escape", "dismiss(None)", "fechar")]

    CSS = """
    SeletorMotor { align: center middle; }
    #box { width: 62; border: round #FF9E4F; padding: 1 2; background: $surface; }
    #titulo { color: #6E9BFF; margin-bottom: 1; }
    """

    def compose(self) -> ComposeResult:
        with Container(id="box"):
            yield Static("/model — selecionar motor", id="titulo")
            yield OptionList(
                *[Option(f"{m}  [dim]· {d}[/]", id=m) for m, d in MOTORES]
            )
            yield Static("[dim]↑↓ mover · enter selecionar · esc fechar[/]")

    def on_option_list_option_selected(self, ev: OptionList.OptionSelected) -> None:
        self.dismiss(ev.option.id)


# ---------------------------------------------------------------------------
# App principal
# ---------------------------------------------------------------------------

class SinteseTUI(App):
    TITLE = "síntese"
    BINDINGS = [("q", "quit", "sair"), ("ctrl+c", "quit", "sair")]

    CSS = """
    Screen { background: #0A0A0F; }
    #banner { border: round #FF9E4F; padding: 0 1; margin: 1 2 0 2; height: auto; }
    #log { margin: 1 2; border: round #2B2A38; padding: 0 1; }
    #progresso { margin: 0 3; height: 1; color: #FF9E4F; }
    #entrada { margin: 0 2 1 2; border: round #2B2A38; }
    #rodape { margin: 0 3; color: #6B6878; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.estado = Estado()

    # ---------------- layout ----------------

    def compose(self) -> ComposeResult:
        yield Static(BANNER, id="banner")
        yield RichLog(id="log", highlight=False, markup=True, wrap=True)
        yield Static("", id="progresso")
        yield Input(placeholder="› digite um comando… (/help)", id="entrada")
        yield Static("", id="rodape")
        yield Footer()

    async def on_mount(self) -> None:
        self.log_ = self.query_one("#log", RichLog)
        await self.checar_api()
        self.atualizar_rodape()
        self.query_one("#entrada", Input).focus()
        modo = "[#5FD68A]API online[/]" if self.estado.api_online else "[#FF9E4F]modo demo[/]"
        self.log_.write(f"[dim]conectado ·[/] {modo} [dim]· {API_BASE}[/]")

    # ---------------- infra ----------------

    async def checar_api(self) -> None:
        """Tenta alcançar a API do Síntese; se falhar, fica em modo demo."""
        if httpx is None:
            self.estado.api_online = False
            return
        try:
            async with httpx.AsyncClient(timeout=2) as cli:
                r = await cli.get(f"{API_BASE}{EP_HEALTH}")
                self.estado.api_online = r.status_code == 200
        except Exception:
            self.estado.api_online = False

    def atualizar_rodape(self) -> None:
        fila = "0" if not self.estado.job_ativo else "1"
        self.query_one("#rodape", Static).update(
            f"◦ [#FF9E4F]{self.estado.motor}[/] · fila: {fila} · marcos@forja"
        )

    # ---------------- comandos ----------------

    async def on_input_submitted(self, ev: Input.Submitted) -> None:
        cmd = ev.value.strip()
        ev.input.value = ""
        if not cmd:
            return
        self.log_.write(f"[dim]›[/] {cmd}")

        if cmd in ("q", "/q", "sair"):
            self.exit()
        elif cmd == "/help":
            self.log_.write(
                "[dim]comandos:[/] /model · gerar clipe \"Nome\" --cenas N --estilo X · q"
            )
        elif cmd == "/model":
            self.escolher_motor()
        elif cmd.startswith("gerar clipe"):
            self.gerar_clipe(cmd)
        else:
            self.log_.write(f"[#FF5D3A]?[/] comando desconhecido: {cmd} · tente /help")

    @work
    async def escolher_motor(self) -> None:
        """push_screen_wait só funciona dentro de um worker."""
        escolhido = await self.push_screen_wait(SeletorMotor())
        if escolhido:
            self.estado.motor = escolhido
            self.log_.write(f"[#5FD68A]✔[/] motor: [b]{escolhido}[/]")
            self.atualizar_rodape()

    # ---------------- job: gerar clipe ----------------

    @staticmethod
    def _parse_gerar(cmd: str) -> tuple[str, int, str]:
        m = re.search(r'"([^"]+)"', cmd)
        titulo = m.group(1) if m else "Sem título"
        partes = shlex.split(cmd)
        cenas = int(partes[partes.index("--cenas") + 1]) if "--cenas" in partes else 6
        estilo = partes[partes.index("--estilo") + 1] if "--estilo" in partes else "padrão"
        return titulo, cenas, estilo

    @work(exclusive=True)
    async def gerar_clipe(self, cmd: str) -> None:
        titulo, n_cenas, estilo = self._parse_gerar(cmd)
        self.estado.job_ativo = titulo
        self.atualizar_rodape()
        self.log_.write(
            f"[b]job[/] \"{titulo}\" · {n_cenas} cenas · estilo [i]{estilo}[/] "
            f"· motor [#FF9E4F]{self.estado.motor}[/]"
        )

        try:
            if self.estado.api_online:
                await self._job_real(titulo, n_cenas, estilo)
            else:
                await self._job_demo(titulo, n_cenas)
        except Exception as e:  # noqa: BLE001 — o job falha, o TUI continua de pé
            self.log_.write(f"[#FF5D3A]✖ job[/] {type(e).__name__}: {e}")

        self.estado.job_ativo = None
        self._limpar_progresso()
        self.atualizar_rodape()

    # ---- modo real: fala com o FastAPI do Síntese -------------------------

    async def _job_real(self, titulo: str, n_cenas: int, estilo: str) -> None:
        # JobRequest (app/api/schemas.py): topic/lang/formats/mode/scenes/disclosure.
        # No modo documentary o pipeline decide as cenas — --cenas/--estilo só
        # valem no demo; mode="creative" exigiria uma lista de Scene completa.
        if n_cenas != 6 or estilo != "padrão":
            self.log_.write(
                "[dim]nota: --cenas/--estilo não existem no JobRequest documentary; "
                "ignorados no modo real.[/]"
            )
        payload = {
            "topic": titulo,
            "lang": "pt-BR",
            "formats": ["16:9", "9:16"],
            "mode": "documentary",
            "disclosure": True,
        }
        async with httpx.AsyncClient(base_url=API_BASE, timeout=30) as cli:
            r = await cli.post(EP_CREATE_JOB, json=payload)
            if r.status_code == 422:
                self.log_.write(f"[#FF5D3A]✖[/] payload recusado: {r.text}")
                return
            r.raise_for_status()
            dados = r.json()
            job_id = dados["job_id"]           # 202 JobAccepted {job_id, stage}
            self.log_.write(f"[dim]job criado:[/] {job_id} [dim]· {dados['stage']}[/]")

            visto = None
            while True:
                s = await cli.get(EP_JOB_STATUS.format(job_id=job_id))
                s.raise_for_status()
                st = s.json()                  # JobStatus {job_id, stage, cost_brl, error, artifacts}
                stage = st["stage"]
                if stage != visto:
                    self.log_.write(f"[#6E9BFF]›[/] {stage.lower()}")
                    visto = stage
                pct = (ORDEM_STAGES.index(stage) / (len(ORDEM_STAGES) - 1)
                       if stage in ORDEM_STAGES else 1.0)
                self._linha_progresso(f"{titulo} · R$ {st['cost_brl']:.2f}", pct)
                if stage in STAGES_FINAIS:
                    break
                await asyncio.sleep(2)

            if stage == "FAILED":
                self.log_.write(f"[#FF5D3A]✖ falhou[/] {st.get('error') or 'sem detalhe'}")
                return
            for nome, caminho in (st.get("artifacts") or {}).items():
                self.log_.write(f"[#5FD68A]✔[/] {nome} [dim]{caminho}[/]")
            self.log_.write(
                f"[#5FD68A b]✔ export[/] {titulo} [dim]· R$ {st['cost_brl']:.2f}[/]"
            )

    # ---- modo demo: simula o pipeline (bom para gravar tela) --------------

    async def _job_demo(self, titulo: str, n_cenas: int) -> None:
        temas = [
            "praia noturna, neon refletindo", "close do artista, luz de poste",
            "drone sobre a orla", "grafite ganhando vida",
            "dança sob chuva de brasas", "plano final, maré subindo",
            "travelling na calçada molhada", "silhueta contra o letreiro",
        ]
        for i in range(n_cenas):
            nome = f"cena {i+1:02d} · {temas[i % len(temas)]}"
            passos = random.randint(14, 22)
            for p in range(passos + 1):
                self._linha_progresso(nome, p / passos)
                await asyncio.sleep(random.uniform(0.05, 0.12))
            self.log_.write(f"[#5FD68A]✔[/] {nome} [dim]· 8s · áudio ok[/]")
        await asyncio.sleep(0.4)
        self.log_.write("[dim]ffmpeg[/] corte + concat + trilha [#5FD68A]✔[/]")
        await asyncio.sleep(0.4)
        self.log_.write(
            f"[#5FD68A b]✔ export[/] {titulo.lower().replace(' ', '-')}_v1.mp4 "
            f"[dim]· {n_cenas * 8}s · selo de IA aplicado · vault/[/]"
        )
        self.log_.write(f"[dim]{n_cenas * 8} segundos de clipe. 0 diárias de filmagem.[/]")

    def _linha_progresso(self, nome: str, pct: float) -> None:
        largura = 22
        cheio = round(pct * largura)
        barra = "█" * cheio + "░" * (largura - cheio)
        motor = self.estado.motor.split("/")[-1]
        self.query_one("#progresso", Static).update(
            f"[dim]{motor}[/] {nome} [#FF9E4F]{barra}[/] {round(pct * 100):3d}%"
        )

    def _limpar_progresso(self) -> None:
        self.query_one("#progresso", Static).update("")


if __name__ == "__main__":
    SinteseTUI().run()
