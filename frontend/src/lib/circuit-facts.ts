export type CircuitFact = {
  firstGrandPrix: string;
  laps: string;
  raceDistance: string;
  circuitLength: string;
};

// Presentation-only facts. The calendar/API remains authoritative for the
// event date, type and circuit identifier.
export const CIRCUIT_FACTS: Record<string, CircuitFact> = {
  albert_park: { firstGrandPrix: "1996", laps: "58", raceDistance: "306,124 km", circuitLength: "5,278 km" },
  shanghai: { firstGrandPrix: "2004", laps: "56", raceDistance: "305,066 km", circuitLength: "5,451 km" },
  suzuka: { firstGrandPrix: "1987", laps: "53", raceDistance: "307,471 km", circuitLength: "5,807 km" },
  bahrain: { firstGrandPrix: "2004", laps: "57", raceDistance: "308,238 km", circuitLength: "5,412 km" },
  jeddah: { firstGrandPrix: "2021", laps: "50", raceDistance: "308,450 km", circuitLength: "6,174 km" },
  miami: { firstGrandPrix: "2022", laps: "57", raceDistance: "308,326 km", circuitLength: "5,412 km" },
  villeneuve: { firstGrandPrix: "1978", laps: "70", raceDistance: "305,270 km", circuitLength: "4,361 km" },
  monaco: { firstGrandPrix: "1950", laps: "78", raceDistance: "260,286 km", circuitLength: "3,337 km" },
  catalunya: { firstGrandPrix: "1991", laps: "66", raceDistance: "307,236 km", circuitLength: "4,657 km" },
  imola: { firstGrandPrix: "1980", laps: "63", raceDistance: "309,049 km", circuitLength: "4,909 km" },
  portimao: { firstGrandPrix: "2020", laps: "66", raceDistance: "306,826 km", circuitLength: "4,684 km" },
  red_bull_ring: { firstGrandPrix: "1970", laps: "71", raceDistance: "306,452 km", circuitLength: "4,318 km" },
  silverstone: { firstGrandPrix: "1950", laps: "52", raceDistance: "306,198 km", circuitLength: "5,891 km" },
  spa: { firstGrandPrix: "1950", laps: "44", raceDistance: "308,052 km", circuitLength: "7,004 km" },
  hungaroring: { firstGrandPrix: "1986", laps: "70", raceDistance: "306,630 km", circuitLength: "4,381 km" },
  zandvoort: { firstGrandPrix: "1950", laps: "72", raceDistance: "306,587 km", circuitLength: "4,259 km" },
  monza: { firstGrandPrix: "1950", laps: "53", raceDistance: "306,720 km", circuitLength: "5,793 km" },
  baku: { firstGrandPrix: "2016", laps: "51", raceDistance: "306,049 km", circuitLength: "6,003 km" },
  marina_bay: { firstGrandPrix: "2008", laps: "62", raceDistance: "306,143 km", circuitLength: "4,940 km" },
  americas: { firstGrandPrix: "2012", laps: "56", raceDistance: "308,405 km", circuitLength: "5,513 km" },
  rodriguez: { firstGrandPrix: "1963", laps: "71", raceDistance: "305,354 km", circuitLength: "4,304 km" },
  interlagos: { firstGrandPrix: "1973", laps: "71", raceDistance: "305,879 km", circuitLength: "4,309 km" },
  vegas: { firstGrandPrix: "2023", laps: "50", raceDistance: "309,958 km", circuitLength: "6,201 km" },
  losail: { firstGrandPrix: "2021", laps: "57", raceDistance: "308,664 km", circuitLength: "5,419 km" },
  yas_marina: { firstGrandPrix: "2009", laps: "58", raceDistance: "306,183 km", circuitLength: "5,281 km" },
};
