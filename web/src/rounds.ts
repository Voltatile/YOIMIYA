import type { BoardRound, Match } from "./types";
import { pct } from "./text";

/** One round of a match with names on the numbers. `chance` is the picked team's, before the round. */
export type Round = {
  n: number; side: "attacking" | "defending"; part: "Attacking" | "Defending" | "Overtime"; gear: number; foeGear: number;
  ults: number; foeUlts: number; chance: number; won: boolean; pistol: boolean;
};

export const read = ([n, att, gear, foeGear, ults, foeUlts, chance, won, pistol]: BoardRound): Round => ({
  n, side: att ? "attacking" : "defending", part: n > 24 ? "Overtime" : att ? "Attacking" : "Defending",
  gear, foeGear, ults, foeUlts, chance, won: won === 1, pistol: pistol === 1,
});

export const thousands = (credits: number) => `${(credits / 1000).toFixed(1)}k`;

/** Named from the equipment value alone, for a whole team. */
export const buyName = (gear: number) => (gear < 10000 ? "eco" : gear < 20000 ? "light buy" : "full buy");

export function sentence(r: Round): string {
  const gear = r.pistol
    ? `Pistol round, equipment ${thousands(r.gear)} against ${thousands(r.foeGear)}`
    : `Equipment ${thousands(r.gear)} (${buyName(r.gear)}) against ${thousands(r.foeGear)} (${buyName(r.foeGear)})`;
  return `Round ${r.n}, ${r.side}. ${gear}. Ultimates ready: ${r.ults} against ${r.foeUlts}. Win chance ${pct(r.chance)}, ${r.won ? "won" : "lost"}.`;
}

export const CLEAR = 0.65;
/** Lost with a clear edge, or won without one. */
export const against = (r: Round) => (r.won ? r.chance <= 1 - CLEAR : r.chance >= CLEAR);
/** The rounds that went most clearly against the chance: the ones to rewatch first. */
export const surprises = (rounds: Round[], most = 5) =>
  rounds.filter(against).sort((a, b) => Math.abs(b.chance - Number(b.won)) - Math.abs(a.chance - Number(a.won)) || a.n - b.n).slice(0, most);

export const expected = (rounds: Round[]) => rounds.reduce((s, r) => s + r.chance, 0);

/** What the strength gap alone is worth in a round where both teams hold the same equipment. */
export const evenRound = (edge: number, per400: number) => 1 / (1 + Math.exp((-per400 * edge) / 400));

/** Neighbouring rounds of the same part, for the header above the round numbers. */
export function parts(rounds: Round[]): [Round["part"], number][] {
  const out: [Round["part"], number][] = [];
  for (const r of rounds) {
    const last = out[out.length - 1];
    if (last && last[0] === r.part) last[1]++;
    else out.push([r.part, 1]);
  }
  return out;
}

export const matchLabel = (m: Match) => `${m.date} vs ${m.vs}, ${m.score[0]} to ${m.score[1]}`;
