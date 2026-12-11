"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { CIRCUIT_FACTS } from "@/lib/circuit-facts";

type AnimatedCircuitShowcaseProps = {
  circuitId: string;
  circuitName: string;
  round: number;
  raceType: string;
  raceDateLabel: string;
  localSource?: string;
  fallback: ReactNode;
  circuitFacts?: {
    first_grand_prix?: number | null;
    laps?: number | null;
    race_distance_km?: number | null;
    circuit_length_km?: number | null;
    fastest_lap?: string | null;
    last_winner?: string | null;
    last_fastest_lap?: string | null;
    last_fastest_lap_year?: number | null;
  } | null;
};

type TrackShape = {
  d: string;
  fill: string;
  stroke: string;
  strokeWidth: number;
  strokeLinecap?: "butt" | "round" | "square";
  strokeLinejoin?: "miter" | "round" | "bevel";
};

type ParsedTrack = {
  viewBox: string;
  shapes: TrackShape[];
};

function styleValue(style: string, property: string): string | undefined {
  return style.split(";").map((entry) => entry.trim().split(":")).find(([key]) => key?.trim() === property)?.[1]?.trim();
}

function parseTrackSvg(markup: string): ParsedTrack {
  const document = new DOMParser().parseFromString(markup, "image/svg+xml");
  if (document.querySelector("parsererror")) return { viewBox: "0 0 500 500", shapes: [] };
  const root = document.documentElement;
  const rawViewBox = root.getAttribute("viewBox")?.trim();
  const viewBox = rawViewBox && /^-?[\d.]+(?:\s+|,)-?[\d.]+(?:\s+|,)[\d.]+(?:\s+|,)[\d.]+$/.test(rawViewBox)
    ? rawViewBox.replaceAll(",", " ")
    : `0 0 ${Number.parseFloat(root.getAttribute("width") ?? "500") || 500} ${Number.parseFloat(root.getAttribute("height") ?? "500") || 500}`;
  const shapes = Array.from(document.querySelectorAll("path")).map((path) => {
    const style = path.getAttribute("style") ?? "";
    const strokeWidth = Number(path.getAttribute("stroke-width") ?? styleValue(style, "stroke-width") ?? 5);
    return {
      d: path.getAttribute("d") ?? "",
      fill: path.getAttribute("fill") ?? styleValue(style, "fill") ?? "none",
      stroke: path.getAttribute("stroke") ?? styleValue(style, "stroke") ?? "currentColor",
      strokeWidth: Number.isFinite(strokeWidth) ? strokeWidth : 5,
      strokeLinecap: (path.getAttribute("stroke-linecap") ?? styleValue(style, "stroke-linecap")) as TrackShape["strokeLinecap"],
      strokeLinejoin: (path.getAttribute("stroke-linejoin") ?? styleValue(style, "stroke-linejoin")) as TrackShape["strokeLinejoin"],
    };
  }).filter((shape) => Boolean(shape.d));
  return { viewBox, shapes };
}

function formatKilometers(value: number | null | undefined): string | undefined {
  return value == null ? undefined : `${new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 3, maximumFractionDigits: 3 }).format(value)} km`;
}

