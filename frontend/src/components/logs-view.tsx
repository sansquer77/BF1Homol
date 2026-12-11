"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiRequest, type AccessLogs, type BettingLogs, type User } from "@/lib/api/client";
import { useSeason } from "@/lib/season-context";
import { useTimezone } from "@/lib/timezone-context";

type ParticipantOption = { id: number; name: string };
type LogTab = "bets" | "access";

const INITIAL_START = isoDay(-7);
const INITIAL_END = isoDay();

function isoDay(offset = 0) {
  const value = new Date();
  value.setDate(value.getDate() + offset);
  return value.toISOString().slice(0, 10);
}

const BET_KIND_OPTIONS: { value: string; label: string }[] = [
  { value: "", label: "Todos" },
  { value: "on_time", label: "No prazo" },
  { value: "late", label: "Fora do prazo" },
  { value: "automatic", label: "Automática" },
  { value: "no_ideas", label: "Sem Ideias" },
];

const STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: "", label: "Todos" },
  { value: "Registrada", label: "Registrada" },
  { value: "Não Registrada", label: "Não Registrada" },
];

export function LogsView() {
  const { season } = useSeason();
  const { formatDateTime } = useTimezone();
  const [user, setUser] = useState<User | null>(null);
  const [bets, setBets] = useState<BettingLogs | null>(null);
  const [access, setAccess] = useState<AccessLogs | null>(null);
  const [error, setError] = useState(false);
  const [activeTab, setActiveTab] = useState<LogTab>("bets");
  const [betPage, setBetPage] = useState(1);
  const [accessPage, setAccessPage] = useState(1);

  const [bettor, setBettor] = useState("");
  const [betKind, setBetKind] = useState("");
  const [eventDate, setEventDate] = useState("");
  const [logStatus, setLogStatus] = useState("");

  const [participants, setParticipants] = useState<ParticipantOption[]>([]);

  const [start, setStart] = useState(INITIAL_START);
  const [end, setEnd] = useState(INITIAL_END);
  const [userFilter, setUserFilter] = useState("");

  const isMaster = user?.perfil === "master";

  const loadBets = useCallback((page = 1) => {
    const query = new URLSearchParams({ season, page: String(page), page_size: "50" });
    if (bettor) query.set("bettor_id", bettor);
    if (betKind) query.set("bet_kind", betKind);
    if (eventDate) query.set("event_date", eventDate);
    if (logStatus) query.set("log_status", logStatus);
    setError(false);
    apiRequest<BettingLogs>(`/api/v1/logs/bets?${query}`).then(setBets).catch(() => setError(true));
  }, [bettor, betKind, eventDate, logStatus, season]);

  const loadAccess = useCallback((page = 1) => {
    const query = new URLSearchParams({ start, end, page: String(page), page_size: "50" });
    if (userFilter.trim()) query.set("user_contains", userFilter.trim());
    setError(false);
    apiRequest<AccessLogs>(`/api/v1/logs/access?${query}`).then(setAccess).catch(() => setError(true));
  }, [end, start, userFilter]);

  useEffect(() => {
    let active = true;
    setBets(null);
    setAccess(null);
    setBettor("");
    setBetKind("");
    setEventDate("");
    setLogStatus("");
    setBetPage(1);
    setAccessPage(1);
    setActiveTab("bets");
    Promise.all([
      apiRequest<User>("/api/v1/auth/me"),
      apiRequest<BettingLogs>(`/api/v1/logs/bets?season=${season}&page=1&page_size=50`),
      apiRequest<ParticipantOption[]>(`/api/v1/calendar/participants?season=${season}`),
    ])
      .then(([identity, betting, options]) => {
        if (active) {
          setUser(identity);
          setBets(betting);
          setParticipants(options);
        }
      })
      .catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [season]);

  useEffect(() => {
    if (activeTab !== "access" || !isMaster) return;
    let active = true;
    setAccess(null);
    apiRequest<AccessLogs>(`/api/v1/logs/access?start=${INITIAL_START}&end=${INITIAL_END}&page=1&page_size=50`)
      .then((value) => { if (active) setAccess(value); })
      .catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [activeTab, isMaster]);

  function applyBets(event: FormEvent) {
    event.preventDefault();
    setBetPage(1);
    loadBets(1);
  }

  function applyAccess(event: FormEvent) {
    event.preventDefault();
    setAccessPage(1);
    loadAccess(1);
  }

  function changeBetPage(page: number) {
    setBetPage(page);
    loadBets(page);
  }

  function changeAccessPage(page: number) {
    setAccessPage(page);
    loadAccess(page);
  }

  function statusClass(status: string | null | undefined): string {
    if (status === "Não Registrada") return "log-status log-status--warning";
    return "log-status";
  }

  function kindLabel(item: BettingLogs["items"][number]): string {
    if (item.automatica) return "Automática";
    if (item.origem_aposta === "sem_ideias") return "Sem Ideias";
    if (item.tipo_aposta === 1) return "Fora do prazo";
    return "No prazo";
  }

  function selectTab(tab: LogTab) {
    if (tab === "access" && !isMaster) return;
    setActiveTab(tab);
  }

  return (
    <div className="logs-view">
      <header className="institutional-hero">
        <div>
          <p className="eyebrow">Monitoramento</p>
          <h1>Logs e auditoria.</h1>
          <p>Histórico rastreável, filtrado no servidor e limitado ao seu nível de acesso.</p>
        </div>
      </header>
      {error ? <div className="calendar-state calendar-state--error" role="alert">Não foi possível carregar os logs.</div> : null}

      <nav className="log-tabs" aria-label="Abas de logs">
        <button
          type="button"
          className={activeTab === "bets" ? "log-tab log-tab--active" : "log-tab"}
          onClick={() => selectTab("bets")}
          aria-current={activeTab === "bets" ? "page" : undefined}
        >
          Apostas
        </button>
        {isMaster ? (
          <button
            type="button"
            className={activeTab === "access" ? "log-tab log-tab--active" : "log-tab"}
            onClick={() => selectTab("access")}
            aria-current={activeTab === "access" ? "page" : undefined}
          >
            Acessos
          </button>
        ) : null}
      </nav>

      {activeTab === "bets" ? (
        <section className="logs-section" aria-labelledby="bet-logs-title">
          <div className="panel__heading">
            <div>
              <p className="eyebrow">Apostas</p>
              <h2 id="bet-logs-title">Log de apostas</h2>
            </div>
            {bets ? <small>{bets.pagination.total} registros · {bets.scope === "individual" ? "Meu histórico" : "Visão consolidada"}</small> : null}
          </div>
          <form className="logs-filters" onSubmit={applyBets}>
            <label>
              Apostador
              <select value={bettor} onChange={(event) => setBettor(event.target.value)} disabled={bets?.scope === "individual"}>
                <option value="">Todos os participantes ativos</option>
                {participants.map((participant) => <option value={participant.id} key={participant.id}>{participant.name}</option>)}
              </select>
            </label>
            <label>
              Data da aposta
              <input type="date" value={eventDate} onChange={(event) => setEventDate(event.target.value)} />
            </label>
            <div className="logs-filter-pair">
              <label>
                Tipo
                <select value={betKind} onChange={(event) => setBetKind(event.target.value)}>
                  {BET_KIND_OPTIONS.map((option) => <option value={option.value} key={option.value}>{option.label}</option>)}
                </select>
              </label>
              <label>
                Status
                <select value={logStatus} onChange={(event) => setLogStatus(event.target.value)}>
                  {STATUS_OPTIONS.map((option) => <option value={option.value} key={option.value}>{option.label}</option>)}
                </select>
              </label>
            </div>
            <button className="primary-action logs-filter-submit" type="submit">Aplicar filtros</button>
          </form>
          {!bets ? (
            <div className="calendar-state" role="status">Carregando apostas…</div>
          ) : (
            <>
              <div className="table-scroll" tabIndex={0}>
                <table className="logs-table">
                  <caption className="sr-only">Registros do log de apostas</caption>
                  <thead>
                    <tr>
                      <th>Data</th>
                      <th>Apostador</th>
                      <th>Prova</th>
                      <th>Pilotos</th>
                      <th>11º</th>
                      <th>Tipo</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {bets.items.map((item) => (
                      <tr key={item.id}>
                        <td>{item.data ?? "—"}<small>{item.horario ?? ""}</small></td>
                        <td>{item.apostador ?? "—"}</td>
                        <td>{item.nome_prova ?? "—"}</td>
                        <td>{item.pilotos ?? "—"}<small>{item.aposta ?? ""}</small></td>
                        <td>{item.piloto_11 ?? "—"}</td>
                        <td>{kindLabel(item)}</td>
                        <td><span className={statusClass(item.status)}>{item.status ?? "Registrada"}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={betPage} pages={bets.pagination.total_pages} onChange={changeBetPage} />
            </>
          )}
        </section>
      ) : null}

      {activeTab === "access" && isMaster ? (
        <section className="logs-section" aria-labelledby="access-logs-title">
          <div className="panel__heading">
            <div>
              <p className="eyebrow">Segurança</p>
              <h2 id="access-logs-title">Log de acessos</h2>
            </div>
            <small>Exclusivo do Master</small>
          </div>
          <form className="logs-filters logs-filters--access" onSubmit={applyAccess}>
            <label>Início<input type="date" value={start} onChange={(event) => setStart(event.target.value)} /></label>
            <label>Fim<input type="date" value={end} onChange={(event) => setEnd(event.target.value)} /></label>
            <label>Usuário ou email<input value={userFilter} onChange={(event) => setUserFilter(event.target.value)} placeholder="Buscar" /></label>
            <button className="secondary-action" type="submit">Aplicar filtros</button>
          </form>
          {access ? (
            <>
              <div className="log-summary">
                <span><strong>{access.pagination.total}</strong>Total</span>
                <span><strong>{access.successes}</strong>Sucessos</span>
                <span><strong>{access.failures}</strong>Falhas</span>
              </div>
              <div className="table-scroll" tabIndex={0}>
                <table className="logs-table">
                  <caption className="sr-only">Registros do log de acessos</caption>
                  <thead>
                    <tr><th>Instante</th><th>Evento</th><th>Usuário</th><th>Perfil</th><th>Resultado</th><th>IP</th></tr>
                  </thead>
                  <tbody>
                    {access.items.map((item) => (
                      <tr key={item.id}>
                        <td>{formatDateTime(item.created_at)}</td>
                        <td>{item.evento ?? "—"}</td>
                        <td>{item.nome ?? item.email ?? "—"}<small>{item.nome ? item.email : ""}</small></td>
                        <td>{item.perfil ?? "—"}</td>
                        <td><span className={item.sucesso ? "log-status" : "log-status log-status--failure"}>{item.sucesso ? "Sucesso" : "Falha"}</span></td>
                        <td>{item.ip_address ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={accessPage} pages={access.pagination.total_pages} onChange={changeAccessPage} />
            </>
          ) : (
            <div className="calendar-state" role="status">Carregando acessos…</div>
          )}
        </section>
      ) : null}
    </div>
  );
}

function Pagination({ page, pages, onChange }: { page: number; pages: number; onChange: (page: number) => void }) {
  return (
    <nav className="pagination" aria-label="Paginação">
      <button type="button" disabled={page <= 1} onClick={() => onChange(page - 1)}>Anterior</button>
      <span>Página {page} de {pages}</span>
      <button type="button" disabled={page >= pages} onClick={() => onChange(page + 1)}>Próxima</button>
    </nav>
  );
}
