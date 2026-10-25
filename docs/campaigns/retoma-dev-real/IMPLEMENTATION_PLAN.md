# Plano único de implementação no Motor Síntese

## Princípio

Não criar motor paralelo. A pesquisa vira manifesto de campanha e cenas no `mode="creative"`; o orquestrador atual continua responsável por job, provider, checkpoints, narração, montagem e exportação.

## Capacidades existentes a reutilizar

| Necessidade | Componente existente | Uso planejado |
|---|---|---|
| job/API/idempotência | `app/api/routes_jobs.py`, `app/api/schemas.py` | payload completo determina job; reenvio não duplica geração |
| estado/retomada | `app/core/state.py`, `app/pipeline/orchestrator.py` | salvar script, clips, VO, master e exports; continuar do artefato existente |
| orçamento | `app/core/budget.py`, `app/config.py` | limitar cenas e abortar antes do provider |
| direção criativa | `prompts/scene_director.md`, `mode="creative"` | cenas prontas baseadas na pesquisa, sem simular pesquisa factual no job |
| personagem | `assets/retoma/ambassador.json` | Lia, uniforme, símbolo, Sala e Bela |
| referências visuais | `assets/retoma/lia-reference-black-symbol-v2.png`, símbolo | continuidade e composição; logo exato entra em pós quando necessário |
| vídeo | `app/pipeline/video_provider.py` | geração só após aprovação; áudio do vídeo desativado |
| voz | `scripts/generate_retoma_vo.py`, `app/pipeline/narration.py` | Bela para campanha; fallback por idioma onde aplicável |
| trilha | `scripts/generate_trilha.py` | identidade sonora após aprovação; reutilizar uma trilha nos derivados |
| montagem | `app/pipeline/assembly.py`, `scripts/render_cue.py`, `scripts/render_segmentado.py` | master, timeline, mix e checkpoints locais |
| formatos | `app/pipeline/export.py`, `scripts/render_retoma_campaign.py` | 16:9/9:16/1:1, Reels, Stories, arte e thumbnail |
| compliance | `app/pipeline/compliance.py`, `docs/COMPLIANCE.md` | disclosure de IA e fontes em conteúdo factual |
| testes | `tests/test_*`, `tests/test_campaign_retoma.py` | orçamento, idempotência, continuidade e ausência de provider no dry-run |

## Fases após aprovação

### Fase 2 — manifesto executável

Criar `campaigns/retoma-dev-real/campaign.json` e `post.json`, selecionar 10 roteiros, definir cenas reutilizáveis e saída 9:16. Adicionar `scripts/campaign_retoma_dev_real.py` como adaptador fino do `JobRequest`, não pipeline.

### Fase 3 — prova de identidade sem vídeo

Validar referência de Lia, camiseta/símbolo, safe zones, terminal determinístico e voz com dry-run. O logo deve ser aplicado em pós ou por composição exata quando o provider não preservar geometria.

### Fase 4 — lote piloto

Gerar apenas 3 Reels (README, Git, IA), no máximo 6–9 cenas reutilizáveis. Aprovar rosto, voz, cenário, áudio e leitura antes do restante.

### Fase 5 — derivados

Reaproveitar os masters para Stories, thumbnails e ganchos. Não gerar B-roll separado para cada variação.

### Fase 6 — publicação e aprendizagem

Instrumentar retenção, salvamento, compartilhamento, candidatura e evidência Beta. Atualizar pesquisa e matriz; não reescrever tese para perseguir view isolada.

## Arquivos previstos (não criados nesta fase)

- `campaigns/retoma-dev-real/campaign.json`
- `campaigns/retoma-dev-real/post.json`
- `scripts/campaign_retoma_dev_real.py`
- `scripts/render_retoma_dev_real.py` somente se for extensão/configuração do renderer atual; preferir parametrizar `render_retoma_campaign.py`
- `tests/test_campaign_retoma_dev_real.py`

## Custo estimado do piloto

Hipóteses do orçamento atual do projeto, sujeitas à cotação real antes de executar:

| Item | Quantidade | Estimativa |
|---|---:|---:|
| vídeo Veo Fast | 9 cenas × 4 s | US$ 3,60 |
| Bela/MiniMax | até 3.000 caracteres | US$ 0,30 |
| trilha Stable Audio | 1 geração | US$ 0,20 |
| imagens adicionais | 0 no piloto; usar referência existente | US$ 0,00 |
| montagem/derivados locais | todos | US$ 0,00 |
| contingência de uma cena/voz | — | US$ 0,60 |
| **total piloto** | 3 Reels + derivados | **US$ 4,70** |

Campanha inicial de 10 Reels, com reutilização de cenas: teto recomendado **US$ 8–11**, nunca assumir 30 vídeos × geração independente. Antes de qualquer chamada, o dry-run deve recalcular preço/configuração e comparar com o saldo autorizado.

## Comando único proposto para geração posterior

```bash
.venv/bin/python -m scripts.campaign_retoma_dev_real --campaign campaigns/retoma-dev-real/campaign.json --execute
```

Sem `--execute`, o comando deverá ser dry-run: validar referências, roteiro, cenas, formatos, orçamento, job id e providers, sem rede paga.

## Gates de aprovação

1. pesquisa/estratégia (este pacote);
2. dez roteiros e representação ética;
3. dry-run e orçamento;
4. três Reels piloto;
5. campanha restante.

Este documento para no gate 1. Nenhum provider deve ser chamado antes da aprovação explícita.
