# Jacob Soul — Bastidores da Criação

Episódio 01: **Ainda Tem Café**. Photo motion local em 16:9,
1920×1080, 30 fps. Nove cenas, 162 segundos, 4.860 frames.

O manifesto declara fotos locais por cena e a música externa existente em
`assets/jacob-soul/audio/ainda-tem-cafe.wav`. Copie o áudio existente para esse
caminho ou ajuste o manifesto para seu caminho local. Nenhum áudio é sintetizado.
Os nomes de fotos são slots de entrada, não arquivos já disponíveis.
Crossfade requer duas fotos. A pasta `references` reserva referências opcionais.

Movimentos: push_in, pull_out, pan_left, pan_right, ken_burns e crossfade.
`editorial_duration_s` controla o tempo na timeline; `provider_duration_s` é
opcional e só aceita null nesta campanha exclusivamente local.

Execute na raiz:

```sh
.venv/bin/python -m scripts.campaign_jacob_soul
```

O comando somente valida e imprime o plano; oferece render local somente com `--preview`. Não acessa rede, Redis, Veo, Stable Audio ou outros
providers. Custo pago: R$ 0,00. Código de saída 0 significa planejamento concluído,
mesmo com blockers; manifesto inválido retorna 2. O campo `status` mostra blockers.
Assets ausentes, vazios, ilegíveis ou fora da raiz permitida bloqueiam o plano.
O WAV PCM é lido localmente: diferença absoluta acima de 1 segundo em relação
à timeline gera blocker editorial. Presença de fotos não certifica qualidade visual.

Fingerprints SHA-256 usam JSON canônico, parâmetros editoriais e hashes dos
assets. Não incluem relógio nem caminhos absolutos. Alterar conteúdo de entrada
altera a identidade do plano. Nenhum manifesto de saída é gravado.

Os testes Jacob incluem uma seleção de regressões existentes da Retoma; isso
não equivale à execução integral da suíte Retoma.


## Gate 3 — preview local

```sh
.venv/bin/python -m scripts.campaign_jacob_soul --preview
```

Saída: `out/jacob-soul-bastidores/previews/ep01-preview-20s.mp4`.
Pillow aplica crop proporcional e movimentos lentos; FFmpeg codifica H.264,
yuv420p, 1920×1080, 30 fps, AAC estéreo 48 kHz e faststart. Transições
centradas de 0,8 s preservam a duração editorial; layers e endcard também
fazem crossfade interno entre suas duas fotos. Nenhum texto novo é gerado.
Textos já incorporados nos assets são preservados.

O preview usa somente os primeiros 20 segundos da música, fade-in de 0,3 s e
fade-out de 0,5 s. Não há loop, repetição ou alteração de velocidade. Originais
não são alterados; preview existente não é sobrescrito. O CLI não disponibiliza
render do master. Após validação visual, o master futuro deverá usar a faixa
completa com fade no final real do áudio, em
`out/jacob-soul-bastidores/ep01-ainda-tem-cafe-preview.mp4`.
