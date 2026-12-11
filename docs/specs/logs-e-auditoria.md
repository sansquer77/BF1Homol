---
tipo: spec
area: auditoria
status: implementado
versao: 1.9
atualizado: 2026-09-28
relacionados: ["[[specs/controle-de-acesso]]", "[[specs/apostas-de-prova]]", "[[04_arquitetura]]"]
tags: [spec, "area/auditoria", "status/implementado"]
aliases: ["Logs e auditoria"]
---

# Logs e auditoria

> [!info] Status
> **implementado** · área: `auditoria` · atualizado em 2026-09-28 · relacionados: [[specs/controle-de-acesso]], [[specs/apostas-de-prova]], [[04_arquitetura]]

## Problema

Permitir investigação operacional de acessos e alterações de apostas com filtros, paginação e proteção de dados sensíveis.

## Usuários

- Master: consulta logs de acesso e apostas de todos os usuários.
- Administrador: consulta o escopo de apostas autorizado.
- Participante/Inativo autorizado: consulta o próprio histórico de apostas quando previsto pela matriz.

## Jornada

1. O usuário autorizado abre o tipo de log.
2. Aplica filtros e escolhe a página.
3. O sistema filtra no servidor, apresenta total/página e converte horários para exibição.

## Dados

- Acesso: usuário, instante, resultado e metadados técnicos necessários.
- Aposta: usuário, temporada, prova, ação, instante e valores auditáveis permitidos.
- Origem da aposta: manual, automática administrativa ou acionada por `Sem Ideias`.
- Status da aposta: **Registrada** ou **Não Registrada**.
- Paginação: filtros, total, página e tamanho, limitado a 500 registros por página.

## Regras

1. O serviço aplica autorização e escopo antes de retornar registros.
2. Filtros são executados antes de `LIMIT/OFFSET`; `COUNT` usa os mesmos predicados da listagem.
3. Página fora do intervalo é ajustada de modo seguro e determinístico.
4. IP do cliente só confia em cabeçalhos de proxy na topologia explicitamente configurada.
5. Senhas, JWTs, segredos e credenciais nunca são persistidos nem exibidos em logs.
6. A retenção segue configuração operacional; ausência de configuração não autoriza exclusão inesperada.
7. Horários persistidos são convertidos para o timezone de exibição sem alterar o instante auditado.
8. A API V4 persiste eventos operacionais correlacionados em `application_logs`;
   indisponibilidade dessa escrita não derruba a requisição e usa o log do processo como contingência.
9. Somente Master reautenticado exporta até o limite configurado e por no máximo
   31 dias, em JSON Lines compactado, com nome produzido exclusivamente pelo servidor.
10. O tipo e o status do log obedecem à matriz abaixo:

    | Tipo | Origem / descrição | Momento da aposta | Status |
    |---|---|---|---|
    | No Prazo | Aposta regular | Dentro do prazo | Registrada |
    | Fora do prazo | Aposta regular | Fora do prazo | Não Registrada |
    | Automática | Gerada pelo Master no menu Gestão de apostas | N/A (regra do sistema) | Registrada |
    | Sem Ideias | Função acionada pelo participante | Dentro do prazo válido | Registrada |
    | Sem Ideias | Função acionada pelo participante | Fora do prazo válido | Não Registrada |
11. O log de apostas pode ser filtrado por participante (dropdown), data exata,
    tipo (No Prazo, Fora do prazo, Automática, Sem Ideias) e status (Registrada, Não Registrada).
12. O status **Não Registrada** é destacado visualmente na interface Next.js.
13. Os seletores de tipo e status ficam lado a lado, dividem o espaço disponível e a ação de aplicar filtros possui destaque visual primário.
13. A senha exigida na exportação usa o mesmo bucket de tentativas críticas da
    restauração, persistido por conta e IP, sem registrar a credencial.
14. Reautenticação de backup concedida, restauração SQL/Excel concluída e
    exportação de logs geram eventos de segurança próprios; recusas e bloqueios
    de reautenticação permanecem auditados sem senha, token ou conteúdo do backup.
15. Requests HTTP com status diferente de 200 geram `request_completed`; status
    200 não gera esse evento.
16. `application_logs` retém no máximo 15 dias por padrão; a limpeza ocorre no
    startup e diariamente enquanto a API estiver ativa, configurável por
    `APPLICATION_LOG_RETENTION_DAYS`. Réplicas coordenam a limpeza com advisory lock.

## Interface, serviços e dados

- Telas: Informações → Logs, com abas **Apostas** (todos os perfis autorizados) e **Acessos** (exclusivo do Master).
- Serviços/repositórios: controle de acesso, `db/repo_logs.py` e consultas paginadas.
- Persistência: tabelas de logs de acesso e de apostas.
- API V4: `GET /api/v1/logs/bets` com escopo derivado da sessão,
  `GET /api/v1/logs/access` exclusivo do Master e `GET /api/v1/logs/export`
  reautenticado, sem parâmetro de caminho ou nome de arquivo.

## Critérios de aceite

