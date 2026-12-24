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
  maps: Record<string, Partial<Record<Side, Slice>>>;
};
export type FloorPlan = {
  map: string; w: number; h: number; path: string;
  labels: { name: string; x: number; y: number }[]; sites: { name: string; x: number; y: number }[];
};
export type League = { won: number; traded: number; convert: number; supported: number; nearest: number };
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
  league: Record<Side, League>; clock_t: number[];
};
export type TeamRef = { id: string; name: string; last: string; event: string; core_maps: number; maps: Record<string, number>; cards: number };
/** `findings` is present only in the synthetic demo: the results measured on the official data. */
export type Index = { teams: TeamRef[]; left_out: string[]; method: Method; synthetic: boolean; findings?: Method };
