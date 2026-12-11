---
tipo: spec
area: apostas
status: implementado
versao: 1.13
atualizado: 2026-10-10
relacionados:
  - "[[02_regras_de_negocio]]"
  - "[[specs/deadline-de-apostas]]"
  - "[[specs/pontuacao-de-provas]]"
  - "[[specs/apostas-automaticas]]"
tags: [spec, "area/apostas", "status/implementado"]
aliases: ["Apostas de Prova"]
---

# Apostas de prova

> [!info] Status
> **implementado** · área: `apostas` · atualizado em 2026-09-20 · relacionados: [[02_regras_de_negocio]], [[specs/deadline-de-apostas]], [[specs/pontuacao-de-provas]], [[specs/apostas-automaticas]]

## Problema

Participantes precisam distribuir fichas segundo as regras da temporada, com
validação consistente e registro auditável antes da largada.

## Usuários

Participantes ativos apostam; admin e master podem gerir apostas nas operações
explicitamente autorizadas.

## Jornada

1. O usuário escolhe temporada e prova disponível.
2. Seleciona pilotos, fichas e palpite do 11º colocado.
3. O sistema valida composição e deadline.
4. A aposta válida é persistida, cache invalidado e log registrado.

## Dados

- `pilotos`: nomes únicos de pilotos ativos.
- `fichas`: inteiros alinhados aos pilotos e com soma exata.
- `piloto_11`: piloto ativo diferente dos pilotos apostados.
- `automatica`: zero para envio manual; positivo para geração automática.
- `temporada` e `prova_id`: escopo obrigatório da aposta.

## Regras

1. Quantidade mínima de pilotos vem da regra aplicável.
2. Soma das fichas deve ser exatamente `quantidade_fichas`.
3. Nenhum piloto excede `fichas_por_piloto`.
4. Pilotos não se repetem e precisam estar disponíveis.
5. O palpite de 11º é obrigatório e não pode estar entre os demais.
6. Quando `mesma_equipe` é falso, equipes apostadas não se repetem.
7. Persistência só ocorre com composição válida, deadline válido e contexto autorizado.
8. Escrita invalida caches de apostas e registra auditoria.
9. A ação `Sem ideias` gera e registra uma composição válida usando o serviço
   legado, com estratégia assistida quando disponível e fallback aleatório.
10. A aposta criada por `Sem ideias` é manual (`automatica = 0`) e não consome
    o benefício reservado às ausências automáticas.
11. Cada seletor pesquisável omite os pilotos já escolhidos nas outras linhas;
    o seletor do 11º omite todos os pilotos apostados.
12. Nome completo, caixa e acentos são normalizados. Um sobrenome ou token
    identifica o piloto somente quando a correspondência é única; entradas
    desconhecidas ou ambíguas são recusadas sem escolher silenciosamente.
13. A integração Gemini desabilita AFC e repete uma única vez, após espera curta,
    somente respostas HTTP 429 ou 503; demais falhas seguem para o fallback local.
14. Toda tentativa de `Sem Ideias` é auditada com essa origem: dentro do prazo
    como **Registrada** e fora do prazo como **Não Registrada**, sem persistir aposta inválida.
15. Antes da chamada externa, o backend verifica se as regras são viáveis. O schema
    estruturado restringe pilotos, quantidade de itens e fichas aos valores vigentes;
    a validação de domínio permanece obrigatória antes da persistência.
16. Saídas JSON curtas não usam orçamento de thinking. A análise do e-mail pede
    somente comentário em texto puro validado; métricas são calculadas pelo BF1.
17. A estimativa atribui cada piloto a no máximo uma posição pontuável e cada
    posição a no máximo um piloto, maximizando a compatibilidade estatística do conjunto.
18. Pontos estimados representam somente a pontuação do grid projetado: pontos da
    posição exclusiva multiplicados pelas fichas. A probabilidade é exibida
    separadamente e não reduz novamente a pontuação projetada; bônus do 11º e
    abandono permanecem indicadores separados.
19. Sprint usa sua tabela e, quando configurado, dobra o resultado completo. A
    estimativa nunca supera o teto teórico da regra aplicável.
20. A integração é direcionada à família Gemini 3.x: geração estruturada usa
    `thinking_level=minimal` e nenhuma chamada envia parâmetros de amostragem.
