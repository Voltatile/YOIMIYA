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

export type Mode = "scout" | "own";

export function readHash(hash: string): { team: string; map: string; side: Side } | null {
  const m = /^#(\d+)-([a-z]+)-(attacker|defender)$/.exec(hash);
  return m ? { team: m[1]!, map: m[2]!, side: m[3] as Side } : null;
}

const evidence = (c: Card) =>
  `${c.k}/${c.n} ${c.type === "trade" ? "lost first duels" : "rounds"} (${pct(c.k / c.n)}, 95% interval ${pct(c.lo)} to ${pct(c.hi)}` +
  (c.maps ? `; ${c.maps_hit} of ${c.maps} maps)` : ")");

/** The brief as Markdown: short enough to read before a scrim. */
export function brief(team: Team, map: string, slice: Slice, mode: Mode, synthetic = false): string {
  const lines = [
    `# ${team.name}, ${nice(map)}, ${sideWord(slice.side)}`,
    "",
    ...(synthetic ? ["**Synthetic demo data. This team, its players and its matches are invented.**", ""] : []),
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
