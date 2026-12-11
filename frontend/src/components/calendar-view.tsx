"use client";

import { useEffect, useMemo, useState } from "react";
import { apiRequest, type Race } from "@/lib/api/client";
import { CircuitTrackImage } from "@/components/circuit-track-image";
import { TRACK_ASSETS } from "@/lib/track-assets";
import { useSeason } from "@/lib/season-context";
import { useTimezone } from "@/lib/timezone-context";

function useCalendarFormatters() {
  const { timezone } = useTimezone();
  return {
    formatDate: (date: string, time: string | null) => new Intl.DateTimeFormat("pt-BR", {
      day: "2-digit", month: "short", year: "numeric", timeZone: timezone,
    }).format(new Date(date + "T" + (time ?? "23:59") + ":00-03:00")),
    formatTime: (date: string, time: string | null) => {
      if (!time) return "Horário a confirmar";
      return new Intl.DateTimeFormat("pt-BR", {
        hour: "2-digit", minute: "2-digit", timeZoneName: "short", timeZone: timezone,
      }).format(new Date(date + "T" + time + ":00-03:00"));
    },
  };
}

export function CalendarView() {
  const { season } = useSeason();
  const { formatDate, formatTime } = useCalendarFormatters();
  const [races, setRaces] = useState<Race[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true); setError(false);
    apiRequest<Race[]>(("/api/v1/calendar?season=" + season) as `/api/v1/${string}`)
      .then((response) => { if (active) setRaces(response); })
      .catch(() => { if (active) setError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [season]);

  const nextRaceId = useMemo(() => {
    const now = Date.now();
    return races.find((race) => new Date(race.date + "T" + (race.time ?? "23:59") + ":00-03:00").getTime() >= now)?.id;
  }, [races]);
  const orderedRaces = useMemo(() => {
    const now = Date.now();
    return races.map((race, originalIndex) => ({ race, originalIndex, occurred: new Date(race.date + "T" + (race.time ?? "23:59") + ":00-03:00").getTime() < now }))
      .sort((left, right) => Number(left.occurred) - Number(right.occurred) || left.originalIndex - right.originalIndex);
  }, [races]);

  return (
    <div className="calendar-view">
      <header className="institutional-hero calendar-hero">
        <div><p className="eyebrow">Calendário · Temporada {season}</p><h1>O mapa da temporada.</h1><p>A próxima largada abre a fila; provas concluídas seguem ao final do calendário.</p></div>
      </header>
      {loading ? <div className="calendar-state" role="status">Carregando provas…</div> : null}
      {error ? <div className="calendar-state calendar-state--error" role="alert">Não foi possível carregar o calendário. Tente novamente após autenticar.</div> : null}
      {!loading && !error && races.length === 0 ? <div className="calendar-state">Nenhuma prova disponível para esta temporada.</div> : null}
      <div className="race-grid">
        {orderedRaces.map(({ race, originalIndex, occurred }) => {
          const track = race.circuit_id ? TRACK_ASSETS[race.circuit_id] : undefined;
          return <article className={race.id === nextRaceId ? "race-card race-card--next" : occurred ? "race-card race-card--past" : "race-card"} key={race.id}>
            <div className="race-card__art">{race.circuit_id ? <CircuitTrackImage key={race.circuit_id} circuitId={race.circuit_id} localSource={track?.src} alt={"Desenho da pista de " + race.name} sizes="(max-width: 760px) 100vw, 280px" fallback={<span aria-hidden="true">BF1</span>} /> : <span aria-hidden="true">BF1</span>}</div>
            <div className="race-card__body"><div className="race-card__top"><span className="race-round">R{String(originalIndex + 1).padStart(2, "0")}</span><span className={race.type.toLowerCase() === "sprint" ? "race-type race-type--sprint" : "race-type"}>{race.type}</span></div><h2>{race.name.replace("Grande Prêmio", "GP")}</h2><dl><div><dt>Data</dt><dd>{formatDate(race.date, race.time ?? null)}</dd></div><div><dt>Largada</dt><dd>{formatTime(race.date, race.time ?? null)}</dd></div></dl>{race.id === nextRaceId ? <span className="next-badge">Próxima prova</span> : occurred ? <span className="past-badge">Realizada</span> : null}</div>
          </article>;
        })}
      </div>
    </div>
  );
}
