import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def test_api_python_version_tracks_patch_updates_within_314():
    assert (ROOT / ".python-version").read_text(encoding="utf-8").strip() == "3.14"


def compact_source(path: Path) -> str:
    return "".join(path.read_text(encoding="utf-8").split())


def test_frontend_uses_next_app_router_typescript_and_standalone_output():
    package = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))
    config = (FRONTEND / "next.config.ts").read_text(encoding="utf-8")

    assert package["dependencies"]["next"]
    assert package["dependencies"]["react"]
    assert package["engines"]["node"] == "22.x"
    assert (FRONTEND / ".nvmrc").read_text(encoding="utf-8").strip() == "22"
    assert package["scripts"]["typecheck"] == "tsc --noEmit"
    assert (FRONTEND / "src/app/layout.tsx").is_file()
    assert (FRONTEND / "src/app/page.tsx").is_file()
    assert (FRONTEND / "src/app/login/page.tsx").is_file()
    assert 'output: "standalone"' in config


def test_digitalocean_build_ignores_generated_next_output_and_copies_standalone_assets():
    manifest = (ROOT / "bf1-v4.yaml").read_text(encoding="utf-8")
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")

    assert "frontend/.next/" in gitignore
    assert "mkdir -p .next/standalone/public .next/standalone/.next/static" in manifest
    assert "cp -R public/. .next/standalone/public/" in manifest
    assert "cp -R .next/static/. .next/standalone/.next/static/" in manifest


def test_apexcharts_is_shared_responsive_and_has_text_alternative():
    package = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))
    chart = (FRONTEND / "src/components/accessible-chart.tsx").read_text(encoding="utf-8")

    assert package["dependencies"]["apexcharts"]
    assert package["dependencies"]["react-apexcharts"]
    assert 'dynamic(() => import("react-apexcharts")' in chart
    assert "responsive:" in chart
    assert 'role="img"' in chart
    assert "Ver dados do gráfico em tabela" in chart
    assert "<caption" in chart


def test_classification_position_chart_ranks_discard_adjusted_cumulative_points():
    view = compact_source(FRONTEND / "src/components/classification-view.tsx")

    assert "b.cumulative_points-a.cumulative_points" in view
    assert "positionsByRace.get(race.race_id)?.get(participant)" in view


def test_mobile_first_contract_has_360px_without_page_overflow():
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")

    assert "@media (max-width: 430px)" in css
    assert "min-width: 0" in css
    assert "overflow-x: auto" in css
    assert "prefers-reduced-motion" in css
    assert "44px" in css
    assert ".sidebar__footer .text-link { min-width: 44px; min-height: 44px" in css


def test_typed_client_is_generated_from_versioned_openapi_and_uses_secure_transport():
    package = json.loads((FRONTEND / "package.json").read_text(encoding="utf-8"))
    client = (FRONTEND / "src/lib/api/client.ts").read_text(encoding="utf-8")
    generated = (FRONTEND / "src/lib/api/schema.d.ts").read_text(encoding="utf-8")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))

    assert package["scripts"]["generate:api"]
    assert openapi["openapi"].startswith("3.")
    assert openapi["info"]["version"] == "4.0.0"
    assert "This file was auto-generated" in generated
    assert 'credentials: "include"' in client
    assert '"x-csrf-token"' not in client.lower() or "X-CSRF-Token" in client
    assert "localStorage" not in client


def test_v4_python_runtime_has_no_legacy_ui_or_plotly_dependencies():
    requirements = (ROOT / "requirements-api.txt").read_text(encoding="utf-8").lower()
    transitional = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()

    assert "fastapi" in requirements
    assert "uvicorn" in requirements
    assert "streamlit" not in requirements
    assert "streamlit-calendar" not in requirements
    assert "plotly" not in requirements
    assert "requirements-api.txt" in transitional


