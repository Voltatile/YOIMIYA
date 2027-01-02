import type { Beside, Card, Habit, Method, Phase, Side, TeamPlan, TeamRef } from "./types";
import { byCircuit, clock, nice, pct, sideWord } from "./text";

/** Cloud9 first, then Cloud9 GC. In the demo neither exists, so a team of the opponent's circuit stands in. */
const HOME = ["79", "3429"];

/** The team the plan is for: the one asked for, unless it is the opponent. */
export function ownTeam(teams: TeamRef[], opponent: string, asked?: string): TeamRef | undefined {
  const others = teams.filter((t) => t.id !== opponent);
  const near = byCircuit(teams).find(([, g]) => g.some((t) => t.id === opponent))?.[1].find((t) => t.id !== opponent);
  return [asked, ...HOME].map((id) => others.find((t) => t.id === id)).find(Boolean) ?? near ?? others[0];
}

export const LEVELS = { strong: 3, medium: 2, weak: 1, repeats: 1, neutral: 0 } as const;
export type Level = keyof typeof LEVELS;
export type Proof = { level: Level; label: string; why: string };

/** The labels are fixed by the tests in METHODOLOGY.md. tests/test_plan.py fails if the measured numbers stop supporting them. */
export function proofs(m: Method): Record<"down" | "up" | "habits" | "force", Proof> {
  const all = Object.values(m.plan.habits);
  const sum = (f: (h: (typeof all)[number]) => number) => all.reduce((s, h) => s + f(h), 0);
  return {
    down: { level: "medium", label: "Medium evidence", why: "It held on matches not used to find it, but was smaller when no other kill followed, and only players still alive are counted." },
    up: { level: "weak", label: "Weak evidence", why: "It was gone when no other kill followed, and in the wider study it did not survive the correction for testing several choices." },
    habits: { level: "repeats", label: "Habit repeats, gain not proven",
      why: `Team habits this clear were still on the same side of usual over the next three maps ${pct(sum((h) => h.held) / sum((h) => h.clear))} of the time, utility spots ${pct(m.backtest.passed.held / m.backtest.passed.n)}.` },
    force: { level: "neutral", label: "Neutral", why: "Over four rounds, forcing and saving came out level." },
  };
}

const FEW = 10;
export const peerName = (b: Beside) => (b.peers?.kind === "equal" ? "teams of your strength" : "other teams");

/** Where a team stands next to its peers. "Same" means the difference could be chance. */
export function standing(b: Beside): "few" | "more" | "less" | "same" {
  if (b.n < FEW || !b.peers) return "few";
  return b.lo > b.peers.rate ? "more" : b.hi < b.peers.rate ? "less" : "same";
}

export function verdict(b: Beside, what: "move" | "force"): string {
  const who = peerName(b);
  const say = standing(b);
  if (say === "few") return b.n ? `Only ${b.n} such ${b.n === 1 ? "round" : "rounds"}, too few to compare.` : "No such rounds yet.";
  if (what === "force") return { more: `You force more than ${who}.`, less: `You force less than ${who}.`, same: `You force about as often as ${who}.` }[say];
  return {
    more: `You already do this more than ${who}. Keep it.`,
    less: `You do this less than ${who}. Start here in practice.`,
    same: `You do this about as often as ${who}.`,
  }[say];
}

type Text = { title: string; do: string };
const HABITS: Record<Habit["habit"], { high: Text; low: Text; fact: (h: Habit) => string }> = {
  op_attack: {
    high: { title: "Often an Operator on attack", do: "Decide which long lanes you still hold, and who falls back after the first shot." },
    low: { title: "Rarely an Operator on attack", do: "Do not give up long lanes out of habit." },
    fact: (h) => `In ${pct(h.value)} of full buys. Usual is ${pct(h.usual)}.`,
  },
  op_defence: {
    high: { title: "Often an Operator on defence", do: "Decide before the match who clears the long lanes, and with which utility." },
    low: { title: "Rarely an Operator on defence", do: "Do not build your attack around avoiding one." },
    fact: (h) => `In ${pct(h.value)} of full buys. Usual is ${pct(h.usual)}.`,
  },
  utility_attack: {
    high: { title: "Much early utility on attack", do: "Rehearse your first positions under early smokes and flashes." },
    low: { title: "Little early utility on attack", do: "A quiet first 20 seconds is normal for them. Do not read it as a sign." },
    fact: (h) => `${h.value.toFixed(1)} casts in the first 20 seconds. Usual is ${h.usual.toFixed(1)}.`,
  },
  utility_defence: {
    high: { title: "Much early utility on defence", do: "Rehearse your opening under early smokes, flashes and stalls." },
    low: { title: "Little early utility on defence", do: "Fewer early casts than usual. It does not show that more is left in hand later." },
    fact: (h) => `${h.value.toFixed(1)} casts in the first 20 seconds. Usual is ${h.usual.toFixed(1)}.`,
  },
  plant: {
    high: { title: "Late plants", do: "Keep some utility for the last 40 seconds." },
    low: { title: "Early plants", do: "Have your retake calls ready early." },
    fact: (h) => `With ${clock(h.value)} on the clock on average. Usual is ${clock(h.usual)}.`,
  },
  force: {
    high: { title: "Often forces after a loss", do: "Expect guns, not a save, in the round after you beat them." },
    low: { title: "Often saves after a loss", do: "Expect a save after you beat them, then a full buy." },
    fact: (h) => `Forces ${pct(h.value)} of the time with 10k to 20k to spend. Usual is ${pct(h.usual)}.`,
  },
};

