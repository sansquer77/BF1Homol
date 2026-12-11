---
tipo: spec
area: calendario
status: implementado
versao: 1.11
atualizado: 2026-11-23
relacionados: ["[[02_regras_de_negocio]]", "[[specs/deadline-de-apostas]]", "[[specs/resultados-de-provas]]"]
tags: [spec, "area/calendario", "status/implementado"]
aliases: ["Calendário, provas e pilotos"]
---

# Calendário, provas e pilotos

> [!info] Status
> **implementado** · área: `calendario` · atualizado em 2026-09-28 · relacionados: [[02_regras_de_negocio]], [[specs/deadline-de-apostas]], [[specs/resultados-de-provas]]

## Problema

Manter o calendário da temporada e o cadastro de pilotos que alimentam apostas, deadlines e resultados.

## Usuários

- Administrador e Master: mantêm provas e pilotos.
- Participante e Inativo autorizado: consultam o calendário.

## Jornada

1. Um operador seleciona a temporada.
2. Cadastra pilotos ativos e provas com data, horário, ordem e tipo.
3. O sistema exibe o calendário ordenado e usa a próxima prova pendente nos fluxos dependentes.

## Dados

- `pilotos`: nome, equipe, número e indicador de atividade.
- `equipes`: catálogo V4 complementar com nome, até duas cores e status; o nome
  continua materializado em `pilotos.equipe` para compatibilidade V3.x.
- `provas`: temporada, nome, `circuit_id` canônico, data, horário, ordem, tipo Normal/Sprint e situação do resultado.
- `circuitos_f1.track_svg`: SVG validado da pista, opcional e obtido da fonte licenciada durante a atualização administrativa do catálogo.
- Datas operacionais: interpretadas em `America/Sao_Paulo`.

## Regras

1. Apenas Administrador e Master executam `piloto.write` e `prova.write`.
2. Provas são ordenadas pela sequência/data válida da temporada; entradas inválidas não podem quebrar a consulta.
3. O tipo da prova deve ser Normal ou Sprint e determina regras de pontuação e composição.
4. Piloto inativo deixa de ser opção para novas apostas sem apagar histórico.
5. A data/hora da prova é a referência do deadline em `America/Sao_Paulo`.
6. A tela de resultado manual abre na prova atual já alcançada pelo calendário e ainda sem resultado; se não houver, usa fallback explícito.
7. Escritas invalidam somente caches de calendário, prova ou piloto afetados.
8. O `circuit_id` usado pela V4 é o identificador canônico mantido pela rotina de atualização de circuitos do V3 (`circuitos_utils.atualizar_base_circuitos`) e associado pela Gestão de Provas; nunca é inferido do nome da corrida.
9. O desenho da pista é uma representação complementar versionada; data e horário continuam sendo os dados operacionais prioritários e permanecem visíveis mesmo quando não houver vetor compatível.
10. A Gestão de Provas atualiza a base por uma operação autenticada restrita a Administrador/Master, usando somente a API Jolpica/Ergast fixa do backend e as temporadas conhecidas, a selecionada, seu ano anterior e os anos de referência das três pistas substitutas; nessa mesma operação tenta persistir os SVGs ausentes.
11. O vínculo de circuito é escolhido da base canônica retornada pela API; valores legados desconhecidos permanecem legíveis até serem corrigidos.
12. A edição de piloto ou prova existente é exclusiva do Master; Admin pode
    consultar e mantém apenas as operações explicitamente autorizadas fora desse fluxo.
13. A gestão explícita de equipes é exclusiva do Master; Admin pode consultar o catálogo.
14. Criar ou editar equipe não remove histórico; renomear sincroniza
    `pilotos.equipe` na mesma transação e preserva os demais contratos legados.
15. Ao restaurar backup V3.x sem `equipes`, a migração idempotente recria o
    catálogo a partir dos nomes distintos presentes em `pilotos`.
16. A paleta autenticada de equipes abastece as marcações visuais da V4; se a
    consulta falhar, as cores padrão locais preservam a legibilidade.
17. Os vetores locais reconhecem os IDs canônicos `sepang`, `portimao` e `imola`,
    para que essas pistas possam ilustrar provas substitutas no calendário.
18. Ao atualizar os circuitos, o backend busca os SVGs ausentes no catálogo
    fixo de Jules Roy e os salva em `circuitos_f1.track_svg`; falha ao obter um
    desenho não invalida a atualização do restante do catálogo.
19. A API autenticada serve o SVG salvo por `circuit_id`, com cache de leitura
    invalidado quando um vetor é persistido; a navegação não consulta a fonte
    externa e mantém o arquivo estático como fallback.
20. Na primeira atualização, o backend tenta preencher também os circuitos já
    cadastrados sem SVG; falhas individuais permanecem sem desenho e podem ser
    tentadas novamente na próxima atualização.