def test_championship_administration_tracks_bets_and_official_result():
    page = FRONTEND / "src/app/admin/campeonato/page.tsx"
    view = (FRONTEND / "src/components/championship-admin-view.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    assert page.is_file()
    assert "/api/v1/championship/admin?season=" in view
    assert "/api/v1/championship/result?season=" in view
    assert "completion_percent" in view
    assert "Ainda não apostaram" in view
    assert "Histórico completo de alterações" in view
    assert 'label:"Apostasdocampeonato",href:"/admin/campeonato"' in shell


def test_login_is_invite_only_and_calendar_contract_is_preserved():
    login = (FRONTEND / "src/app/login/page.tsx").read_text(encoding="utf-8")
    login_form = (FRONTEND / "src/components/login-form.tsx").read_text(encoding="utf-8")
    readme = (FRONTEND / "README.md").read_text(encoding="utf-8")

    assert "Não existe cadastro público" in login
    assert "Streamlit" not in readme
    assert "Next.js" in readme
    assert "fuso" in readme
    assert "/api/v1/auth/password-reset" in login_form
    assert "/api/v1/auth/password-reset/confirm" in login_form


def test_v4_uses_official_identity_telemetry_name_and_accessible_team_palette():
    layout = (FRONTEND / "src/app/layout.tsx").read_text(encoding="utf-8")
    brand = (FRONTEND / "src/components/brand-mark.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    dashboard = (FRONTEND / "src/components/dashboard-overview.tsx").read_text(encoding="utf-8")
    palette = (FRONTEND / "src/lib/team-colors.ts").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")
    spec = (ROOT / "docs/specs/migracao-v4-nextjs-fastapi.md").read_text(encoding="utf-8")

    assert (FRONTEND / "public/bf1-icon.png").is_file()
    assert (FRONTEND / "src/app/icon.png").is_file()
    assert 'src="/bf1-icon.png"' in brand
    assert 'icons: { icon: "/bf1-icon.png"' in layout
    assert 'label:"Telemetria",href:"/"' in shell
    assert "Participante” é apresentado como **Telemetria**" in spec

    assert "--red: #e10600" in css
    assert "--success: #00e073" in css
    assert "#dfff3f" not in css.lower()
    assert "getTeamMarkerBackground" in palette

    expected_colors = {
        "#DC0000", "#FF8700", "#0A1B40", "#00A39A", "#005F41",
        "#005BA9", "#FF80BD", "#1868DB", "#6C98FF", "#01C00E",
        "#9C9FA2", "#EB0A1E",
    }
    assert expected_colors.issubset(set(palette.split('"')))


def test_regulation_and_about_pages_preserve_institutional_contract():
    regulation = (FRONTEND / "src/app/regulamento/page.tsx").read_text(encoding="utf-8")
    about = (FRONTEND / "src/app/sobre/page.tsx").read_text(encoding="utf-8")
    tenor = (FRONTEND / "src/components/tenor-embed.tsx").read_text(encoding="utf-8")
    about_version = (FRONTEND / "src/components/about-version.tsx").read_text(encoding="utf-8")
    spec = (ROOT / "docs/specs/conteudo-institucional-v4.md").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")

    for marker in ("Regulamento BF1-2026", "Inscrições", "Ausências e penalizações", "Regra de descarte", "Critérios de desempate", "Pagamento e premiação"):
        assert marker in regulation
    assert "14649753" in tenor
    assert "sandbox=" in tenor
    assert 'loading="lazy"' in tenor
    assert "iframe" in tenor
    assert "Next.js, TypeScript e ApexCharts" in about
    assert '"/api/v1/content/about"' in about_version
    assert "Versão V4" in about_version
    assert "sem overflow horizontal" in spec
    assert ".tenor-frame iframe" in css
    assert ".about-grid" in css


def test_calendar_uses_canonical_circuit_ids_and_vetted_track_sources():
    calendar = (FRONTEND / "src/components/calendar-view.tsx").read_text(encoding="utf-8")
    assets = (FRONTEND / "src/lib/track-assets.ts").read_text(encoding="utf-8")
    page = (FRONTEND / "src/app/calendario/page.tsx").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")

    assert '"/api/v1/calendar?season=" + season' in calendar
    assert "useSeason" in calendar
    assert "race-card--past" in calendar
    assert 'alt={"Desenho da pista de " + race.name}' in calendar
    assert "f1laps/f1-track-vectors" not in calendar
    assert "julesr0y/f1-circuits-svg" not in calendar
    assert "julesr0y/f1-circuits-svg" in assets
    assert "albert_park" in assets
    assert "red_bull_ring" in assets
    assert (FRONTEND / "public/tracks/albert_park.svg").is_file()
    assert (FRONTEND / "public/tracks/baku-1.svg").is_file()
    assert "race-grid" in css
    assert "calendar-view" in page
    attribution = FRONTEND / "public/tracks/ATTRIBUTION.md"
    assert attribution.is_file()
    assert "Creative Commons Attribution 4.0" in attribution.read_text(encoding="utf-8")


def test_telemetry_has_no_demonstrative_data_and_uses_authenticated_api():
    dashboard = (FRONTEND / "src/components/dashboard-overview.tsx").read_text(encoding="utf-8")
    chart = (FRONTEND / "src/components/accessible-chart.tsx").read_text(encoding="utf-8")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))

    assert '"/api/v1/telemetry?season=" + season' in dashboard
    assert "useSeason" in dashboard
    assert "data.metrics.current_position" in dashboard
    assert "data.metrics.bets_submitted" in dashboard
    assert "data.automatic_bet.benefit_available" in dashboard
    assert "Benefício já utilizado" in dashboard
    assert "regra vigente" in dashboard
    assert "TRACK_ASSETS[nextRace.circuit_id]" in dashboard
    assert "data.evolution" in dashboard
    assert "data.ranking" in dashboard
    assert "nextRace.weather?.available" in dashboard
    assert "Previsão para a largada" in dashboard
    assert (FRONTEND / "public/weather/meteocons/rain.svg").is_file()
    assert (FRONTEND / "public/weather/meteocons/LICENSE").is_file()
    assert "Ana Martins" not in dashboard
    assert "GP do Azerbaijão" not in dashboard
    assert "const points =" not in chart
    assert 'type: "column"' in chart
    assert 'type: "line"' in chart
    assert "reversed: true" in chart
    assert "Evolução da posição e pontuação" in chart
    assert "/api/v1/telemetry" in openapi["paths"]