export type Ready = Text & { fact: string; figure: string; of: string; card?: Card; side?: Side };

const shown = (h: Habit, v: number) => h.habit === "plant" ? clock(v) : h.habit.startsWith("utility") ? v.toFixed(1) : pct(v);

export const habitText = (h: Habit): Ready => ({
  ...HABITS[h.habit][h.away > 0 ? "high" : "low"], fact: `${HABITS[h.habit].fact(h)} Last ${h.maps} maps.`,
  figure: shown(h, h.value), of: `usual ${shown(h, h.usual)}`,
});

const upper = (s: string) => s[0]!.toUpperCase() + s.slice(1);
const PHASE: Record<Phase, string> = { setup: "before the round", open: "early", mid: "mid-round", late: "late" };

const spotText = (c: Card, side: Side): Ready => ({
  title: `${nice(c.agent!)} ${nice(c.ability!)} ${PHASE[c.phase!]}, ${sideWord(side)}`,
  fact: `${upper(c.then.replace(/^expect /, ""))}: ${c.k} of ${c.n} rounds with ${nice(c.agent!)} that reached this phase before the plant or round end.`, do: c.do, figure: `${c.k}/${c.n}`, of: "rounds", card: c, side,
});

/** Every Viper sets up her screen, so it says less about a team than another spot does. */
const routine = (c: Card) => Number(c.ability === "toxic-screen");

/** What to be ready for: the two clearest team habits, then the surest utility spot of each side on this map. */
export function readyFor(plan: TeamPlan | undefined, slices: Partial<Record<Side, { cards: Card[] }>>): Ready[] {
  const spots = (["defender", "attacker"] as const).flatMap((side) => {
    const best = (slices[side]?.cards ?? []).filter((c) => c.type === "pattern").sort((a, b) => routine(a) - routine(b) || b.lo - a.lo)[0];
    return best ? [spotText(best, side)] : [];
  });
  return [...(plan?.habits ?? []).slice(0, 2).map(habitText), ...spots];
}

export const TITLES = {
  move: "Go to a site together after the first kill",
  force: "Agree on one rule for forcing",
  ready: (foe: string) => `Be ready for what ${foe} keeps doing`,
};
export const DO = {
  move: "On attack, have three living players within 30 m of one site 5 seconds after the first kill. Few teams do this often. The evidence is better when you are the ones a player down.",
  force: "Neither forcing nor saving came out ahead. Pick your rule before the match and keep to it.",
};
export const MOVES = [["down", "You lost the first player (4v5)"], ["up", "You got the first kill (5v4)"]] as const;

/** The plan as Markdown, for the top of the brief. */
export function planText(own: string, foe: string, map: string, mine: TeamPlan, ready: Ready[], m: Method): string {
  const p = proofs(m);
  const count = (b: Beside) => `${b.k} of ${b.n}${b.peers ? `, ${peerName(b)} ${pct(b.peers.rate)}` : ""}. ${verdict(b, "move")}`;
  const proof = (q: Proof) => `   - ${q.label}. ${q.why}`;
  return [
    `# Win plan: ${own} against ${foe}, ${nice(map)}`, "",
    `1. **${TITLES.ready(foe)}**`,
    ...(ready.length ? ready.map((r) => `   - ${r.title}. ${r.fact} ${r.do}`) : ["   - No habit stands out. Do not plan around one."]), proof(p.habits), "",
    `2. **${TITLES.move}**`, `   - ${DO.move}`,
    ...MOVES.flatMap(([k, label]) => [`   - ${label}: ${count(mine[k])} ${p[k].label}.`]), "",
    `3. **${TITLES.force}**`, `   - ${DO.force}`, `   - ${verdict(mine.force, "force")}`, proof(p.force), "",
  ].join("\n");
}
