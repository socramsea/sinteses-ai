# Mapa de dores

Notas de 1 (baixa) a 5 (alta). `F/G/T/RT/RN/E/R/D/Q` = frequência percebida, gravidade, custo de tempo, risco técnico, risco de negócio, emoção, reconhecimento em Reels, demonstrabilidade, qualidade da evidência. Frequência é julgamento editorial, não estatística.

| ID | Dor | F | G | T | RT | RN | E | R | D | Q | Retoma |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| P01 | Voltar sem saber onde parou | 5 | 4 | 5 | 4 | 3 | 5 | 5 | 5 | 5 | `capture`, `status`, `next` |
| P02 | Git mostra mudanças, não intenção | 5 | 4 | 4 | 5 | 4 | 4 | 5 | 5 | 4 | estado Git + `explain` |
| P03 | Repetir tentativa já falha | 4 | 4 | 5 | 3 | 3 | 5 | 5 | 5 | 3 | `history`, tentativas, bloqueios |
| P04 | Decisão sem porquê | 4 | 5 | 4 | 5 | 5 | 3 | 4 | 4 | 4 | decisões + `explain` |
| P05 | Teste passa, regra não foi provada | 4 | 5 | 4 | 5 | 5 | 4 | 5 | 5 | 4 | evidência + `verify` |
| P06 | IA continua de premissa errada | 5 | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 5 | `context`, `handoff`, `verify` |
| P07 | README estável versus trabalho transitório | 5 | 3 | 4 | 3 | 3 | 4 | 5 | 5 | 5 | `capture`, `status` |
| P08 | Handoff depende de conversa | 4 | 5 | 5 | 4 | 5 | 4 | 4 | 5 | 5 | `handoff`, `context` |
| P09 | Júnior sabe comando, não critério | 4 | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 4 | `next`, `verify`, `doctor` |
| P10 | Vários projetos/agentes fragmentam memória | 5 | 4 | 5 | 4 | 4 | 5 | 5 | 5 | 4 | histórico por projeto + contexto |
| P11 | Estado local diverge do imaginado | 4 | 5 | 4 | 5 | 5 | 5 | 5 | 5 | 4 | Git + `doctor`, `status` |
| P12 | Bloqueio vira atividade sem direção | 4 | 4 | 5 | 3 | 4 | 5 | 4 | 4 | 3 | bloqueios + próximo passo |

## Cartões de dor

### P01 — “Eu sei o projeto; não sei o estado”

- Situação: volta após 24 h, abre abas e navega antes de editar.
- Linguagem real: “pick up where you left off”; “lembrando o que está acontecendo” [S10, S19].
- Causa aparente: memória ruim. Causa profunda: estado transitório não externalizado.
- Consequência: tempo de reorientação e ação sobre premissa antiga.
- Improviso: abas abertas, TODO e terminal. Limite: pistas sem significado/critério.
- Demonstração: capturar, fechar ambiente, voltar e rodar `retoma status` + `retoma next`.
- Gancho: “Você não perdeu o código. Perdeu o estado da tarefa.”
- CTA: salve o checklist; no Beta, tente retomar após 24 h.

### P02 — “14 arquivos alterados. Por quê?”

- Situação: `git status` lista alterações de escopos diferentes.
- Linguagem: Git recupera etapas, mas discussões pedem arquitetura e “por que as coisas são como são” [S21].
- Causa profunda: diff é evidência de mudança, não intenção.
- Consequência: commit misto, descarte incorreto, revisão lenta.
- Improviso: reler diff/commit. Limite: tentativas não commitadas e alternativas somem.
- Retoma: estado Git associado à tarefa/decisão/evidência; `retoma explain`.
- Gancho: “`git status` respondeu o quê. Você consegue responder por quê?”
- CTA: comente qual arquivo você investigaria primeiro.

### P03 — “Eu já tentei isso?”

- Situação: erro reaparece depois de interrupção ou agente novo.
- Linguagem: issue descreve agente que “repeated work already done” [S14].
- Causa profunda: resultado sem registro de hipótese e interpretação.
- Consequência: loop de diagnóstico, fadiga e custo de tokens/tempo.
- Improviso: shell history/chat. Limite: comando sem leitura do resultado.
- Retoma: tentativas, bloqueios e `retoma history`.
- Gancho: “Histórico de comando não é histórico de raciocínio.”
- CTA: salve antes do próximo debug.

### P04 — “O código diz como; ninguém lembra por quê”

- Situação: alguém “simplifica” uma restrição deliberada.
- Linguagem: documentação distribuída/possivelmente antiga e necessidade de ADR [S17].
- Causa profunda: decisão e trade-off não acompanham mudança.
- Consequência: regressão, discussão repetida, dependência de especialista.
- Improviso: commit/Slack/ADR. Limite: granularidade ou descoberta ruim.
- Retoma: decisão ligada à tarefa e `retoma explain`.
- Gancho: “A linha estranha pode ser um bug. Ou uma decisão sem registro.”
- CTA: compartilhe com quem já desfez uma decisão sem saber.

