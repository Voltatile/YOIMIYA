import type { Card, Rate, Side, Slice, Team } from "./types";

export const nice = (s: string) => (s === "kay/o" ? "KAY/O" : s.replace(/-/g, " ").replace(/\b[a-z]/g, (c) => c.toUpperCase()));
export const pct = (v: number) => `${Math.round(v * 100)}%`;
export const share = (r: Rate) => (r.n ? pct(r.k / r.n) : "no data");
export const clock = (t: number) => {
  const left = Math.max(0, Math.round(100 - t));
  return `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
};
export const sideWord = (s: Side) => (s === "defender" ? "defending" : "attacking");
export const PHASES = [
  { id: "setup", label: "Before the round" }, { id: "open", label: "First 20 s" },
  { id: "mid", label: "20 to 40 s" }, { id: "late", label: "After 40 s" },
] as const;

/** Teams under the circuit and year of their last match, so a long list stays easy to scan. */
export function byCircuit<T extends { event: string; last: string }>(teams: T[]): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const t of teams) {
    const circuit = /^(VCT|VALORANT)/.test(t.event) ? "VCT" : t.event.startsWith("Game Changers") ? "Game Changers" : t.event;
    const key = `${circuit} ${t.last.slice(0, 4)}`;
    groups.set(key, [...(groups.get(key) ?? []), t]);
  }
  return [...groups].sort(([a], [b]) => (a.slice(-4) === b.slice(-4) ? b.localeCompare(a) : b.slice(-4).localeCompare(a.slice(-4))));
}

export type Mode = "scout" | "own";

export const TABS = [["plan", "Plan"], ["map", "Map"], ["rounds", "Rounds"], ["stats", "Stats"], ["method", "How we know"]] as const;
export type Tab = (typeof TABS)[number][0];
export type View = { team: string; map: string; side: Side; own?: string; tab?: Tab };

/** #opponent-map-side, optionally followed by your team and the open tab. */
export function readHash(hash: string): View | null {
  const m = /^#(\d+)-([a-z]+)-(attacker|defender)(?:-(\d+))?(?:-([a-z]+))?$/.exec(hash);
  if (!m) return null;
  const tab = TABS.find(([id]) => id === m[5])?.[0];
  return { team: m[1]!, map: m[2]!, side: m[3] as Side, ...(m[4] && { own: m[4] }), ...(tab && { tab }) };
}
export const writeHash = (v: View) => `#${v.team}-${v.map}-${v.side}${v.own ? `-${v.own}` : ""}${v.tab ? `-${v.tab}` : ""}`;

const evidence = (c: Card) =>
  `${c.k}/${c.n} ${c.type === "trade" ? "lost first duels" : c.type === "pattern" ? "rounds with the agent that reached the phase before the plant or round end" : "rounds"} (${pct(c.k / c.n)}, 95% interval ${pct(c.lo)} to ${pct(c.hi)}` +
  (c.maps ? `; ${c.maps_hit} of ${c.maps} maps)` : ")");

/** The brief as Markdown: short enough to read before a scrim. */
export function brief(team: Team, map: string, slice: Slice, mode: Mode, synthetic = false, plan = ""): string {
  const lines = [
    ...(synthetic ? ["**Synthetic demo data. The teams, players and matches are invented.**", ""] : []),
    ...(plan ? [plan] : []),
    `# ${team.name}, ${nice(map)}, ${sideWord(slice.side)}`,
    "",
    `${slice.rounds} rounds on ${slice.maps} maps, ${slice.from} to ${slice.to}. ` +
      `Counts only maps where at least four of ${team.roster.join(", ")} played.`,
    "",
    mode === "scout" ? "## What to expect" : "## What opponents can read",
    "",
  ];
  if (!slice.cards.length) lines.push("No habit passed the test on this map and side. Do not plan around one.", "");
  slice.cards.forEach((c, i) => {
    lines.push(`${i + 1}. **If** ${c.if}, **then** ${c.then}.`, `   - ${mode === "scout" ? c.do : c.own}`, `   - Evidence: ${evidence(c)}`);
    if (c.receipts.length)
      lines.push(`   - Watch: ${c.receipts.slice(0, 3).map((r) => `${r.date} vs ${r.vs}, map ${r.map_no}, round ${r.round}`).join("; ")}`);
    lines.push(`   - ${c.drop}`, "");
  });
  const e = slice.entry;
  lines.push("## First duels", "", `- Won ${share(e.won)} (${e.won.k}/${e.won.n})`,
    `- Lost duels traded within 5 s: ${share(e.traded)} (${e.traded.k}/${e.traded.n})` +
      (e.expected === null ? "" : `, ${pct(e.expected)} expected from their spacing`),
    `- Rounds won after winning the first duel: ${share(e.convert)} (${e.convert.k}/${e.convert.n})`, "",
    "Positions show where the caster stood, not where the ability landed.");
  return lines.join("\n");
}
