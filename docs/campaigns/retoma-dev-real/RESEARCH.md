# Pesquisa — como desenvolvedores perdem e recuperam contexto

## Síntese executiva

A dor central não é esquecer sintaxe. É reconstruir **estado operacional**: objetivo atual, intenção, evidência, tentativas descartadas, risco e próximo passo. A evidência converge em cinco pontos:

1. retomar programação começa por navegação e busca de pistas, não por editar imediatamente [S10];
2. README, código e Git preservam partes diferentes do sistema, mas raramente registram o estado transitório de uma tarefa [S12, S17, S21];
3. interrupção não tem um custo único universal, porém exige reconstrução de objetivo e localização [S10, S11];
4. IA acelera produção, mas sofre com contexto, lógica complexa e qualidade inconsistente [S01–S04, S08];
5. profissionais avançados se diferenciam por delegar, limitar, verificar e conectar código ao objetivo, não por digitar mais [S06, S08, S09].

As referências `[Sxx]` apontam para `SOURCE_LEDGER.md`.

## Respostas às perguntas da pesquisa

### 1. Primeiros minutos ao voltar

O comportamento observado inclui navegar por arquivos, localizar símbolos, reler código e consultar outras fontes antes da primeira edição. Em 10 mil sessões, apenas 10% começaram a codificar em menos de um minuto e apenas 7% não navegaram antes de editar [S10]. Relatos atuais acrescentam `git status`, histórico do terminal, TODOs, issue, chat e conversa com colega. Não há evidência para uma ordem universal.

### 2. Onde procura contexto

Código aberto no editor, diff, `git status`, commits, issue/ticket, README, testes, logs, terminal, chats, documentação arquitetural e pessoas. Em agentes, procura também sessão anterior, arquivo de instruções e histórico [S14–S18]. O problema é a fragmentação: cada fonte responde uma pergunta diferente.

### 3. Dependência da memória

Não encontramos porcentagem atual confiável. Estudos de retomada inferem dependência de memória ao observar navegação e reconstrução; relatos falam em “breadcrumbs”, notas e arquivos de contexto para externalizar o que estava na cabeça [S10, S19, S22]. Conclusão segura: memória participa e os devs criam apoios externos; não quantificar além disso.

### 4. O que normalmente não está no README

Estado de uma tarefa em andamento; hipótese atual; tentativas que falharam; decisão ainda não consolidada; risco aceito; evidência recém-coletada; comando exato de verificação; alterações locais não finalizadas; próximo passo. README tende a explicar propósito, instalação e arquitetura estável. A comunidade pede “pegadinhas” e porquês justamente porque costumam faltar [S17, S21].

### 5. Por que Git, terminal e TODO não recuperam intenção completa

`git status` mostra diferença entre árvore/índice/HEAD, não por que cada arquivo mudou. Commit mostra uma alteração consolidada, não todas as hipóteses descartadas. Histórico do terminal mostra comandos, não objetivo nem interpretação do resultado. TODO marca pendência, não critério de sucesso. Juntos são evidências valiosas; isolados não são memória operacional.

### 6. Repetição de tentativas falhas

Há relatos claros de agentes e pessoas repetindo trabalho após perder o ponteiro da tarefa [S14, S26], mas não encontramos uma frequência global defensável. Tratar como risco demonstrável: executar uma tentativa, registrar falha, interromper, retomar e verificar se ela é sugerida novamente.

### 7. Decisão técnica não registrada

O próximo dev vê o “o quê” no código, mas precisa inferir restrições e alternativas. Isso favorece reversão acidental, discussão repetida, inconsistência arquitetural e dependência de quem decidiu [S12, S17]. ADRs aparecem como improviso útil, mas decisões de tarefa ainda podem não justificar um ADR formal.

### 8. Estado imaginado versus estado real

Exemplos: branch errada; mudança local esquecida; teste que nunca passou; migration não aplicada; feature flag diferente; dependência/ambiente divergente; deploy apontando para artefato antigo; agente assumindo que um passo já foi verificado. Consequências plausíveis: código sobrescrito, commit incompleto, falso positivo e deploy incorreto. São mecanismos técnicos, não taxas de incidência.

### 9. Dificuldade júnior com tarefa, hipótese e evidência

Relatos mostram domínio de comandos/padrões sem segurança para definir arquitetura, regra ou critério [S22, S24]. A revisão de onboarding identifica “finding a way to start”, documentação e excesso de informação como barreiras [S12]. O conteúdo deve ensinar um vocabulário operacional: tarefa é mudança desejada; hipótese é explicação testável; evidência é observação; decisão escolhe caminho; próximo passo produz novo estado.

### 10. Efeito sobre código, Git, testes e deploy

Troca de contexto aumenta reorientação; se o estado externo é pobre, o risco atravessa todas as camadas: editar local errado, misturar escopos no Git, repetir ou ignorar teste e aplicar deploy sobre premissa antiga. O impacto varia com interrupção e contexto [S10, S11]; evitar números universais.

### 11. IA sem contexto operacional

Modelos podem produzir muito código coerente com uma premissa errada. DORA recomenda reforçar testes e feedback quando a produção cresce [S03, S04]; JetBrains lista falta de contexto e lógica complexa entre preocupações [S08]; issues mostram perda de objetivo e repetição após resume [S14, S15]. Formulação válida: **IA pode acelerar a direção errada quando objetivo, limites e verificação não estão explícitos.**

### 12. Executar versus engenheirar

Executar é aplicar instrução. Engenheirar é definir o estado desejado, entender regra de negócio, levantar riscos, escolher evidência e provar resultado. A distinção não humilha quem está aprendendo; oferece uma escada: comando → resultado → interpretação → decisão → impacto.

### 13. Capacidades importantes na era dos agentes

Compreensão de negócio e lógica; decomposição; contexto; especificação; delegação; revisão; segurança; testes; avaliação de evidência; comunicação e handoff. GitHub descreve usuários avançados como orquestradores que delegam e verificam [S06]. JetBrains mostra preferência por manter controle de compreensão e lógica [S08, S09].

### 14. Conteúdo com potencial de identificação e salvamento

Não encontramos uma pesquisa específica e robusta que ranqueie formatos de conteúdo para este nicho. A estratégia será hipótese testável: cenas concretas (`git status`, terminal, teste vermelho), contraste entre estado imaginado/real, checklists salváveis e demonstrações antes/depois. Métricas: retenção em 3 s e 15 s, conclusão, salvamentos, compartilhamentos, comentários qualificados e cliques; não alegar causalidade antes do teste.

## Tese editorial sustentada

> Seu maior risco não é a IA tomar o seu trabalho. É permanecer apenas executando tarefas enquanto outro desenvolvedor aprende a entender o negócio, orquestrar ferramentas de IA e provar resultados.

Esta é uma tese educativa, não previsão de emprego. Evidência: adoção de IA é alta [S01, S08], confiança e contexto ainda limitam resultado [S01–S04, S08], e usuários avançados migram para delegação/verificação [S06]. Caminho proposto: aprender a produzir estado, distinguir fato/hipótese, registrar decisão, definir critério e entregar handoff verificável.

## Limitações

- Surveys têm seleção e autorrelato; Stack Overflow e JetBrains não representam todo o mercado.
- Estudos de interrupção variam em idade, ambiente e definição.
- Fóruns amplificam casos intensos; são linguagem, não prevalência.
- A relação específica entre Retoma e redução de tempo ainda precisa ser validada pelo Beta 10.
