import type { BoardCheck, Method } from "./types";
import { clock, pct } from "./text";

const num = (n: number) => n.toLocaleString("en-US");

export function MethodBand({ m, synthetic, leftOut }: { m: Method; synthetic: boolean; leftOut: string[] }) {
  const { passed, rejected } = m.backtest;
  const curve = [...new Set(m.trade.curve.map((c) => c.lo))].map((lo) => ({
    lo, hi: m.trade.curve.find((c) => c.lo === lo)!.hi,
    util: m.trade.curve.find((c) => c.lo === lo && c.support === "util")!, dry: m.trade.curve.find((c) => c.lo === lo && c.support === "dry")!,
  }));
  const bar = (label: string, v: number, of: string, cls = "") => (
    <div className={`bar ${cls}`} key={label}><span>{label}</span><i style={{ width: pct(v) }} /><b>{pct(v)}</b><small>{of}</small></div>
  );
  return (
    <section className="method">
      <h2>{pct(passed.held / passed.n)} of tested habits were still there on later maps</h2>
      {synthetic && <p className="lead"><b>This section is real.</b> It was measured on the official hackathon match data, not on the invented matches above. That data is licensed, so the demo ships without it.</p>}
      <p className="lead">
        We found habits on the first 60% of each team&apos;s maps, then looked for them on the rest. A habit reaches the brief only if it shows
        in at least {pct(m.gate.freq)} of rounds, on {m.gate.maps} maps or more, on {pct(m.gate.spread)} of those maps, and its interval stays above {pct(m.gate.low)}.
      </p>
      <div className="cols">
        <div>
          <h3>Still in 35% of later rounds</h3>
          {bar("Passed the test", passed.held / passed.n, `${passed.held} of ${passed.n}`, "hot")}
          {bar("Common, but failed it", rejected.held / rejected.n, `${rejected.held} of ${rejected.n}`)}
        </div>
        <div>
          <h3>Lost first duels that get traded</h3>
          {curve.map((c) => bar(`Nearest teammate ${c.hi > 100 ? `over ${c.lo}` : `${c.lo} to ${c.hi}`} m`,
            (c.util.k + c.dry.k) / (c.util.n + c.dry.n), num(c.util.n + c.dry.n), "hot"))}
          <p>Distance does most of the work. At 5 to 10 m, teammate utility in the 4 seconds before lifts it from {pct(curve[1]!.dry.k / curve[1]!.dry.n)} to {pct(curve[1]!.util.k / curve[1]!.util.n)}.</p>
        </div>
        <div>
          <h3>An idea that failed</h3>
          <p>We expected attackers to win more against defenders who had used up their utility. They do not. In even 5v5 rounds after a full buy, attackers won:</p>
          <table>
            <thead><tr><th>Clock</th><th>Least left</th><th>Most left</th></tr></thead>
            <tbody>{m.dry.filter((d) => d.t % 20 === 15).map((d) => <tr key={d.t}><td>{clock(d.t)}</td><td>{pct(d.low)}</td><td>{pct(d.high)}</td></tr>)}</tbody>
          </table>
        </div>
      </div>
      <ChanceCheck b={m.board} />
      <h3>What the numbers rest on</h3>
      <ul className="notes">
        <li>{num(m.rounds)} rounds, {num(m.maps)} maps and {m.teams} teams from the official GRID hackathon data, {m.from} to {m.to}.</li>
        {leftOut.length > 0 && <li>{leftOut.length} teams count towards these totals but have no page, because their current roster played fewer than 3 matches on every map: {leftOut.join(", ")}.</li>}
        <li>Setups come from ability events that GRID records in the buy phase. The {num(m.offgrid.n)} supplement records marked as missing from GRID are left out: {(100 * m.offgrid.at_reset / m.offgrid.n).toFixed(1)}% fire in the second before the buy phase starts, and {m.offgrid.in_buy_phase} fire during it.</li>
        <li>Charge counts match GRID&apos;s own snapshot at the plant {(100 * m.ledger.ok / m.ledger.n).toFixed(1)}% of the time ({num(m.ledger.n)} checks). The rest is mostly charges that refill mid-round.</li>
        <li>Cloud9&apos;s main team appears only in 2025 matches. Cloud9 GC appears from July to September 2026.</li>
        <li>GRID does not record where an ability lands, so this tool never claims to know.</li>
      </ul>
      <p className="legal">{synthetic ? "Floor plans above are invented. Findings in this section use match data" : "Floor plans are drawn from player positions. Match data"} by GRID, © GRID eSports GmbH and Riot Games. YOIMIYA isn&apos;t endorsed by Riot Games and doesn&apos;t reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.</p>
    </section>
  );
}

