---
tipo: spec
area: notificacoes
status: implementado
versao: 1.9
atualizado: 2026-09-16
relacionados: ["[[specs/autenticacao-e-sessao]]", "[[specs/resultados-de-provas]]", "[[04_arquitetura]]"]
tags: [spec, "area/notificacoes", "status/implementado"]
aliases: ["Notificações por email"]
---

# Notificações por email

> [!info] Status
> **implementado** · área: `notificacoes` · atualizado em 2026-09-20 · relacionados: [[specs/autenticacao-e-sessao]], [[specs/resultados-de-provas]], [[04_arquitetura]]

## Problema

Enviar comunicações transacionais de recuperação de senha e resultado de prova sem tornar o email um ponto único de falha do domínio.

## Usuários

- Usuário com email cadastrado: recebe recuperação e, quando elegível, resumo de resultado.
- Usuário recém-cadastrado: recebe convite com senha temporária e troca obrigatória.
- Operador: visualiza estatísticas de sucesso/falha do envio iniciado pelo fluxo.

## Jornada

1. Recuperação de senha ou publicação de resultado cria uma notificação elegível.
2. O serviço monta a mensagem e tenta o envio com a configuração do ambiente.
3. Sucessos e falhas são consolidados; falha parcial não desfaz o resultado já salvo.

## Dados

- Destinatário: email cadastrado e validado.
- Recuperação: token de uso limitado, sem exposição da senha.
- Resultado: prova, pontuação e resumo permitido da aposta do destinatário.
- Configuração: remetente, credencial SMTP e parâmetros de transporte via ambiente.

## Regras

1. Credenciais de email não ficam em `secrets.toml` de produção nem no repositório; vêm do ambiente seguro.
2. Recuperação envia token limitado e nunca senha em texto claro.
3. Notificação de resultado considera somente participantes elegíveis com email válido.
4. Destinatário ausente ou inválido é ignorado e contabilizado sem interromper os demais.
5. Falha parcial de SMTP é reportada, mas não reverte um resultado de prova já confirmado.
6. Logs não contêm senha, token completo nem credencial SMTP.
7. Sem configuração de email, o app permanece utilizável e informa indisponibilidade no fluxo dependente.
8. O cadastro administrativo envia a senha temporária somente ao email cadastrado e
   grava `must_change_password` antes do primeiro login; a senha nunca aparece em logs.
9. O email de recuperação mantém o token em payload pequeno, sem imagens inline
   grandes que possam fazer clientes truncarem o código.
10. A análise da aposta solicita ao Gemini apenas o comentário em texto puro;
    probabilidades e estimativas permanecem calculadas e validadas pelo BF1.
11. Comentário vazio, curto demais, excessivo, JSON ou markdown é rejeitado e
    substituído pelo fallback local sem nova chamada externa.
12. O email nomeia o percentual agregado como **Probabilidade média das posições
    estimadas**, evitando apresentá-lo como chance de acerto integral da aposta.
13. Chamadas Gemini 3.x usam os parâmetros de amostragem padrão do modelo, sem
    sobrescrever `temperature`, `top_p` ou `top_k`.
14. O comentário usa referências de tom por cenário, menciona elementos
    concretos da aposta e rejeita respostas com URLs, comandos de prompt ou
    ausência de vínculo contextual; dados não confiáveis são normalizados e delimitados.
15. Métricas esportivas não são inventadas pelo gerador textual: corridas usam
    somente o cálculo estatístico do BF1 e campeonato exibe um índice lúdico de ousadia.
16. Comentário de email é acessório e não repete falha 429/503; indisponibilidade
    externa e rejeição de conteúdo possuem logs distintos e acionam fallback local.
17. Confirmação de aposta de prova apresenta hierarquia responsiva, país,
    bandeira, traçado disponível e grid projetado sem depender do Gemini.
18. Markdown leve e prefixos editoriais do comentário são normalizados antes da
    validação; rejeições registram somente motivo, tamanho e assinatura do texto.
19. Confirmação de aposta, lembrete de aposta e publicação de resultado usam a
    mesma linguagem visual responsiva; dados esportivos continuam vindos do BF1.
20. Comentários textuais curtos usam `thinking_level=minimal` no Gemini 3 para
    reservar o orçamento de saída ao texto útil; término anormal registra
    `finish_reason` e contagens técnicas sem registrar o conteúdo gerado.

## Interface, serviços e dados

- Telas: recuperação de senha e confirmação de resultado manual.
- Serviços: `services/email_service.py` e `services/result_notification_service.py`.
- Persistência: usuários, tokens de recuperação, apostas e resultados.
- Integração externa: servidor SMTP configurado em produção.

## Critérios de aceite