def test_telemetry_circuit_showcase_animates_track_and_exposes_summary_fallback():
    dashboard = (FRONTEND / "src/components/dashboard-overview.tsx").read_text(encoding="utf-8")
    showcase = (FRONTEND / "src/components/animated-circuit-showcase.tsx").read_text(encoding="utf-8")
    facts = (FRONTEND / "src/lib/circuit-facts.ts").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")
    spec = (ROOT / "docs/specs/telemetria-v4.md").read_text(encoding="utf-8")

    assert "AnimatedCircuitShowcase" in dashboard
    assert "fetch(source" in showcase
    assert "pathLength=\"1\"" in showcase
    assert "circuit-map__track" in showcase
    assert "Resumo do circuito" in showcase
    assert "Resumo da próxima prova" in showcase
    assert "circuitFacts" in showcase
    assert "circuit_facts" in dashboard
    assert "last_winner" in showcase
    assert "circuitFacts?.last_fastest_lap" in showcase
    assert "last_fastest_lap_year" in showcase
    assert "Volta mais rápida de" in showcase
    assert "facts.fastestLap" not in showcase
    assert "fastestLap" not in facts
    assert "Último vencedor" in showcase
    assert "JOLPICA_BASE_URL" in (ROOT / "services/circuit_winner_service.py").read_text(encoding="utf-8")
    assert 'stroke="currentColor"' in showcase
    assert "circuit-map__marker" in showcase
    assert 'stroke="#fff"' in showcase
    assert "grid-template-columns: minmax(0, 1fr) minmax(0, 1fr)" in css
    assert "width: 100%; height: 100%; min-height: 0" in css
    assert "viewBox={track.viewBox}" in showcase
    assert 'strokeWidth="5.5"' in showcase
    assert 'strokeWidth="8"' in showcase
    assert "circuit-map__base" not in showcase
    assert ".circuit-showcase__frame--track { display: none; }" in css
    assert "marcador branco percorre o traçado continuamente" in spec
    assert "prefers-reduced-motion: reduce" in showcase
    assert "CIRCUIT_FACTS" in facts
    assert "circuit-flow" in css
    assert "prefers-reduced-motion" in css
    assert "Dada próxima prova com circuito e vetor disponíveis" in spec
    assert "não mostra valores demonstrativos" in spec