export function AnimatedCircuitShowcase({ circuitId, circuitName, round, raceType, raceDateLabel, localSource, fallback, circuitFacts }: AnimatedCircuitShowcaseProps) {
  const [track, setTrack] = useState<ParsedTrack>({ viewBox: "0 0 500 500", shapes: [] });
  const [reducedMotion, setReducedMotion] = useState(false);
  const hasPersistedSummaryFacts = circuitFacts && [circuitFacts.first_grand_prix, circuitFacts.laps, circuitFacts.race_distance_km, circuitFacts.circuit_length_km, circuitFacts.fastest_lap].some((value) => value != null);
  const persistedFacts = hasPersistedSummaryFacts ? {
    firstGrandPrix: circuitFacts.first_grand_prix == null ? "" : String(circuitFacts.first_grand_prix),
    laps: circuitFacts.laps == null ? "" : String(circuitFacts.laps),
    raceDistance: formatKilometers(circuitFacts.race_distance_km) ?? "",
    circuitLength: formatKilometers(circuitFacts.circuit_length_km) ?? "",
  } : undefined;
  const facts = persistedFacts ?? CIRCUIT_FACTS[circuitId];
  const storedSource = `/api/v1/calendar/circuits/${encodeURIComponent(circuitId)}/track.svg`;

  useEffect(() => {
    const controller = new AbortController();
    setTrack({ viewBox: "0 0 500 500", shapes: [] });
    const sources = [storedSource, localSource].filter((source, index, all): source is string => Boolean(source) && all.indexOf(source) === index);

    async function loadTrack() {
      for (const source of sources) {
        try {
          const response = await fetch(source, { credentials: "include", signal: controller.signal });
          if (!response.ok) continue;
          const parsed = parseTrackSvg(await response.text());
          if (parsed.shapes.length) {
            setTrack(parsed);
            return;
          }
        } catch (error) {
          if ((error as DOMException).name === "AbortError") return;
        }
      }
    }

    void loadTrack();
    return () => controller.abort();
  }, [localSource, storedSource]);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const updatePreference = () => setReducedMotion(media.matches);
    updatePreference();
    media.addEventListener("change", updatePreference);
    return () => media.removeEventListener("change", updatePreference);
  }, []);

  const summaryRows = useMemo(() => {
    if (!facts) return [
      ["Etapa", `R${String(round).padStart(2, "0")}`],
      ["Tipo", raceType],
      ["Largada", raceDateLabel],
    ];
    const rows: string[][] = [
      ["Primeiro GP", facts.firstGrandPrix],
      ["Voltas", facts.laps],
      ["Distância", facts.raceDistance],
      ["Extensão", facts.circuitLength],
    ];
    if (circuitFacts?.last_fastest_lap) {
      const label = circuitFacts.last_fastest_lap_year
        ? `Volta mais rápida de ${circuitFacts.last_fastest_lap_year}`
        : "Volta mais rápida";
      rows.push([label, circuitFacts.last_fastest_lap]);
    }
    return rows;
  }, [circuitFacts?.last_fastest_lap, circuitFacts?.last_fastest_lap_year, facts, raceDateLabel, raceType, round]);

  const animatedShape = track.shapes.find((shape) => shape.fill === "none" && !["#000", "#000000", "black"].includes(shape.stroke.toLowerCase()) && shape.strokeWidth >= 10)
    ?? track.shapes.find((shape) => shape.fill === "none" && !["#000", "#000000", "black"].includes(shape.stroke.toLowerCase()))
    ?? track.shapes[0];
  const summaryLabel = facts ? "Resumo do circuito" : "Resumo da próxima prova";

  return <div className={reducedMotion ? "circuit-showcase circuit-showcase--reduced" : "circuit-showcase"} aria-label={`${circuitName}: mapa animado e ${summaryLabel.toLocaleLowerCase("pt-BR")}`}>
    <div className="circuit-showcase__frame circuit-showcase__frame--track">
      {track.shapes.length && animatedShape ? <svg className="circuit-map" viewBox={track.viewBox} role="img" aria-label={`Traçado de ${circuitName}`} focusable="false">
        <path className="circuit-map__track" d={animatedShape.d} fill="none" stroke="currentColor" strokeWidth="5.5" strokeLinecap="round" strokeLinejoin="round" pathLength="1" />
        <path className="circuit-map__marker" d={animatedShape.d} fill="none" stroke="#fff" strokeWidth="8" strokeLinecap="round" strokeLinejoin="round" pathLength="1" aria-hidden="true" />
      </svg> : <span className="circuit-map__fallback">{fallback}</span>}
      {circuitFacts?.last_winner ? <p className="circuit-map__winner"><span>Último vencedor</span><strong>{circuitFacts.last_winner}</strong></p> : null}
    </div>
    <div className="circuit-showcase__frame circuit-showcase__frame--summary">
      <section className="circuit-summary" aria-labelledby={`circuit-summary-${circuitId}`}>
        <p className="eyebrow">{summaryLabel}</p>
        <h3 id={`circuit-summary-${circuitId}`}>{circuitName}</h3>
        <dl>{summaryRows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
      </section>
    </div>
  </div>;
}