21. O comentário do email referencia dados concretos da aposta, usa repertório
    por cenário e rejeita resposta genérica, URL ou instrução de prompt.
22. O email apresenta discretamente a posição exclusiva projetada de cada piloto,
    além de país, bandeira e traçado quando o circuito cadastrado possui ativo local.

## Interface, serviços e dados

- Tela: `/apostas` no frontend V4.
- Serviços: `services/bets_rules.py`, `services/bets_write.py` e `services/race_bets_v4_service.py`.
- Tabelas: `apostas`, `log_apostas`, `provas`, `pilotos`, `regras`.
- API V4: `GET /api/v1/race-bets`, `POST /api/v1/race-bets` e
  `POST /api/v1/race-bets/generate`; a identidade vem exclusivamente da sessão.

## Critérios de aceite

1. Dada composição válida, quando enviada dentro do prazo, então a aposta é persistida.
2. Dada soma incorreta de fichas, quando enviada, então a aposta é rejeitada.
3. Dado piloto repetido, quando enviada, então a aposta é rejeitada.
4. Dado 11º também apostado, quando enviada, então a aposta é rejeitada.
5. Dadas equipes repetidas quando proibidas, quando enviada, então a aposta é rejeitada.
6. Dado piloto desconhecido ou inativo, quando enviado, então a aposta é rejeitada.
7. Dado prazo encerrado, quando enviada, então nenhuma escrita ocorre.
8. Dado envio confirmado, quando a tela continua, então cache e feedback refletem a nova aposta.
9. Dado um formulário V4, quando prova ou regra muda, então totais, limites, pilotos e deadline são relidos do backend antes do envio.
10. Dada uma distribuição acima do total ou do máximo por piloto, quando o
    usuário edita a aposta, então a linha e o resumo correspondentes ficam em
    estado visual vermelho e acessível antes do envio.
11. Dada uma prova aberta, quando o usuário aciona `Sem ideias`, então uma
    aposta válida é registrada e o formulário é recarregado com a composição.
12. Dada prova encerrada ou falha do gerador, quando `Sem ideias` é acionado,
    então nenhuma aposta inválida é persistida e a interface informa a falha.
13. Dado um piloto escolhido, quando os seletores seguintes e o 11º são
    abertos, então esse piloto não aparece como opção.
14. Dado o texto `Norris` e apenas `Lando Norris` disponível, quando o campo é
    confirmado ou a aposta é enviada, então o valor canônico `Lando Norris` é
    utilizado.
15. Dado sobrenome/token ambíguo, quando a aposta é enviada, então o backend
    recusa a composição e não persiste uma escolha arbitrária.
16. Dado retorno 429 ou 503 do Gemini, quando gerar `Sem Ideias`, então ocorre
    no máximo uma repetição curta antes do fallback; outros erros não são repetidos.
17. Dado acionamento de `Sem Ideias` fora do prazo, então nenhuma aposta é
    persistida e uma tentativa **Não Registrada** aparece no log.
18. Dadas regras inviáveis, quando `Sem Ideias` for acionado, então o fallback é
    usado sem consumir uma chamada externa.
19. Dadas regras viáveis, quando o Gemini responder, então nomes e limites são
    restringidos pelo schema e a resposta ainda passa pela validação canônica.
20. Dada análise de e-mail, quando a resposta textual for aceita, então o
    comentário é validado e as métricas locais compõem a mensagem.
21. Dados pilotos com maior probabilidade para a mesma posição, quando estimar,
    então a posição é usada uma única vez e os demais recebem posições distintas.
22. Dada prova Normal ou Sprint, quando estimar pontos, então a tabela e o
    multiplicador aplicáveis compõem o valor, limitado somente pelo teto teórico.
23. Dado Gemini 3.x configurado, quando gerar uma aposta estruturada, então a
    chamada usa pensamento mínimo sem `temperature` nem `thinking_budget`.
24. Dada resposta textual sem vínculo com piloto, equipe, fichas, distribuição
    ou palpite, então o email usa o fallback local contextual.
25. Dado circuito conhecido, quando confirmar a aposta, então a comunicação
    relaciona visualmente prova, país, traçado, fichas e posições projetadas.