21. Ao buscar SVG, o backend traduz IDs canônicos do app para IDs do catálogo
    quando necessário (`albert_park`→`melbourne`, `villeneuve`→`montreal`,
    `red_bull_ring`→`spielberg`, `spa`→`spa-francorchamps`,
    `americas`→`austin`, `rodriguez`→`mexico-city`, `vegas`→`las-vegas` e
    `losail`→`lusail`), preservando o `circuit_id` do app no banco.
22. O mesmo fluxo de atualização persiste no catálogo os fatos estáveis dos
    circuitos usados pela Telemetria; uma nova edição do calendário e cada uso
    de “Atualizar circuitos” reprocessam esses fatos e invalidam os caches de
    calendário, circuitos e Telemetria.

## Interface, serviços e dados

- Telas: Calendário (`/calendario` na V4); Administração → Provas, Pilotos e Equipes.
- Serviços: `services/admin_operations.py`, `api/routes/calendar.py`, calendário e seleção da prova padrão.
- Persistência: repositórios de provas/pilotos e suas tabelas.
- Vetores: SVGs locais em `frontend/public/tracks/`, com atribuição/licença em `ATTRIBUTION.md`.

## Critérios de aceite

1. Dado Administrador ou Master, quando cadastrar dados válidos, então prova ou piloto aparece na temporada selecionada.
2. Dado perfil sem permissão, quando invocar escrita direta, então o serviço nega a operação.
3. Dadas provas fora de ordem de cadastro, quando listar, então a ordem do calendário é estável e cronológica/configurada.
4. Dado piloto inativo, quando abrir nova aposta, então ele não aparece como opção, mas apostas antigas continuam legíveis.
5. Dada prova Sprint, quando consultada, então seu tipo permanece disponível aos cálculos dependentes.
6. Dadas provas passadas sem resultado, quando abrir Atualizar Resultado Manualmente, então a prova atual pendente é pré-selecionada.
7. Dada data inválida legada, quando listar o calendário, então a tela continua funcional e evidencia dado tratável.
8. Dada prova com `circuit_id` conhecido, quando abrir a V4, então o vetor correspondente, nome, data e horário são exibidos.
9. Dado `circuit_id` ausente ou sem vetor, quando abrir a V4, então data e horário continuam disponíveis e a tela usa estado alternativo acessível.
10. Dado o calendário em andamento, a próxima prova abre a lista e as etapas realizadas seguem ao final, sombreadas e com a rodada original preservada.
11. Dado Administrador ou Master na Gestão de Provas, quando atualizar circuitos, então a V4 consulta a fonte fixa Jolpica/Ergast, persiste os IDs canônicos e o combo passa a listar nome, localidade, país e identificador.
12. Dado um perfil sem permissão, quando consultar ou atualizar a base administrativa de circuitos, então a API responde com acesso negado sem executar a sincronização.
13. Dado Admin, quando chamar diretamente a edição de piloto ou prova, então a
    API nega; dado Master e dados válidos, a alteração aparece após recarregar.
14. Dado backup V3.x restaurado, quando as migrações executam, então cada equipe
    distinta dos pilotos fica disponível no catálogo sem alterar o schema legado.
15. Dado Master, quando renomear uma equipe, então o catálogo e todos os pilotos
    vinculados passam a usar o novo nome atomicamente.
16. Dada uma cor alterada pelo Master, quando a paleta autenticada for recarregada,
    então as marcações da equipe usam a nova cor sem alterar apostas históricas.
17. Dada prova com `circuit_id` `sepang`, `portimao` ou `imola`, quando abrir o
    calendário ou painel, então o desenho correspondente é exibido.
18. Dado um circuito novo na resposta Jolpica com vetor disponível, quando um
    Administrador ou Master atualizar a base, então o SVG validado fica salvo na
    coluna `track_svg` sem impedir a atualização dos dados do circuito.
19. Dado um usuário autenticado e um circuito com vetor salvo, quando o
    calendário ou painel solicitar o desenho, então a API serve o SVG salvo;
    se não houver registro, a UI usa o arquivo local conhecido ou estado alternativo.
20. Dada a primeira atualização em uma base com circuitos antigos sem SVG,
    quando a rotina concluir, então ela persiste os desenhos disponíveis para
    todos os circuitos retornados pela fonte e deixa ausências recuperáveis.
21. Dado um circuito cujo ID canônico do app difere do catálogo SVG, quando a
    atualização ocorrer, então o backend busca pelo ID correspondente no catálogo
    e persiste o vetor na linha identificada pelo ID canônico do app.
22. Dado um circuito com fatos catalogados, quando “Atualizar circuitos” for
    usado após uma alteração de calendário, então os fatos persistidos ficam
    disponíveis à Telemetria sem edição manual adicional.

## Verificação

