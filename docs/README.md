---
tipo: produto
area: meta
status: implementado
versao: 1.27
atualizado: 2026-11-23
relacionados:
  - "[[sdd]]"
  - "[[01_necessidade]]"
  - "[[03_spec]]"
  - "[[04_arquitetura]]"
tags: [produto, "area/meta", "status/implementado"]
aliases: ["Documentação BF1", "Map of Content"]
---

# Documentação BF1

> [!info] Status
> **implementado** · área: `meta` · atualizado em 2026-09-20 · relacionados: [[sdd]], [[01_necessidade]], [[03_spec]], [[04_arquitetura]]

Este é o ponto de entrada da documentação do BF1. O vault é compatível com
Obsidian e permanece legível no GitHub, IDEs e ferramentas de IA.

## Estado atual da migração V4

- Fases 1–8 concluídas; backup/restore SQL e Excel confirmados em homologação.
- Jornadas funcionais V4 concluídas, incluindo equipes e processamento de resultados.
- Fase 9 concluída: controles de segurança, acessibilidade e experiência
  responsiva aprovados; o gate aquecido de 25 usuários simultâneos passou com
  erro de 0% e p95 de 377,835 ms.
- Fase 10 em andamento: promoção para produção agendada para 2026-09-20;
  builds, restores e estratégia de rollback aprovados, restando health checks
  e observação pós-deploy.
- O repositório contém somente o runtime V4; compatibilidade 3.x permanece nos
  contratos de dados, fixtures e testes de restauração.

## Comece aqui

| Documento | Finalidade |
|---|---|
| [[sdd]] | Processo de especificação, implementação e revisão |
| [[01_necessidade]] | Problema, público, escopo e valor do produto |
| [[02_regras_de_negocio]] | Regras canônicas e verificáveis do bolão |
| [[03_spec]] | Especificação funcional consolidada legada |
| [[04_arquitetura]] | Arquitetura, camadas, dados e decisões vigentes |
| [[05_projeto]] | Visão executiva, stack e qualidade |
| [[06_modulos_tecnicos]] | Referência dos módulos implementados |
| [[07_guia_deploy]] | Deploy e operação na DigitalOcean |
| [[PERFORMANCE]] | Metas, instrumentação e benchmark |
| [[MAPA_MENTAL_MODULOS]] | Relações entre componentes |
| [[glossario]] | Vocabulário de domínio |
| [[CHANGELOG]] | Versão vigente e histórico de releases do produto |
| [[inventario-v4]] | Inventário de telas, jornadas, serviços e contratos para a versão 4 |
| [[relatorio-qualidade-v4-2026-09-19]] | Build limpo, padrões e backlog técnico priorizado |

## Especificações focadas

- [[specs/autenticacao-e-sessao|Autenticação e sessão]]
- [[specs/controle-de-acesso|Controle de acesso]]
- [[specs/apostas-de-prova|Apostas de prova]]
- [[specs/deadline-de-apostas|Deadline de apostas]]
- [[specs/pontuacao-de-provas|Pontuação de provas]]
- [[specs/resultados-de-provas|Resultados de provas]]
- [[specs/apostas-automaticas|Apostas automáticas]]
- [[specs/apostas-de-campeonato|Apostas de campeonato]]
- [[specs/classificacao|Classificação]]
- [[specs/gestao-de-usuarios|Gestão de usuários]]
- [[specs/gestao-de-equipes|Gestão de equipes]]
- [[specs/gestao-de-temporadas-e-regras|Gestão de temporadas e regras]]
- [[specs/calendario-provas-e-pilotos|Calendário, provas e pilotos]]
- [[specs/historico-do-participante|Histórico do participante]]
- [[specs/logs-e-auditoria|Logs e auditoria]]
- [[specs/backup-e-restauracao|Backup e restauração]]
- [[specs/notificacoes-por-email|Notificações por email]]
- [[specs/analises-e-dashboard|Análises e dashboard]]
- [[specs/hall-da-fama|Hall da Fama]]
- [[specs/pwa-e-preferencias-do-cliente|PWA e preferências do cliente]]
- [[specs/temporada-global|Temporada global]]
- [[specs/migracao-v4-nextjs-fastapi|Migração BF1 4.0 para Next.js e FastAPI]]
- [[specs/conteudo-institucional-v4|Regulamento e Sobre da versão 4]]
- [[specs/telemetria-v4|Telemetria da versão 4]]
- [[specs/financeiro-da-temporada|Gestão financeira da temporada]]
- [[specs/gestao-administrativa-de-apostas|Gestão administrativa de apostas]]