def test_telemetry_closes_v35_participant_panel_tabs():
    dashboard = (FRONTEND / "src/components/dashboard-overview.tsx").read_text(encoding="utf-8")
    tabs = (FRONTEND / "src/components/participant-tabs.tsx").read_text(encoding="utf-8")
    bets = (FRONTEND / "src/components/personal-bets-view.tsx").read_text(encoding="utf-8")
    history = (FRONTEND / "src/components/personal-history-view.tsx").read_text(encoding="utf-8")
    account = (FRONTEND / "src/components/account-view.tsx").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")

    assert "<ParticipantTabs />" in dashboard
    for route in ("/telemetria/apostas", "/telemetria/historico", "/telemetria/minha-conta"):
        assert route in tabs
    assert "/api/v1/telemetry/bets?season=" in bets
    assert "Regra de descarte ativa" in bets
    assert "points_contribution" in bets
    assert ">Contribuição</th>" in bets
    assert "/api/v1/telemetry/history" in history
    assert "categories: drivers" in history
    assert "Últimas duas temporadas" in history
    assert 'className="metric-help"' in history and ">?</button>" in history
    assert "/api/v1/auth/account/email" in account
    assert "/api/v1/auth/account/password" in account
    assert ".track-art::before" not in css
    assert (FRONTEND / "src/app/telemetria/apostas/page.tsx").is_file()
    assert (FRONTEND / "src/app/telemetria/historico/page.tsx").is_file()
    assert (FRONTEND / "src/app/telemetria/minha-conta/page.tsx").is_file()


def test_race_management_refreshes_and_selects_api_circuits():
    source = (FRONTEND / "src/components/admin-catalog-view.tsx").read_text()
    assert '"/api/v1/admin/circuits"' in source
    assert '"Atualizar circuitos"' in source
    assert '<select value={value("circuit_id")}' in source
    assert "circuitLabel(circuit)" in source


def test_v4_has_explicit_team_management_and_processed_results_journey():
    catalog = (FRONTEND / "src/components/admin-catalog-view.tsx").read_text(encoding="utf-8")
    results = (FRONTEND / "src/components/results-admin-view.tsx").read_text(encoding="utf-8")
    shell = (FRONTEND / "src/components/app-shell.tsx").read_text(encoding="utf-8")
    assert '"teams", "Equipes"' in catalog
    assert '"/api/v1/admin/teams"' in catalog
    assert "primary_color" in catalog and "secondary_color" in catalog
    assert "function TeamColorField" in catalog
    assert 'className="team-color-picker"' in catalog
    assert 'className="team-color-code"' in catalog
    assert "team-color-current" in catalog
    assert "value={value(\"primary_color\")" in catalog
    assert "disabled={!value(\"secondary_color\")}" in catalog
    assert '"/api/v1/admin/results?season="' not in results  # template literal keeps the selected season explicit
    assert "/api/v1/admin/results?season=${season}" in results
    assert "Salvar e processar resultado" in results
    assert "Atualizar e recalcular" in results
    assert 'href: "/admin/resultados"' in shell
    assert (FRONTEND / "src/app/admin/resultados/page.tsx").is_file()


