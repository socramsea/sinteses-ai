# Matriz de Reels

Fontes `[Sxx]`: `SOURCE_LEDGER.md`. Duração em segundos. `—` indica que a Retoma não precisa aparecer.

| # | Dor / público | Gancho | Cena cotidiana → explicação → princípio | Retoma / comando | CTA | Dur. | Cenário / emoção | Fonte | Funil |
|---|---|---|---|---|---|---:|---|---|---|
| 1★ | P02 / multi-projeto | “14 arquivos alterados. Explique por quê.” | terminal `git status` → diff não é intenção → estado precisa de justificativa | Git + `explain` | comentar primeiro arquivo | 30 | terminal / desconforto | S17,S21 | reconhecimento |
| 2★ | P07 / todos | “README ensina começar. Quem registra onde você parou?” | abre README após 24 h → docs estáveis ≠ tarefa transitória → checkpoint | `capture`,`status` | salvar | 28 | Sala / identificação | S10,S12,S21 | reconhecimento |
| 3★ | P03 / debug | “Você já tentou isso ontem.” | repete comando → shell não guarda interpretação → registrar hipótese/resultado | `history` | salvar antes do debug | 30 | terminal / frustração | S14,S19 | compreensão |
| 4★ | P06 / agentes | “Você pediu para a IA continuar. Continuar de qual estado?” | novo chat lê repo → falta task pointer → fornecer contexto/limites/prova | `context`,`handoff` | ver próximo ep. | 30 | split screen / tensão | S08,S14,S15 | compreensão |
| 5★ | P05 / juniores | “O teste passou. Qual regra ele provou?” | verde no terminal, caso de negócio falha → teste ≠ critério completo → evidência | `verify` | salvar modelo | 30 | terminal / surpresa | S03,S08 | capacitação |
| 6★ | P09 / aprendizes | “O comando está certo. A pergunta está errada.” | copia comando → não prevê saída → estado antes/depois | `next`,`verify` | seguir série | 27 | Lia + terminal / acolhimento | S12,S24 | reconhecimento |
| 7★ | P08 / equipes | “Se o handoff precisa de você online, ele não terminou.” | reunião para explicar PR → artefatos fragmentados → entregar decisão/risco/próximo | `handoff` | marcar colega | 30 | mesa dupla / alívio | S12,S17 | compreensão |
| 8★ | P11 / Git/deploy | “A branch que você lembra pode não ser a branch em que está.” | volta e executa deploy → estado mental diverge → provar ambiente primeiro | `doctor`,`status` | checklist 20 s | 25 | terminal / alerta legítimo | S10,S11 | capacitação |
| 9★ | P10 / agentes | “Seu contexto pertence ao chat ou ao projeto?” | busca em várias sessões → organização por ferramenta → estado por projeto | `context` | compartilhar | 30 | múltiplas telas / reconhecimento | S18,S23 | compreensão |
| 10★ | P01 / Beta | “Feche o projeto agora. Amanhã você continua sem ajuda?” | sessão 1/24 h/sessão 2 → teste real de retomada | `capture`,`next` | Beta 10 | 30 | cronômetro / curiosidade | S10 + protocolo | recrutamento |
| 11 | P04 / manutenção | “Essa linha estranha é bug ou decisão?” | refactor remove restrição → porquê ausente → guardar trade-off | `explain` | comentar caso | 25 | código / dúvida | S17,S13 | reconhecimento |
| 12 | P12 / debug | “Investigar não é trocar de tentativa.” | comandos em sequência → nenhuma hipótese muda → evidência decide | `history`,`next` | salvar quadro | 25 | terminal / foco | S19 | capacitação |
| 13 | P01 / multi-projeto | “Cinco abas abertas não são um checkpoint.” | abas como memória → desaparecem/reordenam → estado explícito | `capture` | salvar | 18 | desktop / humor leve | S10,S19 | reconhecimento |
| 14 | P02 / Git | “Commit é memória completa?” | log limpo → tentativas ausentes → commit é uma evidência | `history`,`explain` | próximo ep. | 22 | terminal / quebra de expectativa | S17 | compreensão |
| 15 | P05 / backend | “200 OK pode estar errado.” | endpoint responde, regra viola limite → critério de negócio | `verify` | baixar checklist | 25 | API / surpresa | S08,S13 | capacitação |
| 16 | P06 / IA | “Mais contexto também pode ser ruído.” | cola repo inteiro → agente lê aleatório → relevância + limites | `context` | comparar handoffs | 27 | chat/terminal / clareza | S08,S26 | compreensão |
| 17 | P09 / júnior | “Sintaxe é requisito. Diagnóstico é outra habilidade.” | sabe escrever if, não isola causa → hipótese testável | — | seguir módulo 3 | 30 | lousa / encorajamento | S12,S24 | educação |
| 18 | P08 / onboarding | “Novo no projeto: onde você começaria?” | README, ticket, código, pessoa → task discovery → trilha verificável | `status`,`explain` | responder enquete | 25 | Sala / empatia | S12 | reconhecimento |
| 19 | P04 / arquitetura | “A alternativa descartada pode salvar o próximo dev.” | decisão revisitada → repete debate → registrar restrição | `explain` | salvar | 24 | glass board / reflexão | S17 | capacitação |
| 20 | P10 / freelancer | “Trocar de cliente não troca sua memória instantaneamente.” | projetos distintos → reload → checkpoint por projeto | `status` | comentar número de projetos | 24 | três mesas / identificação | S10,S11 | reconhecimento |
| 21 | P11 / deploy | “Antes do deploy: qual estado você está prestes a publicar?” | versão/branch/dirty tree → checklist → verificação | `doctor`,`verify` | salvar checklist | 30 | deploy panel / tensão | S03,S04 | capacitação |
| 22 | P06 / agente | “O agente concluiu. Quem definiu concluído?” | diff grande → sem critério → humano conserva decisão | `verify` | próximo ep. | 27 | PR / responsabilidade | S01,S03,S06 | compreensão |
| 23 | P03 / testes | “Falhou diferente ou igual?” | erro visual parecido → evidência difere → comparar resultado | `history` | comentar método | 22 | teste / curiosidade | S10,S19 | educação |
| 24 | P07 / docs | “Documentação antiga não é motivo para não documentar.” | medo de desatualizar → não registra nada → artefatos com ciclo certo | `capture` | salvar | 28 | README / contraponto | S12,S17 | compreensão |
| 25 | P09 / negócio | “A feature funciona. Para quem?” | código atende ticket, não regra → impacto/critério | `explain`,`verify` | responder regra | 30 | produto / provocação | S08,S13 | educação |
| 26 | P08 / equipe | “PR aprovado não é handoff completo.” | merge feito, operação desconhecida → risco/próximo passo | `handoff` | marcar revisor | 25 | PR / responsabilidade | S12,S17 | compreensão |
| 27 | P12 / bloqueio | “Se nada mudou na sua hipótese, por que o próximo comando mudaria?” | loop → reformular hipótese → gerar evidência nova | `next` | salvar | 20 | terminal / firmeza | S19 | capacitação |
| 28 | P06 / carreira | “Delegar código não exige delegar compreensão.” | agente escreve, júnior explica regra/testes → revisão é competência | — | seguir série | 30 | Lia + diff / esperança | S06,S09,S22,S24 | educação |
| 29 | P01 / pesquisa | “Quanto tempo você leva para voltar?” | cronômetro real, sem número inventado → medir antes/depois | `status` | participar da medição | 20 | cronômetro / curiosidade | S10 | prova |
| 30 | P01/P03 / Beta | “Procuramos 10 devs para tentar quebrar a Retoma.” | protocolo real + critérios + privacidade | fluxo completo | candidatar-se | 30 | Lia / convite | protocolo Beta 10 | recrutamento |

