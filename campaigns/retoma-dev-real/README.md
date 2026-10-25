# Piloto Retoma Dev Real

Configuração declarativa dos três primeiros episódios da série educativa
**Mente Operacional na Era da IA**.

O comando padrão é um dry-run local:

```bash
.venv/bin/python -m scripts.campaign_retoma_dev_real
```

Ele valida o manifesto e os assets, calcula IDs determinísticos, identifica
cenas compartilhadas, monta os manifestos planejados e apresenta custos e
bloqueios. Não enfileira Redis, não abre rede e não instancia providers.

A geração futura é explicitamente habilitada por:

```bash
.venv/bin/python -m scripts.campaign_retoma_dev_real --execute
```

Mesmo com `--execute`, o executor falha fechado enquanto houver preço sem
calibração, contingência não confirmada, custo acima do teto, cenas acima do
limite ou qualquer requisito editorial/técnico ausente.

## Integração com o Motor Síntese

O piloto não cria um pipeline paralelo. Depois dos gates, o executor converte
cada episódio em `app.core.state.Job` no modo criativo e usa o `enqueue` já
existente. O import de Redis ocorre apenas nesse caminho de execução. As cenas
levam uma chave de reúso derivada do conteúdo, da Lia, da Sala de Continuidade
e do formato; os manifestos guardam o mesmo identificador para retomada sem
regenerar uma cena aprovada.

Os valores de custo exibidos como provisórios vêm da configuração atual do
motor. Somente preços marcados como calibrados podem autorizar execução.

O snapshot financeiro offline fica em `pricing.json`; fontes, inventário e
limitações estão documentados em `PRICING.md`.