1. Dado pedido válido de recuperação, quando o SMTP responde, então o usuário recebe link/token limitado sem senha.
2. Dado resultado confirmado, quando notificar, então cada participante elegível recebe apenas o próprio resumo.
3. Dado participante sem email, quando enviar lote, então os demais continuam e a omissão é contabilizada.
4. Dada falha em um destinatário, quando concluir o lote, então sucessos anteriores permanecem e o operador recebe resumo parcial.
5. Dado SMTP indisponível, quando um resultado já foi salvo, então o resultado permanece persistido.
6. Dada configuração ausente, quando disparar email, então a falha é controlada e não revela credenciais.
7. Dado qualquer envio, quando registrar logs, então token e segredo não aparecem integralmente.
8. Dado usuário novo, quando cadastrado, então recebe convite e o servidor exige troca
   da senha temporária no próximo login.
9. Dado pedido de recuperação, quando o email é gerado, então o token permanece visível
   no corpo sem dependência de imagem inline volumosa.
10. Dada resposta textual válida do Gemini, quando compor o email de aposta, então
    o comentário é utilizado e as métricas continuam sendo produzidas pelo BF1.
11. Dada resposta fora do contrato, quando compor o email, então o fallback local
    é utilizado sem consumir uma segunda chamada.
12. Dado Gemini 3.x configurado, quando gerar comentário, então a chamada não
    envia `temperature`, `top_p` nem `top_k`.
13. Dado comando ou URL nos dados/na resposta, quando processar o comentário,
    então o conteúdo é neutralizado ou rejeitado e o fallback local é utilizado.
14. Dada aposta de campeonato, quando montar o email, então nenhum percentual é
    apresentado como probabilidade; o índice de ousadia é identificado como lúdico.
15. Dada indisponibilidade do Gemini no comentário, quando receber 429/503/504,
    então o fallback é imediato, sem segunda chamada ou atraso adicional.
16. Dado circuito conhecido e estimativa válida, quando enviar a confirmação,
    então o email mostra bandeira, traçado, piloto, fichas e posição projetada.
17. Dado comentário contextual com negrito, aspas, bullet ou prefixo editorial,
    quando validar, então a apresentação é removida e o conteúdo é aproveitado.
18. Dado lembrete ou resultado de prova, quando compor o email, então etapa,
    país, bandeira e traçado disponível seguem o padrão visual da confirmação.
19. Dado Gemini 3 disponível, quando gerar o comentário do email, então a
    requisição usa raciocínio mínimo e preserva as duas frases no orçamento.

## Verificação

- Critérios 1, 7 e 9 — testes em `tests/test_email_notifications.py` e `tests/test_security_utils.py`.
- Critérios 2–6 — teste manual/integrado com SMTP de homologação, incluindo um destinatário inválido e servidor indisponível.
- Critérios 16, 18 e 19 — `tests/test_email_notifications.py`,
  `tests/test_admin_bets_v4.py` e `tests/test_gemini_migration.py`.

## Pendências

- Nenhuma pendência conhecida.

## Fora de escopo

- Campanhas de marketing, notificações push e garantia de entrega após aceitação pelo servidor SMTP.

## Plano de implementação

- [x] Implementar transporte e recuperação segura. Fecha: critérios 1, 6 e 7.
- [x] Integrar notificação de resultado com tolerância parcial. Fecha: critérios 2–5.
- [x] Enviar convite de cadastro com troca obrigatória e reduzir payload da recuperação. Fecha: critérios 8 e 9.

## Changelog

- `1.9` — 2026-09-20 — Comentário textual passa a usar raciocínio mínimo e diagnosticar encerramentos anormais do Gemini.
- `1.8` — 2026-09-20 — Lembretes e resultados passam a compartilhar a identidade visual responsiva dos emails de prova.
- `1.7` — 2026-09-20 — Validação aceita Markdown leve normalizado e passa a diagnosticar rejeições sem expor o comentário.

- `1.6` — 2026-09-20 — Email de prova ganha hero do circuito, país, grid projetado e fallback imediato com diagnóstico preciso.

- `1.5` — 2026-09-20 — Prompt e fallback ganham cenários ácidos; validação bloqueia injeção/URLs e separa índice lúdico de probabilidade estatística.

- `1.4` — 2026-09-20 — Chamadas Gemini 3.x deixam de sobrescrever os parâmetros de amostragem otimizados do modelo.

- `1.3` — 2026-09-20 — Percentual agregado renomeado para probabilidade média das posições estimadas.

- `1.2` — 2026-09-20 — Análise de aposta simplificada para comentário textual validado; métricas permanecem locais.

- `1.1` — 2026-09-16 — Convite inicial por email com senha temporária e `must_change_password`; recuperação sem logo inline volumoso.
- `1.0` — 2026-07-31 — Especificação operacional inicial.

## Relacionados

- [[specs/autenticacao-e-sessao]]
- [[specs/resultados-de-provas]]
- [[04_arquitetura]]