## Dez roteiros completos

### R01 — 14 arquivos (30 s)

- **0–2:** close no terminal. Lia: “Quatorze arquivos alterados. Explique por quê.”
- **2–7:** `git status` real; cursor percorre nomes. “O Git mostra o estado dos arquivos.”
- **7–15:** “Não mostra qual hipótese você testou, qual arquivo foi acidente ou por que parou.”
- **15–23:** “Uma mente operacional liga cada mudança à tarefa, à decisão e à evidência.”
- **23–27:** demonstração `retoma explain`, com saída real e legível.
- **27–30:** “Qual arquivo você investigaria primeiro?”
- Tela: “Git é evidência. Não é intenção completa.” Fonte na legenda: S17/S21.

### R02 — README (28 s)

- **0–2:** “README ensina começar. Quem registra onde você parou?”
- **2–7:** Lia abre projeto depois de 24 h, lê instalação/arquitetura.
- **7–15:** “A documentação estável não sabe sua hipótese de ontem, o teste que falhou nem o próximo passo.”
- **15–22:** “Não sobrecarregue o README. Crie um checkpoint da tarefa.”
- **22–26:** `retoma status` mostra tarefa, bloqueio e próximo passo.
- **26–28:** “Salve para a próxima retomada.”

### R03 — tentativa repetida (30 s)