26. Dado um campo de piloto no formulário, quando recebe foco ou é clicado,
    então uma lista com todos os pilotos elegíveis é exibida para seleção e a
    digitação de nome completo ou sobrenome continua disponível.
27. Dada uma nova linha de piloto, quando é adicionada ao formulário, então o
    campo de piloto inicia vazio, sem uma seleção automática.

## Verificação

- Critérios 2 a 7 — `tests/test_bets_rules_extended.py`.
- Critério 8 — `tests/test_apostas_dataframe_contract.py` e `tests/test_performance_optimizations.py`.
- Critério 1 — verificação de integração do fluxo de envio.
- Critérios 1–15 na V4 — `tests/test_race_bets_v4.py`, contrato estático do frontend e testes de API/segurança.
- Critério 26 — contrato estático em `tests/test_v4_frontend_foundation.py` e
  verificação manual do seletor pesquisável em `/apostas`.
- Critério 27 — contrato estático em `tests/test_v4_frontend_foundation.py`.

## Pendências

- Nenhuma pendência conhecida.

## Fora de escopo

- Fórmula de pontos e geração automática, cobertas por specs próprias.

## Plano de implementação

- [x] Consolidar composição, persistência e auditoria. Fecha: critérios 1 a 8.
- [x] Relacionar validações e contratos de UI. Fecha: critérios 2 a 8.
- [x] Expor formulário responsivo e endpoints V4 usando identidade da sessão, regras e escrita legadas. Fecha: critérios 1 a 9.
- [x] Sinalizar visualmente total e piloto acima dos limites vigentes. Fecha: critério 10.
- [x] Expor `Sem ideias` reutilizando o gerador V3 e recarregar a composição. Fecha: critérios 11 e 12.
- [x] Tornar a seleção pesquisável, omitir escolhas anteriores e resolver
  sobrenomes únicos também no servidor. Fecha: critérios 13 a 15.
- [x] Exibir explicitamente todos os pilotos elegíveis ao focar o campo, sem
  remover a digitação livre. Fecha: critério 26.
- [x] Manter novas linhas sem piloto pré-selecionado. Fecha: critério 27.

## Changelog

- `1.13` — 2026-10-10 — Campos de piloto passam a abrir uma lista explícita de
  opções elegíveis, mantendo pesquisa e digitação de nomes; novas linhas não
  recebem piloto pré-selecionado.

- `1.12` — 2026-09-20 — Confirmação por email ganha visual do circuito e tabela auditável de fichas e posições projetadas.

- `1.11` — 2026-09-20 — Comentários ganham exemplos por cenário, vínculo contextual obrigatório e proteção reforçada contra injeção.

- `1.10` — 2026-09-20 — Integração Gemini 3.x passa a usar pensamento mínimo estruturado e amostragem padrão do modelo.

- `1.9` — 2026-09-20 — Pontos passam a representar o grid projetado; probabilidades ficam separadas e o teto atua somente como limite superior.

- `1.8` — 2026-09-20 — Estimativa passa a usar atribuição exclusiva de posições, esperança probabilística e teto por tipo de prova.

- `1.7` — 2026-09-20 — Análise do email simplificada para texto validado, sem JSON ou métricas redundantes do Gemini.

- `1.6` — 2026-09-20 — Schema Gemini passa a incorporar regras vigentes, preflight evita chamadas inviáveis e saídas JSON desabilitam thinking.

- `1.5` — 2026-09-20 — AFC desabilitado, retry restrito a 429/503 e origem/status de `Sem Ideias` explicitamente auditados.

- `1.4` — 2026-09-19 — Seletores passam a omitir pilotos já usados e a resolver sobrenomes únicos para o nome canônico.
- `1.3` — 2026-09-13 — Formulário V4 recebe geração `Sem ideias` compatível com o fluxo V3.5.
- `1.2` — 2026-09-12 — Formulário passa a destacar em vermelho pilotos e total de fichas acima dos limites da regra.
- `1.1` — 2026-09-10 — Formulário de apostas V4 conectado a provas, pilotos, regras, deadline e persistência legada.
- `1.0` — 2026-07-31 — Fluxo de aposta de prova especificado.

## Relacionados

- [[specs/deadline-de-apostas]]
- [[specs/pontuacao-de-provas]]
- [[specs/apostas-automaticas]]