Novas funcionalidades devem ganhar uma spec focada em `docs/specs/`. A
[[03_spec|spec consolidada]] continua como referência de compatibilidade até a
migração gradual de cada módulo.

## Decisões arquiteturais

- [[adr/0002-limites-de-camadas|ADR-0002 — Limites entre UI, serviços e banco]]
- [[adr/0003-nextjs-fastapi-e-compatibilidade-de-dados|ADR-0003 — Next.js, FastAPI e compatibilidade de dados]]

## Governança

- Todo documento novo usa [[templates/spec-template|o template]].
- Frontmatter, callout de status, changelog e relacionados são obrigatórios.
- `app_version.py::APP_VERSION` define a versão do produto exibida em Sobre;
  `versao` no frontmatter controla somente a versão do respectivo documento.
- `AGENTS.md` resume as regras para agentes, mas `docs/` é canônico.
- Código e testes são a fonte executável; specs ancoram intenção e aceite.

## Changelog

- `1.27` — 2026-11-23 — Telemetria passa a apresentar o traçado animado e o resumo visual do próximo circuito.

- `1.26` — 2026-09-20 — Adicionada a spec focada da gestão e edição de cores de equipes.

- `1.25` — 2026-09-20 — Promoção para produção agendada; validações de homologação e estratégia de rollback reconciliadas.
- `1.24` — 2026-09-20 — Cache FastAPI consolidado como autoridade única, com agrupamento de misses concorrentes por chave.
- `1.23` — 2026-09-19 — Runtime anterior removido e versão 4.0.0 consolidada.

- `1.22` — 2026-09-19 — Registrado o build limpo e a revisão de qualidade da V4.

- `1.21` — 2026-09-19 — Fase 9 concluída após aprovação de segurança, carga com 25 VUs e validação responsiva/acessível.

- `1.20` — 2026-09-19 — Segurança V4 endurecida e gate da Fase 9 recalibrado para 25 usuários simultâneos.

- `1.19` — 2026-09-16 — Estado da Fase 9 reconciliado com o primeiro gate de carga e a mitigação por cache da Classificação.
- `1.18` — 2026-09-13 — Gestão administrativa de apostas V4 concluída com visões por prova/usuário, lembretes, geração automática e relatório anual.
- `1.17` — 2026-09-13 — Formulário V4 passa a oferecer geração assistida `Sem ideias`, preservando o fluxo e as regras da V3.5.
- `1.16` — 2026-09-13 — Detalhamento de apostas passa a expor contribuição por piloto e histórico compara as duas temporadas mais recentes.
- `1.15` — 2026-09-13 — Telemetria V4 fecha o Painel do Participante com gráfico combinado e abas de apostas, histórico e conta.
- `1.14` — 2026-09-13 — Telemetria passa a informar o uso do benefício de aposta automática e a penalização vigente.
- `1.13` — 2026-09-13 — Gestão e acompanhamento das apostas de Campeonato implantados na V4.
- `1.12` — 2026-09-12 — Pendências funcionais de equipes e resultados encerradas; migração segue para validação não funcional.
- `1.11` — 2026-09-12 — Adicionada a spec da gestão financeira da temporada.
- `1.10` — 2026-09-12 — Fase 8 marcada como concluída após confirmação operacional do fluxo Excel.
- `1.9` — 2026-09-12 — Adicionado status consolidado da migração V4 e gate operacional do restore Excel.
- `1.8` — 2026-09-08 — Adicionada a spec da Telemetria V4 ao mapa canônico.
- `1.7` — 2026-09-06 — Aprovada a arquitetura V4 e registrada a primeira fonte de backup V3.5.0.
- `1.6` — 2026-09-06 — Adicionados inventário, spec e ADR proposto da migração 4.0.
- `1.5` — 2026-08-16 — Adicionada a spec de temporada global ao índice.
- `1.4` — 2026-07-31 — Adicionados política SemVer e changelog próprio do produto.
- `1.3` — 2026-07-31 — Documentada a separação entre versão do produto e versão dos documentos.
- `1.2` — 2026-07-31 — Dez módulos operacionais e de suporte adicionados ao índice.
- `1.1` — 2026-07-31 — Oito domínios críticos adicionados ao índice de specs focadas.
- `1.0` — 2026-07-31 — Criado o mapa de conteúdo e a navegação por specs e ADRs.

## Relacionados

- [[sdd]]
- [[templates/spec-template|Template documental]]
- [[glossario]]