### P05 — “Passou no teste errado”

- Situação: teste unitário verde, comportamento de negócio incorreto.
- Linguagem: devs preferem manter controle de lógica complexa [S08, S09].
- Causa profunda: critério técnico confundido com sucesso do negócio.
- Consequência: falso positivo e incidente.
- Improviso: “rodou aqui”. Limite: não prova regra nem ambiente.
- Retoma: evidência, risco e comando de verificação; `retoma verify`.
- Gancho: “O teste passou. Qual regra ele provou?”
- CTA: salve o modelo fato–critério–evidência.

### P06 — “A IA acelerou a premissa errada”

- Situação: prompt pede correção sem estado, limites ou critério.
- Linguagem: falta de contexto e lógica complexa são preocupações centrais [S08]; resume pode perder task pointer [S14].
- Causa profunda: agente recebe repositório, mas não intenção operacional.
- Consequência: código convincente, escopo errado, retrabalho.
- Improviso: colar repo/chat gigante. Limite: volume não equivale a relevância.
- Retoma: `retoma context`, `handoff`, `verify`.
- Gancho: “Continuar de qual estado?”
- CTA: próximo episódio mostra um handoff humano versus um handoff verificável.

### P07 — “README ensina começar, não continuar”

- Situação: setup está documentado, trabalho de ontem não.
- Linguagem: “coisas que eu gostaria de saber antes de ter começado” [S21].
- Causa profunda: docs estáveis e estado transitório têm ciclos diferentes.
- Consequência: leitura ampla para pergunta estreita.
- Improviso: seção de notas no README. Limite: degrada e conflita entre tarefas.
- Retoma: `capture`, `status`, histórico por tarefa.
- Gancho: “README responde como iniciar. Quem responde onde você parou?”
- CTA: candidate-se para testar sem consultar o README.

### P08 — “Handoff que só funciona com reunião”

- Situação: colega recebe PR, ticket e uma chamada de 45 minutos.
- Linguagem: onboarding depende de comunicação, task discovery e docs [S12].
- Causa profunda: artefatos não carregam decisão, risco, falha e próximo passo.
- Consequência: espera, dependência, interpretação divergente.
- Improviso: mensagem longa ou gravação. Limite: difícil consultar/verificar.
- Retoma: `retoma handoff` e `retoma context`.
- Gancho: “Se o handoff precisa de você online, não terminou.”
- CTA: marque quem recebe seu trabalho.

### P09 — “Qual comando?” versus “qual estado?”

- Situação: júnior coleciona comandos sem saber o que prova.
- Linguagem: “replicando o que já via no projeto” e “terceirizando meu aprendizado” [S24].
- Causa profunda: ensino focado em procedimento, não modelo e critério.
- Consequência: dependência de receita; dificuldade de diagnosticar exceção.
- Improviso: tutorial/IA. Limite: funciona no caminho feliz.
- Retoma: `next`, `verify`, `doctor` como andaime pedagógico.
- Gancho: “O comando está certo. A pergunta ainda está errada.”
- CTA: siga a série Mente Operacional na Era da IA.

### P10 — “Sessão em todo lugar, contexto em lugar nenhum”

- Situação: vários projetos e agentes; sabe que discutiu, não sabe onde [S18].
- Causa profunda: memória organizada por ferramenta/sessão, trabalho por projeto/tarefa.
- Consequência: busca, duplicação e instrução inconsistente.
- Improviso: nomear chats e manter Markdown. Limite: disciplina manual e formatos distintos.
- Retoma: contexto operacional por projeto, independente do agente.
- Gancho: “Seu contexto pertence ao chat ou ao projeto?”
- CTA: salve e compare seu fluxo atual.

### P11 — “A branch que você acha versus a branch em que está”

- Situação: retorno e execução sem checar branch, dirty tree ou ambiente.
- Causa profunda: estado mental persiste; estado técnico muda.
- Consequência: commit/deploy no alvo errado.
- Improviso: checklist mental e `git status`. Limite: não conecta estado a intenção/risco.
- Retoma: `doctor` + estado Git + `status`.
- Gancho: “Antes do próximo comando: prove em que estado você está.”
- CTA: use o checklist de 20 segundos.

### P12 — “O bloqueio disfarçado de progresso”

- Situação: alternar arquivos, prompts e comandos sem nova evidência.
- Causa profunda: atividade não foi formulada como hipótese testável.
- Consequência: tempo e ansiedade; diagnóstico circular.
- Improviso: tentar outra coisa. Limite: perde a árvore de hipóteses.
- Retoma: bloqueio, tentativa, evidência e próximo passo.
- Gancho: “Você está investigando ou só mudando de tentativa?”
- CTA: salve o quadro hipótese → comando → evidência → decisão.
