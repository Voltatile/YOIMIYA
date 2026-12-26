export type Rate = { k: number; n: number; lo: number; hi: number };
export type Receipt = { date: string; vs: string; map_no: number; round: number; won: boolean };
export type Phase = "setup" | "open" | "mid" | "late";
export type Pattern = {
  phase: Phase; agent: string; ability: string; kind: string; x: number; y: number;
  aim: [number, number] | null; place: string; t: number; k: number; n: number; lo: number; hi: number;
  maps: number; maps_hit: number; gate: boolean; status: "holds" | "fading" | "thin"; low_rate: number;
  receipts: Receipt[];
};
export type Card = Rate & {
  type: "pattern" | "operator" | "trade"; kind: string; if: string; then: string; do: string; own: string;
  drop: string; status: string | null; receipts: Receipt[]; maps?: number; maps_hit?: number;
  phase?: Phase; agent?: string; ability?: string; x?: number; y?: number;
};
export type Slice = {
  side: Side; rounds: number; maps: number; won: Rate; from: string; to: string;
  agents: [string, number][]; patterns: Pattern[]; cards: Card[];
  operator: {
    start: Rate; holders: [string, number][]; win_with: Rate; win_without: Rate;
    kill_spots: { place: string; window: string; k: number }[];
  };
  entry: {
    won: Rate; traded: Rate; expected: number | null; expected_sd: number | null; convert: Rate; supported: Rate;
    nearest: number | null; first: [string, number][]; points: [number, number, number, number, number][];
    untraded_spots: [string, number][];
  };
  clock: (number | null)[]; league_clock: (number | null)[]; plants: Record<string, number>;
};
export type Side = "attacker" | "defender";
export type Team = {
  id: string; name: string; roster: string[]; last: string; event: string; all_maps: number; core_maps: number;
  maps: Record<string, Partial<Record<Side, Slice>>>; boards: Record<string, Match[]>;
};
/** [round, 1 if attacking, equipment, their equipment, ultimates ready, theirs, win chance before the round, 1 if won, 1 if a pistol round] */
export type BoardRound = [number, number, number, number, number, number, number, number, number];
/** `edge` is the rating gap before the map, `seen` how many earlier maps each rating rests on. */
export type Match = {
  date: string; vs: string; map_no: number; score: [number, number]; edge: number; seen: [number, number]; rounds: BoardRound[];
};
export type FloorPlan = {
  map: string; w: number; h: number; path: string;
  labels: { name: string; x: number; y: number }[]; sites: { name: string; x: number; y: number }[];
};
export type League = { won: number; traded: number; convert: number; supported: number; nearest: number };
export type Gain = { gain: number; lo: number; hi: number };
export type BoardCheck = {
  fit_on: string; n_fit: number; maps_fit: number; model: Record<string, number>;
  tests: {
    group: string; n: number; maps: number; auc: number; auc_gear: number; auc_both: number; per_ultimate: number;
    gain: Record<string, Gain>; calibration: { said: number; was: number; n: number }[];
  }[];
};
type Held = { n: number; held: number; then: number; later: number };
export type Method = {
  rounds: number; maps: number; series: number; teams: number; from: string; to: string;
  gate: { freq: number; low: number; maps: number; spread: number };
  ledger: { n: number; ok: number }; offgrid: { n: number; at_reset: number; in_buy_phase: number };
  backtest: { passed: Held; rejected: Held; setup: Held; open: Held };
  trade: {
    calibration: { said: number; was: number; n: number }[];
    curve: { lo: number; hi: number; support: "util" | "dry"; k: number; n: number }[];
    n_train: number; n_test: number;
  };
  dry: { t: number; n: number; z: number; low: number; high: number }[];
  board: BoardCheck;
  league: Record<Side, League>; clock_t: number[];
};
export type TeamRef = { id: string; name: string; last: string; event: string; core_maps: number; maps: Record<string, number>; cards: number };
/** `findings` is present only in the synthetic demo: the results measured on the official data. */
export type Index = { teams: TeamRef[]; left_out: string[]; method: Method; synthetic: boolean; findings?: Method };
