---
tipo: spec
area: equipes
status: implementado
versao: 1.0
atualizado: 2026-09-20
relacionados:
  - "[[specs/controle-de-acesso]]"
  - "[[specs/calendario-provas-e-pilotos]]"
  - "[[specs/migracao-v4-nextjs-fastapi]]"
tags: [spec, "area/equipes", "status/implementado"]
aliases: ["Gestão de equipes"]
---

# Gestão de equipes

> [!info] Status
> **implementado** · área: `equipes` · atualizado em 2026-09-20 · relacionados: [[specs/controle-de-acesso]], [[specs/calendario-provas-e-pilotos]], [[specs/migracao-v4-nextjs-fastapi]]

## Problema

O Master precisa cadastrar e editar equipes, conferindo de forma inequívoca as
cores atuais e as novas cores escolhidas antes de salvar.

## Usuários

- Master: cadastra e edita equipes.
- Administrador: consulta equipes sem permissão de escrita.

## Jornada

1. O Master seleciona uma equipe existente.
2. O formulário carrega nome, cores e status atuais.
3. A escolha visual e o código hexadecimal permanecem sincronizados.
4. O Master salva e a lista passa a refletir a nova paleta.

## Dados

- `primary_color`: cor hexadecimal obrigatória no formato `#RRGGBB`.
- `secondary_color`: cor hexadecimal opcional no mesmo formato.

## Regras

1. A amostra visual e o valor hexadecimal representam o mesmo estado.
2. Ao editar, as cores persistidas são exibidas antes de qualquer alteração.
3. Alterar pelo seletor atualiza imediatamente o hexadecimal e a amostra.
4. Alterar o hexadecimal válido atualiza imediatamente o seletor e a amostra.
5. A ausência de cor secundária é explícita e não substitui o valor por uma cor silenciosa.

## Interface, serviços e dados

- Tela: Administração → Cadastros → Equipes.
- Componente: `frontend/src/components/admin-catalog-view.tsx`.
- API: `GET/POST/PUT /api/v1/admin/teams`.
- Persistência: tabela `equipes`.

## Critérios de aceite

1. Dada uma equipe existente, quando o Master clicar em Editar, então as duas cores atuais aparecem como amostra e hexadecimal.
2. Dada uma nova seleção de cor, quando o seletor mudar, então a amostra e o hexadecimal mudam imediatamente.
3. Dado um hexadecimal válido digitado, quando o valor mudar, então o seletor representa a mesma cor.
4. Dada equipe sem cor secundária, quando o formulário abrir, então “Sem cor secundária” fica marcado e o controle secundário fica desabilitado.
5. Dado perfil sem escrita, quando consultar equipes, então o formulário de edição permanece indisponível.

## Verificação

- Critérios 1–4 — contrato estático em `tests/test_v4_frontend_foundation.py` e build TypeScript.
- Critério 5 — testes de autorização existentes em `tests/test_teams_v4.py`.

## Pendências

- Nenhuma pendência conhecida.

## Fora de escopo

- Sugestão automática de paleta e verificação algorítmica de contraste.

## Changelog

- `1.0` — 2026-09-20 — Contrato do editor sincronizado de cores de equipe.

## Relacionados

- [[specs/controle-de-acesso]]
- [[specs/calendario-provas-e-pilotos]]
- [[specs/migracao-v4-nextjs-fastapi]]