1. Dado Master, quando filtrar logs, então total e itens refletem exatamente os mesmos filtros.
2. Dado participante, quando consultar apostas, então nenhum registro de outro usuário é retornado.
3. Dado perfil sem acesso ao log de acessos, quando abrir ou chamar o serviço, então a consulta é negada.
4. Dado conjunto maior que a página, quando navegar, então não há salto ou repetição causada por paginação instável.
5. Dada página inexistente, quando consultar, então o sistema usa uma página válida sem erro.
6. Dado cabeçalho de IP de origem não confiável, quando registrar acesso, então ele não suplanta o endereço observado.
7. Dado evento sensível, quando registrar, então senha, token e segredo não aparecem no payload nem na interface.
8. Dada aposta fora do prazo e não automática, quando registrada no log, então o status persistido é **Não Registrada**.
9. Dado log existente com `tipo_aposta = 1`, não automática e status diferente de **Não Registrada**, quando a migration rodar, então o status é atualizado.
10. Dada aposta fora do prazo e automática, quando registrada no log, então o status persistido é **Registrada**.
11. Dada interface V4, quando o usuário filtrar por tipo, então as opções são No Prazo, Fora do prazo, Automática e Sem Ideias.
12. Dada interface V4, quando o usuário filtrar por status, então as opções são Registrada e Não Registrada.
13. Dado registro com status **Não Registrada**, quando exibido na interface V4, então recebe destaque visual de aviso.
14. Dada interface V4 de Logs, quando o usuário acessar, então a aba ativa padrão é **Apostas**.
15. Dado perfil diferente de Master, quando acessar a tela de Logs, então a aba **Acessos** não é exibida.
16. Dado Master, quando alternar para a aba **Acessos**, então o log de acessos é carregado com filtros de data, usuário/email e paginação.
17. Dado limite crítico atingido na restauração ou exportação, quando tentar
    exportar logs, então a consulta não é executada e a recusa é auditada.
18. Dada operação crítica concluída, quando consultar a auditoria, então existe
    evento identificando tipo, usuário, request_id e metadados mínimos não sensíveis.
19. Dado acionamento de `Sem Ideias`, quando o log for consultado, então a origem
    permanece distinguível e o status reflete se a tentativa ocorreu dentro ou fora do prazo.
20. Dado o formulário de filtros, quando exibido, então tipo e status ficam lado
    a lado e a ação de aplicação possui contraste de botão primário.

## Verificação

- Critérios 1–7 — testes: `tests/test_logs_read_service_v4.py`,
  `tests/test_logs_read_service_v4.py`, `tests/test_v4_api_security.py`,
  `tests/test_proxy_topology.py` e `tests/test_access_matrix.py`.
- Critério 7 — inspeção automatizada/manual dos campos de log e tentativa de autenticação com valor sentinela.
- Critérios 8–20 — testes: `tests/test_log_apostas_nao_efetiva.py`, `tests/test_v4_frontend_foundation.py`, `tests/test_critical_reauthentication.py` e verificação visual da tela V4.
- Critério 15 — teste `test_live_health_has_versioned_contract_and_request_id` e `test_unhandled_failure_is_opaque_and_correlated` em `tests/test_v4_api_security.py`.
- Critério 16 — verificação da migration `create_application_logs_table_if_missing`, da rotina diária `prune_application_logs` e do padrão em `api/config.py`.

## Pendências

- Nenhuma pendência conhecida.

## Plano de implementação

- [x] Suprimir a persistência dos requests HTTP 200 e preservar o registro de erros. Fecha: critério 15.
- [x] Definir retenção padrão de 15 dias para logs de aplicação. Fecha: critério 16.
- [x] Executar a limpeza diariamente enquanto a API estiver ativa e coordená-la entre réplicas. Fecha: critério 16.

## Fora de escopo

- SIEM externo, trilha imutável criptográfica e exportação pública de logs.

## Plano de implementação

- [x] Aplicar autorização, filtros e paginação server-side. Fecha: critérios 1–5.
- [x] Endurecer origem de IP e conteúdo auditável. Fecha: critérios 6 e 7.

## Changelog

- `1.9` — 2026-09-28 — Retenção de 15 dias também é aplicada diariamente durante a execução da API.

- `1.8` — 2026-09-28 — Requests HTTP 200 deixam de ser persistidos e retenção padrão de logs de aplicação passa a 15 dias.

- `1.7` — 2026-09-20 — Definida a matriz canônica de tipos/origens/status, incluído `Sem Ideias` e aprimorado o layout dos filtros.

- `1.6` — 2026-09-19 — Eventos explícitos de segurança adicionados à reautenticação e restauração de backups.

- `1.5` — 2026-09-16 — Exportação reautenticada passa a compartilhar limite persistido de tentativas críticas com o restore.
- `1.4` — 2026-09-13 — Adicionado status "Não Registrada" para apostas fora do prazo, filtros por tipo/status/data na interface V4 e destaque visual.
- `1.3` — 2026-09-09 — Filtro de apostador limitado ao combo de participantes autorizados da temporada global.
- `1.2` — 2026-09-08 — Adicionados contratos V4 paginados para log de apostas com escopo de sessão e log de acessos exclusivo do Master.
- `1.1` — 2026-09-08 — Documentadas observabilidade V4 e exportação administrativa limitada e reautenticada.
- `1.0` — 2026-07-31 — Especificação operacional inicial.

## Relacionados

- [[specs/controle-de-acesso]]
- [[specs/apostas-de-prova]]
- [[04_arquitetura]]
