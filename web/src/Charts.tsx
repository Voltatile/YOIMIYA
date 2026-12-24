import { useState } from "react";
import type { Rate } from "./types";
import { clock, pct } from "./text";

/** One share with its 95% interval and a tick for the league. */
export function Meter({ label, rate, league, tick = "league" }: { label: string; rate: Rate; league: number | null; tick?: string }) {
  const v = rate.n ? rate.k / rate.n : 0;
  return (
    <div className="meter">
      <div className="row"><span>{label}</span><b>{rate.n ? pct(v) : "no data"}</b></div>
      <div className="track" title={`95% interval ${pct(rate.lo)} to ${pct(rate.hi)}`}>
        <i className="fill" style={{ width: pct(v) }} />
        {rate.n > 0 && <i className="ci" style={{ left: pct(rate.lo), width: pct(rate.hi - rate.lo) }} />}
        {league !== null && <i className="tick" style={{ left: pct(league) }} />}
      </div>
      <small>{rate.k} of {rate.n}{league !== null && `, ${tick} ${pct(league)}`}</small>
    </div>
  );
}

type ClockProps = { t: number[]; team: (number | null)[]; league: (number | null)[]; name: string };

/** Average stopping charges still in living hands, by round clock. */
export function ClockChart({ t, team, league, name }: ClockProps) {
  const [at, setAt] = useState<number | null>(null);
  const W = 560, H = 220, L = 28, R = 92, T = 12, B = 28;
  const last = t[t.length - 1] ?? 80;
  const top = Math.ceil(Math.max(...[...team, ...league].map((v) => v ?? 0)) + 0.5);
  const x = (s: number) => L + (s / last) * (W - L - R), y = (v: number) => H - B - (v / top) * (H - T - B);
  const path = (v: (number | null)[]) =>
    v.map((q, i) => (q === null ? "" : `${i && v[i - 1] !== null ? "L" : "M"}${x(t[i]!).toFixed(1)} ${y(q).toFixed(1)}`)).join("");
  const end = (v: (number | null)[]) => { let i = v.length - 1; while (i > 0 && v[i] === null) i--; return i; };
  const a = end(team), b = end(league);
  let ya = y(team[a] ?? 0), yb = y(league[b] ?? 0);
  if (Math.abs(ya - yb) < 16) { const up = ya <= yb; const m = (ya + yb) / 2; ya = m + (up ? -8 : 8); yb = m + (up ? 8 : -8); }
  const move = (e: React.PointerEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const s = (((e.clientX - box.left) / box.width) * W - L) / (W - L - R) * last;
    setAt(Math.max(0, Math.min(t.length - 1, Math.round(s / 5))));
  };
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="chart" onPointerMove={move} onPointerLeave={() => setAt(null)} role="img"
        aria-label={`${name} start with ${team[0]} charges, the league with ${league[0]}`}>
        {[0, Math.round(top / 2), top].map((v) => (
          <g key={v}><line className="grid" x1={L} x2={W - R} y1={y(v)} y2={y(v)} /><text x={L - 6} y={y(v) + 4} textAnchor="end">{v}</text></g>
        ))}
        {[0, 20, 40, 60, 80].map((s) => <text key={s} x={x(s)} y={H - 8} textAnchor="middle">{clock(s)}</text>)}
        <path className="line league" d={path(league)} /><path className="line team" d={path(team)} />
        <text className="end" x={x(t[a]!) + 8} y={ya + 4}>{name.length > 11 ? "This team" : name}</text>
        <text x={x(t[b]!) + 8} y={yb + 4}>League</text>
        {at !== null && <line className="cross" x1={x(t[at]!)} x2={x(t[at]!)} y1={T} y2={H - B} />}
      </svg>
      <figcaption>
        {at === null ? "Charges left by round clock, while the spike is not planted."
          : `At ${clock(t[at]!)}: ${team[at] ?? "too few rounds"} charges, league ${league[at] ?? "too few rounds"}.`}
      </figcaption>
    </figure>
  );
}
