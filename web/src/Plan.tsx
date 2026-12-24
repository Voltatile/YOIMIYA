import type { FloorPlan, Pattern, Slice } from "./types";
import { nice } from "./text";

type Props = {
  plan: FloorPlan; patterns: Pattern[]; picked: Pattern | null; onPick: (p: Pattern) => void;
  duels: Slice["entry"]["points"] | null;
};

/** Push overlapping markers apart so every number can be read. The aim line still starts at the true spot. */
export function spread(points: { x: number; y: number }[], gap: number): [number, number][] {
  const at = points.map((p, i): [number, number] => [p.x + i * 0.01, p.y]);
  for (let step = 0; step < 60; step++)
    for (const [i, a] of at.entries())
      for (const b of at.slice(i + 1)) {
        const dx = b[0] - a[0], dy = b[1] - a[1], d = Math.hypot(dx, dy);
        if (d >= gap) continue;
        const push = (gap - d) / 2 / (d || 1);
        a[0] -= dx * push; a[1] -= dy * push; b[0] += dx * push; b[1] += dy * push;
      }
  return at;
}

/** Floor plan in metres. Filled markers passed the test, hollow ones did not. */
export function Plan({ plan, patterns, picked, onPick, duels }: Props) {
  const r = Math.max(plan.w, plan.h) / 44;
  const spots = spread(patterns, r * 2.15);
  return (
    <svg className="plan" viewBox={`-3 -3 ${plan.w + 6} ${plan.h + 6}`} role="group" aria-label={`Floor plan of ${nice(plan.map)}`}>
      <path className="land" d={plan.path} fillRule="evenodd" />
      {plan.sites.map((s) => (
        <text key={s.name} className="site" x={s.x} y={s.y} fontSize={r * 3.4} dy="0.35em">{s.name}</text>
      ))}
      {plan.labels.map((l) => (
        <text key={l.name} className="place" x={l.x} y={l.y} fontSize={r * 0.72}>{l.name}</text>
      ))}
      {duels?.map(([x, y, won, traded, untraded]) => {
        const n = won + traded + untraded, lost = untraded > won + traded;
        return (
          <g key={`${x}-${y}`} className={lost ? "duel lost" : "duel"}>
            <title>{`${n} first duels here: ${won} won, ${traded} lost and traded, ${untraded} lost and not traded`}</title>
            <circle cx={x} cy={y} r={0.9 + Math.sqrt(n) * 0.75} />
            {lost && <path d={`M${x - 0.7} ${y - 0.7}l1.4 1.4m0 -1.4l-1.4 1.4`} />}
          </g>
        );
      })}
      {patterns.map((p, i) => {
        const len = r * 3.6, [cx, cy] = spots[i]!;
        return (
          <g key={`${p.phase}${p.agent}${p.ability}${p.x}${p.y}`} tabIndex={0} role="button"
            className={`mark${p.gate ? " solid" : ""}${p === picked ? " picked" : ""}`}
            aria-label={`${i + 1}. ${nice(p.agent)} ${nice(p.ability)}, ${p.k} of ${p.n} rounds`}
            onClick={() => onPick(p)} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onPick(p))}>
            <title>{`${nice(p.agent)} ${nice(p.ability)}: ${p.k} of ${p.n} rounds`}</title>
            {p.aim && <line x1={p.x} y1={p.y} x2={p.x + p.aim[0] * len} y2={p.y + p.aim[1] * len} />}
            <path d={`M${p.x} ${p.y}L${cx} ${cy}`} />
            <circle cx={cx} cy={cy} r={r} />
            <text x={cx} y={cy} fontSize={r * 1.15} dy="0.36em">{i + 1}</text>
          </g>
        );
      })}
      <g className="scale" transform={`translate(0 ${plan.h})`}>
        <path d="M0 -1v1h20v-1" /><text x="22" y="0.4" fontSize={r * 0.8}>20 m</text>
      </g>
    </svg>
  );
}
