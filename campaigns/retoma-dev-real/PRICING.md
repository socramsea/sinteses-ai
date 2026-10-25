# Calibração financeira — snapshot de 06/08/2026

Consulta realizada em 06/08/2026 às 20:58:48 (America/Sao_Paulo). O cálculo
offline usa exclusivamente `pricing.json`; o dry-run não consulta a rede.

## Inventário efetivamente cobrado

- Vídeo: 12 cenas únicas de 4 s, total de 48 s. As quatro cenas compartilhadas
  aparecem nos três episódios, mas são cobradas uma única vez.
- Voz Bela: 1.213 caracteres Unicode no texto exato enviado ao TTS, incluindo
  espaços e pontuação (362 + 426 + 425).
- Trilha: um render compartilhado de 28 s, recortado localmente para o episódio
  de 24 s e reutilizado nos dois episódios de 28 s.
- Pós-produção: três montagens e derivados feitos localmente, sem preço de
  provider no orçamento.

## Fontes oficiais

| Item | Modelo | Unidade | Snapshot | Fonte oficial |
|---|---|---:|---:|---|
| Vídeo | `fal-ai/veo3.1/fast/image-to-video` | segundo sem áudio | US$ 0,10 | https://fal.ai/models/fal-ai/veo3.1 |
| Voz | `fal-ai/minimax/speech-02-hd` | 1.000 caracteres | US$ 0,10 | https://fal.ai/models/fal-ai/minimax/speech-02-hd |
| Trilha | `fal-ai/stable-audio-25/text-to-audio` | áudio | US$ 0,20 | https://fal.ai/models/fal-ai/stable-audio-25/text-to-audio |
| Câmbio | PTAX USD/BRL venda | BRL por USD | R$ 5,1017 | https://ptax.bcb.gov.br/ptax_internet/consultarUltimaCotacaoDolar.do |

## Correção técnica aplicada

O endpoint foi migrado para `fal-ai/veo3.1/fast/image-to-video`. A imagem
inicial vertical da Lia é obrigatória, com `9:16`, `1080p`, `4s` e áudio
desligado. O caminho da campanha rejeita `image_url=None` e não faz fallback
para texto-para-vídeo. A referência local aprovada é validada por formato,
proporção e limite de 8 MB antes da execução.

A conversão usa a PTAX de venda do fechamento de 06/08/2026. A taxa tem validade
curta no snapshot; depois do vencimento, uma nova consulta oficial é obrigatória.

A margem de 15% é política operacional da campanha e não preço de provider.
