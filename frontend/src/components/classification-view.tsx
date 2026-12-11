"use client";
import dynamic from "next/dynamic";
import { useEffect, useMemo, useState } from "react";
import type { ApexOptions } from "apexcharts";
import { apiRequest, type Classification, type ClassificationHistory } from "@/lib/api/client";
import { useSeason } from "@/lib/season-context";

const ApexChart = dynamic(() => import("react-apexcharts"), { ssr: false, loading: () => <div className="chart-skeleton" /> });
const number = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percentage = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function shortRaceName(name: string): string {
  return name.replace(/^Grande Prêmio\s+(?:d(?:a|e|o|as|os)\s+)?/i, "").replace(/^GP\s+(?:d(?:a|e|o|as|os)\s+)?/i, "");
}

export function ClassificationView() {
  const { season } = useSeason();
  const [data, setData] = useState<Classification | null>(null);
  const [history, setHistory] = useState<ClassificationHistory | null>(null);
  const [raceId, setRaceId] = useState("");
  const [error, setError] = useState(false);
  const [historyError, setHistoryError] = useState(false);
  useEffect(() => {
    let active = true;
    setData(null);
    setHistory(null);
    setError(false);
    setHistoryError(false);
    apiRequest<Classification>(`/api/v1/classification?season=${season}`)
      .then((value) => { if (active) setData(value); })
      .catch(() => { if (active) setError(true); });
    apiRequest<ClassificationHistory>(`/api/v1/classification/history?season=${season}`)
      .then((value) => { if (active) { setHistory(value); setRaceId(value.races.at(-1)?.race_id.toString() ?? ""); } })
      .catch(() => { if (active) setHistoryError(true); });
    return () => { active = false; };
  }, [season]);
  const participants = useMemo(() => data?.entries.map((entry) => entry.participant) ?? [], [data]);
  const accumulatedOptions: ApexOptions = { chart: { id: "classification-points", toolbar: { show: false }, foreColor: "#8A94A6" }, stroke: { width: 2, curve: "smooth" }, legend: { position: "top", horizontalAlign: "left" }, xaxis: { categories: history?.races.map((race) => shortRaceName(race.race_name)) ?? [], labels: { rotate: -35, rotateAlways: true, hideOverlappingLabels: true, trim: true, maxHeight: 90 } }, grid: { borderColor: "rgba(255,255,255,.08)", padding: { bottom: 18 } }, dataLabels: { enabled: false } };
  const positionOptions: ApexOptions = { ...accumulatedOptions, chart: { ...accumulatedOptions.chart, id: "classification-positions" }, yaxis: { reversed: true, min: 1, forceNiceScale: true } };
  const pointsSeries = participants.map((participant) => ({ name: participant, data: history?.races.map((race) => race.scores.find((score) => score.participant === participant)?.cumulative_points ?? 0) ?? [] }));
  const positionsByRace = useMemo(() => {
    const positions = new Map<number, Map<string, number>>();
    history?.races.forEach((race) => {
      const ranking = [...race.scores].sort((a, b) => b.cumulative_points - a.cumulative_points || a.participant.localeCompare(b.participant));
      positions.set(race.race_id, new Map(ranking.map((score, index) => [score.participant, index + 1])));
    });
    return positions;
  }, [history]);
  const positionSeries = participants.map((participant) => ({ name: participant, data: history?.races.map((race) => positionsByRace.get(race.race_id)?.get(participant) ?? null) ?? [] }));
  const combined: Classification | null = data && history ? { ...data, races: history.races } : data;
  return <div className="classification-view"><header className="institutional-hero"><div><p className="eyebrow">Classificação · Temporada {season}</p><h1>Cada ponto conta.</h1><p>Total geral, bônus de campeonato e descarte reunidos na mesma base oficial.</p></div>{data ? <a className="secondary-action" href={`/api/v1/classification/image?season=${data.season}`}>Baixar classificação em PNG</a> : null}</header>
    {error ? <div className="calendar-state calendar-state--error" role="alert">Não foi possível carregar a classificação.</div> : null}{!data && !error ? <div className="calendar-state">Calculando classificação…</div> : null}{data?.discard_active ? <p className="classification-note">O descarte atual é provisório e pode mudar após cada novo resultado.</p> : null}
    {data?.entries.length ? <div className="table-scroll classification-table-wrap"><table className="classification-table"><colgroup><col className="col-position" /><col className="col-participant" /><col span={data.discard_active ? 8 : 7} className="col-number" /></colgroup><thead><tr><th>Pos.</th><th>Participante</th><th>Total geral</th><th>Bônus campeão</th><th>Bônus vice</th><th>Bônus equipe</th>{data.discard_active ? <th>Descarte</th> : null}<th>Total válido</th><th>Diferença</th><th>Movimentação</th></tr></thead><tbody>{data.entries.map((entry) => <tr key={entry.participant}><td><strong>{entry.position}</strong></td><td>{entry.participant}</td><td>{number.format(entry.total)}</td><td>{number.format(entry.champion_bonus)}</td><td>{number.format(entry.vice_bonus)}</td><td>{number.format(entry.team_bonus)}</td>{data.discard_active ? <td>−{number.format(entry.discard)}</td> : null}<td className="valid-total">{number.format(entry.valid_total)}</td><td>{entry.position === 1 ? "—" : number.format(entry.difference)}</td><td><Movement value={entry.movement} /></td></tr>)}</tbody></table></div> : null}
    {history?.races.length ? <><section className="panel classification-race-panel"><div className="panel__heading"><div><p className="eyebrow">Pontuação por prova</p><h2>Comparativo da etapa</h2></div><label>Prova<select value={raceId} onChange={(event) => setRaceId(event.target.value)}>{history.races.map((race) => <option key={race.race_id} value={race.race_id}>{race.race_name}</option>)}</select></label><a className="secondary-action" href={`/api/v1/classification/image?season=${season}&race_id=${raceId}`}>Baixar imagem da prova</a></div>{combined ? <RaceScores data={combined} raceId={raceId} /> : null}</section><div className="classification-charts"><section className="panel"><h2>Evolução da pontuação acumulada</h2><div role="img" aria-label="Evolução dos pontos por prova"><ApexChart type="line" height={470} options={accumulatedOptions} series={pointsSeries} /></div></section><section className="panel"><h2>Posição ao longo do campeonato</h2><div role="img" aria-label="Posições por prova"><ApexChart type="line" height={470} options={positionOptions} series={positionSeries} /></div></section></div></> : null}
    {historyError ? <div className="calendar-state calendar-state--error" role="alert">Não foi possível carregar o histórico por prova.</div> : null}
  </div>;
}