- **0–2:** “Você já tentou isso ontem.”
- **2–7:** mesmo comando aparece no terminal; falha novamente.
- **7–15:** “O histórico guardou o comando. Não guardou a hipótese nem o que a saída descartou.”
- **15–23:** “Falha útil muda sua árvore de hipóteses. Registre resultado e decisão.”
- **23–27:** `retoma history` destaca tentativa → evidência → descartada.
- **27–30:** “Antes do próximo debug, deixe uma pista verificável.”

### R04 — IA: continuar de onde? (30 s)

- **0–2:** Lia: “Você pediu para a IA continuar. Continuar de qual estado?”
- **2–7:** agente lê arquivos aleatórios em um chat novo.
- **7–15:** “Repositório é contexto de código. Não é tarefa ativa, limite, tentativa e critério.”
- **15–23:** “Orquestre: dê objetivo, estado real, risco, ferramentas permitidas e prova de conclusão.”
- **23–27:** `retoma context` gera pacote; agente primeiro resume plano.
- **27–30:** “No próximo episódio: contexto grande versus contexto relevante.”

### R05 — teste verde (30 s)

- **0–2:** tela verde. “O teste passou. Qual regra ele provou?”
- **2–7:** endpoint retorna 200; cenário de limite falha.
- **7–15:** “Teste técnico pode provar execução e ainda não provar o comportamento que o negócio precisa.”
- **15–23:** “Defina regra, resultado observável e comando de verificação antes de comemorar.”
- **23–27:** `retoma verify`; mostra comando e evidência.
- **27–30:** “Salve: regra, critério, evidência.”

### R06 — comando certo, pergunta errada (27 s)

- **0–2:** “O comando está certo. A pergunta está errada.”
- **2–7:** júnior copia comando de tutorial sem prever saída.
- **7–15:** “Se você não sabe qual estado espera produzir, qualquer saída parece progresso.”
- **15–22:** “Antes: estado atual. Depois: estado desejado. Entre eles: uma verificação.”
- **22–27:** Lia: “Qual estado você precisa produzir?” CTA: seguir Mente Operacional.

### R07 — handoff (30 s)

- **0–2:** “Se o handoff precisa de você online, ele não terminou.”
- **2–7:** colega abre PR e manda “pode me explicar?”.
- **7–15:** “Código e ticket não carregam todas as decisões, riscos e tentativas.”
- **15–23:** “Entregue estado, porquê, evidência, risco e próximo passo.”
- **23–27:** `retoma handoff` gera resumo; colega executa verificação.
- **27–30:** “Marque quem sempre recebe contexto por reunião.”

### R08 — branch imaginada (25 s)

- **0–2:** “A branch que você lembra pode não ser a branch em que está.”
- **2–7:** Lia volta, mão sobre Enter; corta antes de executar.
- **7–14:** “Seu estado mental atravessou a noite. O Git, o ambiente e o deploy podem ter mudado.”
- **14–21:** “Primeiro prove branch, alterações locais, dependências e verificação.”
- **21–25:** `retoma doctor` + `status`. “Checklist de vinte segundos. Salve.”

### R09 — contexto do chat (30 s)

- **0–2:** “Seu contexto pertence ao chat ou ao projeto?”
- **2–7:** cinco sessões/agentes; busca por uma decisão antiga.
- **7–15:** “Ferramentas organizam conversas. Seu trabalho é organizado por tarefa, estado e evidência.”
- **15–23:** “Guarde o contexto operacional fora do modelo e entregue só o necessário.”
- **23–27:** `retoma context` usado por dois agentes diferentes.
- **27–30:** “Compartilhe com quem alterna projetos e agentes.”

### R10 — desafio Beta 10 (30 s)

- **0–2:** “Feche este projeto agora. Amanhã você continuaria sem ajuda?”
- **2–7:** sessão 1 em projeto preparado; captura do estado.
- **7–15:** “No Beta 10, você volta depois de pelo menos 24 horas. Sem enviar código confidencial.”
- **15–23:** “Vamos medir ajuda consultada, tempo perdido, tentativas repetidas e contexto para pessoa ou IA.”
- **23–27:** Lia: “Procuramos 10 desenvolvedores para tentar quebrar a Retoma.”
- **27–30:** “Beta privado e gratuito. Candidate-se: 129.212.147.66/get.”
- Disclosure: Lia personagem digital; experiência registrada via GitHub.