const signed = (v: number) => { const p = (v * 100).toFixed(1); return v >= 0.0005 ? `+${p}` : p.replace("-0.0", "0.0"); };
const FIFTHS = ["Lowest fifth", "Second", "Middle", "Fourth", "Highest fifth"];

/** How the win chance on the board did on matches that were not used to fit it. */
function ChanceCheck({ b }: { b: BoardCheck }) {
  if (!b.tests.length) return null;
  const miss = Math.max(...b.tests.flatMap((t) => t.calibration.map((c) => Math.abs(c.said - c.was))));
  const names = Object.keys(b.tests[0]!.gain);
  const list = (f: (t: BoardCheck["tests"][number]) => string) => b.tests.map(f).join(" and ");
  return (
    <div className="chance">
      <h2>On new matches, the round win chance came within {Math.ceil(miss * 100)} points in every group</h2>
      <p className="lead">
        We set it on {num(b.n_fit)} rounds from {b.fit_on}, then compared it with {list((t) => `${num(t.n)} rounds from ${t.group}`)}. Rounds are
        sorted by the attackers&apos; chance and cut into five equal groups. This says how rounds go on average. A single round can still go either way.
      </p>
      <div className="cols two">
        <div>
          <h3>What it said, and how often attackers won</h3>
          <table>
            <thead>
              <tr><td />{b.tests.map((t) => <th key={t.group} colSpan={2} scope="colgroup">{t.group}</th>)}</tr>
              <tr><th scope="col">Rounds</th>{b.tests.flatMap((t) => [<th key={`${t.group}s`} scope="col">Said</th>, <th key={`${t.group}w`} scope="col">Won</th>])}</tr>
            </thead>
            <tbody>{FIFTHS.map((f, i) => <tr key={f}><th scope="row">{f}</th>{b.tests.flatMap((t) => {
              const c = t.calibration[i]!;
              return [<td key={`${t.group}s`}>{pct(c.said)}</td>, <td key={`${t.group}w`}><b>{pct(c.was)}</b></td>];
            })}</tr>)}</tbody>
          </table>
        </div>
        <div>
          <h3>What each piece adds</h3>
          <p>Take one round the attackers won and one they lost. How often did the won one have the higher chance? Guessing gives 50%.</p>
          <table>
            <thead><tr><th scope="col">Forecast from</th>{b.tests.map((t) => <th key={t.group} scope="col">{t.group}</th>)}</tr></thead>
            <tbody>
              <tr><th scope="row">Equipment alone</th>{b.tests.map((t) => <td key={t.group}>{(t.auc_gear * 100).toFixed(1)}%</td>)}</tr>
              {names.map((k) => <tr key={k}><th scope="row">{k === "strength" ? "Equipment and team strength" : `Both, and ${k}`}</th>
                {b.tests.map((t) => <td key={t.group} title={`95% interval ${signed(t.gain[k]!.lo)} to ${signed(t.gain[k]!.hi)}`}>
                  {k === "strength" ? <b>{signed(t.gain[k]!.gain)}</b> : signed(t.gain[k]!.gain)}</td>)}</tr>)}
            </tbody>
          </table>
          <p>Differences are in points. Only equipment and strength are in the chance: anything else on top of them adds {(Math.max(...b.tests.flatMap((t) => names.filter((k) => k !== "strength").map((k) => t.gain[k]!.gain))) * 100).toFixed(1)} or less. Pistol rounds and overtime are left out of this table.</p>
        </div>
      </div>
    </div>
  );
}