function RaceScores({ data, raceId }: { data: Classification; raceId: string }) { const race = data.races.find((item) => String(item.race_id) === raceId); if (!race) return null; const scores = [...race.scores].sort((a, b) => a.race_position - b.race_position || a.participant.localeCompare(b.participant)); return <><p className="race-maximum">Máximo da etapa ({race.race_type}): <strong>{number.format(race.maximum_points)} pontos</strong></p><div className="table-scroll"><table className="analysis-table race-score-table"><colgroup><col className="col-position" /><col className="col-position" /><col className="col-participant" /><col className="col-score" /><col className="col-percentage" /><col className="col-cumulative" /></colgroup><thead><tr><th>Pos. prova</th><th>Pos. campeonato</th><th>Participante</th><th>Pontos na prova</th><th>% do máximo</th><th>Acumulado*</th></tr></thead><tbody>{scores.map((score) => <tr key={score.participant}><td><strong>{score.race_position}</strong></td><td>{score.position}</td><td>{score.participant}</td><td>{number.format(score.points)}</td><td><PercentageBar value={score.maximum_percentage} /></td><td>{number.format(score.cumulative_points)}</td></tr>)}</tbody></table></div><p className="race-maximum">* O acumulado já considera os descartes aplicáveis até a etapa.</p></>; }
function PercentageBar({ value }: { value: number }) {
  const boundedValue = Math.max(0, Math.min(100, value));
  return <div className="percentage-bar" role="img" aria-label={`${percentage.format(value)}% do máximo`}>
    <span className="percentage-bar__track" aria-hidden="true"><span className="percentage-bar__fill" style={{ width: `${boundedValue}%` }} /></span>
    <strong className="percentage-bar__value">{percentage.format(value)}%</strong>
  </div>;
}
function Movement({ value }: { value?: number | null }) { if (value == null) return <span className="movement movement--new">Novo</span>; if (value > 0) return <span className="movement movement--up" aria-label={`Subiu ${value} posições`}>↑ {value}</span>; if (value < 0) return <span className="movement movement--down" aria-label={`Caiu ${Math.abs(value)} posições`}>↓ {Math.abs(value)}</span>; return <span className="movement movement--same">—</span>; }