def test_phase6_classification_uses_canonical_api_and_formula_columns():
    view = (FRONTEND / "src/components/classification-view.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))

    assert 'href:"/classificacao"' in shell
    assert "/api/v1/classification?season=${season}" in view
    assert "classification/image?season=${season}&race_id=${raceId}" in view
    assert "Evolução da pontuação acumulada" in view
    assert "Posição ao longo do campeonato" in view
    for field in ("total", "champion_bonus", "vice_bonus", "team_bonus", "discard", "valid_total", "difference"):
        assert f"entry.{field}" in view
    assert "/api/v1/classification" in openapi["paths"]
    assert "/api/v1/classification/image" in openapi["paths"]
    assert "Baixar classificação em PNG" in view


def test_phase6_bets_analysis_is_real_scoped_and_accessible():
    view = (FRONTEND / "src/components/bets-analysis-view.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    assert 'href:"/analises"' in shell
    assert "/api/v1/analysis/bets?${query}" in view
    assert "participant_id" in view
    assert 'role="img"' in view
    assert "<caption" in view
    assert "getOptionalTeamMarkerBackground" in view


def test_phase6_hall_of_fame_has_real_history_chart_and_empty_state():
    view = (FRONTEND / "src/components/hall-of-fame-view.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    assert 'href:"/hall-da-fama"' in shell
    assert 'apiRequest<HallOfFame>("/api/v1/hall-of-fame")' in view
    assert 'stacked: true' in view
    assert "Temporadas realizadas" in view
    assert "Participantes históricos" in view
    assert 'role="img"' in view
    assert "Nenhuma classificação histórica registrada" in view
    assert "/api/v1/hall-of-fame" in openapi["paths"]


def test_phase6_logs_use_server_scope_pagination_and_master_access():
    view = (FRONTEND / "src/components/logs-view.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    assert 'href:"/logs"' in shell
    assert 'apiRequest<User>("/api/v1/auth/me")' in view
    assert "/api/v1/logs/bets?" in view
    assert "/api/v1/calendar/participants?season=" in view
    assert "/api/v1/logs/access?" in view
    assert "scope" in view
    assert "pagination.total_pages" in view
    assert 'user?.perfil === "master"' in view
    assert "/api/v1/logs/bets" in openapi["paths"]
    assert "/api/v1/logs/access" in openapi["paths"]


def test_phase6_f1_dashboard_uses_v3_provider_contract_and_accessible_apexcharts():
    view = (FRONTEND / "src/components/f1-dashboard-view.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    service = (ROOT / "services/f1_dashboard_service.py").read_text(encoding="utf-8")
    assert 'href:"/dashboard-f1"' in shell
    assert "/api/v1/f1-dashboard?season=" in view
    assert 'dynamic(() => import("react-apexcharts")' in view
    assert 'role="img"' in view
    assert "Ver dados do gráfico em tabela" in view
    assert "get_driver_standings" in service
    assert "get_pit_stop_data" in service
    assert "/api/v1/f1-dashboard" in openapi["paths"]


def test_phase6_championship_preserves_deadline_and_role_boundaries():
    view = (FRONTEND / "src/components/championship-view.tsx").read_text(encoding="utf-8")
    shell = compact_source(FRONTEND / "src/components/app-shell.tsx")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    assert 'href:"/campeonato"' in shell
    assert "/api/v1/championship?season=" in view
    assert "/api/v1/championship/bet?season=" in view
    assert "deadline_message" in view
    assert "disabled={!data.can_bet" in view
    assert "official_result" in view
    assert "/api/v1/championship" in openapi["paths"]
    assert "/api/v1/championship/bet" in openapi["paths"]
    assert "/api/v1/championship/result" in openapi["paths"]


def test_race_bet_form_and_collapsible_navigation_are_connected():
    form = (FRONTEND / "src/components/race-bet-form.tsx").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")
    shell = (FRONTEND / "src/components/app-shell.tsx").read_text(encoding="utf-8")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    assert "/api/v1/race-bets" in form
    assert "eleventh_driver" in form
    assert "max_chips_per_driver" in form
    assert "bet-allocation--invalid" in form
    assert "totalOverLimit" in form
    assert 'aria-invalid={overLimit}' in form
    assert "eleventhConflicts" in form
    assert "O piloto do 11º não pode estar entre os apostados." in form
    assert "resolveDriverName" in form
    assert "Digite o nome ou sobrenome" in form
    assert "function DriverSelector" in form
    assert 'aria-expanded={isOpen}' in form
    assert 'role="listbox"' in form
    assert "Pilotos disponíveis" in form
    assert '{ driver: "", chips: 1 }' in form
    assert ".driver-selector__options" in css
    assert "background: #1e232b" in css
    assert 'data.drivers.filter((item) => !otherDrivers.has(item.name))' in form
    assert 'data?.drivers.filter((driver) => !used.has(driver.name))' in form
    assert "teamsValid" in form
    assert 'className={!teamsValid ? "rule-error" : ""}' in form
    assert "Pilotos repetidos" in form
    assert "/api/v1/race-bets/generate?season=" in form
    assert '"Sem ideias"' in form
    assert 'aria-expanded={isExpanded}' in shell
    assert 'aria-current={active ? "page" : undefined}' in shell
    assert "/api/v1/race-bets" in openapi["paths"]
    assert "/api/v1/race-bets/generate" in openapi["paths"]


def test_admin_bet_management_preserves_v35_views_and_adds_reports():
    view = (FRONTEND / "src/components/bets-admin-view.tsx").read_text(encoding="utf-8")
    shell = (FRONTEND / "src/components/app-shell.tsx").read_text(encoding="utf-8")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    assert 'label: "Gestão de apostas"' in shell
    assert 'href: "/admin/apostas"' in shell
    for label in ("Por prova", "Por usuário", "Relatórios"):
        assert label in view
    assert "/api/v1/admin/bets?season=" in view
    assert "/api/v1/admin/bets/${kind}" in view
    assert "Enviar lembrete em CCO" in view
    assert "Enviar lembrete individual" in view
    assert "Gerar aposta automática" in view
    assert "automatic_races" in view and "manual_races" in view and "missing_races" in view
    for path in ("/api/v1/admin/bets", "/api/v1/admin/bets/generate", "/api/v1/admin/bets/reminder"):
        assert path in openapi["paths"]


def test_phase7_admin_contract_is_explicitly_versioned_and_server_authorized():
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    service = (ROOT / "services/admin_v4_service.py").read_text(encoding="utf-8")
    routes = (ROOT / "api/routes/admin.py").read_text(encoding="utf-8")
    for path in ("/api/v1/admin/users", "/api/v1/admin/users/{user_id}", "/api/v1/admin/drivers", "/api/v1/admin/races", "/api/v1/admin/races/{race_id}/result"):
        assert path in openapi["paths"]
    assert "authorize_context" in service
    assert 'frozenset({"master"})' in service
    assert "positions: dict[str, Any]" in routes


def test_result_retirements_are_compact_and_use_team_markers():
    view = (FRONTEND / "src/components/results-admin-view.tsx").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")
    assert "getOptionalTeamMarkerBackground(driver.team)" in view
    assert 'className="result-team-marker"' in view
    assert ".result-team-marker" in css
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in css


def test_hall_of_fame_admin_allows_editing_existing_records():
    view = (FRONTEND / "src/components/hall-admin-view.tsx").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")
    openapi = json.loads((ROOT / "api/openapi-v1.json").read_text(encoding="utf-8"))
    assert "startEdit" in view
    assert "editingId" in view
    assert 'method: "PUT"' in view
    assert "Editar" in view
    assert "Cancelar" in view
    assert ".hall-admin-actions" in css
    assert "/api/v1/admin/hall-of-fame/{record_id}" in openapi["paths"]


def test_financial_admin_recalculates_summary_on_toggle_and_validates_fee():
    view = (FRONTEND / "src/components/financial-admin-view.tsx").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")
    assert "recalculate" in view
    assert "updateDerived" in view
    assert "feeValid" in view
    assert "Informe uma taxa válida" in view
    assert "admin-season--error" in css
    assert 'disabled={busy || !/^\\d{4}$/.test(season) || !feeValid}' in view


def test_rules_admin_has_v35_editor_positions_recalculation_and_telemetry_summary():
    rules = (FRONTEND / "src/components/rules-admin-view.tsx").read_text(encoding="utf-8")
    telemetry = (FRONTEND / "src/components/dashboard-overview.tsx").read_text(encoding="utf-8")
    css = (FRONTEND / "src/app/globals.css").read_text(encoding="utf-8")
    for label in ("Regras por temporada", "Criar/Editar regras", "Pontuação por posição"):
        assert label in rules
    for field in ("bonus_vencedor", "bonus_podio_completo", "pontos_sprint_pole", "penalidade_auto_percent"):
        assert field in rules
    assert "/api/v1/admin/rules/position-points" in rules
    assert "/api/v1/admin/rules/recalculate" in rules
    assert "Recalcular pontuação da temporada" in rules
    assert "Regras Vigentes" in telemetry
    assert "current_rules.position_points" in telemetry
    assert ".rules-position-toolbar { grid-template-columns: repeat(3, minmax(0, 1fr))" in css
    assert ".rules-position-toolbar input, .rules-position-toolbar select { width: 100%; min-width: 0; max-width: 100%; }" in css


def test_master_can_edit_users_drivers_and_races_in_v4_catalog():
    view = (FRONTEND / "src/components/admin-catalog-view.tsx").read_text(encoding="utf-8")
    service = (ROOT / "services/admin_v4_service.py").read_text(encoding="utf-8")
    assert "editingId" in view
    assert 'method: "PATCH"' in view
    assert 'method: editingId === null ? "POST" : "PUT"' in view
    assert "A edição é exclusiva do usuário Master." in view
    assert 'frozenset({"master"}) if driver_id is not None' in service
    assert 'frozenset({"master"}) if race_id is not None' in service
