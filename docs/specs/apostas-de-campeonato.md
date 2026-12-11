---
tipo: spec
area: campeonato
status: implementado
versao: 1.3
atualizado: 2026-09-20
relacionados:
  - "[[02_regras_de_negocio]]"
  - "[[specs/deadline-de-apostas]]"
  - "[[specs/classificacao]]"
  - "[[specs/controle-de-acesso]]"
tags: [spec, "area/campeonato", "status/implementado"]
aliases: ["Apostas de Campeonato"]
---

# Apostas de campeonato

> [!info] Status
> **implementado** · área: `campeonato` · atualizado em 2026-09-13 · relacionados: [[02_regras_de_negocio]], [[specs/deadline-de-apostas]], [[specs/classificacao]], [[specs/controle-de-acesso]]

## Problema

O bolão precisa registrar palpites anuais de campeão, vice e equipe antes da
primeira largada e somar os acertos à classificação ao final da temporada.

## Usuários

Participante, admin e master podem apostar enquanto o prazo está aberto. Admin
e master registram o resultado; inativos não apostam.

## Jornada

1. O usuário escolhe campeão, vice e equipe.
2. O serviço valida temporada, identidade e deadline da primeira prova.
3. A aposta é salva ou atualizada e auditada.
4. Admin/master registra o resultado final.
5. Cada acerto gera bônus separado na classificação.
6. Admin/master acompanha adesão, pendências, distribuição dos palpites e o
   histórico de alterações, e registra o resultado oficial pela interface V4.

## Dados

- `champion`: campeão de pilotos apostado ou realizado.
- `vice`: vice-campeão apostado ou realizado.
- `team`: equipe campeã apostada ou realizada.
- `season`: temporada obrigatória.
- `pontos_campeao`, `pontos_vice`, `pontos_equipe`: bônus configurados.

## Regras

1. Aposta fecha exatamente na primeira largada válida da temporada.
2. Deadline ausente ou inválido bloqueia a aposta.
3. Campeão e vice devem ser escolhas distintas e válidas na interface.
4. Salvamento atualiza a aposta da temporada e preserva log auditável.
5. Somente admin/master executam `resultado_campeonato.write`.
6. Cada acerto soma exclusivamente o bônus configurado correspondente.
7. Resultado e aposta de campeonato invalidam caches de campeonato e classificação.
8. O acompanhamento administrativo considera os participantes ativos da temporada,
   identifica pendentes por `user_id` e não concede escrita sobre apostas alheias.
9. O histórico administrativo é somente leitura e mantém todas as alterações
   registradas em `championship_bets_log`.
10. A análise textual do email pode exibir um **índice lúdico de ousadia**, mas
    nunca o apresenta como probabilidade estatística de acerto.

## Interface, serviços e dados

- Telas: `ui/championship_bets.py` e `ui/championship_results.py`.
- Serviços: `services/championship_service.py` e `services/deadlines.py`.
- Tabelas: `championship_bets`, `championship_bets_log`, `championship_results`, `regras`, `provas`.
- API V4: `GET /api/v1/championship?season=YYYY`, `POST /api/v1/championship/bet?season=YYYY`, `GET /api/v1/championship/admin?season=YYYY` e `POST /api/v1/championship/result?season=YYYY`. A gestão e o resultado oficial são restritos a `admin` e `master`.

## Critérios de aceite

1. Dado instante anterior à primeira largada, quando a aposta é salva, então ela é aceita.
2. Dado instante igual ou posterior, quando a aposta é salva, então ela é bloqueada.
3. Dado deadline ausente, quando a aposta é tentada, então falha fechado.
4. Dada aposta existente da temporada, quando alterada no prazo, então o estado atual é atualizado e o log preserva auditoria.
5. Dado resultado final, quando salvo por admin/master, então ele fica disponível à classificação.
6. Dado perfil não autorizado, quando tenta registrar resultado, então a operação é negada.
7. Dados acertos parciais, quando a pontuação é calculada, então somente os bônus correspondentes são somados.
8. Dado resultado alterado, quando salvo, então o cache da classificação é invalidado.
9. Dado Admin ou Master, quando abrir a gestão, então vê quantidade de elegíveis,
   apostas atuais, pendentes, distribuições e histórico da temporada selecionada.
10. Dado participante sem aposta, quando abrir o acompanhamento, então seu nome
    consta como pendente sem expor credenciais ou outros dados sensíveis.
11. Dado perfil participante, quando chamar a gestão diretamente, então a API nega.
12. Dada confirmação por email, quando houver análise da aposta, então qualquer
    percentual opinativo é rotulado como índice lúdico e acompanhado de aviso explícito.

## Verificação

- Critérios 1 a 3 — `tests/test_championship_deadline.py`.
- Critério 6 — `tests/test_access_matrix.py` e `tests/test_permissions_extended.py`.
- Contratos tabulares — `tests/test_apostas_dataframe_contract.py`.
- Critérios 4, 5, 7 e 8 — `tests/test_championship_v4.py` e verificação de integração.
- Critérios 9 a 11 — `tests/test_championship_admin_v4.py` e `tests/test_v4_frontend_foundation.py`.

## Pendências

- Nenhuma pendência conhecida.

## Fora de escopo

- Importar classificação oficial automaticamente.
- Alterar os valores de bônus definidos na regra da temporada.

## Plano de implementação

- [x] Especificar aposta, deadline e auditoria. Fecha: critérios 1 a 4.
- [x] Especificar resultado, autorização e bônus. Fecha: critérios 5 a 8.
- [x] Implantar gestão e acompanhamento V4. Fecha: critérios 9 a 11.

## Changelog

- `1.3` — 2026-09-20 — Email substitui probabilidade decorativa por índice lúdico de ousadia explicitamente não estatístico.

- `1.2` — 2026-09-13 — Gestão V4 adicionada com adesão, pendências, distribuições, histórico e resultado oficial.
- `1.1` — 2026-09-08 — Contratos V4 migrados para Next.js/FastAPI, mantendo deadline fail-closed, histórico e compatibilidade das tabelas `championship_*`.
- `1.0` — 2026-07-31 — Fluxo de campeonato especificado.

## Relacionados

- [[specs/deadline-de-apostas]]
- [[specs/classificacao]]
- [[specs/controle-de-acesso]]