- Critérios 1, 2, 3, 5–7 — testes: `tests/test_access_matrix.py`, `tests/test_apostas_dataframe_contract.py` e `tests/test_result_default_race.py`.
- Listagens administrativas de pilotos e provas com linhas nomeadas do psycopg 3 — `tests/test_admin_v4_dict_rows.py`.
- Critérios 8–9 — testes: `tests/test_v4_api_security.py` e `tests/test_v4_frontend_foundation.py`.
- Critérios 11–12 — testes: `tests/test_admin_v4_circuits.py` e `tests/test_v4_frontend_foundation.py`.
- Critérios 14–16 — testes: `tests/test_teams_v4.py` e `tests/test_v4_frontend_foundation.py`.
- Critério 17 — verificação manual: associar cada ID a uma prova e conferir o
  desenho no calendário e no destaque da próxima prova.
- Critérios 18–19 — verificação manual: atualizar a base com circuito que possua
  vetor, conferir a coluna `track_svg` e abrir a URL da API autenticada; confirmar
  também que uma falha na fonte não bloqueia o catálogo Jolpica.
- Critério 20 — verificação manual: fazer a primeira atualização com circuitos
  antigos já cadastrados, conferir preenchimento em lote limitado e confirmar
  que falhas externas deixam a coluna vazia para nova tentativa.
- Critério 21 — verificação manual: atualizar os circuitos sem SVG do backup e
  conferir que os oito IDs mapeados recebem o vetor sem alterar seus IDs no banco.
- Critério 22 — teste direcionado e verificação manual: atualizar um fato do
  catálogo, executar “Atualizar circuitos” e conferir o novo resumo na Telemetria.
- Critério 4 — verificação manual: inativar piloto com aposta histórica e comparar seletores novo/histórico.

## Pendências

- Nenhuma pendência conhecida.

## Fora de escopo

- Sincronização automática com calendário ou cadastro oficial externo da Fórmula 1.

## Plano de implementação

- [x] Autorizar e persistir provas e pilotos. Fecha: critérios 1, 2, 4 e 5.
- [x] Ordenar calendário e resolver prova padrão. Fecha: critérios 3, 6 e 7.
- [x] Expor calendário autenticado na API V4 e renderizar vetores locais por `circuit_id` canônico. Fecha: critérios 8 e 9.
- [x] Expor atualização/listagem administrativa e substituir o identificador livre por seletor canônico. Fecha: critérios 11 e 12.
- [x] Expor edição V4 de piloto e prova exclusivamente ao Master. Fecha: critério 13.
- [x] Implantar catálogo explícito e gestão Master de equipes. Fecha: critérios 14 e 15.
- [x] Adicionar desenhos locais para Sepang, Portimão e Imola no catálogo V4. Fecha: critério 17.
- [x] Persistir SVGs no PostgreSQL durante atualização do catálogo e servi-los pela API com fallback local. Fecha: critérios 18 e 19.
- [x] Backfill de SVGs ausentes em todos os circuitos existentes na primeira atualização. Fecha: critério 20.
- [x] Mapear os IDs canônicos do app aos IDs correspondentes no catálogo de SVGs. Fecha: critério 21.
- [x] Persistir fatos do catálogo junto com circuitos e invalidar a Telemetria após a atualização. Fecha: critério 22.

## Changelog

- `1.11` — 2026-11-23 — Fatos do circuito passam a ser persistidos e atualizados junto com o calendário e os vetores.
- `1.10` — 2026-09-28 — IDs canônicos Jolpica traduzidos para os IDs equivalentes do catálogo de SVGs.
- `1.9` — 2026-09-28 — A primeira atualização tenta preencher vetores ausentes em todos os circuitos já cadastrados.
- `1.8` — 2026-09-28 — Vetores ausentes passam a ser validados, persistidos em `circuitos_f1.track_svg` e servidos pela API autenticada.
- `1.7` — 2026-09-28 — Vetores de Sepang, Portimão e Imola associados aos IDs canônicos do calendário.
- `1.6` — 2026-09-12 — Gestão explícita de equipes adicionada sem romper `pilotos.equipe` ou backups V3.x.
- `1.5` — 2026-09-12 — Edição de pilotos e provas V4 especificada como exclusiva do Master.
- `1.4` — 2026-09-10 — Gestão de Provas V4 passou a atualizar a base Jolpica/Ergast e selecionar circuitos canônicos pela API.
- `1.3` — 2026-09-09 — Corrigida leitura das listagens administrativas V4 restauradas no PostgreSQL com `dict_row`.
- `1.2` — 2026-09-09 — Próxima prova priorizada e etapas realizadas movidas ao final com estado sombreado.
- `1.1` — 2026-09-08 — Calendário V4 autenticado com `circuit_id` canônico e vetores de pista versionados.
- `1.0` — 2026-07-31 — Especificação operacional inicial.

## Relacionados

- [[specs/deadline-de-apostas]]
- [[specs/resultados-de-provas]]
- [[specs/apostas-de-prova]]
